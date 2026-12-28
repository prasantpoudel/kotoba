#!/bin/sh
set -eu
# Let Compose resolve .env quoting, overrides and the published proxy port.
url=$(docker compose config --format json proxy | python3 -c '
import json, sys
proxy = json.load(sys.stdin)["services"]["proxy"]
port = next(p for p in proxy["ports"] if str(p["target"]) == "8080")
host = port.get("host_ip") or "127.0.0.1"
if host == "0.0.0.0":
    host = "127.0.0.1"
if host == "::":
    host = "::1"
if ":" in host:
    host = f"[{host}]"
scheme = "https" if proxy["environment"]["SITE"].startswith("https://") else "http"
print("{}://{}:{}/api/v1/health".format(scheme, host, port["published"]))
')
exec curl --noproxy '*' --retry 5 --retry-connrefused --retry-delay 2 --max-time 5 -fsS "$url"
