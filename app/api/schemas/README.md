# Форматы запросов и ответов API

Модели Pydantic проверяют данные на границе API. Файлы `auth.py`, `user.py`, `prayer.py`, `fasting.py`, `statistics.py`, `moderator.py` и `admin.py` соответствуют своим областям. При изменении публичного формата данных проверьте типы клиента в [`web/src/lib`](../../../web/src/lib/README.md).
