"""SAP S/4HANA Connector extension declaration and tenant-scoped credential storage.

SAP S/4HANA OData service availability is tenant-, license-, and authorization
(PFCG role)-dependent, and differs between Cloud and On-premise deployments. The
connector therefore stores one or more explicitly configured tenant connections
and handlers must treat any OData service as potentially unavailable until a real
response (or $metadata) confirms it.
"""
from __future__ import annotations

from imperal_sdk import ChatExtension, Extension

ext = Extension(
    "sap-s4hana-connector",
    version="0.1.0",
    display_name="SAP S/4HANA",
    description=(
        "Connect your own SAP S/4HANA tenant (Cloud or On-premise) through "
        "OAuth2 client credentials or Gateway Basic Auth. Read and safely manage "
        "Business Partners, Sales Orders, Purchase Orders, Materials, stock, and "
        "financial journal entries through the tenant's enabled OData services."
    ),
    icon="icon.svg",
    capabilities=["sap_s4hana:read", "sap_s4hana:write"],
    actions_explicit=True,
    system=False,
)

chat = ChatExtension(
    ext,
    tool_name="sap_s4hana",
    description=(
        "SAP S/4HANA Connector — capability-aware, tenant-scoped OData operations "
        "for Business Partners, Sales Orders, Purchase Orders, Materials, stock, "
        "and financial journal entries, restricted to services the tenant has "
        "actually enabled."
    ),
)

ext.secret(
    "sap_s4hana_connections",
    "JSON list of connected SAP S/4HANA tenants and encrypted credentials. Managed only through connect_sap_s4hana and disconnect_sap_s4hana.",
    required=True,
    write_mode="both",
    max_bytes=65536,
    rotation_hint_days=90,
)(lambda: None)


@ext.health_check
async def health_check(ctx) -> dict:
    from sap_s4hana_client import SAPS4HANAError
    import handlers as h

    try:
        connections = await h._load_connections(ctx)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"Could not read stored connections: {exc}"}
    if not connections:
        return {"ok": True, "message": "No SAP S/4HANA tenant connected yet."}
    checked = 0
    for connection in connections:
        try:
            client = h._client_for(connection)
            await client.ping()
            checked += 1
        except SAPS4HANAError as exc:
            return {"ok": False, "message": f"Tenant '{connection.get('label', '')}' unreachable: {exc}"}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "message": f"Tenant '{connection.get('label', '')}' health check failed: {exc}"}
    return {"ok": True, "message": f"{checked} SAP S/4HANA tenant(s) reachable."}
