#!/usr/bin/env bash
# Yangi versiyani olish: sudo bash archa/deploy/update.sh
set -euo pipefail
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$APP_DIR/.."
git pull --ff-only
"$APP_DIR/.venv/bin/pip" install -q -r "$APP_DIR/requirements.txt"
systemctl restart archa
# Video tabrik (20 MB) uchun nginx yuklash chegarasi — faqat archa.conf, boshqa saytlarga tegmaydi
for NGX in /etc/nginx/sites-available/archa.conf /etc/nginx/conf.d/archa.conf; do
  if grep -qs 'client_max_body_size 8m;' "$NGX"; then
    sed -i 's/client_max_body_size 8m;/client_max_body_size 24m;/' "$NGX"
    nginx -t -q && systemctl reload nginx
  fi
done
PORT="$(grep -s '^PORT=' "$APP_DIR/.env" | cut -d= -f2)"
sleep 3
curl -fsS "http://127.0.0.1:${PORT:-8090}/healthz" >/dev/null && echo "Yangilandi ✅" || { echo "Xato: journalctl -u archa -n 50"; exit 1; }
