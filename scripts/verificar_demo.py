"""Ejecuta la demo aislada y comprueba los episodios inyectados por generar_demo."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


def verificar(run: Path) -> None:
    informes = run / "data/informes"
    resum = json.loads((run / "logs/darrera_execucio.json").read_text(encoding="utf-8"))
    etapes = {e["etapa"]: e for e in resum["etapes"]}
    if etapes["ingesta"]["files"] != 105264 or etapes["ingesta"]["edificis"] != 6:
        raise ValueError("Muestra de demo incompleta")
    models = pd.read_csv(informes / "resum_prova.csv").set_index("model")
    if set(models.index) != {"baseline", "ridge", "random_forest", "xgboost", "prophet"} or not models.edificis.eq(6).all():
        raise ValueError("Falta algún modelo o edificio en la evaluación")

    episodis = [
        ("2017-10-17 20:00:00", "2017-10-18 05:00:00", "exces"),
        ("2017-11-20 09:00:00", "2017-11-20 16:00:00", "defecte"),
    ]
    esperats = sorted((f"ED-{i:03}", inici, fi, signe, "critica")
                      for i in range(1, 7) for inici, fi, signe in episodis)
    alertes = pd.read_csv(informes / "alertes.csv")
    camps = ["building_id", "inici", "fi", "signe", "gravetat"]
    obtinguts = sorted(alertes[camps].itertuples(index=False, name=None))
    if obtinguts != esperats:
        raise ValueError(f"Alertas distintas de las inyectadas: {obtinguts}")
    print("Demo verificada: 6 edificios, 5 modelos y 12 episodios críticos.")


def main() -> None:
    informes = ROOT / "reports/demo"
    informes.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="enersight-") as carpeta:
        run = Path(carpeta)
        config = shutil.copy(ROOT / "config.yaml", run)
        try:
            subprocess.run(
                [sys.executable, "-m", "enersight.pipeline", "--config", config, "--mode", "demo"],
                cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / "src"), "MPLBACKEND": "Agg",
                               "PYTHONUTF8": "1"}, check=True,
            )
            verificar(run)
        finally:
            for path in [run / "logs/darrera_execucio.json", run / "data/informes/resum_prova.csv",
                         run / "data/informes/alertes.csv"]:
                if path.exists():
                    shutil.copy(path, informes)


if __name__ == "__main__":
    main()
