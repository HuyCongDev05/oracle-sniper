import argparse
import sys
import threading

import oci

from core.config import load_config
from core.health import start_health_server
from core.logger import logger
from core.oci_client import load_oci_config
from core.oci_ops import run_check
from core.sniper import run_sniper


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Oracle Cloud Always Free VPS Sniper (Render worker)"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Chỉ kiểm tra cấu hình & kết nối OCI rồi thoát.",
    )
    args = parser.parse_args()

    # Mở cổng trước để Render health check không timeout
    start_health_server()

    try:
        cfg = load_config()
        oci_cfg = load_oci_config()
    except Exception as exc:
        logger.error("Lỗi cấu hình: %s", exc)
        sys.exit(1)

    if args.check:
        identity_client = oci.identity.IdentityClient(oci_cfg)
        compute_client = oci.core.ComputeClient(oci_cfg)
        network_client = oci.core.VirtualNetworkClient(oci_cfg)
        try:
            run_check(oci_cfg, identity_client, compute_client, network_client, cfg)
        except oci.exceptions.ServiceError as exc:
            logger.error("Lỗi OCI API [%s - %s]: %s", exc.status, exc.code, exc.message)
            sys.exit(1)
        return

    ok = run_sniper(cfg, oci_cfg)

    if ok:
        # Đã có VPS: giữ process để Render không restart vòng canh vô ích
        logger.info("Đã có VPS. Giữ process sống, không canh tiếp.")
        threading.Event().wait()

    sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.info("Đã dừng bot (Ctrl+C).")
