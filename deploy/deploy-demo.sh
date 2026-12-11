#!/usr/bin/env bash
# Deploy / update the ONLINE DEMO on the VPS. Run from the project root on your PC (Git Bash):
#   bash deploy/deploy-demo.sh root@<vps-ip> [ssh-key]
# Needs on the VPS: docker (with compose plugin), nginx, certbot.
# Needs in DNS (Hostinger hPanel > Domains > edsolution.co.in > DNS):
#   A record  leogym  ->  <vps-ip>
set -euo pipefail

TARGET="${1:?usage: deploy-demo.sh root@<vps-ip> [ssh-key]}"
KEY="${2:-}"
SSH=(ssh -o BatchMode=yes)
SCP=(scp -o BatchMode=yes)
if [[ -n "$KEY" ]]; then SSH+=(-i "$KEY"); SCP+=(-i "$KEY"); fi
DOMAIN=leogym.edsolution.co.in
REMOTE_DIR=/opt/leo-checkin-demo

echo "1/4 Packing the committed code..."
git archive --format=tar.gz -o /tmp/leo-demo.tar.gz HEAD

echo "2/4 Uploading..."
"${SSH[@]}" "$TARGET" "mkdir -p $REMOTE_DIR"
"${SCP[@]}" /tmp/leo-demo.tar.gz "$TARGET:$REMOTE_DIR/leo-demo.tar.gz"

echo "3/4 Building and starting the container..."
"${SSH[@]}" "$TARGET" "set -e; cd $REMOTE_DIR && rm -rf src && mkdir src && tar -xzf leo-demo.tar.gz -C src \
  && cd src/deploy && docker compose -f docker-compose.demo.yml up -d --build \
  && for i in \$(seq 1 60); do curl -fs http://127.0.0.1:7860/health && break; sleep 2; done"

echo "4/4 Web address and HTTPS..."
"${SSH[@]}" "$TARGET" "set -e; cp $REMOTE_DIR/src/deploy/nginx-leogym.conf /etc/nginx/sites-available/$DOMAIN \
  && ln -sf /etc/nginx/sites-available/$DOMAIN /etc/nginx/sites-enabled/$DOMAIN \
  && nginx -t && systemctl reload nginx \
  && (test -d /etc/letsencrypt/live/$DOMAIN || certbot --nginx -d $DOMAIN --non-interactive --agree-tos --register-unsafely-without-email --redirect)"

echo "Done: https://$DOMAIN/kiosk"
