<div align="center">

# 👁️ Seen Telegram Pro v2.0

**Async Telegram Post View Engine, Smart Proxy Hub & Auto-Watcher**  
**موتور غیرهمگام افزایش بازدید تلگرام، مرکز هوشمند پروکسی و پایش خودکار کانال**

[![CI](https://github.com/MilMit/seen-telegram-pro/actions/workflows/ci.yml/badge.svg)](https://github.com/MilMit/seen-telegram-pro/actions/workflows/ci.yml)
[![Release](https://github.com/MilMit/seen-telegram-pro/actions/workflows/release.yml/badge.svg)](https://github.com/MilMit/seen-telegram-pro/actions/workflows/release.yml)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)
![Electron](https://img.shields.io/badge/Desktop-Electron-47848F?logo=electron&logoColor=white)

[English](#-english) • [فارسی](#-فارسی)

</div>

---

## 🌐 English

### ✨ Key Features
- **Async Core Engine (`asyncio` + `aiohttp-socks`)**: High-concurrency non-blocking requests with `CookieJar` session handling, modern browser headers, random `User-Agent` rotation, jitter, and exponential backoff retries.
- **Smart Proxy Hub**:
  - Full support for `HTTP`, `HTTPS`, `SOCKS4`, and `SOCKS5`.
  - Built-in concurrent **Multi-Source Proxy Scraper** (70+ public repositories + custom URL extraction).
  - Real-time **Health & Ping Checker**, dead proxy cleanup, Drag & Drop `.txt` import, and `/24` subnet diversity prioritization.
- **Flexible Targeting & Auto-Watcher**:
  - Accepts full post URLs (`https://t.me/channel/1551`), `@channel`, ranges (`100-120`), or comma-separated IDs (`12,15`).
  - **Auto-Watcher Mode**: Monitors channels periodically and automatically boosts newly published posts.
- **Modern Cross-Platform UI/UX**:
  - Glassmorphic **Dark / Light** theme, **Bilingual (English LTR / Persian RTL)**, real-time WebSocket KPIs, live throughput chart, filterable activity console, and `JSON / CSV` campaign export.
  - **Web & PWA** (installable on Android, iOS, and Desktop browsers), **Desktop App** (Windows, macOS, Linux via Electron), and **CLI (`seen_v2`)**.

### 🚀 Quick Start

#### 1. Web & PWA (Recommended)
```bash
git clone https://github.com/MilMit/seen-telegram-pro.git
cd seen-telegram-pro

# Backend setup
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt

# Frontend build
cd frontend && npm install && npm run build && cd ..

# Launch server (serves both API & UI)
./start.sh
```
Open `http://127.0.0.1:8000` in your browser (or use **Install App / Add to Home Screen** on mobile/desktop for PWA).

#### 2. CLI Mode (`seen_v2`)
```bash
# Send views to a post or range with proxy health check
backend/.venv/bin/python -m backend.cli https://t.me/channel/1551 --protocol socks5 --check --speed turbo

# Auto-Watcher mode for new channel posts
backend/.venv/bin/python -m backend.cli @channel --watch --watch-interval 30
```

#### 3. Desktop App (Windows / macOS / Linux)
```bash
cd desktop
npm install
npm start
```

#### 4. Run Tests
```bash
backend/.venv/bin/pytest -v backend/tests
```

---

## 🇮🇷 فارسی

### ✨ امکانات کلیدی
- **هسته غیرهمگام (`asyncio` + `aiohttp-socks`)**: ارسال همزمان و پرسرعت با مدیریت کامل کوکی‌ها (`CookieJar`)، هدرهای واقعی مرورگر، چرخش `User-Agent`، تاخیر تصادفی و Retry هوشمند.
- **مرکز هوشمند پروکسی (Proxy Hub)**:
  - پشتیبانی کامل از `HTTP`، `HTTPS`، `SOCKS4` و `SOCKS5`.
  - **اسکرپر همزمان داخلی** از بیش از ۷۰ مخزن عمومی + پشتیبانی از لینک دلخواه.
  - **تست سلامت و پینگ لحظه‌ای**، حذف پروکسی‌های خراب، آپلود Drag & Drop فایل و اولویت‌بندی تنوع ساب‌نت `/24`.
- **هدف‌گیری منعطف و پایش خودکار (Auto-Watcher)**:
  - پشتیبانی از لینک کامل پست (`https://t.me/channel/1551`)، `@channel`، بازه پست‌ها (`100-120`) و لیست پست‌ها (`12,15`).
  - **حالت Auto-Watcher**: بررسی دوره‌ای کانال و ارسال خودکار بازدید برای پست‌های جدید به محض انتشار.
- **رابط کاربری مدرن و چندپلتفرمی**:
  - طراحی شیشه‌ای (Glassmorphism) با تم **تاریک / روشن**، **دوزبانه فارسی (RTL) و انگلیسی (LTR)**، داشبورد KPI و نمودار لحظه‌ای با WebSocket، کنسول لاگ قابل فیلتر و خروجی `JSON / CSV`.
  - قابل اجرا روی **وب و PWA** (موبایل اندروید/iOS و مرورگر دسکتاپ)، **اپلیکیشن دسکتاپ Electron** (ویندوز، مک، لینوکس) و **خط فرمان (CLI)**.

### 🚀 راه‌اندازی سریع

#### ۱. اجرای وب و PWA (پیشنهادی)
```bash
git clone https://github.com/MilMit/seen-telegram-pro.git
cd seen-telegram-pro

# نصب وابستگی‌های بک‌اند
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt

# بیلد رابط کاربری
cd frontend && npm install && npm run build && cd ..

# اجرای سرور
./start.sh
```
سپس آدرس `http://127.0.0.1:8000` را در مرورگر باز کنید (برای نصب روی موبایل یا دسکتاپ از گزینه **Install App / Add to Home Screen** استفاده کنید).

#### ۲. اجرای خط فرمان (CLI)
```bash
# ارسال بازدید برای یک پست یا بازه با تست سلامت پروکسی
backend/.venv/bin/python -m backend.cli https://t.me/channel/1551 --protocol socks5 --check --speed turbo

# پایش خودکار کانال برای پست‌های جدید
backend/.venv/bin/python -m backend.cli @channel --watch --watch-interval 30
```

#### ۳. اجرای نسخه دسکتاپ (ویندوز / مک / لینوکس)
```bash
cd desktop
npm install
npm start
```

#### ۴. اجرای تست‌ها
```bash
backend/.venv/bin/pytest -v backend/tests
```

---

<div align="center">
<sub>Disclaimer: This project is provided for educational and network/telemetry testing purposes.</sub>
</div>
