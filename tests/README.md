# Автоматические проверки

`conftest.py` подключает тесты к отдельному временному SQLite-файлу через подмену общего менеджера базы. Запуск из корня: `python -m pytest -q`. Зависимости перечислены в `requirements-dev.txt`.

## Подпапки

- [api](api/README.md)
- [bot](bot/README.md)
- [core](core/README.md)

## Калькулятор и история в браузере

[Проверки в Chromium](web/prayer-calculator.cjs) и [проверки истории постов](web/fasting-history.cjs) используют локальную страницу и подменяют обращения к API. Для них не нужны база и вход через Telegram. Правильность чисел в ответах API отдельно проверяет [test_prayers.py](api/test_prayers.py).

Запустите [сайт](../web/README.md) на порту 3000. В другом терминале из корня проекта установите Playwright в отдельный каталог и запустите проверки.

```bash
npm install --prefix tmp/browser-check --no-save playwright@1.62.1
tmp/browser-check/node_modules/.bin/playwright install chromium
NODE_PATH="$PWD/tmp/browser-check/node_modules" node --test tests/web/prayer-calculator.cjs tests/web/fasting-history.cjs
```

Для другого локального порта задайте `WEB_TEST_PORT`. Если Chromium уже установлен, можно указать путь к нему в `CHROMIUM_PATH` и пропустить установку браузера.
