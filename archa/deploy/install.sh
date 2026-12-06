#!/usr/bin/env bash
# Archa Mini App'ni Aql chempionati boti turgan serverga o'rnatish (Ubuntu/Debian).
#   sudo bash archa/deploy/install.sh archa.noma.duckdns.org
#   sudo bash archa/deploy/install.sh archa.noma.duckdns.org /root/aql-bot/.env   # Aql .env boshqa joyda bo'lsa
# Aql botining kodi va sozlamalariga tegilmaydi: archa uning tokenini faqat xabar yuborish va
# obunani tekshirish uchun ishlatadi (yangilanishlarni olmaydi), alohida portda (8090) ishlaydi.
# Qayta ishga tushirsa ham xavfsiz: bor .env va bazaga tegmaydi.
set -euo pipefail

DOMAIN="${1:-}"
if [[ -z "$DOMAIN" || "$DOMAIN" == http* ]]; then
  echo "Foydalanish: sudo bash archa/deploy/install.sh archa.domen.uz   (https:// siz)"; exit 1
fi
[[ $EUID -eq 0 ]] || { echo "sudo bilan ishga tushiring"; exit 1; }

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"     # .../archa
RUN_USER="$(stat -c %U "$APP_DIR")"      # papka egasi nomidan ishlaydi (root bo'lsa — root)
PORT=8090

if ! command -v caddy >/dev/null && systemctl is-active --quiet nginx 2>/dev/null; then
  echo "Bu serverda nginx ishlayapti — Caddy o'rniga nginx + certbot sozlanadi."
  NO_CADDY=1
fi

echo "==> 1/6 Paketlar"
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-pip curl ffmpeg >/dev/null
if [[ -z "${NO_CADDY:-}" ]] && ! command -v caddy >/dev/null; then
  apt-get install -y -qq caddy >/dev/null 2>&1 || {
    apt-get install -y -qq debian-keyring debian-archive-keyring apt-transport-https gnupg >/dev/null
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list
    apt-get update -qq && apt-get install -y -qq caddy >/dev/null
  }
fi

echo "==> 2/6 Python muhiti"
python3 -m venv "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/pip" install -q --upgrade pip
"$APP_DIR/.venv/bin/pip" install -q -r "$APP_DIR/requirements.txt"
mkdir -p "$APP_DIR/data"

echo "==> 3/6 Sozlamalar (.env)"
ENV="$APP_DIR/.env"
if [[ ! -f "$ENV" ]]; then
  MAIN_ENV="${2:-$APP_DIR/../.env}"      # Aql chempionati botining .env (faqat o'qiladi; 2-argument)
  TOKEN="$(grep -s '^BOT_TOKEN=' "$MAIN_ENV" | tail -1 | cut -d= -f2- | tr -d "\r\"' " || true)"
  ADMINS="$(grep -s '^ADMIN_IDS=' "$MAIN_ENV" | tail -1 | cut -d= -f2- | tr -d "\r\"' " || true)"
  if [[ -n "$TOKEN" ]]; then
    echo "   Bot tokeni Aql chempionati .env faylidan olindi (ekranga chiqarilmaydi)."
  else
    read -rsp "Aql chempionati botining tokeni: " TOKEN; echo
  fi
  read -rp  "Admin Telegram ID lari [${ADMINS}]: " A2; ADMINS="${A2:-$ADMINS}"
  read -rp  "Mini App qisqa nomi (BotFather /newapp, masalan archa): " APPNAME
  # Kanal va karta keyin ilovadagi admin panelida («⚙️ Admin» → sozlamalar) kiritiladi
  CHANNELS=""; CARD=""; CARD_HOLDER=""
  umask 077
  cat > "$ENV" <<CONF
BOT_MODE=shared
ARCHA_BOT_TOKEN=$TOKEN
ARCHA_APP_NAME=$APPNAME
ADMIN_IDS=$ADMINS
CHANNELS=$CHANNELS
WEBAPP_URL=https://$DOMAIN
HOST=127.0.0.1
PORT=$PORT
DB_PATH=data/archa.db
TIMEZONE=Asia/Tashkent
OPEN_AT=2027-01-01T00:00:00
CARD_NUMBER=$CARD
CARD_HOLDER=$CARD_HOLDER
CONF
else
  OLD_URL="$(grep '^WEBAPP_URL=' "$ENV" | cut -d= -f2-)"
  if [[ "$OLD_URL" != "https://$DOMAIN" ]]; then
    sed -i "s|^WEBAPP_URL=.*|WEBAPP_URL=https://$DOMAIN|" "$ENV"
    echo "   Domen yangilandi: $OLD_URL → https://$DOMAIN"
    OLD_DOMAIN="${OLD_URL#https://}"
  else
    echo "   $ENV bor — o'zgartirilmadi"
  fi
fi
chown -R "$RUN_USER" "$APP_DIR/data" "$ENV"
chmod 600 "$ENV"

echo "==> 4/6 systemd xizmati (archa)"
cat > /etc/systemd/system/archa.service <<UNIT
[Unit]
Description=Yangi yil archasi (bot + Mini App)
After=network-online.target
Wants=network-online.target

[Service]
User=$RUN_USER
WorkingDirectory=$APP_DIR
ExecStart=$APP_DIR/.venv/bin/python -m archa
Restart=always
RestartSec=3
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable -q archa
systemctl restart archa

echo "==> 5/6 HTTPS (Caddy)"
if [[ -n "${NO_CADDY:-}" ]]; then
  # nginx: alohida fayl (boshqa saytlarga tegmaydi), keyin certbot bilan HTTPS
  if [[ -d /etc/nginx/sites-enabled ]]; then NGX=/etc/nginx/sites-available/archa.conf; LINK=/etc/nginx/sites-enabled/archa.conf
  else NGX=/etc/nginx/conf.d/archa.conf; LINK=""; fi
  if ! grep -qs "server_name $DOMAIN;" "$NGX"; then
    cat > "$NGX" <<NGINX
server {
    listen 80;
    server_name $DOMAIN;
    client_max_body_size 24m;
    location / {
        proxy_pass http://127.0.0.1:$PORT;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
}
NGINX
    [[ -n "$LINK" ]] && ln -sf "$NGX" "$LINK"
  fi
  nginx -t && systemctl reload nginx
  command -v certbot >/dev/null || apt-get install -y -qq certbot python3-certbot-nginx >/dev/null
  dpkg -s python3-certbot-nginx >/dev/null 2>&1 || apt-get install -y -qq python3-certbot-nginx >/dev/null
  certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos --register-unsafely-without-email --redirect \
    || echo "   certbot sertifikat olmadi: domen shu server IP siga qaraganini tekshiring va qayta ishga tushiring."
  systemctl reload nginx
else
CADDY=/etc/caddy/Caddyfile
touch "$CADDY"
if [[ -n "${OLD_DOMAIN:-}" && "$OLD_DOMAIN" != "$DOMAIN" ]]; then
  # eski archa domenining blokini olib tashlaymiz (faqat aynan 127.0.0.1:PORT ga yo'naltirilgan bo'lsa)
  python3 - "$CADDY" "$OLD_DOMAIN" "$PORT" <<'PY'
import re, sys
path, dom, port = sys.argv[1:]
s = open(path).read()
block = "\n%s {\n\tencode gzip\n\treverse_proxy 127.0.0.1:%s\n}\n" % (dom, port)
if block in s:
    open(path, "w").write(s.replace(block, ""))
    print("   Eski domen bloki olib tashlandi:", dom)
PY
fi
if ! grep -q "^$DOMAIN\b" "$CADDY"; then
  printf '\n%s {\n\tencode gzip\n\treverse_proxy 127.0.0.1:%s\n}\n' "$DOMAIN" "$PORT" >> "$CADDY"
fi
caddy validate --config "$CADDY" --adapter caddyfile >/dev/null
systemctl reload caddy 2>/dev/null || systemctl restart caddy
fi

echo "==> 6/6 Tekshiruv"
UP=""
for _ in $(seq 1 15); do curl -fsS "http://127.0.0.1:$PORT/healthz" >/dev/null 2>&1 && { UP=1; break; }; sleep 1; done
if [[ -n "$UP" ]]; then echo "   Ilova ishlayapti ✅"; else
  echo "   Ilova javob bermadi. Oxirgi jurnal:"
  journalctl -u archa -n 25 --no-pager | grep -v -i token || true
  exit 1; fi
if curl -fsS --max-time 20 "https://$DOMAIN/healthz" >/dev/null 2>&1; then echo "   https://$DOMAIN ochiladi ✅"; else
  echo "   https://$DOMAIN hali ochilmadi: domen shu server IP siga qaraganini va 80/443 portlar ochiqligini tekshiring."
  echo "   (Sertifikat birinchi marta 1-2 daqiqa olinadi.)"; fi
echo
APPN="$(grep -s '^ARCHA_APP_NAME=' "$ENV" | cut -d= -f2-)"
TOK="$(grep -s '^ARCHA_BOT_TOKEN=' "$ENV" | cut -d= -f2-)"
BOTU="$(curl -fsS --max-time 10 "https://api.telegram.org/bot$TOK/getMe" 2>/dev/null | python3 -c 'import sys,json; print(json.load(sys.stdin)["result"]["username"])' 2>/dev/null || echo '<aql_boti>')"
echo "Tayyor. Havola: https://t.me/$BOTU/${APPN:-archa}   Jurnal: journalctl -u archa -f"
