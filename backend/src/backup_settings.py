import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from cryptography.fernet import Fernet
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, model_validator

from vocabulary import Conn

router = APIRouter()
KEY_FILE = Path(os.getenv("BACKUP_CONFIG_KEY_FILE", "/backup-config-key/fernet.key"))


class BackupSettingsInput(BaseModel):
    bucket: str = Field(default="", max_length=63)
    region: str = Field(default="ap-northeast-1", min_length=1, max_length=80)
    object_prefix: str = Field(default="kotoba", max_length=512)
    endpoint_url: str = Field(default="", max_length=2048)
    interval_days: int = Field(default=2, ge=1, le=365)
    access_key_id: str = Field(default="", max_length=256)
    secret_access_key: str = Field(default="", max_length=4096)
    session_token: str = Field(default="", max_length=8192)
    clear_credentials: bool = False

    @model_validator(mode="after")
    def validate_backup_settings(self):
        self.bucket = self.bucket.strip()
        self.region = self.region.strip()
        self.object_prefix = self.object_prefix.strip("/")
        self.endpoint_url = self.endpoint_url.strip().rstrip("/")
        self.access_key_id = self.access_key_id.strip()
        if self.bucket and (
            not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", self.bucket)
            or ".." in self.bucket
        ):
            raise ValueError("Enter a valid S3 bucket name")
        if self.endpoint_url:
            parsed = urlsplit(self.endpoint_url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError("S3 endpoint must be an http or https URL")
        if bool(self.access_key_id) != bool(self.secret_access_key):
            raise ValueError("Enter both AWS access key fields")
        if self.session_token and not self.access_key_id:
            raise ValueError("A session token requires AWS access key fields")
        if self.clear_credentials and (
            self.access_key_id or self.secret_access_key or self.session_token
        ):
            raise ValueError("Clear saved credentials or enter new ones")
        return self


def fernet() -> Fernet:
    key_file = KEY_FILE
    if not key_file.exists() and os.getenv("DEV_ORIGIN"):
        key_file = Path(".backup-config.key")
        if not key_file.exists():
            key_file.write_bytes(Fernet.generate_key())
            key_file.chmod(0o600)
    try:
        return Fernet(key_file.read_bytes().strip())
    except OSError:
        raise HTTPException(503, "Backup credential encryption is unavailable") from None


def response(row: dict) -> dict:
    requested = row["manual_requested_at"]
    started = row["manual_started_at"]
    completed = row["manual_completed_at"]
    if requested is None:
        status = "not_run"
    elif completed is not None and completed >= requested:
        status = "failed" if row["manual_error"] else "completed"
    elif started is not None and started >= requested:
        status = "running"
    else:
        status = "queued"
    return {
        "bucket": row["bucket"],
        "region": row["region"],
        "object_prefix": row["object_prefix"],
        "endpoint_url": row["endpoint_url"],
        "interval_days": row["interval_days"],
        "credentials_configured": bool(row["credentials_ciphertext"]),
        "manual_backup_status": status,
        "manual_backup_error": row["manual_error"],
        "manual_backup_archive": row["manual_archive"],
        "manual_backup_completed_at": completed,
    }


@router.get("/backup-settings")
def get_settings(db: Conn):
    row = db.one("SELECT * FROM backup_configuration WHERE id = 1")
    return response(row)


@router.put("/backup-settings")
def update_settings(db: Conn, value: BackupSettingsInput):
    row = db.one("SELECT * FROM backup_configuration WHERE id = 1")
    ciphertext = row["credentials_ciphertext"]
    if value.clear_credentials:
        ciphertext = None
    elif value.access_key_id and value.secret_access_key:
        plaintext = json.dumps(
            {
                "access_key_id": value.access_key_id,
                "secret_access_key": value.secret_access_key,
                "session_token": value.session_token,
            }
        ).encode()
        ciphertext = fernet().encrypt(plaintext).decode()

    db.run(
        """
            UPDATE backup_configuration
            SET bucket = :bucket,
                region = :region,
                object_prefix = :object_prefix,
                endpoint_url = :endpoint_url,
                interval_days = :interval_days,
                credentials_ciphertext = :credentials_ciphertext,
                updated_at = NOW()
            WHERE id = 1
        """,
        bucket=value.bucket,
        region=value.region,
        object_prefix=value.object_prefix,
        endpoint_url=value.endpoint_url,
        interval_days=value.interval_days,
        credentials_ciphertext=ciphertext,
    )
    return {
        "bucket": value.bucket,
        "region": value.region,
        "object_prefix": value.object_prefix,
        "endpoint_url": value.endpoint_url,
        "interval_days": value.interval_days,
        "credentials_configured": bool(ciphertext),
    }


@router.post("/backup-settings/run")
def request_backup(db: Conn):
    row = db.one("SELECT manual_requested_at, manual_completed_at FROM backup_configuration WHERE id = 1")
    if row["manual_requested_at"] and (
        row["manual_completed_at"] is None
        or row["manual_completed_at"] < row["manual_requested_at"]
    ):
        raise HTTPException(409, "A backup is already queued or running")
    db.run(
        """
            UPDATE backup_configuration
            SET manual_requested_at = NOW(),
                manual_started_at = NULL,
                manual_error = NULL,
                manual_archive = NULL,
                updated_at = NOW()
            WHERE id = 1
        """
    )
    return {"status": "queued"}
