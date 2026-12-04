#!/usr/bin/env bash
# Aql chempionati botini Ubuntu serverga o'rnatish / yangilash.
# Serverda boshqa loyiha (masalan, Uchqun) nginx yoki Caddy bilan ishlayotgan bo'lsa —
# unga tegmasdan yangi domenni qo'shadi. Ishlatish (root):  bash deploy/install.sh
set -euo pipefail
cd "$(dirname "$0")/.."
DIR=$(pwd)

say()  { printf '\n\033[1;33m%s\033[0m\n' "$*"; }
fail() { printf '\n\033[1;31m%s\033[0m\n' "$*"; exit 1; }
port_busy() { ss -ltnH "( sport = :$1 )" | grep -q .; }
setenv() { grep -q "^$1=" .env && sed -i "s|^$1=.*|$1=$2|" .env || echo "$1=$2" >> .env; }

[ "$(id -u)" = 0 ] || fail "Skriptni root sifatida ishga tushiring (sudo bash deploy/install.sh)."

# 1) Docker
if ! command -v docker >/dev/null 2>&1; then
  say "Docker o'rnatilmoqda..."
  curl -fsSL https://get.docker.com | sh
fi

# 2) .env (birinchi marta so'raladi)
if [ ! -f .env ]; then
  say "Sozlamalar (keyin /opt/aql-bot/.env faylida o'zgartirish mumkin)"
  read -rp "BOT_TOKEN (@BotFather bergan token): " BOT_TOKEN
  read -rp "ADMIN_IDS (sizning Telegram ID; bir nechta bo'lsa vergul bilan): " ADMIN_IDS
  read -rp "Domen [aqlchempionati.duckdns.org]: " DOMAIN
  DOMAIN=${DOMAIN:-aqlchempionati.duckdns.org}
  printf 'BOT_TOKEN=%s\nADMIN_IDS=%s\nDB_PATH=data/bot.db\nTIMEZONE=Asia/Tashkent\nDOMAIN=%s\nWEBAPP_URL=https://%s\n' \
    "$BOT_TOKEN" "$ADMIN_IDS" "$DOMAIN" "$DOMAIN" > .env
  chmod 600 .env
fi
DOMAIN=$(grep -E '^DOMAIN=' .env | cut -d= -f2)

# 3) Ichki port: bo'sh portni tanlaymiz (Uchqun va boshqalar bilan to'qnashmasin)
APP_PORT=$(grep -E '^APP_PORT=' .env | cut -d= -f2 || true)
if [ -z "$APP_PORT" ]; then
  APP_PORT=8091
  while port_busy "$APP_PORT"; do APP_PORT=$((APP_PORT + 1)); done
  setenv APP_PORT "$APP_PORT"
fi

# 4) Domen shu serverga qaraganini tekshirish
MY_IP=$(curl -fs4 --max-time 10 https://api.ipify.org || true)
DNS_IP=$(getent ahostsv4 "$DOMAIN" | awk 'NR==1{print $1}' || true)
if [ -n "$MY_IP" ] && [ "$MY_IP" != "$DNS_IP" ]; then
  say "DIQQAT: $DOMAIN -> ${DNS_IP:-topilmadi}, bu server IP: $MY_IP"
  echo "duckdns.org da 'current ip' ga $MY_IP yozib 'update ip' bosing, aks holda HTTPS olinmaydi."
  read -rp "Baribir davom etilsinmi? [y/N] " ans; [ "${ans:-n}" = "y" ] || exit 1
fi

# 5) Botni ishga tushirish
mkdir -p data
say "Bot qurilmoqda (birinchi marta 1-3 daqiqa)..."
docker compose up -d --build bot
for i in $(seq 1 20); do curl -fs "http://127.0.0.1:$APP_PORT/" >/dev/null && break; sleep 2; done
curl -fs "http://127.0.0.1:$APP_PORT/" >/dev/null || { docker compose logs --tail 40 bot; fail "Bot ishga tushmadi (yuqoridagi logga qarang)."; }

# 6) HTTPS: kim 80/443 portda turganiga qarab
OWNER=$(ss -ltnpH '( sport = :443 or sport = :80 )' | grep -oE 'users:\(\("[^"]+' | head -1 | sed 's/users:(("//' || true)
say "80/443 portlar: ${OWNER:-band emas}"

case "$OWNER" in
  "")
    docker compose --profile caddy up -d caddy ;;

  nginx)
    SITE=/etc/nginx/sites-available/aqlchempionati
    cat > "$SITE" <<NGINX
server {
    listen 80;
    server_name $DOMAIN;
    location / {
        proxy_pass http://127.0.0.1:$APP_PORT;
        proxy_set_header Host \$host;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
}
NGINX
    ln -sf "$SITE" /etc/nginx/sites-enabled/aqlchempionati
    nginx -t && systemctl reload nginx
    command -v certbot >/dev/null 2>&1 || apt-get install -y certbot python3-certbot-nginx
    certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos --register-unsafely-without-email --redirect ;;

  caddy)
    CF=/etc/caddy/Caddyfile
    [ -f "$CF" ] || fail "Caddy ishlayapti, lekin $CF topilmadi. Caddy sozlamasiga qo'lda qo'shing: $DOMAIN { reverse_proxy 127.0.0.1:$APP_PORT }"
    if ! grep -q "$DOMAIN" "$CF"; then
      cp "$CF" "$CF.bak.$(date +%s)"
      printf '\n%s {\n\treverse_proxy 127.0.0.1:%s\n}\n' "$DOMAIN" "$APP_PORT" >> "$CF"
    fi
    caddy validate --config "$CF" --adapter caddyfile && systemctl reload caddy ;;

  docker-proxy)
    say "80/443 portlarni Docker konteyneri (ehtimol Uchqun'ning nginx/Caddy'si) egallagan:"
    docker ps --format '{{.Names}}\t{{.Image}}\t{{.Ports}}' | grep -E ':(80|443)->' || true
    echo "O'sha proxy sozlamasiga qo'shing:  $DOMAIN  ->  http://172.17.0.1:$APP_PORT"
    echo "(yoki bu chiqishni dasturchiga yuboring)"
    exit 0 ;;

  *)
    fail "80/443 portni '$OWNER' egallagan. Uning sozlamasiga qo'shing: $DOMAIN -> http://127.0.0.1:$APP_PORT" ;;
esac

sleep 3
if curl -fs --max-time 15 "https://$DOMAIN/" >/dev/null; then
  say "Tayyor! https://$DOMAIN ishlayapti. Botga /start yozing.  Loglar: docker compose logs -f bot"
else
  say "Bot ishlayapti, lekin https://$DOMAIN hali ochilmadi — DuckDNS IP va sertifikatni tekshiring."
fi
