# SAP S/4HANA Connector — UI component plan

Источники: `Docs/session-notes/UI_COMPONENT_VOCABULARY.md`, `UI_INTERFACE_STANDARD.md`,
`concepts/panels.md`. Основано на функционале `sap-s4hana-connector`.

## 0. Разница с IDEAL_ONBOARDING.md
Идеал предполагает живую проверку каждого OData-сервиса при подключении и явную
карту "что включено/выключено" в одном экране. Текущая реализация показывает это
как обычный список (`ui.DataTable`/`ui.List`) после подключения, без отдельного
специализированного "service map" виджета — такого примитива в SDK нет; ближайший
существующий эквивалент — `DataTable` со столбцом-Badge (enabled/disabled).

## 1. Компоненты

| Экран | Примитивы | Почему именно эти |
|---|---|---|
| Sidebar (left) | `ui.Column`(align="start") + `ui.Text`(tenant label) + `ui.Divider` + navigation `ui.ListItem`(Business Partners/Sales Orders/Purchase Orders/Materials/Stock) + `ui.Button`("App settings") | Без карточек по стандарту, без дублирования инструкций. |
| Connect form (sidebar, not connected) | `ui.Form` + `ui.Select`(param_name="deployment_mode", label="Deployment", options=[Cloud, On-premise]) + conditional `ui.Input`(labelled fields) + `ui.Button`("How do I get these credentials?" → Dialog) | Один Select переключает поля формы (cloud vs on-prem), как в Workday. |
| Business Partner List (center, `center_overlay=True`) | `ui.Stats`(Total BPs) + `ui.Input`(param_name="query", placeholder="Найти партнёра по имени или ID...", on_submit=Call) + `ui.DataTable`(name, id, role Badge, company code; sortable) | `DataTable` — основной обзор; `Input` для быстрого поиска. |
| Business Partner Detail | Back-button + `ui.KeyValue`(address/role/company code) + `ui.List`(linked Sales Orders/Purchase Orders) | `KeyValue` для мастер-данных, `List` для связанных документов. |
| Sales Order List | `ui.DataTable`(order id, customer, status Badge, net value, delivery date; sortable) + `ui.Input`(search) | Табличный обзор транзакционных документов. |
| Sales Order Detail | Back-button + `ui.KeyValue`(header fields) + `ui.DataTable`(line items: material, qty, price) + `ui.Timeline`(status history if available) | Головной документ + позиции — раздельные представления. |
| Purchase Order List / Detail | Аналогично Sales Order: `ui.DataTable` + `ui.KeyValue` + line items `ui.DataTable` + `ui.Row`(Button "Approve" if pending) | Approval — явное действие по кнопке, не скрытое. |
| Material / Stock View | `ui.DataTable`(material, plant, storage location, quantity) + `ui.Chart`(type="bar", stock by plant) | Численные остатки визуализируются столбцами. |
| Journal Entry List | `ui.DataTable`(document number, posting date, company code, amount; sortable) | Финансовые проводки — табличный обзор. |
| Service Availability Report | `ui.DataTable`(OData service name, status Badge enabled/disabled) | Ближайший существующий эквивалент "service map" — см. §0. |
| Audit / Health report | `ui.Stats`(open POs pending approval, low-stock materials count) + `ui.DataTable`(flagged items) | Тот же audit_* паттерн, что в Cin7 Core/ShipStation/Buildium. |
| App settings (center, `center_overlay=True`) | `ui.Header` + per-connection `ui.Stack`(label, deployment_mode, Button "Disconnect" variant="danger") | Единственное место с disconnect-действием, без дублирования инструкций сайдбара. |
| Help dialog ("How do I get these credentials?") | `ui.Dialog`/`ui.SlideOver` with `ui.Markdown` steps | Вся объяснительная инструкция живёт только здесь, не дублируется в форме. |

## 2. User flow (panel lifecycle)
1. SESSION INIT → sidebar renders connect form (no connections) OR navigation list
   (has connections).
2. Sidebar → center_overlay Business Partner/Sales Order/Purchase Order/Material list
   on nav click.
3. List row click → Detail panel (back-button pattern, not overlay-of-overlay).
4. "App settings" button (sidebar, always last) → center_overlay settings panel with
   disconnect only.
5. Help button (only in unconnected sidebar form) → Dialog with full explanation.

## 3. Implementation files
- `sap_s4hana_client.py` — thin OData v2 client (mirrors `successfactors_client.py`
  generic-OData helpers: `odata_values`, CSRF-token fetch-before-write, tenant URL
  normalisation for both `cloud`/`on_premise` modes).
- `schemas.py` — Pydantic models per tool.
- `handlers.py` — tool implementations (connect/disconnect/list/get/create/update +
  audit_* value-add reports).
- `panels.py` — sidebar + connect form + center list/detail panels, built directly
  from the table above.
- `panels_settings.py` — App settings panel (disconnect only, per §1).
