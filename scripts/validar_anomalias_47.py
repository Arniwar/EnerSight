"""Compare the read-only v2 anomaly center with QA 3.7 and the frozen 3.6 analysis."""

import asyncio
import os
import secrets
from pathlib import Path

import httpx
import pandas as pd

from enersight.api.app import app
from enersight.comu.config import config_lectura

ROOT = Path(__file__).resolve().parents[1]


async def validate():
    key = secrets.token_hex()
    os.environ["ENERSIGHT_API_KEY"] = key
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://qa",
                                 headers={"X-API-Key": key}, timeout=60) as client:
        catalog = (await client.get("/v2/sources")).raise_for_status().json()
        assert len(catalog["sources"]) == 3
        for source in catalog["sources"]:
            name = source["source"]
            db = config_lectura(name).ruta("sqlite")
            snapshot = db.read_bytes()
            path = "/v2/sources/" + name
            params = {"run_id": source["run_id"]}
            response = await client.get(path + "/alerts", params=params | {"limit": 5000, "review": True})
            original = response.raise_for_status().json()
            assert original["next_cursor"] is None
            episodes = original["items"]
            simulation = await client.post(path + "/alert-simulations", params=params, json=original["thresholds"])
            simulated = simulation.raise_for_status().json()["items"]

            def signatures(rows):
                return sorted((e["building_id"], e["start"], e["end"], e["severity"], e["direction"],
                               e["hours"], round(e["delta_kwh"], 5)) for e in rows)

            assert signatures(episodes) == signatures(simulated)
            if name == "helsinki":
                reference = pd.read_csv(ROOT / "reports/fase3/bloque36/episodios.csv")
                expected = {(r.building_id, pd.Timestamp(r.inici).isoformat()): r for r in reference.itertuples()}
                assert len(expected) == len(episodes) == 912
                for item in episodes:
                    row = expected[item["building_id"], item["start"]]
                    assert row.sensible == item["sensitive"] and row.coincidencias == item["coincident"]
                sample = await client.get(path + "/buildings/ED-005/explanations",
                                          params=params | {"episode_id": 64})
                data = sample.raise_for_status().json()
                assert data["peak_time"] == "2026-02-16T09:00:00"
                for block in (data["peak"], data["episode"]):
                    reproduced = block["base"] + block["adjustment"] + sum(
                        c["kwh"] for c in block["contributions"])
                    assert abs(reproduced - block["forecast"]) < 0.002
                strict = await client.post(path + "/alert-simulations", params=params,
                                           json=original["thresholds"] | {"attention": 3.25})
                result = strict.raise_for_status().json()["items"]
                assert len(result) == 764 and sum(e["severity"] == "critical" for e in result) == 221
            assert snapshot == db.read_bytes()
            print(name, len(episodes), "episodes matched, SQLite unchanged")


if __name__ == "__main__":
    asyncio.run(validate())
