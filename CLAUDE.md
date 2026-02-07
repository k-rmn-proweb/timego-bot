# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**navbat-bot** — Telegram-бот для онлайн-записи к частным мастерам (GoTimeGo). Мастера создают профиль, добавляют услуги, настраивают расписание; клиенты записываются через deep link мастера. Оплата депозитов через Click/Payme (Узбекистан). Все цены хранятся в тийинах (1 UZS = 100 тийин).

## Commands

```bash
# Зависимости (используется uv)
uv pip install --system ".[dev]"

# Запуск бота
python -m src.bot

# Запуск Admin API (FastAPI + uvicorn, порт 8000)
python -m src.api

# Запуск Admin Frontend (Vite dev server)
cd admin-frontend && npm run dev

# Инфраструктура (PostgreSQL 16 + Redis 7)
docker compose up -d postgres redis    # только БД и кеш
docker compose up -d                   # всё (бот + API + admin + БД + Redis)

# Миграции (Alembic, async PostgreSQL)
alembic upgrade head
alembic revision --autogenerate -m "description"

# Линтер и типы
ruff check src/ tests/
ruff check --fix src/ tests/
mypy src/

# Тесты
pytest tests/ -v
pytest tests/unit/ -v                  # только unit
pytest tests/integration/ -v           # только integration
pytest tests/api/ -v                   # тесты Admin API
pytest tests/unit/test_foo.py -v       # один файл
pytest tests/unit/test_foo.py::test_bar -v  # одна функция
```

## Architecture

### Стек
- **aiogram 3** — фреймворк Telegram-бота (polling, FSM, middleware, routers)
- **SQLAlchemy 2 async** + **asyncpg** — ORM и БД (PostgreSQL)
- **Redis** — FSM-storage (состояния пользователей между сообщениями)
- **Alembic** — миграции БД (async engine)
- **pydantic-settings** — конфигурация через `.env`
- **APScheduler** — фоновый планировщик (напоминания о записях за 24ч и 1ч)
- **aiohttp** — HTTP-клиент (геокодер Яндекс для локации мастера)
- **FastAPI** + **uvicorn** — Admin REST API (`src/api/`)
- **React 18** + **TypeScript** + **Vite** + **Ant Design** — Admin Frontend (`admin-frontend/`)

### Точка входа и инициализация
`src/bot/__main__.py` — создаёт `Bot`, `Dispatcher`, подключает middleware и роутеры, вызывает `seed_plans()` для создания базовых тарифов, запускает планировщик напоминаний. Порядок подключения роутеров важен: `start_router` должен быть последним (catch-all `/start`).

### Слои приложения

```
handlers/           → роутеры aiogram (принимают Message/CallbackQuery)
  ├── start.py      → /start, выбор роли, deep link входа клиента, проверка is_approved
  ├── admin/        → модерация мастеров (approve/reject)
  ├── master/       → онбординг, профиль, услуги, расписание, записи, экстренная отмена, перенос записей, подписки
  └── client/       → бронирование, мои записи, оплата
callbacks/          → CallbackData-классы (префиксы: role, onb, mm, prf, svc, sch, exc, bm, book, cb, pay, mod, rej, emc, rsch)
states/             → FSM StatesGroup (MasterOnboarding, ServiceCreation, ClientBooking, ...)
keyboards/          → InlineKeyboardMarkup-билдеры (+ admin.py для модерации, common.py)
services/           → бизнес-логика
  ├── slot_calculator.py     → алгоритм расчёта свободных слотов (шаблоны, перерывы, исключения, ночные смены)
  ├── notification_service.py → уведомления (new_booking, confirmed, cancellation, reminder, модерация)
  ├── subscription_service.py → лимиты по плану (Free/Pro/Business)
  └── scheduler.py            → фоновый планировщик (APScheduler), напоминания о записях за 24ч и 1ч
db/
  ├── base.py        → Base (DeclarativeBase), create_engine(), create_session_factory()
  ├── models/        → ORM-модели (User, Master, Service, CancellationRule, Booking, Payment, Subscription, Schedule*)
  └── repositories/  → CRUD-репозитории (Generic[ModelT]), получают session в конструкторе
middlewares/db.py   → DbSessionMiddleware — создаёт session, коммитит/откатывает
utils/              → deep_link, money (tiyin↔UZS), time_utils
```

### Ключевые бизнес-процессы

**Модерация мастеров**: новый мастер после онбординга получает `is_approved=False`. `NotificationService.notify_admins_new_master()` отправляет профиль админам с кнопками approve/reject (callback prefix `mod`). После одобрения мастер получает deep link. Отклонённые мастера могут повторить онбординг (callback prefix `rej`). `start.py` проверяет `is_approved` в нескольких местах.

**Экстренная отмена** (`handlers/master/emergency_cancel.py`): мастер отменяет все записи на конкретную дату. Автоматический возврат депозитов, уведомление клиентов, инкремент `emergency_cancel_count`. Callback prefix `emc`.

**Геолокация мастера**: при онбординге мастер указывает адрес → геокодер Яндекс (`YANDEX_GEOCODER_API_KEY`) конвертирует в lat/lng.

### Admin API (`src/api/`)
Отдельный процесс FastAPI, разделяет DB-модели с ботом из `src/bot/db/`. Аутентификация: Telegram Login Widget → HMAC-SHA256 верификация → JWT (24ч). Доступ ограничен telegram_id из `settings.admin_ids`. API root_path: `/api`. Роутеры: auth, dashboard, users, masters, bookings, payments, services, subscriptions. Зависимости (DI): `get_session` — фабрика сессий, `get_current_admin` — JWT-гвард. Dev-режим: `/auth/dev-login` — вход по telegram_id без виджета (флаг `admin_dev_login`).

### Admin Frontend (`admin-frontend/`)
SPA на React + TypeScript + Ant Design. Архитектура: Feature-Sliced Design (app, pages, features, entities, shared). State management: zustand (persist в localStorage) + @tanstack/react-query. HTTP-клиент: axios с interceptors (JWT в headers, 401→logout). Страницы: Login, Dashboard, Users, Masters, MasterDetail, Bookings, Payments, Services, Subscriptions, Plans. Стили: SCSS modules. Графики: @ant-design/charts. Иконки: lucide-react. Vite dev server (порт 5173) проксирует `/api` → `localhost:8000`. Сборка: `npm run build` (tsc + vite). В docker-compose доступен на порту **3001** (nginx, проксирует `/api/` → `api:8000`).

### Ключевые паттерны
- **Repository pattern**: каждый репозиторий наследует `BaseRepository[ModelT]`, получает `AsyncSession` в конструктор. Сессия создаётся middleware и передаётся в хэндлер через `data["session"]`.
- **Callback Data**: каждая группа действий использует свой `CallbackData`-класс с уникальным prefix. Действие определяется полем `action`.
- **FSM**: состояния разделены по ролям (`states/master.py`, `states/client.py`). Хранилище — Redis.
- **Deep links**: клиент заходит по ссылке `t.me/bot?start=m_{slug}`, slug уникален для мастера.
- **Shared DB layer**: бот и API используют одни и те же модели (`src/bot/db/models/`), но создают отдельные engine/session. API импортирует `create_engine`/`create_session_factory` из `src/bot/db/base.py`.

### Модели данных
- `User` — telegram_id + role (client/master/admin)
- `Master` — профиль мастера (привязан к User, slug, location, lat/lng, `is_approved`, `emergency_cancel_count`)
- `Service` — услуга мастера (цена в тийинах, длительность в минутах, депозит)
- `CancellationRule` — правила отмены (hours_before → refund_percent, привязана к Service)
- `ScheduleTemplate` / `ScheduleBreak` / `ScheduleException` — расписание мастера
- `Booking` — запись (partial unique index idx_no_overlap для защиты от двойного бронирования)
- `Payment` — оплата (Click/Payme)
- `Subscription` / `SubscriptionPlan` — подписки мастеров (Free/Pro/Business)

### Константы (`src/bot/constants.py`)
Enums: `UserRole`, `BookingStatus`, `PaymentStatus`, `PaymentType`, `PaymentProvider`, `SubscriptionStatus`, `BillingPeriod`. Лимиты: `FREE_MAX_SERVICES=3`, `PRO_MAX_SERVICES=10`, `FREE_MAX_BOOKINGS_PER_MONTH=20`, `PRO_MAX_BOOKINGS_PER_MONTH=100`, `UNLIMITED=-1`, `SLOT_STEP_MINUTES=15`, `PENDING_PAYMENT_EXPIRY_MINUTES=15`, `MASTER_LINK_PREFIX="m_"`. Напоминания: `REMINDER_CHECK_INTERVAL_MINUTES=5`, `REMINDER_HOURS=[24, 1]`.

### Конфигурация
Через переменные окружения (`.env`, шаблон — `.env.example`). PostgreSQL для docker-compose на порту **5433** (не стандартный 5432). Таймзона по умолчанию: `Asia/Tashkent`. Docker-compose сервисы: `bot`, `api` (:8000), `admin` (:3001), `postgres` (:5433), `redis` (:6379). Конфиг API реэкспортирует `settings` из `src/bot/config.py`. Папка миграций: `migrations/` (не `alembic/`). Ключевые переменные: `YANDEX_GEOCODER_API_KEY` (геокодер), `ADMIN_DEV_LOGIN` (dev-авторизация в админке).

### CI/CD
GitHub Actions (`.github/workflows/ci.yml`): на push/PR в main → PostgreSQL 16 + Redis 7 → Python 3.12 + uv → ruff check, mypy, pytest. Docker-образы тоже используют Python 3.12 (multi-stage build, non-root user).

## Conventions

- Python 3.9+ совместимость (`from __future__ import annotations` в каждом файле); Docker использует Python 3.12
- Ruff: line-length 100, правила `E, F, I, N, W, UP, B, A, SIM`
- mypy strict mode с pydantic plugin
- pytest с `asyncio_mode = "auto"` — async-тесты без декораторов
- UI-тексты на русском, прямо в коде (директории `locales/ru/`, `locales/uz/` пусты)
- Тесты: `tests/api/` — API-тесты (httpx ASGI + per-test engine, test_auth.py + test_endpoints.py); `tests/unit/` и `tests/integration/` — структура есть, тестов пока нет
