from typing import Any

import httpx

from event_babana.config import db_base


class DbClient:
    def __init__(self) -> None:
        self._client = httpx.AsyncClient(base_url=db_base(), timeout=30.0)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _req(self, method: str, path: str, **kwargs: Any) -> Any:
        resp = await self._client.request(method, path, **kwargs)
        if resp.status_code >= 400:
            detail = resp.text
            try:
                detail = resp.json().get("detail", detail)
            except Exception:
                pass
            raise httpx.HTTPStatusError(
                f"{resp.status_code}: {detail}",
                request=resp.request,
                response=resp,
            )
        if resp.status_code == 204 or not resp.content:
            return None
        return resp.json()

    async def create_event(self, body: dict[str, Any]) -> dict[str, Any]:
        return await self._req("POST", "/events", json=body)

    async def get_event(self, event_id: str) -> dict[str, Any]:
        return await self._req("GET", f"/events/{event_id}")

    async def list_events(self, **params: Any) -> list[dict[str, Any]]:
        return await self._req("GET", "/events", params={k: v for k, v in params.items() if v is not None})

    async def patch_event(self, event_id: str, body: dict[str, Any]) -> dict[str, Any]:
        return await self._req("PATCH", f"/events/{event_id}", json=body)

    async def reserve(self, event_id: str, quantity: int) -> dict[str, Any]:
        return await self._req("POST", f"/events/{event_id}/reserve", json={"quantity": quantity})

    async def release(self, event_id: str, quantity: int) -> dict[str, Any]:
        return await self._req("POST", f"/events/{event_id}/release", json={"quantity": quantity})

    async def create_secret(self, event_id: str, master_key: str) -> dict[str, Any]:
        return await self._req(
            "POST", "/event_secrets", json={"event_id": event_id, "master_key": master_key}
        )

    async def get_secret_by_event(self, event_id: str) -> dict[str, Any]:
        return await self._req("GET", f"/event_secrets/by-event/{event_id}")

    async def get_secret(self, secret_id: str) -> dict[str, Any]:
        return await self._req("GET", f"/event_secrets/{secret_id}")

    async def create_tickets(self, bodies: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return await self._req("POST", "/tickets/bulk", json=bodies)

    async def get_ticket(self, ticket_id: str) -> dict[str, Any]:
        return await self._req("GET", f"/tickets/{ticket_id}")

    async def list_tickets(self, **params: Any) -> list[dict[str, Any]]:
        return await self._req("GET", "/tickets", params={k: v for k, v in params.items() if v is not None})

    async def patch_ticket(self, ticket_id: str, body: dict[str, Any]) -> dict[str, Any]:
        return await self._req("PATCH", f"/tickets/{ticket_id}", json=body)

    async def check_in(self, ticket_id: str) -> dict[str, Any]:
        return await self._req("POST", f"/tickets/{ticket_id}/check-in", json={})

    async def create_snapshots(self, bodies: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return await self._req("POST", "/code_snapshots/bulk", json=bodies)

    async def list_snapshots(self, **params: Any) -> list[dict[str, Any]]:
        return await self._req(
            "GET", "/code_snapshots", params={k: v for k, v in params.items() if v is not None}
        )

    async def create_payment(self, body: dict[str, Any]) -> dict[str, Any]:
        return await self._req("POST", "/payments", json=body)

    async def get_payment(self, payment_id: str) -> dict[str, Any]:
        return await self._req("GET", f"/payments/{payment_id}")

    async def get_payment_by_m(self, m_payment_id: str) -> dict[str, Any]:
        return await self._req("GET", f"/payments/by-m-payment-id/{m_payment_id}")

    async def patch_payment(self, payment_id: str, body: dict[str, Any]) -> dict[str, Any]:
        return await self._req("PATCH", f"/payments/{payment_id}", json=body)

    async def stats(self, event_id: str) -> dict[str, Any]:
        return await self._req("GET", f"/stats/events/{event_id}")

    async def get_org(self, org_id: str) -> dict[str, Any]:
        return await self._req("GET", f"/orgs/{org_id}")
