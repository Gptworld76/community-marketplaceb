# Community Marketplace — Backend

FastAPI API + Telegram-бот + SQLAlchemy. Это backend для отдельного репозитория фронтенда.

## Возможности
- `/health` — проверка доступности API.
- `/api/ads` — публичная лента активных объявлений.
- `/api/my-ads` — объявления текущего пользователя Telegram.
- `POST /api/ads` — создать объявление.
- `PATCH /api/ads/{id}` — изменить своё объявление.
- `PATCH /api/ads/{id}/status` — статус `active`, `sold` или `hidden`.
- Проверка подписи Telegram Mini App `initData` перед личными действиями.
- При наличии `CHANNEL_ID` новое объявление отправляется в канал.

## Развёртывание на Render
1. Создай репозиторий `community-marketplace-backend` и загрузи в него содержимое этого ZIP.
2. На Render выбери **New → Blueprint** и подключи backend-репозиторий.
3. Render прочитает `render.yaml` и предложит создать API, Worker и PostgreSQL.
4. Заполни секретные переменные:
   - `BOT_TOKEN` — токен от @BotFather (в API и Worker один и тот же).
   - `BOT_USERNAME` — username бота без `@`.
   - `WEBAPP_URL` — полный HTTPS URL GitHub Pages.
   - `CHANNEL_ID` — необязательно; username канала вида `@channel` или числовой ID. Бот должен быть администратором канала с правом публикации.
   - `ALLOWED_ORIGINS` — origin GitHub Pages, например `https://username.github.io`.
5. Скопируй адрес Web Service API с Render и вставь его в `config.js` фронтенд-репозитория.
6. После обновления GitHub Pages настрой URL Mini App в @BotFather.

## Переменные окружения
См. `backend/.env.example`. Не загружай настоящий `.env` и никогда не отправляй токен бота в чат.

## Локальный запуск (Python 3.11+)
```bash
cd backend
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
pip install -r requirements.txt
set BOT_TOKEN=YOUR_TOKEN
set BOT_USERNAME=YOUR_BOT_USERNAME
set WEBAPP_URL=https://your-pages-url/
uvicorn main:app --reload
```
В другом терминале из папки `backend` запусти `python bot.py`.

## Ограничения текущей версии
- Фото задаётся HTTPS-ссылкой; загрузка файлов и собственное хранилище не подключены.
- Изменение/скрытие объявления меняет базу данных, но не редактирует ранее отправленное сообщение в Telegram-канале.
- Перед публичным запуском добавь модерацию, жалобы, лимиты запросов, резервные копии и мониторинг.
- Render Worker в Blueprint указан на платном плане `starter`; бесплатный веб-сервис API не означает бесплатную работу постоянно запущенного бота. Проверь актуальные тарифы Render перед деплоем.
- Используй площадку только для обычных разрешённых законом товаров; не размещай запрещённые товары и услуги.
