import os
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv


@dataclass
class BotConfig:
    compartment_id: str
    availability_domain: str
    subnet_id: str
    image_id: str
    ssh_public_key: str
    display_name: str
    shape: str
    ocpus: float
    memory_in_gbs: float
    boot_volume_size_in_gbs: int
    retry_interval_seconds: int
    retry_jitter_seconds: int
    telegram_bot_token: str
    telegram_chat_id: str


def require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value or "xxxx" in value:
        raise ValueError(f"Thiếu hoặc chưa cấu hình biến môi trường: {name}")
    return value


def load_config(dotenv_path: Optional[str] = None) -> BotConfig:
    # Render inject env thật; .env chỉ dùng khi chạy local
    load_dotenv(dotenv_path=dotenv_path, override=False)

    return BotConfig(
        compartment_id=require_env("COMPARTMENT_ID"),
        availability_domain=os.getenv("AVAILABILITY_DOMAIN", "AUTO").strip(),
        subnet_id=require_env("SUBNET_ID"),
        image_id=require_env("IMAGE_ID"),
        ssh_public_key=require_env("SSH_PUBLIC_KEY"),
        display_name=os.getenv("DISPLAY_NAME", "free-vps-singapore").strip(),
        shape=os.getenv("SHAPE", "VM.Standard.A1.Flex").strip(),
        ocpus=float(os.getenv("OCPUS", "2")),
        memory_in_gbs=float(os.getenv("MEMORY_IN_GBS", "12")),
        boot_volume_size_in_gbs=int(os.getenv("BOOT_VOLUME_SIZE_IN_GBS", "50")),
        retry_interval_seconds=max(15, int(os.getenv("RETRY_INTERVAL_SECONDS", "90"))),
        retry_jitter_seconds=max(0, int(os.getenv("RETRY_JITTER_SECONDS", "15"))),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
        telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", "").strip(),
    )
