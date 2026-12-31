"""Select local Compose images by their build inputs, even across skipped releases."""

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path

# Keep these paths in sync with COPY instructions and .dockerignore.
INPUTS = {
    "frontend": [
        "frontend/" + path
        for path in (
            "Dockerfile",
            ".dockerignore",
            "package.json",
            "pnpm-lock.yaml",
            "next.config.mjs",
            "postcss.config.mjs",
            "tsconfig.json",
            "next-env.d.ts",
            "public",
            "src",
        )
    ],
    "backend": [
        "backend/" + path
        for path in (
            "Dockerfile",
            ".dockerignore",
            "pyproject.toml",
            "uv.lock",
            "alembic.ini",
            "migrations",
            "src",
            "setup",
        )
    ],
    "backup": [
        "infrastructure/db/Dockerfile",
        "backend/src/backup.py",
        ".dockerignore",
    ],
}


def fingerprint(service, build):
    digest = hashlib.sha256(json.dumps(build, sort_keys=True).encode())
    for name in INPUTS[service]:
        root = Path(name)
        for path in sorted(root.rglob("*")) if root.is_dir() else [root]:
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            if service == "backend" and path == Path("backend/src/backup.py"):
                continue
            digest.update(os.fsencode(path) + b"\0")
            digest.update(str(path.stat().st_mode).encode() + b"\0")
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--backup", action="store_true")
    args = parser.parse_args()
    compose = ["docker", "compose"]
    config = json.loads(
        subprocess.check_output([*compose, "config", "--format", "json"])
    )
    selected = []
    env = os.environ.copy()
    for service in ["backup"] if args.backup else INPUTS:
        spec = config["services"][service]
        image = spec.get("image", f"{config['name']}-{service}")
        key = fingerprint(service, spec["build"])
        env[f"KOTOBA_{service.upper()}_INPUTS"] = key
        result = subprocess.run(
            [
                "docker",
                "image",
                "inspect",
                "--format",
                '{{index .Config.Labels "io.kotoba.inputs"}}',
                image,
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode or result.stdout.strip() != key:
            selected.append(service)
    if selected:
        print("Building", *selected, flush=True)
        subprocess.run([*compose, "build", *selected], env=env, check=True)
    else:
        print("Local images are current")


if __name__ == "__main__":
    main()
