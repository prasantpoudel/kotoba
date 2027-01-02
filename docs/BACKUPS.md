# Backup and recovery

Run `make backup` before each upgrade. The worker also saves a PostgreSQL custom archive to `./backups` every 24 hours. The dump includes vocabulary, deck images, schedules, history, settings and encrypted backup credentials. Keep an independent copy of the backup configuration key volume or re-enter the S3 credentials after migrating. Preserve the role password volumes and keep archives private.

For small libraries, use **Settings → Download full backup** for a JSON snapshot. A vocabulary export omits study progress. Restore replaces data, so use a fresh installation or save the existing library first.

## Restore a PostgreSQL archive

For S3 recovery, use a separate identity with `s3:GetObject` on the backup prefix. Download with `aws s3 cp s3://BUCKET/kotoba/FILE.dump backups/FILE.dump`. For a local backup, use the existing file. Verify the archive with `docker compose exec -T db pg_restore -f /dev/null < backups/FILE.dump`.

Restore a trusted matching-version archive using `make restore FILE=backups/FILE.dump`. This takes a safety dump, stops writers and replaces database contents in a single transaction. After restoring data, the command reapplies ownership, migrations and grants. If any step fails, keep writers stopped until the database and role permissions have been verified. Keep archives private.

## Scheduled S3 uploads

In **Settings → Backups**, enter the bucket, region, prefix, optional endpoint and credentials. Uploads start when configured and repeat every two days by default (1–365 days). **Run backup now** requests an immediate backup. Failed uploads retry hourly. Check `docker compose logs backup` for status. Configure retention with a bucket lifecycle policy.

The backup worker only uploads objects. It does not list, read or delete objects.

## Create an upload-only policy

In the AWS console, open **IAM → Policies → Create policy → JSON**. Replace `YOUR_BUCKET` and `YOUR_PREFIX` with the exact S3 bucket and prefix configured in Kotoba. The prefix defaults to `kotoba`.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "KotobaBackupUpload",
      "Effect": "Allow",
      "Action": [
        "s3:PutObject",
        "s3:AbortMultipartUpload"
      ],
      "Resource": "arn:aws:s3:::YOUR_BUCKET/YOUR_PREFIX/*"
    }
  ]
}
```

`s3:PutObject` allows the worker to create backup objects. `s3:AbortMultipartUpload` lets it clean up a multipart upload if an upload fails. No bucket listing or object read/delete permissions are needed by the worker.

## Give the worker credentials

Prefer an IAM role or another AWS credential provider when your host supports one. Otherwise, create an IAM user for Kotoba with programmatic access only, attach the upload policy above, and create an access key. Don’t grant the user console access or attach broader managed S3 policies.

In Kotoba, open **Settings → Backups** and enter:

- The bucket name and the same object prefix used in the policy
- The AWS region
- The access key ID and secret access key
- A session token only when using temporary credentials

Save the settings, then select **Run backup now**. Check the result in Settings and `docker compose logs backup`. If you later change the bucket or prefix, update the policy resource to match.

Kotoba encrypts saved credentials in the database and does not return them to the browser. Keep the `backup_config_key` Docker volume with the database volumes; the worker needs it to decrypt credentials.

## Optional AWS KMS encryption

Kotoba relies on the bucket’s default encryption. With default SSE-S3, no KMS permissions are needed. If the bucket enforces SSE-KMS, add these actions to the policy with the ARN of the specific KMS key:

```json
{
  "Effect": "Allow",
  "Action": [
    "kms:GenerateDataKey",
    "kms:Decrypt"
  ],
  "Resource": "arn:aws:kms:REGION:ACCOUNT_ID:key/KEY_ID"
}
```

The KMS key policy must also allow the same IAM principal to use the key through S3.

## Legacy PostgreSQL upgrade


Use this procedure for an existing **dedicated Kotoba** PostgreSQL 17 Compose installation. New installations use the same startup jobs automatically. No password belongs in Git, the Docker build context or .env.

### What changes

| Login | Purpose | Password volume |
| --- | --- | --- |
| postgres | Cluster administration and initial provisioning | secret |
| kotoba_migrator | Owns the kotoba database and runs Alembic | migration_key |
| kotoba_app | Reads and writes learning data | app_key |
| kotoba_backup | Reads tables and sequences for pg_dump | backup_key |

The app can truncate learning tables and reset the events sequence for the in-app full restore. It cannot change the schema or write to alembic_version. The backup role can read private learning data. Protect the backups accordingly.

The init job preserves existing passwords and generates missing ones using OS randomness. Provisioning reads the secret volumes, sets role passwords with psql, then checks authentication. The running API and backup worker each mount only their own password volume. Keep the data, password volumes and `backup_config_key` volume together. The key volume decrypts AWS credentials saved from Settings → Backups; losing it makes those credentials unusable. A newly generated key cannot decrypt existing credentials.

### Deployment permissions

The migration job reads its script and grants from the built backend image. Rebuild with `make deploy` after changing them. A restrictive Git checkout mode is safe. Leave the password and backup key volumes private.

Provisioning assigns a root-owned backups directory to the owner of the checkout’s `infrastructure/db` directory. New scheduled and pre-migration archives inherit the backup directory owner. The directory uses mode 0700 and new archives use 0600. Existing archives keep their permissions. Run `make backup` as the deployment user. It can repair a root-owned directory before the first upgrade. Use a dedicated backups directory, not a symlink.

### Upgrade from the original postgres database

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

3. Once the release is on develop, stop the old clients and deploy from a clean develop checkout. Close any other database clients.

   ```sh
   docker compose stop backend backup
   git fetch origin refs/heads/develop:refs/remotes/origin/develop
   git switch develop
   git merge --ff-only origin/develop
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

### Recovery

If a check fails, keep writes paused. Inspect the job logs, free space and original volume names. Fix the cause and rerun make deploy. Never remove volumes or delete the source database. Do not run the original and upgraded backends together.

Before any new writes, the original database is a rollback point. Stop the new backend and backup worker. Use the recorded previous release in the same project with the original .env and volumes. The old backend needs read access to the administrator password as UID 10001. The upgrade restricted that file to its owner. For the original image, use the old init service to run `docker compose run --rm --no-deps -T init chown 10001 /key/password` before starting the old release. Restore root ownership with the same command using UID 0 before redeploying the new release. If the old release accepts writes, reconcile its new data before attempting another cutover.

After new writes, the postgres copy is stale. Back up kotoba before recovery. Restore a trusted matching archive using the [restore instructions](#restore-a-postgresql-archive). Verify counts and permissions before allowing clients to reconnect.

### Developer verification

Run `sh infrastructure/test-db-upgrade.sh` from the project root with Docker Compose. It creates an isolated project with synthetic data, checks the upgrade, archive, permissions and repeat runs, and removes only its test volumes. Update `backend/setup/grants.sql` and `infrastructure/db/ownership.sql` when adding relations.
