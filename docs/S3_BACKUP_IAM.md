# S3 backup credentials

Kotoba uploads backup objects to the bucket and object prefix saved in **Settings → Backups**. The backup worker only uploads objects. It does not list, read or delete objects.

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

## Restoring from S3

The worker credential does not need read access. To restore an archive, use a separate principal with `s3:GetObject` scoped to the backup prefix, download the object, then follow the [database restore steps](DEPLOYMENT.md#backups).
