# SAP S/4HANA Connector — Preparation

**Version:** 0.1.0 (planning)
**Date:** 2026-08-24
**Product owner:** Vlad / Bluebeeweb
**Related delivery task:** BBW Imperal Apps #2401 — `[App Development] SAP S/4HANA Connector`
**Scope decision:** maximum feasible capability through the tenant's enabled OData
services and authorizations (per standing "максимальный функционал" instruction).

## 1. App passport

**Name:** SAP S/4HANA Connector
**One-line purpose:** Connect an organization's own SAP S/4HANA tenant (cloud or
on-premise) to read, analyse, and safely administer core ERP master data and
transactional records — Business Partners, Sales Orders, Purchase Orders, Materials,
stock, and financial journal entries — through its official OData API surface.

**Why now:** SAP S/4HANA is the world's most widely deployed enterprise ERP core.
Finance, procurement, and operations teams need plain-language access to master data
and transactions without learning SAP GUI transaction codes or writing ABAP.

**What it is not:**
- Not a replacement for SAP's own approval workflows, authorization concept (PFCG
  roles), or financial close process.
- Does not bypass Company Code/Plant scoping, CSRF protection, or tenant-configured
  field-level restrictions.
- Does not assume any specific OData service is enabled — every tenant activates a
  different subset via SICF/Communication Arrangements.

## 2. Human problem

> A finance/ops analyst, procurement officer, or SAP power-user needs to check a
> customer's open orders, look up a material's stock position, create a purchase
> requisition, or pull a journal entry — without opening SAP GUI, remembering
> T-codes, or waiting on IT for a custom Fiori app.

### Personas and high-value moments
| Persona | Trigger | Value |
|---|---|---|
| Procurement officer | Needs PO status/creation | Create/track POs in plain language |
| AR/AP analyst | Needs open items / journal entries | Read financial postings without GUI |
| Sales ops | Needs order status | Check Sales Order fulfillment/billing status |
| Inventory planner | Needs stock levels | Cross-plant stock visibility |
| SAP admin | Needs to audit connector reach | See which OData services are actually live |

## 3. Release scope (Tier 1/2/3)
See `CONNECTOR_DISCOVERY.md` §3 for the entity table. Tier 1 = Business Partner,
Sales Order, Purchase Order, Material/stock read+write. Tier 2 = Financial journal
entries, Production Orders. Tier 3 = audit/value-add reports (stale PO report,
low-stock report, dunning-style AR aging) — same "audit_*" pattern already used by
Cin7 Core / ShipStation / Buildium connectors.

## 4. Non-goals
- No ABAP custom development, no BAPI/RFC calls (OData only).
- No payroll, no HCM overlap (SAP SuccessFactors Connector already covers that).

## 5. Cross-reference
UX map, first-launch flow: see `IDEAL_ONBOARDING.md` and `UI_COMPONENT_PLAN.md`
(both required before `panels.py`, per `ONBOARDING_FIRST_LAUNCH_STANDARD.md`).
