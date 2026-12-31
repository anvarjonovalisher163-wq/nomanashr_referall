#!/usr/bin/env bash
# Yangi versiyani olish: sudo bash archa/deploy/update.sh
set -euo pipefail
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$APP_DIR/.."
git pull --ff-only
"$APP_DIR/.venv/bin/pip" install -q -r "$APP_DIR/requirements.txt"
# Ko'p odam kirganda qotmaslik: fayl limiti, tez qayta ishga tushish
mkdir -p /etc/systemd/system/archa.service.d
cat > /etc/systemd/system/archa.service.d/resilience.conf <<'UNIT'
[Service]
LimitNOFILE=65535
Restart=always
RestartSec=1
UNIT
PORT="$(grep -s '^PORT=' "$APP_DIR/.env" | cut -d= -f2)"
# Qorovul: har 30 soniyada ilovani tekshiradi; 2 marta ketma-ket javob bermasa — qayta ishga tushiradi
cat > /usr/local/bin/archa-watchdog <<WD
#!/usr/bin/env bash
URL="http://127.0.0.1:${PORT:-8090}/healthz"
# yangi ishga tushgan bo'lsa (2 daqiqa ichida) tegmaydi — ishga tushish uchun vaqt kerak
systemctl is-active --quiet archa || exit 0
START=\$(systemctl show archa -p ActiveEnterTimestampMonotonic --value)
NOW=\$(awk '{printf "%d", \$1*1000000}' /proc/uptime)
[ \$(( (NOW - START) / 1000000 )) -lt 120 ] && exit 0
curl -fsS -m 20 "\$URL" >/dev/null && exit 0
sleep 5
curl -fsS -m 20 "\$URL" >/dev/null && exit 0
logger -t archa-watchdog "javob yo'q — archa qayta ishga tushirildi"
systemctl restart archa
WD
chmod +x /usr/local/bin/archa-watchdog
cat > /etc/systemd/system/archa-watchdog.service <<'UNIT'
[Unit]
Description=Archa qorovuli (healthz)
[Service]
Type=oneshot
ExecStart=/usr/local/bin/archa-watchdog
UNIT
cat > /etc/systemd/system/archa-watchdog.timer <<'UNIT'
[Unit]
Description=Archa qorovuli har 30 soniyada
[Timer]
OnBootSec=60
OnUnitActiveSec=30
AccuracySec=5
[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl restart archa
systemctl enable -q --now archa-watchdog.timer
# nginx: 502 o'rniga o'zi qayta ochiladigan «ko'p odam» sahifasi (faqat archa.conf)
mkdir -p /var/www/archa-busy
cp "$APP_DIR/deploy/busy.html" /var/www/archa-busy/archa-busy.html
chmod 644 /var/www/archa-busy/archa-busy.html
if [[ -d /etc/nginx ]]; then
  mkdir -p /etc/nginx/snippets
  cat > /etc/nginx/snippets/archa-busy.conf <<'NGX'
error_page 502 503 504 /archa-busy.html;
location = /archa-busy.html { root /var/www/archa-busy; internal; add_header Cache-Control "no-store" always; }
proxy_connect_timeout 5s;
NGX
  for NGX in /etc/nginx/sites-available/archa.conf /etc/nginx/conf.d/archa.conf; do
    if [[ -f "$NGX" ]] && ! grep -qs 'archa-busy.conf' "$NGX" && grep -qs 'client_max_body_size' "$NGX"; then
      cp "$NGX" "$NGX.bak"
      sed -i '/client_max_body_size/a\    include /etc/nginx/snippets/archa-busy.conf;' "$NGX"
      if nginx -t -q 2>/dev/null; then systemctl reload nginx; echo "nginx: «ko'p odam» sahifasi ulandi"
      else mv "$NGX.bak" "$NGX"; echo "nginx sozlamasi o'zgartirilmadi (tekshiruvdan o'tmadi)"; fi
    fi
  done
fi
# Video tabrik (20 MB) uchun nginx yuklash chegarasi — faqat archa.conf, boshqa saytlarga tegmaydi
for NGX in /etc/nginx/sites-available/archa.conf /etc/nginx/conf.d/archa.conf; do
  if grep -qs 'client_max_body_size 8m;' "$NGX"; then
    sed -i 's/client_max_body_size 8m;/client_max_body_size 24m;/' "$NGX"
    nginx -t -q && systemctl reload nginx
  fi
done
for i in $(seq 1 30); do   # ishga tushishini 60 soniyagacha kutamiz
  curl -fsS -m 5 "http://127.0.0.1:${PORT:-8090}/healthz" >/dev/null 2>&1 && { echo "Yangilandi ✅ (${i}-urinishda)"; exit 0; }
  sleep 2
done
echo "Xato: journalctl -u archa -n 50"; exit 1
