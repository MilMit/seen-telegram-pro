# Seen Telegram Pro v2.0

نسخه ارتقایافته با هسته غیرهمگام (`asyncio` + `aiohttp` + `FastAPI`) و رابط کاربری کراس‌پلتفرم (`React` + `Tailwind CSS` + `PWA` + `Electron`).

## اجرای سریع (وب و PWA برای موبایل و دسکتاپ)
```bash
# ۱. اجرای سرور (بک‌اند + رابط کاربری بیلدشده)
./start.sh
```
سپس در مرورگر آدرس `http://127.0.0.1:8000` را باز کنید (در موبایل یا مرورگر می‌توانید گزینه **Install App / Add to Home Screen** را بزنید تا به صورت PWA نصب شود).

## اجرای CLI جدید (`seen_v2`)
```bash
backend/.venv/bin/python -m backend.cli https://t.me/channel/1551 --protocol socks5 --check --speed turbo
# یا پایش خودکار کانال (Auto-Watcher):
backend/.venv/bin/python -m backend.cli @channel --watch --watch-interval 30
```

## اجرای نسخه دسکتاپ (Windows / macOS / Linux)
```bash
cd desktop && npm install && npm start
```
