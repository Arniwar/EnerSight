"""Variables del perfil de Helsinki, calculadas antes de eliminar las horas no válidas."""
import pandas as pd

# Decisiones del Ayuntamiento de Helsinki, cursos 2023/24 a 2026/27.
# Calendario general de enseñanza básica, aproximación para el uso Education.
RECESOS = (
    ("2023-12-23", "2024-01-07"), ("2024-02-19", "2024-02-23"),
    ("2024-06-02", "2024-08-07"), ("2024-10-14", "2024-10-18"),
    ("2024-12-21", "2025-01-06"), ("2025-02-17", "2025-02-21"),
    ("2025-06-01", "2025-08-06"), ("2025-10-13", "2025-10-17"),
    ("2025-12-22", "2026-01-06"), ("2026-02-16", "2026-02-20"),
    ("2026-05-31", "2026-08-11"), ("2026-10-12", "2026-10-16"),
    ("2026-12-21", "2027-01-06"),
)


def candidatas(df):
    """Un edificio, rejilla horaria completa y consumos dudosos ya en NaN."""
    df = df.sort_values("timestamp").copy()
    ts = df.timestamp
    if df.empty or df.building_id.nunique() != 1 or df.us_principal.nunique() != 1:
        raise ValueError("Se requiere un edificio con un único uso")
    if not pd.DatetimeIndex(ts).equals(pd.date_range(ts.min(), ts.max(), freq="h")):
        raise ValueError("Rejilla horaria incompleta o duplicada")
    if not ts.dt.year.between(2024, 2026).all():
        raise ValueError("Ampliar el calendario de Helsinki antes de usar otros años")
    escuela = df.us_principal.iloc[0] == "Education"
    dias = ts.dt.normalize()
    receso = pd.Series(False, index=df.index)
    if escuela:
        for inicio, fin in RECESOS:
            receso |= dias.between(inicio, fin)
    df["vacaciones"] = receso.astype(int)
    # Hipótesis de actividad, independiente del receso para aislar su contribución.
    apertura, cierre = (8, 16) if escuela else (8, 18)
    laboral = df.laborable.eq(1)
    df["actividad"] = (laboral & ts.dt.hour.between(apertura, cierre - 1)).astype(int)
    df["preapertura"] = (laboral & ts.dt.hour.between(apertura - 2, apertura - 1)).astype(int)
    s = df.consum_kwh
    df["lag7"] = s.shift(168)
    df["lag14"] = s.shift(336)
    # Última semana disponible frente a las tres anteriores. Exigir media ventana.
    df["tendencia"] = (df.lag7.rolling(168, min_periods=84).mean()
                       - df.lag14.rolling(504, min_periods=252).mean())
    return df
