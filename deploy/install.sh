#!/usr/bin/env bash
# Aql chempionati botini Ubuntu serverga o'rnatish / yangilash.
# Ishlatish (root sifatida, loyiha papkasida):  bash deploy/install.sh
set -euo pipefail
cd "$(dirname "$0")/.."

say() { printf '\n\033[1;33m%s\033[0m\n' "$*"; }

# 1) Docker
if ! command -v docker >/dev/null 2>&1; then
  say "Docker o'rnatilmoqda..."
  curl -fsSL https://get.docker.com | sh
fi

# 2) .env (birinchi marta so'raladi)
if [ ! -f .env ]; then
  say "Sozlamalar (keyin .env faylida o'zgartirish mumkin)"
  read -rp "BOT_TOKEN (@BotFather bergan token): " BOT_TOKEN
  read -rp "ADMIN_IDS (sizning Telegram ID, bir nechta bo'lsa vergul bilan): " ADMIN_IDS
  read -rp "Domen [aqlchempionati.duckdns.org]: " DOMAIN
  DOMAIN=${DOMAIN:-aqlchempionati.duckdns.org}
  cat > .env <<ENV
BOT_TOKEN=$BOT_TOKEN
ADMIN_IDS=$ADMIN_IDS
DB_PATH=data/bot.db
TIMEZONE=Asia/Tashkent
DOMAIN=$DOMAIN
WEBAPP_URL=https://$DOMAIN
ENV
  chmod 600 .env
fi
DOMAIN=$(grep -E '^DOMAIN=' .env | cut -d= -f2)

# 3) Domen shu serverga qaraganini tekshirish
MY_IP=$(curl -fs4 --max-time 10 https://api.ipify.org || true)
DNS_IP=$(getent ahostsv4 "$DOMAIN" | awk 'NR==1{print $1}' || true)
if [ -n "$MY_IP" ] && [ "$MY_IP" != "$DNS_IP" ]; then
  say "DIQQAT: $DOMAIN -> ${DNS_IP:-topilmadi}, bu server IP: $MY_IP"
  echo "duckdns.org saytida 'current ip' maydoniga $MY_IP yozib, 'update ip' bosing."
  echo "Aks holda HTTPS sertifikati olinmaydi. Tuzatib, skriptni qayta ishga tushiring."
  read -rp "Baribir davom etilsinmi? [y/N] " ans; [ "${ans:-n}" = "y" ] || exit 1
fi

# 4) 80/443 portlar bo'shligini tekshirish (Caddy uchun)
if ss -ltnH '( sport = :80 or sport = :443 )' | grep -q . && ! docker compose ps caddy 2>/dev/null | grep -q Up; then
  say "80 yoki 443 port band (masalan nginx ishlayapti):"
  ss -ltnp '( sport = :80 or sport = :443 )' || true
  echo "Bu serverda boshqa sayt bo'lsa, deploy/README.md dagi 'nginx' bo'limiga qarang."
  exit 1
fi

# 5) Firewall (yoqilgan bo'lsa)
if command -v ufw >/dev/null 2>&1 && ufw status | grep -q active; then
  ufw allow 80/tcp && ufw allow 443/tcp
fi

# 6) Ishga tushirish
mkdir -p data
say "Bot qurilmoqda va ishga tushirilmoqda..."
docker compose up -d --build
sleep 5
docker compose ps
say "Tayyor! Mini App: https://$DOMAIN   Loglar: docker compose logs -f bot"
