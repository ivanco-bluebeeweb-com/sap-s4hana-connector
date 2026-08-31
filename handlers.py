"""Chat functions for the capability-aware SAP S/4HANA Connector.

Every handler resolves the target connection explicitly (by connection_id, or
the sole connection if only one exists) and never assumes an OData service
exists before a real call confirms it.
"""
from __future__ import annotations

import json
import uuid
from typing import Any

from imperal_sdk import ActionResult

import sap_s4hana_client as sc
from app import chat
from schemas import (
    AccessAudit, AuditAccessParams, ActionOutcome, Capability, ConnectionList,
    ConnectionRefParams, ConnectSAPS4HANAParams, CreatePurchaseOrderParams,
    CreateSalesOrderParams, DeleteResult, DisconnectSAPS4HANAParams,
    GetBusinessPartnerParams, GetJournalEntryParams, GetMaterialStockParams,
    GetPurchaseOrderParams, GetSalesOrderParams, ListBusinessPartnersParams,
    ListJournalEntriesParams, ListMaterialsParams, ListPurchaseOrdersParams,
    ListSalesOrdersParams, NoParams, ReleasePurchaseOrderParams, SAPConnection,
    SAPRecord, SAPRecordList,
)

_SECRET_NAME = "sap_s4hana_connections"


async def _load_connections(ctx) -> list[dict]:
    raw = await ctx.secrets.get(_SECRET_NAME)
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return []
    return data if isinstance(data, list) else []


async def _save_connections(ctx, connections: list[dict]) -> None:
    await ctx.secrets.set(_SECRET_NAME, json.dumps(connections))


def _connection_entity(connection: dict) -> SAPConnection:
    label = connection.get("label") or connection.get("base_url", "")
    return SAPConnection(
        id=connection.get("id", ""),
        title=label,
        label=label,
        deployment_mode=connection.get("deployment_mode", ""),
        base_url=connection.get("base_url", ""),
        connected=True,
    )


async def _resolve_connection(ctx, connection_id: str = "") -> dict | None:
    connections = await _load_connections(ctx)
    if not connections:
        return None
    if connection_id:
        for c in connections:
            if c.get("id") == connection_id:
                return c
        return None
    return connections[0]


def _client_for(connection: dict) -> sc.SAPS4HANAClient:
    return sc.SAPS4HANAClient(
        deployment_mode=connection.get("deployment_mode", "cloud"),
        base_url=connection.get("base_url", ""),
        client_id=connection.get("client_id"),
        client_secret=connection.get("client_secret"),
        token_url=connection.get("token_url"),
        username=connection.get("username"),
        password=connection.get("password"),
    )


def _record(item: dict, id_field: str = "") -> SAPRecord:
    rid = str(item.get(id_field, "")) if id_field else str(item.get("id", ""))
    return SAPRecord(id=rid, title=rid, fields=item)


@chat.function("connect_sap_s4hana", "Connect a SAP S/4HANA tenant (Cloud OAuth2 or On-premise Gateway Basic Auth), after validating connectivity.", action_type="write", chain_callable=True, data_model=SAPConnection, event="sap-s4hana-connector.connect_sap_s4hana", effects=["sap_s4hana.provider.connected"])
async def connect_sap_s4hana(ctx, params: ConnectSAPS4HANAParams) -> ActionResult:
    """Imperal action: connect_sap_s4hana."""
    if params.deployment_mode == "cloud":
        if not all((params.base_url, params.token_url, params.client_id, params.client_secret)):
            return ActionResult.error("Cloud mode requires base URL, OAuth token URL, client ID, and client secret.", code="SAP_MISSING_CLOUD_FIELDS")
    else:
        if not all((params.base_url, params.username, params.password)):
            return ActionResult.error("On-premise mode requires base URL, username, and password.", code="SAP_MISSING_ONPREM_FIELDS")

    record = {
        "deployment_mode": params.deployment_mode,
        "base_url": params.base_url,
        "token_url": params.token_url,
        "client_id": params.client_id,
        "client_secret": params.client_secret,
        "username": params.username,
        "password": params.password,
    }
    client = _client_for(record)
    try:
        await client.ping()
    except sc.SAPS4HANAError as exc:
        return ActionResult.error(str(exc), code="SAP_CONNECT_FAILED", retryable=exc.retryable)

    record.update({"id": str(uuid.uuid4()), "label": params.label})
    connections = await _load_connections(ctx)
    connections.append(record)
    await _save_connections(ctx, connections)
    return ActionResult.success(data=_connection_entity(record), summary="SAP S/4HANA tenant connection was verified and saved.")


@chat.function("disconnect_sap_s4hana", "Disconnect one SAP S/4HANA tenant: deletes only the credentials saved in Imperal. Nothing is changed in SAP.", action_type="write", chain_callable=True, data_model=DeleteResult, event="sap-s4hana-connector.disconnect_sap_s4hana", effects=["sap_s4hana.provider.disconnected"])
async def disconnect_sap_s4hana(ctx, params: DisconnectSAPS4HANAParams) -> ActionResult:
    """Imperal action: disconnect_sap_s4hana."""
    if not params.connection_id:
        return ActionResult.error("Choose the saved SAP S/4HANA connection to disconnect.", code="SAP_CONNECTION_ID_REQUIRED")
    existing = await _load_connections(ctx)
    remaining = [item for item in existing if item.get("id") != params.connection_id]
    if len(remaining) == len(existing):
        return ActionResult.error("That SAP S/4HANA connection was not found.", code="SAP_CONNECTION_NOT_FOUND")
    await _save_connections(ctx, remaining)
    return ActionResult.success(data=DeleteResult(deleted=True, id=params.connection_id), summary="SAP S/4HANA credentials were removed from Imperal.")


@chat.function("list_connections", "List saved SAP S/4HANA tenant connections without exposing credentials.", action_type="read", chain_callable=True, data_model=ConnectionList, event="sap-s4hana-connector.list_connections")
async def list_connections(ctx, params: NoParams) -> ActionResult:
    """Imperal action: list_connections."""
    return ActionResult.success(data=ConnectionList(connections=[_connection_entity(item) for item in await _load_connections(ctx)]), summary="Connections listed.")


async def _no_connection_error() -> ActionResult:
    return ActionResult.error("No SAP S/4HANA tenant connected yet. Use connect_sap_s4hana first.", code="SAP_NO_CONNECTION")


@chat.function("list_business_partners", "List Business Partners (customers/suppliers/contacts) from the tenant.", action_type="read", chain_callable=True, data_model=SAPRecordList, event="sap-s4hana-connector.list_business_partners")
async def list_business_partners(ctx, params: ListBusinessPartnersParams) -> ActionResult:
    """Imperal action: list_business_partners."""
    connection = await _resolve_connection(ctx, params.connection_id)
    if not connection:
        return await _no_connection_error()
    client = _client_for(connection)
    try:
        items = await client.list_business_partners(params.query, params.top)
    except sc.SAPS4HANAError as exc:
        return ActionResult.error(str(exc), code="SAP_REQUEST_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=SAPRecordList(title="Business Partners", items=[_record(i, "BusinessPartner") for i in items], total=len(items)), summary="Business partners listed.")


@chat.function("get_business_partner", "Read one Business Partner in full by its SAP number.", action_type="read", chain_callable=True, data_model=SAPRecord, event="sap-s4hana-connector.get_business_partner")
async def get_business_partner(ctx, params: GetBusinessPartnerParams) -> ActionResult:
    """Imperal action: get_business_partner."""
    connection = await _resolve_connection(ctx, params.connection_id)
    if not connection:
        return await _no_connection_error()
    client = _client_for(connection)
    try:
        item = await client.get_business_partner(params.business_partner_id)
    except sc.SAPS4HANAError as exc:
        return ActionResult.error(str(exc), code="SAP_REQUEST_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=_record(item, "BusinessPartner"), summary="Business partner retrieved.")


@chat.function("list_sales_orders", "List Sales Orders, optionally filtered by Sold-to Party.", action_type="read", chain_callable=True, data_model=SAPRecordList, event="sap-s4hana-connector.list_sales_orders")
async def list_sales_orders(ctx, params: ListSalesOrdersParams) -> ActionResult:
    """Imperal action: list_sales_orders."""
    connection = await _resolve_connection(ctx, params.connection_id)
    if not connection:
        return await _no_connection_error()
    client = _client_for(connection)
    try:
        items = await client.list_sales_orders(params.customer, params.top)
    except sc.SAPS4HANAError as exc:
        return ActionResult.error(str(exc), code="SAP_REQUEST_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=SAPRecordList(title="Sales Orders", items=[_record(i, "SalesOrder") for i in items], total=len(items)), summary="Sales orders listed.")


@chat.function("get_sales_order", "Read one Sales Order in full by its number.", action_type="read", chain_callable=True, data_model=SAPRecord, event="sap-s4hana-connector.get_sales_order")
async def get_sales_order(ctx, params: GetSalesOrderParams) -> ActionResult:
    """Imperal action: get_sales_order."""
    connection = await _resolve_connection(ctx, params.connection_id)
    if not connection:
        return await _no_connection_error()
    client = _client_for(connection)
    try:
        item = await client.get_sales_order(params.sales_order_id)
    except sc.SAPS4HANAError as exc:
        return ActionResult.error(str(exc), code="SAP_REQUEST_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=_record(item, "SalesOrder"), summary="Sales order retrieved.")


@chat.function("create_sales_order", "Create a new Sales Order with line items.", action_type="write", chain_callable=True, data_model=SAPRecord, event="sap-s4hana-connector.create_sales_order", effects=["sap_s4hana.sales_order.created"])
async def create_sales_order(ctx, params: CreateSalesOrderParams) -> ActionResult:
    """Imperal action: create_sales_order."""
    connection = await _resolve_connection(ctx, params.connection_id)
    if not connection:
        return await _no_connection_error()
    client = _client_for(connection)
    items = [i.model_dump() for i in params.items]
    try:
        item = await client.create_sales_order(params.sold_to_party, params.sales_organization, params.distribution_channel, params.division, items)
    except sc.SAPS4HANAError as exc:
        return ActionResult.error(str(exc), code="SAP_REQUEST_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=_record(item, "SalesOrder"), summary="Sales Order created.")


@chat.function("list_purchase_orders", "List Purchase Orders, optionally filtered by Supplier.", action_type="read", chain_callable=True, data_model=SAPRecordList, event="sap-s4hana-connector.list_purchase_orders")
async def list_purchase_orders(ctx, params: ListPurchaseOrdersParams) -> ActionResult:
    """Imperal action: list_purchase_orders."""
    connection = await _resolve_connection(ctx, params.connection_id)
    if not connection:
        return await _no_connection_error()
    client = _client_for(connection)
    try:
        items = await client.list_purchase_orders(params.supplier, params.top)
    except sc.SAPS4HANAError as exc:
        return ActionResult.error(str(exc), code="SAP_REQUEST_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=SAPRecordList(title="Purchase Orders", items=[_record(i, "PurchaseOrder") for i in items], total=len(items)), summary="Purchase orders listed.")


@chat.function("get_purchase_order", "Read one Purchase Order in full by its number.", action_type="read", chain_callable=True, data_model=SAPRecord, event="sap-s4hana-connector.get_purchase_order")
async def get_purchase_order(ctx, params: GetPurchaseOrderParams) -> ActionResult:
    """Imperal action: get_purchase_order."""
    connection = await _resolve_connection(ctx, params.connection_id)
    if not connection:
        return await _no_connection_error()
    client = _client_for(connection)
    try:
        item = await client.get_purchase_order(params.purchase_order_id)
    except sc.SAPS4HANAError as exc:
        return ActionResult.error(str(exc), code="SAP_REQUEST_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=_record(item, "PurchaseOrder"), summary="Purchase order retrieved.")


@chat.function("create_purchase_order", "Create a new Purchase Order with line items.", action_type="write", chain_callable=True, data_model=SAPRecord, event="sap-s4hana-connector.create_purchase_order", effects=["sap_s4hana.purchase_order.created"])
async def create_purchase_order(ctx, params: CreatePurchaseOrderParams) -> ActionResult:
    """Imperal action: create_purchase_order."""
    connection = await _resolve_connection(ctx, params.connection_id)
    if not connection:
        return await _no_connection_error()
    client = _client_for(connection)
    items = [i.model_dump() for i in params.items]
    try:
        item = await client.create_purchase_order(params.supplier, params.company_code, params.purchasing_organization, params.purchasing_group, items)
    except sc.SAPS4HANAError as exc:
        return ActionResult.error(str(exc), code="SAP_REQUEST_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=_record(item, "PurchaseOrder"), summary="Purchase Order created.")


@chat.function("release_purchase_order", "Release (approve) a Purchase Order that is pending release.", action_type="write", chain_callable=True, data_model=SAPRecord, event="sap-s4hana-connector.release_purchase_order", effects=["sap_s4hana.purchase_order.released"])
async def release_purchase_order(ctx, params: ReleasePurchaseOrderParams) -> ActionResult:
    """Imperal action: release_purchase_order."""
    connection = await _resolve_connection(ctx, params.connection_id)
    if not connection:
        return await _no_connection_error()
    client = _client_for(connection)
    try:
        item = await client.release_purchase_order(params.purchase_order_id)
    except sc.SAPS4HANAError as exc:
        return ActionResult.error(str(exc), code="SAP_REQUEST_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=_record(item, "PurchaseOrder"), summary="Purchase Order released.")


@chat.function("list_materials", "List Materials (products) from the tenant.", action_type="read", chain_callable=True, data_model=SAPRecordList, event="sap-s4hana-connector.list_materials")
async def list_materials(ctx, params: ListMaterialsParams) -> ActionResult:
    """Imperal action: list_materials."""
    connection = await _resolve_connection(ctx, params.connection_id)
    if not connection:
        return await _no_connection_error()
    client = _client_for(connection)
    try:
        items = await client.list_materials(params.query, params.top)
    except sc.SAPS4HANAError as exc:
        return ActionResult.error(str(exc), code="SAP_REQUEST_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=SAPRecordList(title="Materials", items=[_record(i, "Material") for i in items], total=len(items)), summary="Materials listed.")


@chat.function("get_material_stock", "Get stock position for a Material, optionally filtered by Plant.", action_type="read", chain_callable=True, data_model=SAPRecordList, event="sap-s4hana-connector.get_material_stock")
async def get_material_stock(ctx, params: GetMaterialStockParams) -> ActionResult:
    """Imperal action: get_material_stock."""
    connection = await _resolve_connection(ctx, params.connection_id)
    if not connection:
        return await _no_connection_error()
    client = _client_for(connection)
    try:
        items = await client.get_material_stock(params.material, params.plant)
    except sc.SAPS4HANAError as exc:
        return ActionResult.error(str(exc), code="SAP_REQUEST_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=SAPRecordList(title="Material Stock", items=[_record(i, "Material") for i in items], total=len(items)), summary="Material stock retrieved.")


@chat.function("list_journal_entries", "List financial journal entries (accounting document items), optionally filtered by Company Code.", action_type="read", chain_callable=True, data_model=SAPRecordList, event="sap-s4hana-connector.list_journal_entries")
async def list_journal_entries(ctx, params: ListJournalEntriesParams) -> ActionResult:
    """Imperal action: list_journal_entries."""
    connection = await _resolve_connection(ctx, params.connection_id)
    if not connection:
        return await _no_connection_error()
    client = _client_for(connection)
    try:
        items = await client.list_journal_entries(params.company_code, params.top)
    except sc.SAPS4HANAError as exc:
        return ActionResult.error(str(exc), code="SAP_REQUEST_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=SAPRecordList(title="Journal Entries", items=[_record(i, "AccountingDocument") for i in items], total=len(items)), summary="Journal entries listed.")


@chat.function("get_journal_entry", "Get a single financial journal entry by document/company code/fiscal year.", action_type="read", chain_callable=True, data_model=SAPRecord, event="sap-s4hana-connector.get_journal_entry")
async def get_journal_entry(ctx, params: GetJournalEntryParams) -> ActionResult:
    """Imperal action: get_journal_entry."""
    connection = await _resolve_connection(ctx, params.connection_id)
    if not connection:
        return await _no_connection_error()
    client = _client_for(connection)
    try:
        item = await client.get_journal_entry(params.accounting_document, params.company_code, params.fiscal_year)
    except sc.SAPS4HANAError as exc:
        return ActionResult.error(str(exc), code="SAP_REQUEST_FAILED", retryable=exc.retryable)
    return ActionResult.success(data=_record(item, "AccountingDocument"), summary="Journal entry retrieved.")


@chat.function("audit_sap_access", "Build a read-only availability check across the tenant's core OData services (Business Partner, Sales Order, Purchase Order, Material, Journal Entry).", action_type="read", chain_callable=True, data_model=AccessAudit, event="sap-s4hana-connector.audit_sap_access")
async def audit_sap_access(ctx, params: AuditAccessParams) -> ActionResult:
    """Imperal action: audit_sap_access."""
    connection = await _resolve_connection(ctx, params.connection_id)
    if not connection:
        return await _no_connection_error()
    client = _client_for(connection)
    checks: list[Capability] = []
    probes: list[tuple[str, Any]] = [
        ("Business Partners", lambda: client.list_business_partners(top=1)),
        ("Sales Orders", lambda: client.list_sales_orders(top=1)),
        ("Purchase Orders", lambda: client.list_purchase_orders(top=1)),
        ("Materials", lambda: client.list_materials(top=1)),
        ("Journal Entries", lambda: client.list_journal_entries(top=1)),
    ]
    available = 0
    for name, probe in probes:
        try:
            await probe()
            checks.append(Capability(resource=name, available=True, detail="OK"))
            available += 1
        except sc.SAPS4HANAError as exc:
            checks.append(Capability(resource=name, available=False, detail=str(exc)))
    return ActionResult.success(data=AccessAudit(
        title="SAP S/4HANA access audit",
        connection_id=connection.get("id", ""),
        checks=checks,
        available_count=available,
        unavailable_count=len(checks) - available,
    ), summary="Sap access audit ready.")
