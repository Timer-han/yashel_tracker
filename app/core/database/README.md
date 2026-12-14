# Хранение данных в SQLite

`connection.py` создаёт подключения через aiosqlite и инициализирует схему в режиме WAL. Модели представляют записи, репозитории выполняют SQL. Версионные изменения существующей базы находятся в [`migrations`](../../../migrations/README.md).

## Подпапки

- [models](models/README.md)
- [repositories](repositories/README.md)
