#!/bin/bash
# First-time setup and later updates on the AWS server: sudo /opt/mindpulse/deploy/setup.sh
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(id -u)" = 0 ] || { echo "Please run with sudo."; exit 1; }

if [ ! -f .env ]; then
  # Written by the CloudFormation template: SITE_ADDRESS, S3_BUCKET, AWS_DEFAULT_REGION
  # shellcheck source=/dev/null
  . /etc/mindpulse.conf
  read -rp "Admin email (only this address can become admin): " ADMIN_EMAILS
  read -rp "Gmail address that sends login codes: " SMTP_EMAIL
  read -rsp "Gmail app password (hidden while typing): " SMTP_PASSWORD; echo
  read -rp "Google Client ID (optional, press Enter to skip): " GOOGLE_CLIENT_ID
  SMTP_PASSWORD="${SMTP_PASSWORD// /}"
  for value in "$ADMIN_EMAILS" "$SMTP_EMAIL" "$SMTP_PASSWORD"; do
    [ -n "$value" ] || { echo "The first three answers are required."; exit 1; }
  done
  (umask 077; touch .env)  # Secrets readable by root only
  cat > .env <<CONF
SECRET_KEY=$(openssl rand -hex 48)
POSTGRES_PASSWORD=$(openssl rand -hex 24)
ADMIN_EMAILS=$ADMIN_EMAILS
SMTP_EMAIL=$SMTP_EMAIL
SMTP_PASSWORD=$SMTP_PASSWORD
GOOGLE_CLIENT_ID=$GOOGLE_CLIENT_ID
SITE_ADDRESS=$SITE_ADDRESS
FRONTEND_ORIGINS=https://$SITE_ADDRESS
S3_BUCKET=$S3_BUCKET
AWS_DEFAULT_REGION=$AWS_DEFAULT_REGION
CONF
else
  git pull --ff-only
fi

docker compose up -d --build --wait
echo "0 21 * * * root /opt/mindpulse/deploy/backup.sh >> /var/log/mindpulse-backup.log 2>&1" \
  > /etc/cron.d/mindpulse-backup
chmod 644 /etc/cron.d/mindpulse-backup
deploy/backup.sh
echo
echo "MindPulse is live at: https://$(grep '^SITE_ADDRESS=' .env | cut -d= -f2)"
