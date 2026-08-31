"""Pydantic input contracts and SDL result entities for SAP S/4HANA Connector."""
from __future__ import annotations

from imperal_sdk import sdl
from pydantic import BaseModel, Field, field_validator


class NoParams(BaseModel):
    pass


class ConnectionRefParams(BaseModel):
    connection_id: str = Field("", description="Optional saved SAP S/4HANA connection ID. Omit to use the first connected tenant.")


class ConnectSAPS4HANAParams(BaseModel):
    label: str = Field("", description="Friendly tenant label, e.g. 'Acme Production'.")
    deployment_mode: str = Field("cloud", description="Deployment: 'cloud' (S/4HANA Cloud OAuth2) or 'on_premise' (Gateway Basic Auth).")
    base_url: str = Field(..., description="HTTPS base URL of the OData/Gateway endpoint, e.g. https://my-tenant.s4hana.cloud.sap.")
    token_url: str = Field("", description="OAuth2 token endpoint URL (Cloud mode).")
    client_id: str = Field("", description="OAuth2 client ID from the Communication Arrangement (Cloud mode).")
    client_secret: str = Field("", description="OAuth2 client secret from the Communication Arrangement (Cloud mode).")
    username: str = Field("", description="Gateway service username (On-premise mode).")
    password: str = Field("", description="Gateway service password (On-premise mode).")

    @field_validator("base_url", "token_url")
    @classmethod
    def strip_urls(cls, value: str) -> str:
        return value.strip()


class DisconnectSAPS4HANAParams(ConnectionRefParams):
    connection_id: str = Field(..., description="Saved SAP S/4HANA connection ID to remove from Imperal.")


class ListBusinessPartnersParams(ConnectionRefParams):
    query: str = Field("", description="Optional name search filter.")
    top: int = Field(50, ge=1, le=200, description="Maximum records to return (1-200).")


class GetBusinessPartnerParams(ConnectionRefParams):
    business_partner_id: str = Field(..., description="SAP Business Partner number.")


class ListSalesOrdersParams(ConnectionRefParams):
    customer: str = Field("", description="Optional Sold-to Party (customer) Business Partner filter.")
    top: int = Field(50, ge=1, le=200)


class GetSalesOrderParams(ConnectionRefParams):
    sales_order_id: str = Field(..., description="SAP Sales Order number.")


class SalesOrderItem(BaseModel):
    material: str = Field(..., description="Material number.")
    quantity: str = Field(..., description="Order quantity.")


class CreateSalesOrderParams(ConnectionRefParams):
    sold_to_party: str = Field(..., description="Customer/Sold-to Party Business Partner number.")
    sales_organization: str = Field(..., description="Sales Organization code.")
    distribution_channel: str = Field(..., description="Distribution Channel code.")
    division: str = Field(..., description="Division code.")
    items: list[SalesOrderItem] = Field(..., min_length=1, max_length=100, description="Line items.")


class ListPurchaseOrdersParams(ConnectionRefParams):
    supplier: str = Field("", description="Optional supplier Business Partner filter.")
    top: int = Field(50, ge=1, le=200)


class GetPurchaseOrderParams(ConnectionRefParams):
    purchase_order_id: str = Field(..., description="SAP Purchase Order number.")


class PurchaseOrderItem(BaseModel):
    material: str = Field(..., description="Material number.")
    quantity: str = Field(..., description="Order quantity.")
    plant: str = Field(..., description="Plant code.")


class CreatePurchaseOrderParams(ConnectionRefParams):
    supplier: str = Field(..., description="Supplier Business Partner number.")
    company_code: str = Field(..., description="Company Code.")
    purchasing_organization: str = Field(..., description="Purchasing Organization code.")
    purchasing_group: str = Field(..., description="Purchasing Group code.")
    items: list[PurchaseOrderItem] = Field(..., min_length=1, max_length=100, description="Line items.")


class ReleasePurchaseOrderParams(ConnectionRefParams):
    purchase_order_id: str = Field(..., description="SAP Purchase Order number to release.")


class ListMaterialsParams(ConnectionRefParams):
    query: str = Field("", description="Optional material name search filter.")
    top: int = Field(50, ge=1, le=200)


class GetMaterialStockParams(ConnectionRefParams):
    material: str = Field(..., description="Material number.")
    plant: str = Field("", description="Optional Plant filter.")


class ListJournalEntriesParams(ConnectionRefParams):
    company_code: str = Field("", description="Optional Company Code filter.")
    top: int = Field(50, ge=1, le=200)


class GetJournalEntryParams(ConnectionRefParams):
    accounting_document: str = Field(..., description="Accounting Document number.")
    company_code: str = Field(..., description="Company Code.")
    fiscal_year: str = Field(..., description="Fiscal Year.")


class AuditAccessParams(ConnectionRefParams):
    pass


# -- SDL result entities ----------------------------------------------------

class SAPConnection(sdl.Entity):
    id: str = ""
    title: str = ""
    label: str = ""
    deployment_mode: str = ""
    base_url: str = ""
    connected: bool = False
    detail: str = ""


class ConnectionList(sdl.Entity):
    id: str = ""
    title: str = ""
    connections: list[SAPConnection] = Field(default_factory=list)


class DeleteResult(sdl.Entity):
    title: str = ""
    deleted: bool = False
    id: str = ""


class SAPRecord(sdl.Entity):
    id: str = ""
    title: str = ""
    fields: dict = Field(default_factory=dict)


class SAPRecordList(sdl.Entity):
    id: str = ""
    title: str = ""
    items: list[SAPRecord] = Field(default_factory=list)
    total: int = 0


class ActionOutcome(sdl.Entity):
    id: str = ""
    title: str = ""
    success: bool = False
    detail: str = ""
    fields: dict = Field(default_factory=dict)


class Capability(sdl.Entity):
    id: str = ""
    title: str = ""
    resource: str = ""
    available: bool = False
    detail: str = ""


class AccessAudit(sdl.Entity):
    id: str = ""
    title: str = ""
    connection_id: str = ""
    checks: list[Capability] = Field(default_factory=list)
    available_count: int = 0
    unavailable_count: int = 0
