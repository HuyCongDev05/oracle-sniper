import time
from typing import List, Optional

import oci

from core.config import BotConfig
from core.logger import logger


def get_availability_domains(
    identity_client: oci.identity.IdentityClient, cfg: BotConfig
) -> List[str]:
    # Cho phép liệt kê AD thủ công, phân tách bằng dấu phẩy
    if cfg.availability_domain.upper() != "AUTO":
        ads = [ad.strip() for ad in cfg.availability_domain.split(",") if ad.strip()]
        if ads:
            return ads

    resp = identity_client.list_availability_domains(cfg.compartment_id)
    ads = [ad.name for ad in resp.data]
    if not ads:
        raise RuntimeError("Không tìm thấy Availability Domain nào trong compartment.")
    return ads


def find_existing_instance(
    compute_client: oci.core.ComputeClient, cfg: BotConfig
) -> Optional[oci.core.models.Instance]:
    # STOPPED cũng tính là đã tồn tại -> bot dừng, không tạo thêm
    active_states = {"PROVISIONING", "STARTING", "RUNNING", "STOPPING", "STOPPED"}
    instances = compute_client.list_instances(
        compartment_id=cfg.compartment_id, display_name=cfg.display_name
    ).data
    for inst in instances:
        if inst.lifecycle_state in active_states:
            return inst
    return None


def build_launch_details(
    cfg: BotConfig, availability_domain: str
) -> oci.core.models.LaunchInstanceDetails:
    source_details = oci.core.models.InstanceSourceViaImageDetails(
        source_type="image",
        image_id=cfg.image_id,
        boot_volume_size_in_gbs=cfg.boot_volume_size_in_gbs,
    )

    create_vnic_details = oci.core.models.CreateVnicDetails(
        subnet_id=cfg.subnet_id,
        assign_public_ip=True,
    )

    # Shape Flex mới cần khai báo OCPU/RAM, shape cố định thì bỏ qua
    shape_config = None
    if "Flex" in cfg.shape:
        shape_config = oci.core.models.LaunchInstanceShapeConfigDetails(
            ocpus=cfg.ocpus,
            memory_in_gbs=cfg.memory_in_gbs,
        )

    return oci.core.models.LaunchInstanceDetails(
        compartment_id=cfg.compartment_id,
        availability_domain=availability_domain,
        shape=cfg.shape,
        display_name=cfg.display_name,
        source_details=source_details,
        create_vnic_details=create_vnic_details,
        shape_config=shape_config,
        metadata={"ssh_authorized_keys": cfg.ssh_public_key},
    )


def get_public_ip(
    compute_client: oci.core.ComputeClient,
    network_client: oci.core.VirtualNetworkClient,
    compartment_id: str,
    instance_id: str,
) -> Optional[str]:
    # IP thường chậm vài giây sau khi tạo máy: thử 6 lần, cách nhau 5s
    for _ in range(6):
        try:
            attachments = compute_client.list_vnic_attachments(
                compartment_id=compartment_id, instance_id=instance_id
            ).data
            for att in attachments:
                if att.vnic_id:
                    vnic = network_client.get_vnic(att.vnic_id).data
                    if vnic.public_ip:
                        return vnic.public_ip
        except Exception:
            pass
        time.sleep(5)
    return None


def run_check(
    oci_cfg: dict,
    identity_client: oci.identity.IdentityClient,
    compute_client: oci.core.ComputeClient,
    network_client: oci.core.VirtualNetworkClient,
    cfg: BotConfig,
) -> None:
    logger.info("Đang kiểm tra kết nối OCI (region: %s)...", oci_cfg.get("region"))
    ads = get_availability_domains(identity_client, cfg)
    logger.info("Availability Domains khả dụng: %s", ", ".join(ads))

    subnet = network_client.get_subnet(cfg.subnet_id).data
    logger.info("Subnet hợp lệ: %s (CIDR: %s)", subnet.display_name, subnet.cidr_block)

    image = compute_client.get_image(cfg.image_id).data
    logger.info("Image hợp lệ: %s (%s)", image.display_name, image.operating_system)

    existing = find_existing_instance(compute_client, cfg)
    if existing:
        logger.warning(
            "Đã có VPS trùng tên '%s' (OCID: %s, Trạng thái: %s)",
            existing.display_name,
            existing.id,
            existing.lifecycle_state,
        )
    else:
        logger.info("Chưa có VPS nào tên '%s'. Cấu hình sẵn sàng!", cfg.display_name)


def is_retryable_error(err: oci.exceptions.ServiceError) -> bool:
    # Hết slot / rate-limit thì thử lại, còn lại là lỗi cấu hình
    msg = (err.message or "").lower()
    code = (err.code or "").lower()
    if err.status == 429 or "toomanyrequests" in code:
        return True
    if err.status == 500 and (
        "out of host capacity" in msg
        or "out of capacity" in msg
        or "internalerror" in code
    ):
        return True
    if "capacity" in msg:
        return True
    return False
