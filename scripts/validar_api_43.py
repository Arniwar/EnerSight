"""Validate v2 against the frozen 3.7 QA results using one HTTP session."""

import asyncio
import os
import secrets

import httpx

from enersight.api.app import app


async def validate():
    key = secrets.token_hex()
    os.environ["ENERSIGHT_API_KEY"] = key
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                 base_url="http://qa", headers={"X-API-Key": key}) as client:
        async def get(url, **params):
            result = await client.get("/v2/sources" + ("/" + url if url else ""), params=params)
            result.raise_for_status()
            assert key not in result.text and "id_original" not in result.text
            return result.json()

        catalog = await get("")
        runs = {s["source"]: s["run_id"] for s in catalog["sources"]}
        assert len(set(runs.values())) == 3
        for source, count, hours, alerts, n in [
            ("helsinki", 40, 284392, 912, 7417), ("bdg2", 30, 64072, 256, 2208),
            ("demo", 6, 13248, 12, 2208),
        ]:
            run = runs[source]
            inventory = await get(source + "/buildings", run_id=run)
            assert len(inventory["items"]) == count
            summary = await get(source + "/overview", run_id=run)
            assert summary["hours"] == hours and summary["alerts"] == alerts
            for path, size, field, params in [
                ("/alerts", alerts, "id", {}),
                ("/buildings/ED-001/series", n, "timestamp", {"resolution": "hour"}),
            ]:
                values = []
                while True:
                    data = await get(source + path, run_id=run, limit=2000, **params)
                    assert data["source"] == source and data["run_id"] == run
                    values.extend(row[field] for row in data["items"])
                    if not data["next_cursor"]:
                        break
                    params["cursor"] = data["next_cursor"]
                assert len(set(values)) == size == len(values)
                if field == "timestamp":
                    assert values == sorted(values)
            print(source, count, hours, alerts, n, values[-1])
        incident = await get("helsinki/alerts", building_id="ED-005", start="2026-02-16",
                             end="2026-02-16", direction="excess")
        assert round(incident["items"][0]["delta_kwh"], 2) == 82.05
        critical = await get("helsinki/alerts", severity="critical")
        assert critical["total"] == 212


if __name__ == "__main__":
    asyncio.run(validate())
