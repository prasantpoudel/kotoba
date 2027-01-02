# Raspberry Pi deployment

[Update](#update-kotoba) · [Backups](BACKUPS.md) · [Remote access](#remote-access) · [Troubleshooting](#troubleshooting) · [Storage](#cache-retention)

Use a 64-bit Pi with Docker Engine, Compose, Git, Make, Python 3 and curl. Run commands as the deployment user with Docker access. Kotoba has no built-in login. Keep the default loopback binding.

## Install

```sh
mkdir -p ~/apps
cd ~/apps
git clone --branch develop --single-branch https://github.com/prasantpoudel/kotoba.git
cd kotoba
cp -n .env.example .env
chmod 600 .env
make deploy
docker compose ps -a
make health
```

The init, provision and migrate jobs should exit with code 0. To check from another computer, run `ssh -N -L 18080:127.0.0.1:8080 your-user@raspberrypi.local` there and open http://127.0.0.1:18080.

## Update Kotoba

For the first upgrade from the original postgres database, follow the [legacy procedure](BACKUPS.md#legacy-postgresql-upgrade). For a single-branch clone previously tracking only main, run `git remote set-branches --add origin develop` once. For routine updates, start in a clean checkout. `make deploy` checks that HEAD matches the latest remote develop.

```sh
cd ~/apps/kotoba
make backup
git fetch origin refs/heads/develop:refs/remotes/origin/develop
git switch develop
git merge --ff-only origin/develop
make deploy
make health
```

The first selective deployment builds all three local images. Later runs compare each image’s input label with the current source files and Compose build settings. This works across multiple pulls. Missing or unlabelled images rebuild. A frontend change builds only the frontend, migrations share the backend image, and changes to the backup worker build only backup. Documentation-only changes skip all builds. Compose still applies configuration changes and runs required startup jobs. `make backup` checks only the backup image.

Changes to remote base tags alone do not trigger builds. To refresh base images deliberately, run `docker compose build --pull` followed by `make deploy` on clean, current develop. Manual builds lack the input labels, so the next deploy runs the build steps again using the refreshed cache.

## Remote access

For Cloudflare, protect the entire hostname with [Access](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app/) before adding a public route. Allow only your email, with no bypass or path exceptions. Create one tunnel and store its token privately in the Pi’s `.env` alongside the default settings.

```dotenv
COMPOSE_PROFILES=cloudflare
CLOUDFLARE_TUNNEL_TOKEN=REPLACE_ME
CLOUDFLARED_HOSTNAME=kotoba-pi5
```

Run `docker compose config -q` and `make deploy`. Route the hostname to `http://proxy:8080` inside Docker. Compose already runs the connector. In a private browser, confirm both the home page and `/api/v1/health` require login. Disable the route if either is public. After signing in on iPhone, use Safari’s **Share → Add to Home Screen**.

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

## Troubleshooting

Run these commands from the checkout when the site reports 502 or a startup job fails.

```sh
docker compose ps -a
docker compose logs --since=10m --tail=80 proxy backend frontend
make health
```

If local health succeeds but remote access fails intermittently, check `docker compose logs cloudflared` and the tunnel’s connector list. Compare `docker compose ps -q cloudflared` with the running containers. Confirm which connector belongs to this deployment before stopping a duplicate. After changing the token, run `docker compose up -d --force-recreate cloudflared`.

## Cache retention

Check free space and identify the builder before deciding whether to reclaim space.

```sh
df -h /
docker system df -v
docker buildx ls
docker buildx du --builder default
```

The default builder can contain other projects. Leave it alone unless all users agree on retention. A dedicated builder makes it possible to expire only Kotoba cache. It adds a BuildKit container and its own cache volume, which may duplicate base layers. Create it once if this trade-off makes sense.

```sh
docker buildx create --name kotoba-build --driver docker-container
export BUILDX_BUILDER=kotoba-build
make deploy
docker buildx du --builder kotoba-build
```

Set the same environment variable in each deployment shell, including for manual backups that build the worker. Review usage monthly. If space is tight, expire unused cache older than seven days on that dedicated builder after checking its name and contents. The command asks for confirmation.

```sh
docker buildx prune --builder kotoba-build --filter 'until=168h'
```

This is an age threshold, not a hard cap. A cache miss can require network access and another cold build. Avoid host-wide prune commands and volume removal. Keep the previous working images until the new release passes its checks.

## Database and rollback

Keep the database and provisioner on postgres:17. A smaller Alpine variant would change the C library and potentially locale, collation and extension behavior. Before considering a switch, compare server major versions, encoding, locale providers, collation versions and installed extensions. Restore a logical dump into a fresh cluster, check ordering and indexes, run migrations and exercise study. Never test a different distribution against the live data directory.

Before upgrading, run `make backup`, verify the archive and record the working commit and Compose project name. Preserve the existing key volumes and backup directory. After deployment run `make health`, open the UI, perform a review and verify another backup. For this image-only change, roll back by checking out the recorded commit in the same clean deployment directory and running `docker compose up -d --build` with the original project name and environment. Verify health and study again. No schema rollback or data restore is needed for this change.

## Raspberry Pi benchmark

Measured on the same ARM64 Pi with a fresh docker-container builder per variant, limited to 2.5 CPUs and 2400 MB of memory. The comparison built frontend, backend and backup together, then repeated the unchanged build twice. Migration uses the backend layers. Measurements preceded the selective deployment change. Build times include registry access and image loading. Background activity, including cleanup of the baseline builder during the second cold build, can affect timing.

| Measurement | Original | Revised |
| --- | ---: | ---: |
| Cold build | 259 s | 219 s |
| Warm builds | 25 / 24 s | 24 / 14 s |
| Dedicated builder cache, all reclaimable | 2.662 GB | 2.145 GB |
| Frontend compilation cache layer | 244 MB | 6.68 MB |

Neither unchanged rebuild increased the reported builder cache at this precision. The host default builder stayed at 6.929 GB with 5.614 GB reclaimable. Dedicated builder storage appears under Docker volumes, so measure it with `docker buildx du --builder NAME`.

| Image | Original total / shared / unique MB | Revised total / shared / unique MB |
| --- | ---: | ---: |
| Frontend | 422 / 135.9 / 286.4 | 96.5 / 87.63 / 8.86 |
| Backup | 841 / 135.9 / 705.2 | 428 / 140.2 / 287.8 |
| Backend | 323 / 322.8 / 0.013 | 323 / 210.8 / 112 |
| PostgreSQL 17 | 697 / 0 / 696.8 | 697 / 140.2 / 556.6 |

These are Docker disk usage snapshots. The baseline included a separate migration tag. The revised snapshot had the original services running alongside three test images, before another migration tag was built. Shared bytes depend on other images present and must only be counted once. The final configuration runs migration from the backend image directly. Production images were not replaced. The backup worker no longer carries a database server but the client and Python packages still exceed the preliminary 250 MB target.

The isolated Compose stack migrated to revision 009, created an automatic archive and passed ten desktop and mobile study tests. A manual archive restored with `make restore` preserved 9 words, 8 decks, 4 review events and 5 sessions. No S3 credentials were configured.
