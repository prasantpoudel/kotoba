import argparse
import json
import logging
import os
import subprocess
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import boto3
import psycopg2
from cryptography.fernet import Fernet

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("kotoba.backup")

ARCHIVES = Path(os.getenv("ARCHIVES_DIR", "/archives"))
LOCAL_MARKER = ARCHIVES / ".last-local-backup"
S3_MARKER = ARCHIVES / ".last-s3-backup"
PENDING_MARKER = ARCHIVES / ".pending-s3-backup"
CONFIG_KEY = Path("/backup-config-key/fernet.key")
DAY = 24 * 60 * 60
CHECK_INTERVAL = 30


def pg_dump_env() -> dict[str, str]:
    return dict(os.environ) | {
        "PGPASSWORD": Path("/key/password").read_text().strip(),
        "PGHOST": "db",
        "PGUSER": "kotoba_backup",
        "PGDATABASE": "kotoba",
    }


def dump_to_stdout() -> None:
    subprocess.run(["pg_dump", "-Fc"], env=pg_dump_env(), check=True)


def archive() -> Path:
    ARCHIVES.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(prefix=".kotoba-", dir=ARCHIVES, delete=False) as f:
        temporary = Path(f.name)
    try:
        subprocess.run(
            ["pg_dump", "-Fc", "-f", str(temporary)], env=pg_dump_env(), check=True
        )
        created = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        destination = ARCHIVES / f"kotoba-{created}-{uuid4().hex[:8]}.dump"
        os.chmod(temporary, 0o600)
        try:
            os.chown(temporary, ARCHIVES.stat().st_uid, ARCHIVES.stat().st_gid)
        except PermissionError:
            if temporary.stat().st_uid != ARCHIVES.stat().st_uid:
                raise
        os.replace(temporary, destination)
        return destination
    finally:
        temporary.unlink(missing_ok=True)


def read_marker(path: Path) -> int:
    try:
        return int(path.read_text().strip())
    except FileNotFoundError:
        return 0


def write_marker(path: Path, value: str | int) -> None:
    with tempfile.NamedTemporaryFile(
        mode="w", prefix=f".{path.name}-", dir=ARCHIVES, delete=False
    ) as f:
        temporary = Path(f.name)
        f.write(f"{value}\n")
    os.replace(temporary, path)


def backup_configuration() -> dict:
    result = subprocess.run(
        [
            "psql",
            "-X",
            "-Atq",
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            """
            SELECT JSON_BUILD_OBJECT(
                'bucket', bucket,
                'region', region,
                'object_prefix', object_prefix,
                'endpoint_url', endpoint_url,
                'interval_days', interval_days,
                'credentials_ciphertext', credentials_ciphertext,
                'manual_requested_at', FLOOR(EXTRACT(EPOCH FROM manual_requested_at)),
                'manual_completed_at', FLOOR(EXTRACT(EPOCH FROM manual_completed_at))
            )::TEXT FROM backup_configuration WHERE id = 1
            """,
        ],
        env=pg_dump_env(),
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def update_manual_request(
    requested_at: int, started: bool, error: str = "", archive_name: str = ""
) -> None:
    env = pg_dump_env()
    connection = psycopg2.connect(
        host=env["PGHOST"],
        user=env["PGUSER"],
        password=env["PGPASSWORD"],
        dbname=env["PGDATABASE"],
    )
    try:
        with connection.cursor() as cursor:
            if started:
                cursor.execute(
                    """
                        UPDATE backup_configuration
                        SET manual_started_at = NOW()
                        WHERE id = 1
                            AND FLOOR(EXTRACT(EPOCH FROM manual_requested_at))::BIGINT = %s
                            AND (manual_completed_at IS NULL OR manual_completed_at < manual_requested_at)
                    """,
                    (requested_at,),
                )
            else:
                cursor.execute(
                    """
                        UPDATE backup_configuration
                        SET manual_completed_at = NOW(),
                            manual_error = %s,
                            manual_archive = %s
                        WHERE id = 1
                            AND FLOOR(EXTRACT(EPOCH FROM manual_requested_at))::BIGINT = %s
                    """,
                    (error[:500] or None, archive_name or None, requested_at),
                )
        connection.commit()
    finally:
        connection.close()


def s3_client(config: dict):
    credentials = {}
    if config["credentials_ciphertext"]:
        cipher = Fernet(CONFIG_KEY.read_bytes().strip())
        secret = json.loads(
            cipher.decrypt(config["credentials_ciphertext"].encode()).decode()
        )
        credentials = {
            "aws_access_key_id": secret["access_key_id"],
            "aws_secret_access_key": secret["secret_access_key"],
        }
        if secret["session_token"]:
            credentials["aws_session_token"] = secret["session_token"]
    return boto3.client(
        "s3",
        region_name=config["region"],
        endpoint_url=config["endpoint_url"] or None,
        **credentials,
    )


def upload(path: Path, config: dict) -> None:
    bucket = config["bucket"]
    prefix = config["object_prefix"].strip("/") or "kotoba"
    key = f"{prefix}/{path.name}"
    s3_client(config).upload_file(str(path), bucket, key)
    log.info("Uploaded %s to s3://%s/%s", path.name, bucket, key)


def run_manual_request(config: dict) -> None:
    requested_at = config["manual_requested_at"]
    completed_at = config["manual_completed_at"]
    if requested_at is None or (completed_at is not None and completed_at >= requested_at):
        return

    update_manual_request(requested_at, started=True)
    archive_file: Path | None = None
    try:
        archive_file = archive()
        if config["bucket"]:
            upload(archive_file, config)
            write_marker(S3_MARKER, int(time.time()))
        update_manual_request(requested_at, started=False, archive_name=archive_file.name)
        log.info("On-demand backup completed: %s", archive_file.name)
    except Exception as error:
        update_manual_request(
            requested_at,
            started=False,
            error=f"{type(error).__name__}: {error}",
            archive_name=archive_file.name if archive_file else "",
        )
        log.exception("On-demand backup failed")


def backup_once() -> None:
    now = int(time.time())
    archive_file: Path | None = None
    config = backup_configuration()

    if now >= read_marker(LOCAL_MARKER) + DAY:
        archive_file = archive()
        write_marker(LOCAL_MARKER, now)
        log.info("Saved local backup %s", archive_file.name)

    if not config["bucket"]:
        run_manual_request(config)
        return

    run_manual_request(config)
    config = backup_configuration()

    interval = config["interval_days"]
    last_s3 = read_marker(S3_MARKER)
    if last_s3 and now < last_s3 + interval * DAY:
        return

    pending: Path | None = None
    try:
        pending = Path(PENDING_MARKER.read_text().strip())
    except FileNotFoundError:
        pass
    if pending and pending.is_file():
        archive_file = pending
    elif archive_file is None:
        archive_file = archive()
        log.info("Saved local backup %s for S3 upload", archive_file.name)

    assert archive_file is not None
    write_marker(PENDING_MARKER, str(archive_file))
    try:
        upload(archive_file, config)
    except Exception:
        log.exception("S3 backup upload failed; retrying on the next hourly check")
        return
    write_marker(S3_MARKER, int(time.time()))
    PENDING_MARKER.unlink(missing_ok=True)


def run() -> None:
    while True:
        backup_once()
        time.sleep(CHECK_INTERVAL)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dump-stdout", action="store_true")
    parser.add_argument("--archive-once", action="store_true")
    args = parser.parse_args()
    if args.dump_stdout:
        dump_to_stdout()
    elif args.archive_once:
        print(archive())
    else:
        run()


if __name__ == "__main__":
    main()
