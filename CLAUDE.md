# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**timego-bot** — Telegram-бот для онлайн-записи к частным мастерам (TimeGo). Мастера создают профиль, добавляют услуги, настраивают расписание; клиенты записываются через deep link мастера. Оплата депозитов через Click/Payme (Узбекистан). Все цены хранятся в тийинах (1 UZS = 100 тийин).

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

# Миграции (Alembic, async PostgreSQL). Папка — migrations/ (не alembic/)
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

### Три процесса

1. **Bot** (`python -m src.bot`) — aiogram 3, polling, FSM + Redis, APScheduler
2. **Admin API** (`python -m src.api`) — FastAPI + uvicorn на :8000, JWT-авторизация
3. **Admin Frontend** (`admin-frontend/`) — React 18 + TypeScript + Vite + Ant Design на :5173 (dev) / :3001 (docker)

Бот и API **разделяют DB-модели** из `src/bot/db/`, но создают отдельные engine/session. API импортирует `create_engine`/`create_session_factory` из `src/bot/db/base.py`.

### Слои бота (`src/bot/`)

```
handlers/           → роутеры aiogram (Message/CallbackQuery)
  ├── start.py      → /start, выбор роли, deep link, проверка is_approved
  ├── admin/        → модерация мастеров (approve/reject)
  ├── master/       → онбординг, профиль, услуги, расписание, записи, экстренная отмена, перенос, подписки, статистика
  └── client/       → бронирование, мои записи, оплата
callbacks/          → CallbackData-классы (см. таблицу префиксов ниже)
states/             → FSM StatesGroup по ролям (master.py, client.py)
keyboards/          → InlineKeyboardMarkup-билдеры
services/           → бизнес-логика (слоты, уведомления, подписки, планировщик)
db/
  ├── base.py       → Base (DeclarativeBase с auto id/created_at/updated_at), engine, session factory
  ├── models/       → ORM-модели
  └── repositories/ → CRUD через BaseRepository[ModelT], получают AsyncSession в конструктор
middlewares/db.py   → DbSessionMiddleware — инжектит session в data["session"], auto-commit/rollback
utils/              → deep_link, money (tiyin↔UZS), time_utils
```

### Порядок подключения роутеров (важно!)

В `__main__.py` роутеры подключаются в определённом порядке: master → admin → client → **start (последним)**. `start_router` — catch-all для `/start`, поэтому должен быть зарегистрирован после всех остальных.

### Callback Data — префиксы

| Prefix | Класс | Область |
|--------|-------|---------|
| `role` | RoleSelect | Выбор роли |
| `mm` | MasterMenu | Главное меню мастера |
| `onb` | OnboardingAction | Онбординг |
| `svc` | ServiceAction | Услуги |
| `sch` | ScheduleAction | Расписание |
| `exc` | ExceptionAction | Исключения расписания |
| `prf` | ProfileAction | Профиль мастера |
| `bm` | BookingMasterAction | Записи (сторона мастера) |
| `emc` | EmergencyCancelAction | Экстренная отмена |
| `rsch` | RescheduleAction | Перенос записи |
| `mst` | MasterStats | Статистика мастера |
| `mod` | ModerationAction | Модерация |
| `rej` | RejectedMasterAction | Повторный онбординг |
| `book` | BookSlot | Бронирование (клиент) |
| `pay` | PaymentProvider | Оплата |
| `cb` | ClientBookingAction | Мои записи (клиент) |

### Ключевые бизнес-процессы

**Модерация мастеров**: после онбординга `is_approved=False` → `NotificationService.notify_admins_new_master()` отправляет профиль в `ADMIN_GROUP_ID` (или каждому админу лично) с кнопками approve/reject → после одобрения мастер получает deep link. Отклонённые мастера могут повторить онбординг (`rej` prefix). `start.py` проверяет `is_approved` в нескольких местах.

**Расчёт слотов** (`services/slot_calculator.py`): генерирует 15-минутные слоты из ScheduleTemplate, вычитает ScheduleBreak и существующие Booking, учитывает ScheduleException. Поддерживает ночные смены (22:00–06:00).

**Защита от двойного бронирования**: partial unique index `idx_no_overlap` на (master_id, booking_date, start_time) для активных статусов. Booking хранит `price_snapshot` / `deposit_snapshot` — снимки цены на момент бронирования.

**Экстренная отмена** (`handlers/master/emergency_cancel.py`): мастер отменяет все записи на дату → автовозврат депозитов, уведомление клиентов, инкремент `emergency_cancel_count`.

**Deep links**: клиент заходит `t.me/bot?start=m_{slug}` → видит профиль мастера и услуги.

### Модели данных

- `User` — telegram_id + role (client/master/admin)
- `Master` — профиль (slug, location, lat/lng, `is_approved`, `is_onboarded`, `emergency_cancel_count`)
- `Service` — услуга (цена в тийинах, длительность 1–480 мин, депозит: `deposit_amount` XOR `deposit_percent` XOR null)
- `CancellationRule` — правила отмены (hours_before → refund_percent, привязана к Service)
- `ScheduleTemplate` / `ScheduleBreak` / `ScheduleException` — расписание (day_of_week 0=Пн, 6=Вс)
- `Booking` — запись (partial unique index, reminder flags `reminder_24h_sent`/`reminder_1h_sent`)
- `Payment` — оплата (Click/Payme, `metadata_` JSONB для данных провайдера)
- `Subscription` / `SubscriptionPlan` — подписки (Free/Pro/Business), `seed_plans()` при старте бота

### Константы (`src/bot/constants.py`)

Enums: `UserRole`, `BookingStatus`, `PaymentStatus`, `PaymentType`, `PaymentProvider`, `SubscriptionStatus`, `BillingPeriod`. Лимиты: `FREE_MAX_SERVICES=3`, `PRO_MAX_SERVICES=10`, `FREE_MAX_BOOKINGS_PER_MONTH=20`, `PRO_MAX_BOOKINGS_PER_MONTH=100`, `UNLIMITED=-1`, `SLOT_STEP_MINUTES=15`, `PENDING_PAYMENT_EXPIRY_MINUTES=15`, `MASTER_LINK_PREFIX="m_"`. Напоминания: `REMINDER_CHECK_INTERVAL_MINUTES=5`, `REMINDER_HOURS=[24, 1]`.

### Admin API (`src/api/`)

Отдельный процесс FastAPI, root_path: `/api`. Аутентификация: Telegram Login Widget → HMAC-SHA256 → JWT (24ч). Доступ ограничен `settings.admin_ids`. DI: `get_session` (фабрика сессий), `get_current_admin` (JWT-гвард). Dev-режим: `/auth/dev-login` (флаг `admin_dev_login`). Роутеры: auth, dashboard, users, masters, bookings, payments, services, subscriptions.

### Admin Frontend (`admin-frontend/`)

Feature-Sliced Design: app → pages → features → entities → shared. State: zustand (localStorage) + @tanstack/react-query. HTTP: axios с JWT interceptor (401→logout). Vite dev server проксирует `/api` → `localhost:8000`. Docker: nginx на :3001, проксирует `/api/` → `api:8000`.

### Конфигурация

Через `.env` (шаблон — `.env.example`). PostgreSQL в docker-compose на порту **5433**. Таймзона по умолчанию: `Asia/Tashkent`. Конфиг API реэкспортирует `settings` из `src/bot/config.py`.

## Conventions

- Python 3.9+ совместимость (`from __future__ import annotations` в каждом файле); Docker использует Python 3.12
- Ruff: line-length 100, правила `E, F, I, N, W, UP, B, A, SIM`
- mypy strict mode с pydantic plugin
- pytest с `asyncio_mode = "auto"` — async-тесты без декораторов
- UI-тексты на русском, прямо в коде (директории `locales/` пусты)
- HTML parse mode для всех сообщений бота (задан в DefaultBotProperties)
- Сессия БД передаётся в хэндлеры через `data["session"]` (инжектится DbSessionMiddleware)
- Каждый новый CallbackData-класс должен иметь уникальный prefix
