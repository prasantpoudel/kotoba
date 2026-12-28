# Deployment and recovery

**Start here:** [Raspberry Pi setup from GitHub SSH key to Cloudflare Tunnel](PI_SETUP.md). Includes updates, backups and 502 troubleshooting.

Use a 64-bit OS, persistent SSD and Compose. Images target Linux multi-architecture runtimes. Build on the destination. The init container generates separate role passwords in named volumes. For an existing installation, follow the [PostgreSQL migration guide](POSTGRES.md) before upgrading. PostgreSQL has no published port. The frontend and API are reachable only through Caddy. No login is enabled by default.

## Private iPhone installation

Keep the default binding for host-only use. For another device, use a private VPN or a trusted LAN. Bind only to the host's private address in .env, e.g. BIND=192.168.1.40. Use PORT=8080 and SITE=https://192.168.1.40:8080 with the actual host address. Inside the site block in infrastructure/Caddyfile add the following, replacing HASH with the output from `docker compose exec proxy caddy hash-password`.

```caddy
tls internal
basic_auth {
  learner HASH
}
```

Recreate the proxy with `docker compose up -d --force-recreate proxy`. Export the public CA certificate with `docker compose cp proxy:/data/caddy/pki/authorities/local/root.crt ./kotoba-root.crt`. Transfer only this certificate through a trusted channel. Install and enable full trust on devices you control only if you trust this server as a certificate authority. Protect the certs volume. Alternatively terminate HTTPS on your private VPN. Never forward this service to the public internet.

Visit the HTTPS address on Safari, use Share and Add to Home Screen. The manifest supports standalone use. Reviews require the server. Set your study timezone in Settings.

## Backups

Run `make backup` before upgrades. The backup service writes a PostgreSQL custom archive every 24 hours to `./backups`. To configure S3, open **Settings → Backups** and enter the bucket, region, object prefix, optional endpoint, interval and AWS credentials. Access keys are encrypted by the server and never returned to the browser. The server can also use its configured AWS role or credential provider when keys are left empty. See the [S3 credential guide](S3_BACKUP_IAM.md) for an upload-only IAM policy. The interval accepts 1–365 days and defaults to 2 days. S3 uploads start once a bucket is configured, then follow the saved interval. Use **Run backup now** in Settings for an immediate local backup and S3 upload. Failed uploads are logged by the backup service and retried hourly. Each upload uses a unique object key, so a retry does not replace an earlier archive. Use bucket default encryption and a lifecycle policy for retention. Check `docker compose logs backup` for upload status. Local backups continue when S3 is not configured.

Download a trusted S3 archive with `aws s3 cp s3://BUCKET/kotoba/FILE.dump backups/FILE.dump`, then verify it with `docker compose exec -T db pg_restore -l < backups/FILE.dump`.

Restore a trusted matching-version archive using `make restore FILE=backups/FILE.dump`. This takes a safety dump, stops writers and replaces database contents in a single transaction. After restoring data, the command reapplies ownership, migrations and grants. If any step fails, keep writers stopped until the database and role permissions have been verified. Keep archives private.

Settings also provides a version 2 JSON snapshot and transactional replacement for small libraries. Only restore trusted files. The browser restore limit is 10 MB. Use PostgreSQL dumps for larger libraries. Vocabulary-only export omits schedules and history.

## Raspberry Pi 5 production

The default compose.yaml is self-contained. Use Raspberry Pi OS 64-bit with Docker Engine and the Compose plugin. No separate Node, Python or storage service is required on the host. The persistent services are Next.js, FastAPI, PostgreSQL, Caddy and a daily backup loop built from the PostgreSQL image with the AWS SDK. The init, provision and migrate jobs run before the API and backup worker. Restart policies bring services back after reboot when Docker starts. A network connection is needed for the initial build.

Run these commands inside a clean Git checkout of main with Make, curl and Python 3 installed on the Pi.

```sh
cp -n .env.example .env
make deploy
docker compose ps
make health
```

For a lower peak memory build, run `docker compose build backend` and `docker compose build frontend` separately before starting. Default access stays loopback-only. Use the SSH tunnel in the README or the private HTTPS setup above.

The application stores deck artwork along with vocabulary in the local PostgreSQL volume and includes it in pg_dump. Copying source code does not copy a library. For an existing Mac library use Settings → Download full backup on the Mac and restore on the empty Pi. For larger databases follow the native backup and recovery procedure above.

## Optional Cloudflare Tunnel

The default installation works without Cloudflare. For private remote access, keep BIND=127.0.0.1 and SITE=:8080. Remove any local-only TLS directive from the Caddy site before using the HTTP tunnel origin. No router forwarding is needed.

1. In Cloudflare Zero Trust create a remotely managed tunnel. Copy only its token into the Pi's private .env file. Uncomment both Cloudflare lines from .env.example, setting COMPOSE_PROFILES=cloudflare and CLOUDFLARE_TUNNEL_TOKEN to the real value. Use chmod 600 .env. Do not commit this file or share rendered Compose configuration.
2. Before publishing, configure a Cloudflare Access self-hosted application covering the entire hostname, including /api/*, with an allow policy restricted to your email. Kotoba has no built-in login. Verify that an unauthenticated browser is challenged by Access.
3. Run make deploy and check docker compose logs --tail=30 cloudflared.
4. Route the public hostname to HTTP service http://proxy:8080 in Cloudflare. Keep the original HTTP Host header. The proxy is Caddy on the private Compose network. Do not use localhost as the origin inside the connector. Cloudflare terminates external HTTPS and proxies traffic through the tunnel.

To disable the connector, run docker compose --profile cloudflare rm -sf cloudflared, then remove the two Cloudflare settings from .env and disable the route in Cloudflare.
