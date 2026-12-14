"""Small async client for the Dawarich REST API."""

from __future__ import annotations

import asyncio
from datetime import datetime
import logging
from typing import Any

from aiohttp import ClientError, ClientResponseError, ClientSession, ClientTimeout

_LOGGER = logging.getLogger(__name__)

TIMEOUT = ClientTimeout(total=30)


class DawarichError(Exception):
    """Base error."""


class DawarichAuthError(DawarichError):
    """Invalid API key."""


class DawarichConnectionError(DawarichError):
    """Server not reachable."""


class DawarichNotSupported(DawarichError):
    """Endpoint not available on this server version."""


class DawarichRateLimited(DawarichError):
    """Server answered 429."""

    def __init__(self, retry_after: float | None) -> None:
        super().__init__(f"rate limited (retry after {retry_after}s)")
        self.retry_after = retry_after


def _iso(value: datetime) -> str:
    return value.isoformat()


class DawarichClient:
    """Dawarich API client.

    The API key is sent both as query parameter and as bearer token, because
    some endpoints (visits, users) only accept the Authorization header.
    """

    def __init__(self, session: ClientSession, url: str, api_key: str, verify_ssl: bool = True) -> None:
        self._session = session
        self._base = url.rstrip("/")
        self._key = api_key
        self._ssl = None if verify_ssl else False
        self.server_version: str | None = None

    async def _request(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        auth: bool = True,
    ) -> Any:
        query = dict(params or {})
        headers = {"Accept": "application/json"}
        if auth:
            query["api_key"] = self._key
            headers["Authorization"] = f"Bearer {self._key}"
        try:
            async with self._session.request(
                method,
                f"{self._base}{path}",
                params=query,
                json=json,
                headers=headers,
                ssl=self._ssl,
                timeout=TIMEOUT,
            ) as resp:
                version = resp.headers.get("X-Dawarich-Version")
                if version:
                    self.server_version = version
                if resp.status in (401, 403):
                    raise DawarichAuthError(f"{path}: {resp.status}")
                if resp.status == 404:
                    raise DawarichNotSupported(path)
                if resp.status == 429:
                    try:
                        retry = float(resp.headers.get("Retry-After", "60"))
                    except ValueError:
                        retry = 60.0
                    raise DawarichRateLimited(retry)
                if resp.status == 204:
                    return None
                resp.raise_for_status()
                if "json" not in resp.headers.get("Content-Type", ""):
                    return await resp.text()
                return await resp.json()
        except (DawarichAuthError, DawarichNotSupported, DawarichRateLimited):
            raise
        except ClientResponseError as err:
            raise DawarichError(f"{path}: {err.status}") from err
        except (ClientError, asyncio.TimeoutError) as err:
            raise DawarichConnectionError(f"{path}: {err}") from err

    async def health(self) -> Any:
        """GET /api/v1/health (no auth)."""
        return await self._request("GET", "/api/v1/health", auth=False)

    async def me(self) -> dict[str, Any]:
        """GET /api/v1/users/me."""
        return await self._request("GET", "/api/v1/users/me")

    async def stats(self) -> dict[str, Any]:
        """GET /api/v1/stats."""
        return await self._request("GET", "/api/v1/stats")

    async def latest_point(self, since: datetime, until: datetime) -> dict[str, Any] | None:
        """Newest point in a window (GET /api/v1/points, order desc)."""
        data = await self._request(
            "GET",
            "/api/v1/points",
            params={"start_at": _iso(since), "end_at": _iso(until), "order": "desc", "per_page": 1, "page": 1},
        )
        if isinstance(data, list):
            return data[0] if data else None
        if isinstance(data, dict):
            items = data.get("points") or data.get("data") or []
            return items[0] if items else None
        return None

    async def visits(self, start: datetime, end: datetime) -> Any:
        """GET /api/v1/visits for a period."""
        return await self._request("GET", "/api/v1/visits", params={"start_at": _iso(start), "end_at": _iso(end)})

    async def update_visit(self, visit_id: int, **fields: Any) -> Any:
        """PATCH /api/v1/visits/{id}."""
        return await self._request("PATCH", f"/api/v1/visits/{visit_id}", json={"visit": fields})

    async def tracks(self, start: datetime, end: datetime, per_page: int = 100) -> Any:
        """GET /api/v1/tracks (GeoJSON FeatureCollection)."""
        return await self._request(
            "GET",
            "/api/v1/tracks",
            params={"start_at": _iso(start), "end_at": _iso(end), "per_page": per_page, "page": 1},
        )

    async def flights(self, start: datetime, end: datetime) -> Any:
        """GET /api/v1/flights (GeoJSON FeatureCollection of AirTrail flights synced into Dawarich)."""
        return await self._request("GET", "/api/v1/flights", params={"start_at": _iso(start), "end_at": _iso(end)})

    async def residency(self, year: int) -> dict[str, Any]:
        """GET /api/v1/residency."""
        return await self._request("GET", "/api/v1/residency", params={"year": year})

    async def places(self, filter_: str = "all") -> Any:
        """GET /api/v1/places (filter: all, manual, confirmed, tagged)."""
        return await self._request("GET", "/api/v1/places", params={"filter": filter_})

    async def create_place(self, name: str, latitude: float, longitude: float) -> Any:
        """POST /api/v1/places."""
        return await self._request(
            "POST", "/api/v1/places", json={"name": name, "latitude": latitude, "longitude": longitude, "source": "manual"}
        )

    async def digest(self, year: int) -> dict[str, Any]:
        """GET /api/v1/digests/{year}."""
        return await self._request("GET", f"/api/v1/digests/{year}", params={"distance_unit": "km"})

    async def family_locations(self) -> Any:
        """GET /api/v1/families/locations (members that share their location)."""
        return await self._request("GET", "/api/v1/families/locations")

    async def photos(self, start: datetime, end: datetime) -> Any:
        """GET /api/v1/photos (needs Immich or Photoprism in Dawarich)."""
        return await self._request(
            "GET", "/api/v1/photos", params={"start_date": _iso(start), "end_date": _iso(end)}
        )

    async def photo_thumbnail(self, photo_id: str, source: str) -> bytes:
        """GET /api/v1/photos/{id}/thumbnail as JPEG bytes."""
        try:
            async with self._session.get(
                f"{self._base}/api/v1/photos/{photo_id}/thumbnail",
                params={"api_key": self._key, "source": source},
                headers={"Authorization": f"Bearer {self._key}"},
                ssl=self._ssl,
                timeout=TIMEOUT,
            ) as resp:
                if resp.status in (401, 403):
                    raise DawarichAuthError("thumbnail")
                resp.raise_for_status()
                if "image" not in resp.headers.get("Content-Type", ""):
                    raise DawarichError("thumbnail: no image")
                return await resp.read()
        except (DawarichError,):
            raise
        except (ClientError, asyncio.TimeoutError) as err:
            raise DawarichConnectionError(f"thumbnail: {err}") from err

    async def create_note(
        self, title: str, body: str | None, latitude: float | None, longitude: float | None, noted_at: datetime
    ) -> Any:
        """POST /api/v1/notes."""
        note: dict[str, Any] = {"title": title, "body": body or "", "noted_at": _iso(noted_at)}
        if latitude is not None and longitude is not None:
            note.update({"latitude": latitude, "longitude": longitude})
        return await self._request("POST", "/api/v1/notes", json={"note": note})

    async def send_points(self, features: list[dict[str, Any]]) -> Any:
        """POST /api/v1/points with GeoJSON features (Overland format)."""
        return await self._request("POST", "/api/v1/points", json={"locations": features})

    async def insights(self, year: int) -> dict[str, Any]:
        """GET /api/v1/insights."""
        return await self._request("GET", "/api/v1/insights", params={"year": year, "distance_unit": "km"})

    async def points_window(self, start: datetime, end: datetime, per_page: int = 2000, page: int = 1) -> Any:
        """GET /api/v1/points for a window (newest first)."""
        return await self._request(
            "GET",
            "/api/v1/points",
            params={"start_at": _iso(start), "end_at": _iso(end), "order": "desc", "per_page": per_page, "page": page},
        )

    async def areas(self) -> Any:
        """GET /api/v1/areas."""
        return await self._request("GET", "/api/v1/areas")

    async def create_area(self, name: str, latitude: float, longitude: float, radius: float) -> Any:
        """POST /api/v1/areas."""
        return await self._request(
            "POST",
            "/api/v1/areas",
            json={"area": {"name": name, "latitude": latitude, "longitude": longitude, "radius": round(radius)}},
        )
