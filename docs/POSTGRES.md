# PostgreSQL upgrade and recovery

Use this procedure for an existing **dedicated Kotoba** PostgreSQL 17 Compose installation. New installations use the same startup jobs automatically. No password belongs in Git, the Docker build context or .env.

## What changes

| Login | Purpose | Password volume |
| --- | --- | --- |
| postgres | Cluster administration and initial provisioning | secret |
| kotoba_migrator | Owns the kotoba database and runs Alembic | migration_key |
| kotoba_app | Reads and writes learning data | app_key |
| kotoba_backup | Reads tables and sequences for pg_dump | backup_key |

The app can truncate learning tables and reset the events sequence for the in-app full restore. It cannot change the schema or write to alembic_version. The backup role can read private learning data. Protect the backups accordingly.

The init job preserves existing passwords and generates missing ones using OS randomness. Provisioning reads the secret volumes, sets role passwords with psql, then checks authentication. The running API and backup worker each mount only their own password volume. Keep the data, password volumes and `backup_config_key` volume together. The key volume decrypts AWS credentials saved from Settings → Backups; losing it makes those credentials unusable. A newly generated key cannot decrypt existing credentials.

## Deployment permissions

The migration job reads its script and grants from the built backend image. Rebuild with `make deploy` after changing them. A restrictive Git checkout mode is safe. Leave the password and backup key volumes private.

Provisioning assigns a root-owned backups directory to the owner of the checkout’s `infrastructure/db` directory. New scheduled and pre-migration archives inherit the backup directory owner. The directory uses mode 0700 and new archives use 0600. Existing archives keep their permissions. Run `make backup` as the deployment user. It can repair a root-owned directory before the first upgrade. Use a dedicated backups directory, not a symlink.

## Upgrade from the original postgres database

Schedule downtime. Stay in the original Compose directory, keep the same project name and .env, and pause reviews and imports. Check free space for a second copy of the database, dump archives, WAL and builds. Stop on any error.

1. Before pulling the release, check the current branch and database. Save the current commit for rollback.

   ```sh
   git status -sb
   git rev-parse HEAD
   docker compose exec -T db psql -U postgres -d postgres -c "SELECT pg_size_pretty(pg_database_size(current_database())), (SELECT count(*) FROM words) AS words, (SELECT count(*) FROM events) AS events"
   df -h
   make backup
   ls -lt backups/
   ```

2. Copy the latest dump to secure storage off the Pi. Verify it is readable, substituting the actual file name.

   ```sh
   docker compose exec -T db pg_restore -f /dev/null < backups/FILE.dump
   ```

3. Once the release is on main, stop the old clients and deploy from a clean main checkout. Close any other database clients.

   ```sh
   docker compose stop backend backup
   git pull --ff-only origin main
   make deploy
   docker compose ps -a
   docker compose logs --tail=30 provision migrate
   ```

   The first upgrade creates and reads back a pre-migration dump in backups/. PostgreSQL then clones the original database as kotoba, preserving table contents, images, IDs and sequences. The original database stays in place. Subsequent runs reuse kotoba and never copy the old tables over it. The init, provision and migrate jobs should exit with status 0.

4. Before resuming study, wait for the API to start and compare counts with step 1. Check an existing deck, image and review history, then take a new backup.

   ```sh
   make health
   docker compose exec -T db psql -U postgres -d kotoba -c "SELECT (SELECT count(*) FROM words) AS words, (SELECT count(*) FROM events) AS events"
   make backup
   ```

## Recovery

If a check fails, keep writes paused. Inspect the job logs, free space and original volume names. Fix the cause and rerun make deploy. Never remove volumes or delete the source database. Do not run the original and upgraded backends together.

Before any new writes, the original database is a rollback point. Stop the new backend and backup worker. Use the recorded previous release in the same project with the original .env and volumes. The old backend needs read access to the administrator password as UID 10001. The upgrade restricted that file to its owner. For the original image, use the old init service to run `docker compose run --rm --no-deps -T init chown 10001 /key/password` before starting the old release. Restore root ownership with the same command using UID 0 before redeploying the new release. If the old release accepts writes, reconcile its new data before attempting another cutover.

After new writes, the postgres copy is stale. Back up kotoba before recovery. Restore a trusted matching archive using the [restore instructions](DEPLOYMENT.md#backups). Verify counts and permissions before allowing clients to reconnect.

## Developer verification

Run `sh infrastructure/test-db-upgrade.sh` from the project root with Docker Compose. It creates an isolated project with synthetic data, checks the upgrade, archive, permissions and repeat runs, and removes only its test volumes. Update `backend/setup/grants.sql` and `infrastructure/db/ownership.sql` when adding relations.
