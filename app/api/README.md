# Веб-API

`app.py` собирает FastAPI и подключает маршруты под `/api`. `auth.py` проверяет сеансы и подписи Telegram, `deps.py` загружает текущего пользователя и проверяет роли. `weblogin_limits.py` ограничивает попытки входа по коду.

## Подпапки

- [routes](routes/README.md)
- [schemas](schemas/README.md)
