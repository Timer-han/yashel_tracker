# Автоматические проверки

`conftest.py` подключает тесты к отдельному временному SQLite-файлу через подмену общего менеджера базы. Запуск из корня: `python -m pytest -q`. Зависимости перечислены в `requirements-dev.txt`.

## Подпапки

- [api](api/README.md)
- [bot](bot/README.md)
- [core](core/README.md)
