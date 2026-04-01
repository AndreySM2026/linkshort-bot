# linkshort-bot

Telegram-бот для сокращения ссылок на домене **sbermarketing.ru**: **aiogram 3.x**, **FastAPI** (редирект + экспорт), **PostgreSQL** (SQLAlchemy 2.0, Alembic).

## Быстрый старт

```bash
cd linkshort-bot
cp .env.example .env
# Укажите TG_TOKEN, ADMIN_IDS, EXPORT_TOKEN; DOMAIN при необходимости
docker compose up --build -d
```

- Бот подключается к PostgreSQL и поднимает polling.
- Сервис **redirect** слушает порт **80** и отдаёт редиректы `/{shortcode}`.

Переменная `DB_URL` в `docker-compose` переопределяется на `postgresql://linkshort:linkshort@postgres:5432/linkshort` — локальный Postgres из compose.

## Переменные окружения

| Переменная     | Описание |
|----------------|----------|
| `TG_TOKEN`     | Токен бота от @BotFather |
| `ADMIN_IDS`    | Telegram user id админов через запятую, например `"123456,789"` |
| `DB_URL`       | Строка подключения SQLAlchemy к PostgreSQL |
| `DOMAIN`       | Базовый URL коротких ссылок, по умолчанию `https://sbermarketing.ru` |
| `EXPORT_TOKEN` | Секрет для `GET /export` (заголовок `X-Export-Token` или `Authorization: Bearer …`) |

## Команды бота

- `/short <URL>` — создать короткую ссылку вида `{DOMAIN}/{shortcode}`, `shortcode` = первые 7 символов hex UUID.
- `/stats <shortcode>` — статистика (владелец ссылки или админ).
- `/admin` — список ссылок (только `ADMIN_IDS`), кнопки с callback `stats_{link_id}` и таблицей кликов.

## HTTP (redirect)

- `GET /{shortcode}` — запись клика (IP, User-Agent, Referer) и **302** на исходный URL.
- `GET /export` — CSV всех кликов (колонки: id, link_id, shortcode, clicked_at, ip, user_agent, ref_url). Нужен заголовок `X-Export-Token: <EXPORT_TOKEN>`.

Пример:

```bash
curl -H "X-Export-Token: change-me-to-random-secret" \
  http://localhost:80/export -o clicks.csv
```

## Ограничения

- Бот: не более **10** сообщений/колбэков в минуту на пользователя.
- Redirect: не более **10** запросов в минуту на IP (защита от злоупотреблений).

## Логи

Файлы `logs/bot.log` и `logs/redirect.log` (JSON через structlog), плюс дублирование в stdout для Docker.

## Локальная разработка без Docker

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export $(grep -v '^#' .env | xargs)
alembic upgrade head
python -m bot.main
# В другом терминале:
uvicorn redirect.main:app --reload --port 8080
```

Укажите `DB_URL` на локальный PostgreSQL.

## Миграции

```bash
alembic revision --autogenerate -m "message"
alembic upgrade head
```
