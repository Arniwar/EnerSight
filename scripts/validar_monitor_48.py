"""Check v2 against the 3.7 QA reports and the drift status used in v1."""

import asyncio
import os
import secrets

import httpx
import pandas as pd

from enersight.api.app import app
from enersight.comu.config import config_lectura
from enersight.models.deriva import estat_deriva


async def validate():
    key = secrets.token_hex()
    os.environ["ENERSIGHT_API_KEY"] = key
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://qa",
                                 headers={"X-API-Key": key}) as client:
        sources = (await client.get("/v2/sources")).raise_for_status().json()["sources"]
        assert len(sources) == 3
        for source in sources:
            name = source["source"]
            cfg = config_lectura(name)
            folder = cfg.ruta("informes")

            async def get(endpoint, **filters):
                response = await client.get(f"/v2/sources/{name}/{endpoint}",
                                            params={"run_id": source["run_id"], **filters})
                assert key not in response.text and "id_original" not in response.text
                return response.raise_for_status().json()

            result = await get("models", building_id="ED-005")
            reference = pd.read_csv(folder / "resum_prova.csv").set_index("model")
            for row in result["scores"]:
                if row["split"] == "test":
                    baseline = reference.loc[row["model"]]
                    assert len(row["buildings"]) == baseline.edificis
                    assert abs(row["median"]["cv_rmse"] - baseline.cv_rmse_mediana) < .006
                    assert abs(row["median"]["wape"] - baseline.wape_mediana) < .006
            if name == "helsinki":
                assert abs(sum(w["percent"] for w in result["weights"]) - 100) < .001
            else:
                assert not result["weights"]
            quality = await get("quality")
            assert all(row["consistent"] for row in quality["buildings"])
            assert len(quality["checks"]) == 25
            assert (await get("runs"))["status"] == "complete"
            pred = pd.read_parquet(cfg.ruta("dades_processades") / "predictions.parquet")
            metrics = pd.read_csv(folder / "metriques_per_edifici.csv")
            for model in reference.index:
                state = estat_deriva(pred, metrics, model, cfg["deriva"]).set_index("building_id")
                observed = (await get("drift", model=model))["buildings"]
                assert len(state) == len(observed)
                for building in observed:
                    original = state.loc[building["id"]]
                    if pd.isna(original.wape_mobil_actual):
                        assert building["review"] is None and building["current"] is None
                    else:
                        assert abs(building["current"] - original.wape_mobil_actual) < .0001
                        assert building["review"] == original.cal_reentrenar
            print(name, len(reference), "models, metrics, drift and quality verified")


if __name__ == "__main__":
    asyncio.run(validate())
