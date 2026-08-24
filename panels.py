"""SAP S/4HANA Connector panel UI, aligned with UI_INTERFACE_STANDARD.md.

The left sidebar contains plain stacked content only: no card containers, all
form controls have visible labels, and App settings is the last element. Setup
instructions live solely in the help dialog and are not duplicated in the form.
"""
from __future__ import annotations

from imperal_sdk import ui

from app import ext
import handlers as h


def _settings_button() -> ui.UINode:
    return ui.Button(
        "App settings", variant="secondary", size="sm", full_width=True,
        icon="settings", on_click=ui.Call("__panel__sap_s4hana_settings"),
    )


def _field(label: str, node: ui.UINode) -> ui.UINode:
    return ui.Stack(direction="v", gap=1, align="stretch", children=[
        ui.Text(label, variant="caption"), node,
    ])


def _connection_rows(connections: list[dict]) -> ui.UINode:
    if not connections:
        return ui.Text("No SAP S/4HANA tenants connected yet.", variant="caption")
    children: list[ui.UINode] = []
    for index, connection in enumerate(connections):
        if index:
            children.append(ui.Divider())
        label = connection.get("label") or connection.get("base_url", "")
        children.append(ui.Stack(direction="v", gap=1, align="start", children=[
            ui.Text(label, variant="body"),
            ui.Text(f"Mode: {connection.get('deployment_mode', '')}", variant="caption"),
        ]))
    return ui.Stack(direction="v", gap=2, align="stretch", children=children)


def _connect_form() -> ui.UINode:
    return ui.Stack(direction="v", gap=3, align="stretch", children=[
        ui.Button("How do I set this up?", variant="ghost", size="sm", icon="HelpCircle",
                  on_click=ui.Call("__panel__sap_s4hana_connect_help")),
        ui.Form(action="connect_sap_s4hana", submit_label="Verify and connect", children=[
            _field("Tenant label (optional)", ui.Input(param_name="label", placeholder="e.g. Acme Production S/4HANA")),
            _field("Deployment", ui.Select(param_name="deployment_mode", options=[
                {"label": "S/4HANA Cloud (OAuth2)", "value": "cloud"},
                {"label": "On-premise (Gateway)", "value": "on_premise"},
            ], value="cloud")),
            _field("Base URL", ui.Input(param_name="base_url", placeholder="https://my-tenant.s4hana.cloud.sap")),
            _field("OAuth token URL (Cloud)", ui.Input(param_name="token_url", placeholder="https://my-tenant.authentication.eu10.hana.ondemand.com/oauth/token")),
            _field("OAuth client ID (Cloud)", ui.Input(param_name="client_id", placeholder="Client ID from the Communication Arrangement")),
            _field("OAuth client secret (Cloud)", ui.Password(param_name="client_secret", placeholder="Secret from the Communication Arrangement")),
            _field("Gateway username (On-premise)", ui.Input(param_name="username", placeholder="Service user configured for OData access")),
            _field("Gateway password (On-premise)", ui.Password(param_name="password", placeholder="Password for the Gateway service user")),
        ]),
    ])


@ext.panel("sap_s4hana_connect", slot="left", title="SAP S/4HANA", icon="🟦", default_width=340, min_width=280, max_width=460)
async def sap_s4hana_connect_panel(ctx, **kwargs) -> ui.UINode:
    connections = await h._load_connections(ctx)
    return ui.Stack(direction="v", gap=4, align="stretch", children=[
        ui.Header(text="SAP S/4HANA", level=2, subtitle="Tenant-authorized ERP operations"),
        ui.Text("Connected tenants", variant="subtitle"),
        _connection_rows(connections),
        ui.Divider(),
        ui.Button("Open ERP overview", variant="primary", size="sm", full_width=True,
                  icon="LayoutDashboard", on_click=ui.Call("__panel__sap_s4hana_center")),
        ui.Divider(),
        _connect_form(),
        ui.Divider(),
        _settings_button(),
    ])


@ext.panel("sap_s4hana_connect_help", slot="center", title="How to connect SAP S/4HANA", center_overlay=True)
async def sap_s4hana_connect_help(ctx, **kwargs) -> ui.UINode:
    return ui.Dialog(
        title="How to connect SAP S/4HANA",
        content=ui.Stack(direction="v", gap=3, children=[
            ui.Text("1. Ask your SAP Basis/BTP administrator which deployment your tenant uses: S/4HANA Cloud or On-premise."),
            ui.Text("2. For Cloud, create a Communication Arrangement (Communication System + Communication User) and copy the OAuth client ID, client secret and token URL it issues."),
            ui.Text("3. For On-premise, obtain the SAP Gateway HTTPS base URL and a service user with authorization to the relevant OData services (via SICF)."),
            ui.Text("4. Connect with one mode at a time. The connector verifies connectivity immediately and never assumes an OData service is enabled until a real response confirms it."),
            ui.Alert(title="Tenant-specific availability", message="Which OData services (Business Partner, Sales Order, Purchase Order, Material, Financials) are active depends on your tenant's licenses and Communication Arrangements. Unavailable services fail with an explicit, readable error.", type="warning"),
        ]),
        confirm_label="", cancel_label="Close",
    )


@ext.panel("sap_s4hana_center", slot="center", title="SAP S/4HANA", icon="🟦", center_overlay=True)
async def sap_s4hana_center_panel(ctx, **kwargs) -> ui.UINode:
    connections = await h._load_connections(ctx)
    if not connections:
        return ui.Empty(message="Connect a SAP S/4HANA tenant from the sidebar to see it here.", icon="🟦")

    from schemas import AuditAccessParams, ListSalesOrdersParams, ListPurchaseOrdersParams, ListMaterialsParams

    conn_id = connections[0].get("id", "")
    body: list[ui.UINode] = [ui.Text("Access audit", variant="subtitle")]
    audit_result = await h.audit_sap_access(ctx, AuditAccessParams(connection_id=conn_id))
    if audit_result.success and audit_result.data:
        r = audit_result.data
        body.append(ui.Stats(children=[
            ui.Stat(label="Available", value=str(r.available_count)),
            ui.Stat(label="Unavailable", value=str(r.unavailable_count)),
        ]))
        for c in r.checks:
            color = "green" if c.available else "red"
            body.append(ui.Stack(direction="h", gap=2, align="center", children=[
                ui.Badge(label="OK" if c.available else "BLOCKED", color=color),
                ui.Text(c.resource, variant="body"),
            ]))
    else:
        body.append(ui.Text("Could not run the access audit.", variant="caption"))

    body.append(ui.Divider())
    body.append(ui.Text("Sales orders", variant="subtitle"))
    so_result = await h.list_sales_orders(ctx, ListSalesOrdersParams(connection_id=conn_id, top=10))
    if so_result.success and so_result.data and so_result.data.items:
        body.append(ui.DataTable(
            columns=[
                {"key": "id", "label": "Order"},
                {"key": "title", "label": "Title"},
            ],
            rows=[{"id": item.id, "title": item.title} for item in so_result.data.items[:10]],
        ))
    else:
        body.append(ui.Text("No sales orders found (or service not enabled on this tenant).", variant="caption"))

    body.append(ui.Divider())
    body.append(ui.Text("Purchase orders", variant="subtitle"))
    po_result = await h.list_purchase_orders(ctx, ListPurchaseOrdersParams(connection_id=conn_id, top=10))
    if po_result.success and po_result.data and po_result.data.items:
        body.append(ui.DataTable(
            columns=[
                {"key": "id", "label": "Order"},
                {"key": "title", "label": "Title"},
            ],
            rows=[{"id": item.id, "title": item.title} for item in po_result.data.items[:10]],
        ))
    else:
        body.append(ui.Text("No purchase orders found (or service not enabled on this tenant).", variant="caption"))

    body.append(ui.Divider())
    body.append(ui.Text("Materials", variant="subtitle"))
    mat_result = await h.list_materials(ctx, ListMaterialsParams(connection_id=conn_id, top=10))
    if mat_result.success and mat_result.data and mat_result.data.items:
        body.append(ui.DataTable(
            columns=[
                {"key": "id", "label": "Material"},
                {"key": "title", "label": "Name"},
            ],
            rows=[{"id": item.id, "title": item.title} for item in mat_result.data.items[:10]],
        ))
    else:
        body.append(ui.Text("No materials found (or service not enabled on this tenant).", variant="caption"))

    return ui.Stack(direction="v", gap=3, align="stretch", children=body)
