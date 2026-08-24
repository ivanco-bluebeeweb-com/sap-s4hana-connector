# SAP S/4HANA Connector — идеальный первый запуск

Источник: `ONBOARDING_FIRST_LAUNCH_STANDARD.md`. Целевой пользователь: финансовый/
закупочный аналитик или SAP power-user, впервые открывающий приложение.

## 1. Credential type
Двойной режим (`deployment_mode`): `cloud` (OAuth2 Client Credentials через
Communication Arrangement) ИЛИ `on_premise` (Basic Auth к SAP Gateway, с опциональным
OAuth2 через SAP Cloud Identity) — определяет, какие поля формы показывать.

## 2. Идеальный флоу (без ограничений SDK)
1. **Первое открытие** — явный выбор `deployment_mode` ДО остальной формы, простыми
   словами: "Cloud — если у вас S/4HANA Cloud/RISE with SAP, On-premise — если система
   развёрнута у вас/в вашем дата-центре".
2. **Cloud путь** — tenant base URL + OAuth client_id/client_secret/token URL
   (получаются в Communication Arrangement на стороне SAP BTP/Fiori Launchpad).
3. **On-premise путь** — Gateway base URL + username/password (или OAuth при наличии).
   В идеале — автоматическая проверка CSRF-токена доступности сразу при подключении.
4. **После успеха** — сразу показать, какие OData-сервисы реально включены на этом
   тенанте (через попытку чтения `$metadata` каждого), а не считать, что все включены.
5. **Живая сводка** — открытые Sales Orders, ожидающие approval Purchase Orders,
   материалы с низким остатком — сразу actionable, а не пустой экран.
6. **Ошибка "service not activated"** — отдельное явное сообщение с указанием, какой
   именно OData-сервис недоступен и что администратору нужно активировать его в SICF
   (or Communication Arrangement для Cloud).
7. **Multi-tenant** — если у консультанта несколько SAP-систем клиентов, явный
   переключатель между сохранёнными подключениями.

## 3. Разница с реализацией сейчас
См. `UI_COMPONENT_PLAN.md` §0 — реализация ограничена тем, что фактически возвращает
tenant (нет предположений о наличии сервисов, которые не подтверждены явным ответом).
