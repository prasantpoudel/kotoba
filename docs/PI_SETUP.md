# Run Kotoba on a Raspberry Pi 5

Follow the numbered steps once. You’ll open `https://kotoba.example.com` from your Mac or iPhone and sign in with your email. Your vocabulary, deck images and review history stay in PostgreSQL on your Pi.

**Already installed?** Jump to [updates](#update-kotoba), [backups](#back-up-your-library) or [troubleshooting](#troubleshooting).

## Before you start

- Use a Pi with Raspberry Pi OS **64-bit**, SSH enabled, internet access and preferably an SSD.
- Use a domain you manage in Cloudflare. Replace `example.com` throughout this guide with your domain, including in `kotoba.example.com`.
- Replace `YOUR_GITHUB_OWNER` with the GitHub user or organization that owns the Kotoba repository.
- The examples use the Pi username `your-user` and hostname `raspberrypi.local`. Substitute your own username and hostname or LAN IP.
- If you already have a working GitHub key, Docker installation or Cloudflare tunnel, reuse it. **Run only one connector for this setup.**

Three names appear in this guide. They do different jobs.

| Name | Where you use it |
| --- | --- |
| `kotoba.example.com` | The address you open in a browser |
| `kotoba-pi5` | The name of the connector in Cloudflare logs |
| `http://proxy:8080` | The address the connector uses to reach Caddy inside Docker |

## 1. Connect to the Pi

**On your Mac**, open Terminal and run:

```sh
ssh your-user@raspberrypi.local
```

Enter your Pi password. Terminal hides the characters as you type. After login, commands in this window run **on the Pi**.

**On your Pi**, check the system and install a few tools.

```sh
uname -m
sudo apt update
sudo apt install -y git openssh-client curl ca-certificates make nano python3
```

You should see `aarch64`. If you see `armv7l`, switch to a 64-bit OS before continuing.

## 2. Give the Pi read-only GitHub access

For a public repository, skip to step 3 and use HTTPS. For a private repository, create an SSH key just for Kotoba **on your Pi**.

```sh
mkdir -p ~/.ssh
chmod 700 ~/.ssh
ssh-keygen -t ed25519 -C "kotoba-pi5" -f ~/.ssh/kotoba_deploy
cat ~/.ssh/kotoba_deploy.pub
```

Choose a passphrase when prompted. You’ll need it for Git operations. If the key already exists, decline the overwrite and use the existing public key.

Copy the entire output line beginning with `ssh-ed25519`. **Only copy the file ending in .pub.** The other file is the private key and stays on your Pi.

**In GitHub**, open your Kotoba repository and go to **Settings → Deploy keys**.

1. Click **Add deploy key**.
2. Enter `kotoba-pi5` as the title and paste the public key.
3. Leave **Allow write access** unchecked. Click **Add key**.

**On your Pi**, add the following SSH shortcut once. Skip this block if `~/.ssh/config` already contains `Host github-kotoba`.

```sh
cat >> ~/.ssh/config <<'SSH'
Host github-kotoba
    HostName github.com
    User git
    IdentityFile ~/.ssh/kotoba_deploy
    IdentitiesOnly yes
SSH
chmod 600 ~/.ssh/config
ssh -T github-kotoba
```

On first connection, compare the displayed fingerprint with [GitHub’s official fingerprints](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints) before typing `yes`. A message saying you authenticated successfully but GitHub does not provide shell access means **the key works**.

## 3. Download the main branch

**On your Pi**, run:

```sh
mkdir -p ~/apps
cd ~/apps
# Public repository (HTTPS)
git clone --branch main --single-branch https://github.com/YOUR_GITHUB_OWNER/kotoba.git

# For a private repository, replace the command above with this SSH command
# git clone --branch main --single-branch git@github-kotoba:YOUR_GITHUB_OWNER/kotoba.git
cd kotoba
git branch --show-current
```

Expected output is `main`. If the folder already exists, use `cd ~/apps/kotoba` and check the branch instead of cloning again.

## 4. Check Docker

**On your Pi**, run:

```sh
docker --version
docker compose version
docker info
```

If all three work, skip to step 5. For a fresh 64-bit Raspberry Pi OS installation, use Docker’s Debian packages. If you already have another Docker installation, check [Docker’s installation guide](https://docs.docker.com/engine/install/debian/) before changing packages.

```sh
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
. /etc/os-release
sudo tee /etc/apt/sources.list.d/docker.sources >/dev/null <<APT
Types: deb
URIs: https://download.docker.com/linux/debian
Suites: $VERSION_CODENAME
Components: main
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
APT
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"
exit
```

The Docker group gives your account root-level control. Use it only for a trusted administrator. The last command disconnects SSH so the new permissions can take effect.

**On your Mac**, reconnect with `ssh your-user@raspberrypi.local`. Repeat the three checks above.

## 5. Start Kotoba locally first

**On your Pi**, run:

```sh
cd ~/apps/kotoba
cp -n .env.example .env
chmod 600 .env
make deploy
docker compose ps -a
make health
```

`make health` uses the proxy address and port that Compose resolves from `BIND` and `PORT` in .env, including shell overrides. A wildcard binding is checked on loopback. For a custom LAN binding, use your configured address and port instead of the localhost defaults in the manual examples below.

The first build can take several minutes. If the API is still starting, wait 30 seconds and run `make health` again. Expect `{"healthy":true}`. Each of the `init`, `provision` and `migrate` jobs should exit with code 0. The database, backend, frontend, proxy and backup service stay running. Docker creates separate database passwords automatically.

**Optional check on your Mac** — open a second Terminal window and run:

```sh
ssh -N -L 18080:127.0.0.1:8080 your-user@raspberrypi.local
```

Open [Kotoba through SSH](http://127.0.0.1:18080). Press Ctrl+C in that second window when finished. If this works, you know the Pi can serve Kotoba before adding Cloudflare.

## 6. Protect the website before publishing

**In Cloudflare**, go to [Zero Trust](https://one.dash.cloudflare.com/). Complete the team setup if prompted. Kotoba has no built-in login. Protect the entire hostname, including the API and backup routes.

1. Under **Integrations → Identity providers**, enable **One-time PIN** if needed.
2. Open **Access controls → Applications → Add an application → Self-hosted**.
3. Name the application `Kotoba`. Set its public hostname to `kotoba.example.com`. Leave the path empty so protection covers every page.
4. Add an **Allow** policy. Under **Include**, select **Emails** and enter only your email address. Avoid Everyone or Bypass policies.
5. Select One-time PIN as an allowed login method and save the application.

See [Cloudflare Access setup](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app/) and [email login](https://developers.cloudflare.com/cloudflare-one/integrations/identity-providers/one-time-pin/).

## 7. Get the tunnel token

**In Cloudflare**, open **Networking → Tunnels**. If you already have a tunnel for Kotoba, select it. Otherwise create a Cloudflared tunnel named `kotoba-pi`.

Open **Overview → Tunnel token → Copy**. If Cloudflare shows an installation command, copy only the long value after `--token`. It usually starts with `eyJ`.

**Do not run the suggested Docker or system service installation command.** Kotoba’s Compose file already runs the connector. A second connector may send some requests to a machine that cannot reach Kotoba.

The token is a secret. Keep it out of Git, screenshots, logs and chat. The tunnel UUID used for DNS is a different value. [Cloudflare token guide](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/configure-tunnels/remote-tunnel-permissions/)

## 8. Connect Docker to the tunnel

**On your Pi**, edit the existing configuration.

```sh
cd ~/apps/kotoba
nano .env
```

Keep one copy of each setting below. Remove the leading `#` on the Cloudflare lines and replace `PASTE_YOUR_TOKEN_HERE` with the actual token.

```dotenv
BIND=127.0.0.1
PORT=8080
SITE=:8080
COMPOSE_PROFILES=cloudflare
CLOUDFLARE_TUNNEL_TOKEN=PASTE_YOUR_TOKEN_HERE
CLOUDFLARED_HOSTNAME=kotoba-pi5
```

Save with **Ctrl+O**, **Enter**, then **Ctrl+X**. Keep Caddy’s original HTTP configuration for this setup. You do not need local certificates, a public IP or router port forwarding.

```sh
chmod 600 .env
docker compose config -q
make deploy
docker compose ps
docker compose logs --tail=30 cloudflared
```

Look for `Registered tunnel connection`. The tunnel should show **Healthy** in Cloudflare. Several connection lines from one connector are normal. Check the connector instances or [live logs grouped by hostname](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/monitor-tunnels/logs/) to identify the Pi.

## 9. Point your domain at Kotoba

**In Cloudflare**, open your tunnel → **Routes → Add route → Published application**.

| Field | Enter |
| --- | --- |
| Subdomain | `kotoba` |
| Domain | `example.com` |
| Path | Leave empty |
| Service URL | `http://proxy:8080` |

If the form has separate fields, choose **HTTP** and enter `proxy:8080` in the address box. Leave the HTTP Host header override empty. Save the route.

**Why HTTP here?** Your browser uses HTTPS to Cloudflare. The tunnel carries traffic to the Pi. Inside Docker, `proxy` is the name of the Caddy container. Using `localhost` here would point to the connector itself.

Open **DNS → Records** for `example.com`. Check for an existing record first. Only if missing, create a **proxied CNAME** named `kotoba` targeting `<TUNNEL-UUID>.cfargotunnel.com`, with TTL set to Auto. Replace the placeholder with the tunnel ID. Leave the main domain’s DNS records unchanged.

[Cloudflare tunnel setup](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/create-remote-tunnel/) · [DNS records](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/routing-to-tunnel/dns/)

## 10. Verify access from your Mac and iPhone

**On your Mac**, open a private browser window. Visit `https://kotoba.example.com` and `https://kotoba.example.com/api/v1/health` using your own domain before signing in. Both must require Cloudflare Access. If either loads directly, disable the public route and correct the Access policy before proceeding.

Sign in using your email and the code Cloudflare sends. Open Kotoba and switch between Today, Vocabulary and Statistics.

**On your iPhone**, open the same address in Safari, sign in, tap **Share → Add to Home Screen** and confirm. Your Pi must stay powered on and connected.

## Update Kotoba

**First upgrade from the original postgres database?** Use the [one-time upgrade procedure](POSTGRES.md) instead of the routine steps below.

Only deploy releases from `main`. Changes on `develop` stay in development until merged. GitHub pushes do not automatically update your Pi.

**Switch an existing Pi from develop once.** These steps assume both branches share Git history. If you are migrating from an unrelated repository, back up the database and keep the old checkout separate. Clone the new repository into a clean directory and preserve your Compose project name, local configuration and volumes. Do not merge unrelated histories.

Run these commands in your existing checkout to keep the same Compose volumes and .env file. Stop if Git shows local changes or any command fails.

```sh
cd ~/apps/kotoba
git status --short
git remote set-branches --add origin main
git fetch origin main
git switch main
```

**On your Pi**, run the following after each merge, including the first switch. Stop on any error. The deploy command checks that the working tree is clean and matches GitHub’s main branch before building.

```sh
cd ~/apps/kotoba
git switch main
make backup
git pull --ff-only origin main
make deploy
docker compose ps
make health
```

If you change only the token or connector hostname, run `docker compose up -d --force-recreate cloudflared`. A simple restart does not load changed environment variables.

## Back up your library

**On your Pi**, run `make backup` from `~/apps/kotoba`. Check the new file with `ls -lh backups/`. The backup container writes a local dump every 24 hours. To enable S3, open **Settings → Backups** and enter the destination and credentials. Set the interval there; it defaults to two days. See [backup and recovery](DEPLOYMENT.md#backups) for encryption, retention and restore details.

PostgreSQL stores the vocabulary, images, decks, schedules and review history. A Git clone does not transfer your data. For a small library, use **Settings → Download full backup** on the old device and restore it on the empty Pi. Restoring replaces existing data. See [backup and recovery](DEPLOYMENT.md#backups) for larger libraries.

**Never use `docker compose down -v` for routine maintenance.** It removes the database, password and backup credential key volumes.

## Troubleshooting

### No configuration file provided

Run `cd ~/apps/kotoba` before Compose commands. If you installed elsewhere, `docker compose ls` lists the configuration paths.

### GitHub says Permission denied (publickey)

Run `ssh -T github-kotoba`. Check that the .pub key is attached to the correct repository and that the clone URL uses the `github-kotoba` shortcut. Run `git remote -v` to inspect it.

### Cloudflare says Invalid service URL

Use the complete `http://proxy:8080` in a single URL field. The HTTPS address belongs in your browser.

### The website sometimes shows 502 Bad Gateway

**On your Pi**, check both the homepage and API several times.

```sh
cd ~/apps/kotoba
docker compose ps -a
for i in 1 2 3 4 5; do
  curl -sS --max-time 5 -o /dev/null -w 'Home %{http_code}\n' http://127.0.0.1:8080/
  curl -sS --max-time 5 -o /dev/null -w 'API  %{http_code}\n' http://127.0.0.1:8080/api/v1/health
  sleep 1
done
docker compose logs --since=10m --tail=80 proxy backend frontend cloudflared
```

| Result | Next check |
| --- | --- |
| Home fails locally | Check frontend and proxy logs |
| API fails locally | Check backend and database health |
| Both return 200 locally, but the website fails | Check the tunnel route, connector logs and duplicate instances |
| Cloudflare login appears again | Sign in again and reload the page |
| Kotoba shows saved data | A refresh failed. Use Retry once connectivity returns |

Remove secrets and personal data before sharing logs. See [Cloudflare’s 502 guide](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/troubleshoot-tunnels/common-errors/).

### Remove a duplicate connector safely

**On your Pi**, identify the Compose-managed connector first.

```sh
cd ~/apps/kotoba
docker compose ps -q cloudflared
docker ps --no-trunc --format 'table {{.ID}}\t{{.Names}}\t{{.Image}}' | grep cloudflared
systemctl is-active cloudflared
```

Compare the container IDs. Keep the one returned by `docker compose ps -q cloudflared`. In Cloudflare, confirm which machines are connected. Another instance might be on your Mac or another server. Multiple connectors can be intentional. Stop only a confirmed duplicate for this tunnel.

- If the old connector runs as a Linux service, use `sudo systemctl disable --now cloudflared` on the machine running it.
- If it is a standalone Docker container, use `docker stop OLD_CONTAINER_NAME`, substituting the confirmed duplicate name. Test the website again. If it works consistently, remove that stopped container with `docker rm OLD_CONTAINER_NAME`.

Keep the Cloudflare tunnel and its DNS record. Verify that the intended connector stays healthy and repeat the five checks above. If the token was exposed, rotate it in Cloudflare, update .env and recreate the connector.
