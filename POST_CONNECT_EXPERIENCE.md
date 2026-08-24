# SAP S4HANA Connector — что видит и чем управляет пользователь после подключения

## 1. Целевой пользователь
Финансовый контроллер, Sales Operations или Procurement-менеджер в enterprise-компании
на SAP S/4HANA (Cloud или On-Premise), отвечающий за заказы на продажу, закупку и
финансовый учёт.

## 2. Момент истины после подключения
Сразу после `connect_sap_s4hana` — доступность ключевых OData-сервисов SAP одним
вызовом: Business Partners, Purchase Orders, Sales Orders, GL — `audit_sap_access`,
показывающая, что реально доступно этому тенанту без единого дополнительного клика.

## 3. Что пользователь видит
- Бизнес-партнёров (клиенты/поставщики/контакты) по номеру SAP — `list_business_partners`,
  `get_business_partner`.
- Заказы на закупку (Purchase Orders) с позициями, фильтр по поставщику —
  `list_purchase_orders`, `get_purchase_order`.
- Заказы на продажу (Sales Orders) с позициями, фильтр по Sold-to Party —
  `list_sales_orders`, `get_sales_order`.
- Финансовые проводки (Journal Entries) — `list_journal_entries`, `get_journal_entry`.
- Складские остатки по материалу и (опционально) заводу — `list_materials`,
  `get_material_stock`.

## 4. Чем пользователь может управлять
- Создать заказ на закупку с позициями — `create_purchase_order`.
- Создать заказ на продажу с позициями — `create_sales_order`.
- Отпустить (одобрить) заказ на закупку, ожидающий релиза — `release_purchase_order`.

## 5. "Вау"-момент для демо потенциальному клиенту
"Смотри — говорю Webbee: 'создай заказ на продажу для этого клиента на эти позиции'.
Она делает это прямо в SAP S/4HANA через `create_sales_order` — без захода в Fiori. А
заказ на закупку, застрявший на релизе, я утверждаю через `release_purchase_order`
одной фразой."

## 6. Что делает это "заточенным под него"
`audit_sap_access` заранее проверяет, какие OData-сервисы реально включены и доступны
именно на этом тенанте (Cloud OAuth2 или On-Premise Gateway Basic Auth) — контроллер
видит точный набор возможностей своей SAP-системы, а не общий список функций SAP.
