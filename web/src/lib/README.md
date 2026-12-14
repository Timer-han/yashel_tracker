# Клиент к FastAPI

`api-client.ts` выполняет запросы к `/api` на том же домене и передаёт сессионные cookie. Файлы `auth.ts`, `profile.ts`, `prayers.ts`, `fasting.ts`, `statistics.ts`, `moderator.ts` и `admin.ts` содержат типы и запросы по функциям. `use-current-user.ts` и `use-profile.ts` управляют загрузкой сессии и профиля.

[release-notes.json](release-notes.json) хранит даты, идентификаторы коммитов и тексты для [истории изменений](../app/[locale]/updates/README.md). У каждой записи есть заголовок и подробное описание на русском, татарском и английском.
