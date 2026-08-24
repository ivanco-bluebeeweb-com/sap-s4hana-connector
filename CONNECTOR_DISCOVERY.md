# SAP S/4HANA — Connector Discovery

**Discovery date:** 2026-08-24
**Release scope:** Tier 1 + Tier 2 + Tier 3 (maximum coverage), per standing instruction
("максимальный функционал, полный максимум" applied to every new app).
**Decision owner:** Vlad — ERP category build-out.

## 1. Target service and official sources

SAP S/4HANA is SAP's ERP suite, available as **on-premise** (customer-hosted, S/4HANA
On-Premise Edition) and **cloud** (S/4HANA Cloud Public Edition / RISE with SAP). API
availability, auth model, and extensibility differ between the two. This connector
targets the **OData v2/v4 services exposed through SAP Gateway** (on-prem) or the
**SAP API Business Hub-published OData services** (cloud), which is the one integration
surface common to both deployment models and does not require SAP-side custom ABAP
development to consume.

### Official sources consulted
- SAP API Business Hub, S/4HANA package catalog: <https://api.sap.com/products/SAPS4HANA/apis>
- SAP S/4HANA Cloud API reference (Business Partner, Sales Order, Purchase Order,
  Material, Journal Entry, etc.): <https://api.sap.com>
- SAP Gateway OData v2 developer guide (on-premise): <https://help.sap.com/docs/SAP_NETWEAVER_750/68bf513362174d54b58cddec28794093>
- SAP S/4HANA Cloud communication scopes / OAuth2 setup: <https://help.sap.com/docs/SAP_S4HANA_CLOUD>
- SAP Business Accelerator Hub sandbox/trial API keys: <https://api.sap.com/package/SAPS4HANACloud>

(Exact per-package links to be re-verified against the live API Business Hub catalog at
implementation time — SAP reorganizes package URLs across releases.)

## 2. Deployment mode decision

Connector supports an explicit `deployment_mode` switch, mirroring the Workday
`api_mode` pattern (`rest_oauth` vs `wws`):
- `cloud` — SAP S/4HANA Cloud, OAuth2 client credentials against the tenant's
  Communication Arrangement / Communication System, base URL like
  `https://<tenant>.s4hana.cloud.sap`.
- `on_premise` — SAP Gateway OData v2, Basic Auth or SAP-issued OAuth2 (via SAP Cloud
  Identity Services) against a customer-hosted Gateway host.

Both speak OData; the client is deployment-mode-agnostic once authenticated, mirroring
`successfactors_client.py`'s generic-OData approach — never assume an entity/field
exists before the tenant's own metadata or a real response confirms it.

## 3. API packages in scope (Tier 1 — core ERP objects)

| Domain | OData entity set (typical name) | Capability |
|---|---|---|
| Business Partner | `A_BusinessPartner`, `A_Customer`, `A_Supplier` | Master data — customers/vendors |
| Sales | `API_SALES_ORDER_SRV` (`A_SalesOrder`, items) | Sales order create/read |
| Purchasing | `API_PURCHASEORDER_PROCESS_SRV` (`A_PurchaseOrder`) | PO create/read/approve |
| Material | `API_MATERIAL_STOCK_SRV`, `API_PRODUCT_SRV` | Material/product master + stock |
| Finance | `API_OPLACCTGDOCITEMCUBE_SRV` / `API_JOURNALENTRY_SRV` | Journal entries, GL line items |
| Production | `API_PRODUCTION_ORDER_2_SRV` | Production order status |
| Inventory | `API_MATERIAL_STOCK_SRV` | Stock overview by plant/storage location |

Tier 2/3 (reporting, batch/$batch OData operations, attachments, workflow approval
inbox) added once Tier 1 client/schemas are stable — same layered approach as
SuccessFactors and Workday connectors.

## 4. Terminology notes (SAP-specific, must NOT be renamed to generic terms)
- **Business Partner** (not "Customer"/"Contact") — SAP's unified master-data object.
- **Material** (not "Product") — though `API_PRODUCT_SRV` also exists.
- **Company Code** — legal entity/ledger scope, required on nearly every financial call.
- **Plant** / **Storage Location** — inventory scoping dimensions.
- **Purchase Requisition** vs **Purchase Order** vs **Purchase Info Record** — distinct
  objects, not interchangeable.

## 5. Auth model
- Cloud: OAuth2 Client Credentials via a Communication Arrangement's OAuth client
  (`client_id`/`client_secret`/token URL), scoped per Communication Scenario.
- On-premise: Basic Auth (service user) as the baseline, OAuth2 via SAP Cloud Identity
  Services as an optional stronger path where the tenant has it configured.
- CSRF token handling: SAP Gateway requires a `X-CSRF-Token: Fetch` GET before any
  unsafe (POST/PUT/PATCH/DELETE) OData call — this is a hard SAP Gateway requirement,
  not optional, and must be implemented in the client for on-premise mode.

## 6. Known constraints / honesty gates
- Every tenant enables a different subset of OData services — the client must read
  `$metadata` (or attempt the call and surface the real error) rather than assume
  availability, exactly like the SuccessFactors connector's approach.
- SAP OData services frequently require deep `$expand` and `$filter` mastery;
  pagination uses `$skiptoken`/`$top`/`$skip` (v2) — client must normalise this like
  `successfactors_client.py` normalises `d.results`.
- No credentials, sandbox tenants, or live SAP systems are available to this build
  process — all field/entity names are taken from SAP's published, versioned OData
  metadata and API Business Hub documentation, not guessed.
