"""Informe local, sin dependencias de red. Ejecutar después de experimentos_32.py."""
from pathlib import Path

import numpy as np
import pandas as pd

RUTA = Path("reports/fase3/bloque32")


def preparar(ruta):
    df = pd.concat([pd.read_csv(ruta / f"detalle_{y}.csv") for y in (2025, 2026)], ignore_index=True)
    claves = ["inicio", "tramo", "edificio", "semilla"]
    grupos = df.groupby(claves)
    if set(df.variante) != {"base", "sin_media", "vacaciones", "actividad", "retardos", "conjunto"}:
        raise ValueError("Variantes inesperadas")
    if not (grupos.variante.nunique().eq(6) & grupos.size().eq(6) & grupos.n.nunique().eq(1)).all():
        raise ValueError("Comparación sin emparejar")
    if df.isna().any().any() or not np.isfinite(df[["cv", "wape", "delta_cv", "delta_wape"]]).all().all():
        raise ValueError("Resultados incompletos")
    edificios = df[["edificio", "uso"]].drop_duplicates()
    if edificios.uso.value_counts().to_dict() != {"Education": 36, "Office": 4} or edificios.edificio.nunique() != 40:
        raise ValueError("Se esperaba la selección de 40 edificios de Helsinki")
    esperado = {
        (fecha, tramo, edificio, semilla)
        for fecha in ("2025-01-01", "2025-04-01", "2025-07-01", "2025-10-01", "2026-01-01")
        for semilla in ([42] if fecha.startswith("2025") else [42, 17, 73, 101, 2026])
        for edificio, uso in edificios.itertuples(index=False)
        for tramo in (["total", "receso", "ordinario"] if uso == "Education" else ["total"])
    }
    if set(grupos.groups) != esperado:
        raise ValueError("Faltan periodos, semillas o tramos de evaluación")
    valores = df.set_index(claves)
    ref = valores[valores.variante == "base"].reindex(valores.index)
    for metrica in ("cv", "wape"):
        np.testing.assert_allclose(valores[metrica] - valores["delta_" + metrica],
                                   ref[metrica], atol=1e-8, rtol=0)
    return df


HTML = """<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EnerSight · Experimentos de Helsinki</title>
<style>
body{margin:4vw auto;max-width:1000px;padding:0 16px;color:#18354a;background:#f2f6f9;font:16px/1.5 system-ui}
strong{color:#006758}h1{font-size:clamp(23px,4vw,36px);line-height:1.15}
label{display:inline-grid;margin:6px 12px 6px 0;font-size:14px;gap:4px}
select{font:inherit;padding:9px;background:white;border:1px solid #8a9db0;border-radius:6px}
section{overflow:auto;background:white;border-radius:12px;padding:12px}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;white-space:nowrap}
td,th{padding:10px 8px;text-align:right;border-bottom:1px solid #e0e7ef}
th{font-size:14px}td:first-child,th:first-child{text-align:left}
.barra{min-width:120px;background:linear-gradient(to right,transparent 49.5%,#99aabb 49.5% 50%,transparent 50%)}
i{display:block;height:14px;position:relative;border-radius:2px}
small{color:#40566c}
</style>
<strong>EnerSight · Helsinki · XGBoost · 3.2</strong>
<h1>¿Qué cambios reducen el error?</h1>
<p>Compara cada experimento con las 21 variables de v1.2.0. Las barras a la izquierda indican menor error. Los cambios se expresan en puntos porcentuales.</p>
<label>Periodo<select id="fecha"><option value="2026-01-01">Ene–nov 2026</option>
<option value="2025-01-01">T1 2025</option><option value="2025-04-01">T2 2025</option>
<option value="2025-07-01">T3 2025</option><option value="2025-10-01">T4 2025</option></select></label>
<label>Edificios<select id="uso"><option value="">Todos</option><option value="Education">Educación</option>
<option value="Office">Oficinas</option></select></label>
<label>Edificio<select id="edificio"><option value="">Todos</option></select></label>
<label>Calendario<select id="tramo"><option value="total">Todas las horas</option><option value="receso">Vacaciones escolares</option>
<option value="ordinario">Fuera de vacaciones</option></select></label>
<label>Métrica<select id="met"><option value="cv">CV(RMSE)</option><option value="wape">WAPE</option></select></label>
<label>Semilla<select id="seed"><option value="">Todas</option></select></label>
<p id="muestra"></p><section><table><thead><tr><th>Variante</th><th>Error</th><th>Cambio</th><th>← Mejor · Peor →</th><th>Mejoran</th></tr></thead><tbody id="filas"></tbody></table></section>
<p><small>Cada edificio pesa lo mismo. Primero se calcula la mediana entre semillas y después entre edificios. La mediana de los cambios se calcula por separado. Los periodos de vacaciones solo se aplican a centros educativos. El horario representa actividad estimada. No hay sensores de presencia.</small></p>
<script>
const datos=__DATOS__, el=id=>document.getElementById(id);
const nombres={base:"Referencia v1.2.0",sin_media:"Sin media de 28 días",vacaciones:"Vacaciones escolares",actividad:"Horario de actividad",retardos:"Retardos y tendencia",conjunto:"Los cuatro cambios"};
function med(a){a.sort((x,y)=>x-y);return (a[Math.floor((a.length-1)/2)]+a[Math.floor(a.length/2)])/2}
const formato=x=>x.toLocaleString("es-ES",{minimumFractionDigits:2,maximumFractionDigits:2});
function render(){
 const uso=el("uso").value,m=el("met").value,fecha=el("fecha").value;
 if(uso==="Office")el("tramo").value="total";
 el("tramo").disabled=uso==="Office";
 if(fecha.startsWith("2025"))el("seed").value="";
 el("seed").disabled=fecha.startsWith("2025");
 const muestra=datos.filter(r=>r.inicio===fecha&&(!uso||r.uso===uso)&&r.tramo===el("tramo").value&&(!el("seed").value||r.semilla===+el("seed").value));
 const selector=el("edificio"), previo=selector.value;
 const opciones=[...new Set(muestra.map(r=>r.edificio))].sort();
 selector.replaceChildren(new Option("Todos",""),...opciones.map(id=>new Option(id,id)));
 selector.value=opciones.includes(previo)?previo:"";
 const g=muestra.filter(r=>!selector.value||r.edificio===selector.value);
 const ids=[...new Set(g.map(r=>r.edificio))];
 const horas=ids.reduce((n,id)=>n+g.find(r=>r.edificio===id).n,0);
 el("muestra").textContent=ids.length+" edificios · "+horas.toLocaleString("es-ES")+" horas de edificio · "+new Set(g.map(r=>r.semilla)).size+" semilla(s)";
 const filas=Object.keys(nombres).map(v=>{
   const grupos=ids.map(id=>g.filter(r=>r.edificio===id&&r.variante===v));
   const cambios=grupos.map(h=>med(h.map(r=>r["delta_"+m])));
   return {v,valor:med(grupos.map(h=>med(h.map(r=>r[m])))),delta:med(cambios),mejoran:cambios.filter(x=>x< -1e-8).length}
 });
 const escala=Math.max(.001,...filas.map(f=>Math.abs(f.delta)));
 el("filas").innerHTML=filas.map(({v,valor,delta,mejoran})=>{
  const ancho=Math.abs(delta)*49/escala,izq=delta<0?50-ancho:50;
  const barra='<i style="background:'+(delta<0?'#007761':'#b7521b')+';width:'+ancho+'%;left:'+izq+'%"></i>';
  return '<tr><td>'+nombres[v]+'</td><td>'+formato(valor)+' %</td><td>'+formato(delta)+'</td><td class="barra">'+barra+'</td><td>'+(v==='base'?'—':mejoran+'/'+ids.length)+'</td></tr>'
 }).join("");
}
for(const s of new Set(datos.map(r=>r.semilla)))el("seed").add(new Option(s,s));
for(const id of ["fecha","uso","tramo","met","seed","edificio"])el(id).onchange=render;
render();
</script></html>"""


if __name__ == "__main__":
    datos = preparar(RUTA).to_json(orient="records").replace("<", "\\u003c")
    (RUTA / "experimentos.html").write_text(HTML.replace("__DATOS__", datos), encoding="utf8")
