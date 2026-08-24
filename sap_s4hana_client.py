"""Thin OAuth2 / Basic Auth OData v2/v4 client for SAP S/4HANA (Cloud or On-premise).

Tenant capability differs by deployment mode, license, and activated OData
services / Communication Arrangements. The client speaks generic OData and
never assumes an entity set exists before the tenant confirms it via metadata
or a real response.
"""
from __future__ import annotations

import time
from typing import Any
from urllib.parse import urljoin

import httpx


class SAPS4HANAError(RuntimeError):
    """A safe provider-facing error; never includes credentials."""

    def __init__(self, message: str, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable


def normalise_base_url(value: str) -> str:
    url = (value or "").strip().rstrip("/")
    if not url.startswith("https://"):
        raise SAPS4HANAError("Base URL must be an HTTPS host, e.g. https://my-tenant.s4hana.cloud.sap.")
    return url


def odata_values(body: Any) -> list[dict[str, Any]]:
    """Normalise OData v2/v4 list envelopes to a list of objects."""
    if isinstance(body, list):
        return [item for item in body if isinstance(item, dict)]
    if not isinstance(body, dict):
        return []
    data = body.get("d", body)
    if isinstance(data, dict):
        results = data.get("results", data.get("value", []))
        return results if isinstance(results, list) else []
    return data if isinstance(data, list) else []


class SAPS4HANAClient:
    """OData client supporting both S/4HANA Cloud (OAuth2 client credentials)
    and On-premise (Gateway Basic Auth, optional OAuth2)."""

    def __init__(
        self,
        deployment_mode: str,
        base_url: str,
        *,
        client_id: str | None = None,
        client_secret: str | None = None,
        token_url: str | None = None,
        username: str | None = None,
        password: str | None = None,
        timeout: float = 30.0,
    ):
        self.deployment_mode = deployment_mode
        self.base_url = normalise_base_url(base_url)
        self.client_id = client_id
        self.client_secret = client_secret
        self.token_url = token_url
        self.username = username
        self.password = password
        self.timeout = timeout
        self._token: str | None = None
        self._token_expiry: float = 0.0
        self._csrf_token: str | None = None

    async def _ensure_token(self, http: httpx.AsyncClient) -> None:
        if self.deployment_mode != "cloud":
            return
        if self._token and time.time() < self._token_expiry - 30:
            return
        if not (self.client_id and self.client_secret and self.token_url):
            raise SAPS4HANAError("Cloud mode requires client_id, client_secret and token_url.")
        resp = await http.post(
            self.token_url,
            data={"grant_type": "client_credentials"},
            auth=(self.client_id, self.client_secret),
        )
        if resp.status_code >= 400:
            raise SAPS4HANAError(f"OAuth token request failed ({resp.status_code}).", retryable=resp.status_code >= 500)
        payload = resp.json()
        self._token = payload.get("access_token")
        self._token_expiry = time.time() + float(payload.get("expires_in", 3600))
        if not self._token:
            raise SAPS4HANAError("OAuth token response did not contain access_token.")

    async def _auth_headers(self, http: httpx.AsyncClient) -> dict[str, str]:
        if self.deployment_mode == "cloud":
            await self._ensure_token(http)
            return {"Authorization": f"Bearer {self._token}"}
        return {}

    async def ping(self) -> bool:
        """Verify connectivity and credentials without assuming a specific service."""
        async with httpx.AsyncClient(timeout=self.timeout) as http:
            headers = await self._auth_headers(http)
            auth = None if self.deployment_mode == "cloud" else (self.username, self.password)
            resp = await http.get(
                urljoin(self.base_url + "/", "sap/opu/odata/sap/API_BUSINESS_PARTNER/$metadata"),
                headers=headers,
                auth=auth,
            )
            if resp.status_code in (401, 403):
                raise SAPS4HANAError("Authentication failed — check credentials and authorizations.")
            if resp.status_code >= 500:
                raise SAPS4HANAError("Tenant unreachable or under maintenance.", retryable=True)
            return True

    async def _request(
        self,
        method: str,
        service: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> Any:
        async with httpx.AsyncClient(timeout=self.timeout) as http:
            headers = await self._auth_headers(http)
            headers["Accept"] = "application/json"
            auth = None if self.deployment_mode == "cloud" else (self.username, self.password)
            url = urljoin(self.base_url + "/", f"sap/opu/odata/sap/{service}/{path.lstrip('/')}")

            if method in ("POST", "PATCH", "PUT", "DELETE") and not self._csrf_token:
                fetch = await http.get(
                    urljoin(self.base_url + "/", f"sap/opu/odata/sap/{service}/"),
                    headers={**headers, "X-CSRF-Token": "Fetch"},
                    auth=auth,
                )
                self._csrf_token = fetch.headers.get("x-csrf-token")

            if self._csrf_token:
                headers["X-CSRF-Token"] = self._csrf_token

            resp = await http.request(method, url, headers=headers, params=params, json=json_body, auth=auth)
            if resp.status_code == 404:
                raise SAPS4HANAError(f"OData service or entity not found: {service}/{path}. It may not be activated on this tenant.")
            if resp.status_code in (401, 403):
                raise SAPS4HANAError("Not authorized for this operation — check tenant authorizations (PFCG roles).")
            if resp.status_code == 429:
                raise SAPS4HANAError("Rate limited by tenant.", retryable=True)
            if resp.status_code >= 500:
                raise SAPS4HANAError("SAP tenant returned a server error.", retryable=True)
            if resp.status_code >= 400:
                raise SAPS4HANAError(f"SAP tenant rejected the request ({resp.status_code}): {resp.text[:300]}")
            if resp.status_code == 204 or not resp.content:
                return {}
            return resp.json()

    # -- Business Partner --------------------------------------------------
    async def list_business_partners(self, query: str = "", top: int = 50) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"$top": top, "$format": "json"}
        if query:
            params["$filter"] = f"substringof('{query}',BusinessPartnerFullName)"
        body = await self._request("GET", "API_BUSINESS_PARTNER", "A_BusinessPartner", params=params)
        return odata_values(body)

    async def get_business_partner(self, business_partner_id: str) -> dict[str, Any]:
        body = await self._request("GET", "API_BUSINESS_PARTNER", f"A_BusinessPartner('{business_partner_id}')", params={"$format": "json"})
        return body.get("d", body)

    async def create_business_partner(self, payload: dict[str, Any]) -> dict[str, Any]:
        body = await self._request("POST", "API_BUSINESS_PARTNER", "A_BusinessPartner", json_body=payload)
        return body.get("d", body)

    # -- Sales Order ---------------------------------------------------------
    async def list_sales_orders(self, query: str = "", top: int = 50) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"$top": top, "$format": "json"}
        if query:
            params["$filter"] = f"substringof('{query}',SoldToParty)"
        body = await self._request("GET", "API_SALES_ORDER_SRV", "A_SalesOrder", params=params)
        return odata_values(body)

    async def get_sales_order(self, sales_order_id: str) -> dict[str, Any]:
        body = await self._request("GET", "API_SALES_ORDER_SRV", f"A_SalesOrder('{sales_order_id}')", params={"$format": "json"})
        return body.get("d", body)

    async def create_sales_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        body = await self._request("POST", "API_SALES_ORDER_SRV", "A_SalesOrder", json_body=payload)
        return body.get("d", body)

    # -- Purchase Order --------------------------------------------------
    async def list_purchase_orders(self, query: str = "", top: int = 50) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"$top": top, "$format": "json"}
        if query:
            params["$filter"] = f"substringof('{query}',Supplier)"
        body = await self._request("GET", "API_PURCHASEORDER_PROCESS_SRV", "A_PurchaseOrder", params=params)
        return odata_values(body)

    async def get_purchase_order(self, purchase_order_id: str) -> dict[str, Any]:
        body = await self._request("GET", "API_PURCHASEORDER_PROCESS_SRV", f"A_PurchaseOrder('{purchase_order_id}')", params={"$format": "json"})
        return body.get("d", body)

    async def create_purchase_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        body = await self._request("POST", "API_PURCHASEORDER_PROCESS_SRV", "A_PurchaseOrder", json_body=payload)
        return body.get("d", body)

    async def approve_purchase_order(self, purchase_order_id: str) -> dict[str, Any]:
        body = await self._request(
            "PATCH",
            "API_PURCHASEORDER_PROCESS_SRV",
            f"A_PurchaseOrder('{purchase_order_id}')",
            json_body={"ReleaseIndicator": "R"},
        )
        return body.get("d", body)

    # -- Material / Stock --------------------------------------------------
    async def list_materials(self, query: str = "", top: int = 50) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"$top": top, "$format": "json"}
        if query:
            params["$filter"] = f"substringof('{query}',MaterialName)"
        body = await self._request("GET", "API_MATERIAL_STOCK_SRV", "A_MatlStkInAcctMod", params=params)
        return odata_values(body)

    async def get_material_stock(self, material: str, plant: str = "") -> list[dict[str, Any]]:
        params: dict[str, Any] = {"$format": "json", "$filter": f"Material eq '{material}'"}
        if plant:
            params["$filter"] += f" and Plant eq '{plant}'"
        body = await self._request("GET", "API_MATERIAL_STOCK_SRV", "A_MatlStkInAcctMod", params=params)
        return odata_values(body)

    # -- Financials --------------------------------------------------------
    async def list_journal_entries(self, company_code: str = "", top: int = 50) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"$top": top, "$format": "json"}
        if company_code:
            params["$filter"] = f"CompanyCode eq '{company_code}'"
        body = await self._request("GET", "API_OPLACCTGDOCITEMCUBE_SRV", "A_OperationalAcctgDocItemCube", params=params)
        return odata_values(body)

    async def get_journal_entry(self, accounting_document: str, company_code: str, fiscal_year: str) -> dict[str, Any]:
        key = f"AccountingDocument='{accounting_document}',CompanyCode='{company_code}',FiscalYear='{fiscal_year}'"
        body = await self._request("GET", "API_OPLACCTGDOCITEMCUBE_SRV", f"A_OperationalAcctgDocItemCube({key})", params={"$format": "json"})
        return body.get("d", body)
