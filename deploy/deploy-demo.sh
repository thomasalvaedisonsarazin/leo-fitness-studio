#!/usr/bin/env bash
# Deploy / update the ONLINE DEMO (https://leogym.edsolution.co.in) on the VPS.
# Run from the project root on your PC, in Git Bash:
#   bash deploy/deploy-demo.sh root@187.126.120.147
# The VPS already runs Traefik with Let's Encrypt; DNS: A record leogym -> VPS IP.
set -euo pipefail

TARGET="${1:?usage: deploy-demo.sh root@<vps-ip>}"
SSH=(ssh -o BatchMode=yes)
SCP=(scp -o BatchMode=yes)
DOMAIN=leogym.edsolution.co.in
REMOTE_DIR=/docker/leo-gym-demo
TARBALL="$(mktemp -d)/leo-demo.tar.gz"

echo "1/3 Packing the committed code..."
git archive --format=tar.gz -o "$TARBALL" HEAD

echo "2/3 Uploading..."
"${SSH[@]}" "$TARGET" "mkdir -p $REMOTE_DIR"
"${SCP[@]}" "$TARBALL" "$TARGET:$REMOTE_DIR/leo-demo.tar.gz"

echo "3/3 Building and starting the container (Traefik picks it up)..."
"${SSH[@]}" "$TARGET" "set -e; cd $REMOTE_DIR && rm -rf src && mkdir src && tar -xzf leo-demo.tar.gz -C src \
  && docker compose -f src/deploy/docker-compose.demo.yml up -d --build \
  && for i in \$(seq 1 60); do \
       docker inspect -f '{{.State.Health.Status}}' leo-gym-demo | grep -q healthy && break; sleep 3; done \
  && docker inspect -f 'container: {{.State.Health.Status}}' leo-gym-demo"

echo "Done: https://$DOMAIN/kiosk (the HTTPS certificate can take a minute the first time)"
