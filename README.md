# TimeGo — Telegram-бот для онлайн-записи

Telegram-бот для онлайн-записи к частным мастерам. Мастера создают профиль, добавляют услуги, настраивают расписание — клиенты записываются через персональную ссылку мастера. Оплата депозитов через Click/Payme (Узбекистан).

## Стек

| Компонент | Технологии |
|-----------|-----------|
| Бот | aiogram 3, FSM + Redis, APScheduler |
| ORM / БД | SQLAlchemy 2 async, asyncpg, PostgreSQL 16, Alembic |
| Admin API | FastAPI, JWT-авторизация (Telegram Login Widget) |
| Admin Frontend | React 18, TypeScript, Vite, Ant Design |
| Инфраструктура | Docker Compose, GitHub Actions CI |

## Быстрый старт

### Требования

- Python 3.9+ (Docker использует 3.12)
- Docker и Docker Compose
- Node.js 18+ (для admin-frontend)

### Установка

```bash
# 1. Клонировать репозиторий
git clone <repo-url> && cd timego-bot

# 2. Скопировать и заполнить конфигурацию
cp .env.example .env
# Заполнить BOT_TOKEN, ADMIN_IDS и другие переменные

# 3. Создать виртуальное окружение и установить зависимости
pip install uv
uv venv .venv
source .venv/bin/activate          # macOS/Linux
uv pip install ".[dev]"
```

### Локальная разработка

Для разработки нужны 3 процесса: PostgreSQL + Redis (в Docker), бот и API (локально).

```bash
# 1. Поднять БД и Redis
docker compose up -d postgres redis

# 2. Применить миграции
python -m alembic upgrade head

# 3. Запустить бота (терминал 1)
source .venv/bin/activate
python -m src.bot

# 4. Запустить Admin API (терминал 2)
source .venv/bin/activate
python -m src.api                  # FastAPI на http://localhost:8000

# 5. Запустить Admin Frontend (терминал 3, опционально)
cd admin-frontend && npm install && npm run dev   # Vite на http://localhost:5173
```

> **Важно:** бот и API — отдельные процессы, запускаются в разных терминалах.
> В каждом терминале нужно активировать venv: `source .venv/bin/activate`

### Запуск через Docker (всё сразу)

```bash
docker compose up -d               # бот + API + админка + БД + Redis
```

## Конфигурация

Все настройки — через переменные окружения (`.env`). Шаблон — `.env.example`.

| Переменная | Описание |
|-----------|----------|
| `BOT_TOKEN` | Токен Telegram-бота |
| `BOT_USERNAME` | Username бота (без @) |
| `DATABASE_URL` | PostgreSQL connection string |
| `REDIS_URL` | Redis URL для FSM-storage |
| `ADMIN_IDS` | JSON-массив telegram_id администраторов |
| `ADMIN_GROUP_ID` | ID группы для уведомлений модерации |
| `TIMEZONE` | Таймзона (по умолчанию `Asia/Tashkent`) |
| `YANDEX_GEOCODER_API_KEY` | API-ключ Яндекс Геокодера |
| `CLICK_PROVIDER_TOKEN` | Токен провайдера Click |
| `PAYME_PROVIDER_TOKEN` | Токен провайдера Payme |
| `ADMIN_JWT_SECRET` | Секрет для JWT токенов админки |
| `ADMIN_DEV_LOGIN` | Включить dev-авторизацию в админке |

> PostgreSQL в docker-compose доступен на порту **5433** (не 5432).

## Архитектура

```
src/
├── bot/
│   ├── __main__.py          # Точка входа бота
│   ├── config.py            # pydantic-settings конфигурация
│   ├── constants.py         # Enums (BookingStatus, UserRole, ...) и лимиты
│   ├── handlers/            # Роутеры aiogram
│   │   ├── start.py         # /start, выбор роли, deep links
│   │   ├── admin/           # Модерация мастеров
│   │   ├── master/          # Онбординг, профиль, услуги, график, записи, статистика
│   │   └── client/          # Бронирование, мои записи, оплата
│   ├── callbacks/           # CallbackData-классы
│   ├── states/              # FSM StatesGroup
│   ├── keyboards/           # InlineKeyboardMarkup-билдеры
│   ├── services/            # Бизнес-логика (слоты, уведомления, подписки, планировщик)
│   ├── db/
│   │   ├── base.py          # Base, engine, session factory
│   │   ├── models/          # ORM-модели
│   │   └── repositories/    # CRUD-репозитории (Repository pattern)
│   ├── middlewares/         # DbSessionMiddleware
│   └── utils/               # deep_link, money, time_utils
├── api/
│   ├── __main__.py          # Точка входа FastAPI
│   ├── auth.py              # Telegram Login Widget + JWT
│   └── routers/             # REST-эндпоинты админки
└── __init__.py
```

### Ключевые бизнес-процессы

- **Онбординг мастера** — заполнение профиля, модерация администратором, генерация deep link
- **Бронирование** — клиент заходит по ссылке `t.me/bot?start=m_{slug}`, выбирает услугу, дату и слот
- **Расчёт слотов** — учитывает шаблоны расписания, перерывы, исключения, ночные смены
- **Оплата депозитов** — Click / Payme, автоматический возврат при отмене
- **Экстренная отмена** — мастер отменяет все записи на дату, автовозврат депозитов
- **Подписки** — тарифы Free / Pro / Business с лимитами на услуги и записи
- **Напоминания** — автоматические уведомления за 24ч и 1ч до записи

### Модели данных

- `User` — telegram_id, роль (client / master / admin)
- `Master` — профиль (slug, локация, is_approved)
- `Service` — услуга (цена в тийинах, длительность, депозит)
- `Booking` — запись (дата, время, статус, price_snapshot)
- `Payment` — оплата (Click / Payme, статус)
- `Subscription` / `SubscriptionPlan` — подписки мастеров
- `ScheduleTemplate` / `ScheduleBreak` / `ScheduleException` — расписание

> Все цены хранятся в **тийинах** (1 UZS = 100 тийин).

## Разработка

Все команды запускать из активированного venv (`source .venv/bin/activate`).

```bash
# Линтер
ruff check src/ tests/
ruff check --fix src/ tests/

# Проверка типов
mypy src/

# Тесты
pytest tests/ -v
pytest tests/api/ -v       # API-тесты
pytest tests/unit/ -v      # Unit-тесты

# Миграции
python -m alembic upgrade head
python -m alembic revision --autogenerate -m "description"
```

## Docker

```bash
# Всё (бот + API + админка + БД + Redis)
docker compose up -d

# Только инфраструктура
docker compose up -d postgres redis
```

| Сервис | Порт |
|--------|------|
| PostgreSQL | 5433 |
| Redis | 6379 |
| Admin API | 8000 |
| Admin Frontend | 3001 |

## CI/CD

GitHub Actions (`.github/workflows/ci.yml`): на push/PR в `main` — PostgreSQL 16 + Redis 7 → Python 3.12 → ruff, mypy, pytest.

## Лицензия

Проприетарный проект. Все права защищены.
