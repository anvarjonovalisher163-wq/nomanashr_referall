# Serverga o'rnatish (Contabo / har qanday Ubuntu VPS)

1. **Domen**: duckdns.org → `aqlchempionati` → *current ip* ga **server IP** manzilini yozing → *update ip*.
2. **Serverga ulanish**: `ssh root@SERVER_IP` (telefonda — Termius ilovasi).
3. **Kodni yuklash** (repo private — GitHub so'raganda Username: GitHub loginingiz, Password: token):
   ```bash
   apt-get update && apt-get install -y git
   git clone -b aql-chempionati https://github.com/anvarjonovalisher163-wq/nomanashr_referall.git /opt/aql-bot
   cd /opt/aql-bot && bash deploy/install.sh
   ```
   Token: GitHub → Settings → Developer settings → Personal access tokens → **Fine-grained** →
   faqat `nomanashr_referall` repo, *Contents: Read-only*.
4. Skript BOT_TOKEN, ADMIN_IDS va domenni so'raydi, Docker'ni o'rnatadi, HTTPS'ni o'zi oladi.

## Kundalik buyruqlar (`cd /opt/aql-bot`)

| Ish | Buyruq |
|---|---|
| Loglar | `docker compose logs -f bot` |
| Qayta ishga tushirish | `docker compose restart bot` |
| Yangilash | `git pull && docker compose up -d --build` |
| To'xtatish | `docker compose down` |
| Bazaning nusxasi | `cp data/bot.db ~/bot-$(date +%F).db` |

## Serverda boshqa loyiha bo'lsa (masalan, Uchqun)

Skript o'zi aniqlaydi: 80/443 portda **nginx** bo'lsa — yangi sayt qo'shib, certbot bilan HTTPS oladi;
**Caddy** bo'lsa — Caddyfile'ga domen qo'shadi (zaxira nusxa bilan). Boshqa loyihaga tegilmaydi.
Bot faqat ichki portda (`127.0.0.1:8091`, band bo'lsa keyingisi) ishlaydi. Proxy Docker ichida bo'lsa,
skript nima qo'shish kerakligini yozib beradi.
