# Deploy MindPulse to AWS

Creates one EC2 server (React, FastAPI and PostgreSQL in Docker Compose) and a private S3 bucket.
Traffic uses TLS 1.3; the disk and bucket are encrypted with AES-256. SSH is closed.

## You need

- An AWS account, signed in to the console
- A Gmail address with 2-Step Verification and an **app password** (for login codes)
- This GitHub repository set to public, so the server can download it

## First deployment

1. AWS console: choose the region, then open **CloudFormation > Create stack > With new resources**.
2. Upload `deploy/aws-template.yaml`, name the stack `mindpulse`, keep the defaults, tick the IAM box and create it.
3. When it shows `CREATE_COMPLETE`, wait about 5 minutes.
4. Open **EC2 > Instances > MindPulse > Connect > Session Manager > Connect**.
5. Run `sudo /opt/mindpulse/deploy/setup.sh` and answer the questions. The first build takes several minutes.
6. Open the address it prints and register with the admin email you entered.

Passwords are generated on the server and stay in `/opt/mindpulse/.env`. Never commit that file.

## Later

| Task | Command on the server (`cd /opt/mindpulse` first) |
| --- | --- |
| Update to the newest code on the branch | `sudo deploy/setup.sh` |
| See logs | `sudo docker compose logs --tail 100 backend` |
| Back up now (also runs daily at 21:00 UTC) | `sudo deploy/backup.sh` |
| Restore a backup copied to `db.dump` | `sudo docker compose exec -T db pg_restore -U mindpulse -d mindpulse --clean < db.dump` |

- **Google sign-in:** add the site address to the authorized JavaScript origins of your Google client.
- **Do not update the CloudFormation stack** once it holds data: a newer Ubuntu image can replace the server and its database. Use `setup.sh` for updates.
- **To stop all charges:** delete the stack, then empty and delete the S3 bucket, which is kept on purpose.
