"""The API client against a small local web server."""

from datetime import timedelta
import traceback

from aiohttp import ClientSession, web
from aiohttp.test_utils import TestServer
import pytest

from homeassistant.util import dt as dt_util

from custom_components.dawarich_companion import api


@pytest.fixture
async def server(socket_enabled):
    calls: list = []

    async def tracks(request):
        page, size = int(request.query["page"]), int(request.query["per_page"])
        calls.append(("tracks", page, size))
        rows = [{"properties": {"id": i}} for i in range(1100)]
        return web.json_response({"type": "FeatureCollection", "features": rows[(page - 1) * size : page * size]})

    async def points(request):
        page, size = int(request.query["page"]), int(request.query["per_page"])
        calls.append(("points", page, request.query.get("slim")))
        return web.json_response([{"timestamp": i} for i in range(12000)][(page - 1) * size : page * size])

    async def create(request):
        raise web.HTTPMovedPermanently("/api/v1/health")

    async def html(request):
        return web.Response(text="<html></html>", content_type="text/html")

    async def forbidden(request):
        return web.json_response({"error": "pro_plan_required"}, status=403)

    async def health(request):
        return web.json_response({"status": "ok"}, headers={"X-Dawarich-Version": "1.26.1"})

    async def broken(request):
        assert request.query["api_key"] == "topsecret"
        return web.Response(status=int(request.query.get("source", 500)))

    app = web.Application()
    app.router.add_get("/api/v1/photos/{id}/thumbnail", broken)
    app.router.add_get("/api/v1/places", broken)
    app.router.add_get("/api/v1/tracks", tracks)
    app.router.add_get("/api/v1/points", points)
    app.router.add_post("/api/v1/points", create)
    app.router.add_get("/api/v1/stats", html)
    app.router.add_get("/api/v1/residency", forbidden)
    app.router.add_get("/api/v1/health", health)
    srv = TestServer(app)
    await srv.start_server()
    async with ClientSession() as session:
        yield api.DawarichClient(session, str(srv.make_url("/")), "topsecret"), calls
    await srv.close()


async def test_client(server) -> None:
    client, calls = server
    now = dt_util.utcnow()
    assert len((await client.tracks(now - timedelta(days=30), now))["features"]) == 1100
    assert [c[1] for c in calls] == [1, 2, 3]
    assert len((await client.tracks(now, now, per_page=2))["features"]) == 2
    assert len(await client.all_points(now - timedelta(days=1), now)) == 12000
    assert calls[-1] == ("points", 2, "true")
    with pytest.raises(api.DawarichUnexpectedResponse):
        await client.stats()
    with pytest.raises(api.DawarichForbidden):
        await client.residency(2026)
    with pytest.raises(api.DawarichError, match="redirected"):
        await client.send_points([{}])
    await client.health()
    assert client.server_version == "1.26.1"


async def test_no_key_in_errors(server) -> None:
    client, _ = server
    for call in (client.photo_thumbnail("1", "404"), client.photo_thumbnail("1", "500"), client.places()):
        with pytest.raises(api.DawarichError) as err:
            await call
        # message and complete traceback, as the log would show them
        assert "topsecret" not in "".join(traceback.format_exception(err.value))
        assert str(err.value).endswith(("404", "500"))
