import base64
import os
import tempfile
from pathlib import Path

import oci

from core.logger import logger


def _private_key_pem() -> str:
    # Nhận OCI_KEY_B64 dạng base64, PEM thô, hoặc PEM escape \n
    raw = os.getenv("OCI_KEY_B64", "").strip()
    if not raw:
        raise ValueError("Thiếu OCI_KEY_B64 (private key của OCI API).")
    if "BEGIN" in raw:
        return raw.replace("\\n", "\n")
    try:
        return base64.b64decode(raw).decode("utf-8")
    except Exception as exc:
        raise ValueError(f"OCI_KEY_B64 không giải mã được: {exc}") from exc


def _write_temp_key(pem: str) -> str:
    path = Path(tempfile.gettempdir()) / "oci_api_key.pem"
    path.write_text(pem if pem.endswith("\n") else pem + "\n", encoding="utf-8")
    path.chmod(0o600)
    return str(path)


def load_oci_config() -> dict:
    # Dựng config OCI từ biến môi trường (Render không có ~/.oci)
    oci_cfg = {
        "user": os.getenv("OCI_USER", "").strip(),
        "fingerprint": os.getenv("OCI_FINGERPRINT", "").strip(),
        "tenancy": os.getenv("OCI_TENANCY", "").strip(),
        "region": os.getenv("OCI_REGION", "").strip(),
        "key_file": _write_temp_key(_private_key_pem()),
    }

    pass_phrase = os.getenv("OCI_PASSPHRASE", "")
    if pass_phrase:
        oci_cfg["pass_phrase"] = pass_phrase

    missing = [k for k in ("user", "fingerprint", "tenancy", "region") if not oci_cfg[k]]
    if missing:
        raise ValueError("Thiếu biến môi trường OCI: " + ", ".join(missing))

    oci.config.validate_config(oci_cfg)
    logger.info("Đã nạp OCI credentials (region: %s)", oci_cfg["region"])
    return oci_cfg
