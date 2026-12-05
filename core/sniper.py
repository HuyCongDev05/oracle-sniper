import random
import time

import oci

from core.config import BotConfig
from core.logger import logger
from core.notify import notify
from core.oci_ops import (
    build_launch_details,
    find_existing_instance,
    get_availability_domains,
    get_public_ip,
    is_retryable_error,
)


def run_sniper(cfg: BotConfig, oci_cfg: dict) -> bool:
    identity_client = oci.identity.IdentityClient(oci_cfg)
    compute_client = oci.core.ComputeClient(oci_cfg)
    network_client = oci.core.VirtualNetworkClient(oci_cfg)

    ads = get_availability_domains(identity_client, cfg)
    logger.info(
        "Bắt đầu canh VPS '%s' | Shape: %s (%s OCPU, %s GB RAM) | ADs: %s",
        cfg.display_name,
        cfg.shape,
        cfg.ocpus,
        cfg.memory_in_gbs,
        ", ".join(ads),
    )

    attempt = 0

    while True:
        existing = find_existing_instance(compute_client, cfg)
        if existing:
            msg = (
                f"[Oracle Bot] VPS '{existing.display_name}' đã tồn tại "
                f"(OCID: {existing.id}, trạng thái: {existing.lifecycle_state}). Dừng canh."
            )
            logger.info(msg)
            notify(cfg, msg)
            return True

        for ad in ads:
            attempt += 1
            logger.info("Lần thử #%d tại AD: %s ...", attempt, ad)
            try:
                details = build_launch_details(cfg, ad)
                resp = compute_client.launch_instance(details)
                inst = resp.data
                logger.info("TẠO VPS THÀNH CÔNG! OCID: %s", inst.id)

                public_ip = get_public_ip(
                    compute_client, network_client, cfg.compartment_id, inst.id
                )
                ip_text = public_ip if public_ip else "Đang cấp phát (xem trên Console)"
                success_msg = (
                    f"[Oracle Bot] Tạo VPS thành công!\n"
                    f"Tên: {inst.display_name}\n"
                    f"AD: {ad}\n"
                    f"Shape: {cfg.shape} ({cfg.ocpus} OCPU / {cfg.memory_in_gbs} GB)\n"
                    f"Public IP: {ip_text}\n"
                    f"OCID: {inst.id}"
                )
                logger.info(success_msg)
                notify(cfg, success_msg)
                return True

            except oci.exceptions.ServiceError as exc:
                if is_retryable_error(exc):
                    extra_wait = 60 if exc.status == 429 else 0
                    logger.warning(
                        "Chưa có slot [%s - %s]: %s", exc.status, exc.code, exc.message
                    )
                    if extra_wait:
                        logger.warning("Bị rate-limit (429), nghỉ thêm %ds...", extra_wait)
                        time.sleep(extra_wait)
                else:
                    err_msg = (
                        f"Lỗi cấu hình/quyền hạn không thể tự phục hồi "
                        f"[{exc.status} - {exc.code}]: {exc.message}"
                    )
                    logger.error(err_msg)
                    notify(cfg, f"[Oracle Bot] Dừng bot vì lỗi:\n{err_msg}")
                    return False
            except Exception as exc:
                logger.warning("Lỗi mạng/tạm thời: %s", exc)

        # Jitter để tránh nhịp cố định bị Oracle nghi bot
        sleep_sec = cfg.retry_interval_seconds + random.randint(
            0, cfg.retry_jitter_seconds
        )
        logger.info("Đợi %d giây trước lần thử tiếp theo...", sleep_sec)
        time.sleep(sleep_sec)
