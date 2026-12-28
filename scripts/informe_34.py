"""Vista local de decisiones y resultados históricos por edificio."""
from pathlib import Path

import pandas as pd

RUTA = Path("reports/fase3/bloque34")
HTML = """<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EnerSight · Selección de modelos</title>
<style>
body{margin:4vw auto;max-width:980px;padding:0 16px;font:16px/1.5 system-ui;color:#18354a;background:#f2f6f9}
h1{line-height:1.15;font-size:clamp(24px,4vw,36px)}strong,.mejor{color:#006758}.peor{color:#a03915}
label{display:inline-grid;margin:6px 12px 6px 0;font-size:14px;gap:4px}
select{font:inherit;padding:9px;background:white;border:1px solid #8a9db0;border-radius:6px}
section{overflow:auto;background:white;border-radius:12px;padding:12px}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;white-space:nowrap}
td,th{padding:9px;text-align:right;border-bottom:1px solid #dfe7ef}
th{font-size:14px}td:first-child,th:first-child,td:nth-child(2){text-align:left}
small{color:#40566c}
</style>
<strong>EnerSight · Helsinki · 3.4</strong>
<h1>¿Compensa cambiar de modelo por edificio?</h1>
<p>La elección se hizo con los cuatro trimestres de 2025. Compara los errores de enero a noviembre de 2026 con los de la configuración común, entrenada por separado en cada edificio.</p>
<label>Selección<select id="politica"><option value="familia">Por familia</option><option value="libre">Familia e hiperparámetros</option><option value="prudente">Cambio prudente</option><option value="xgb_33">Referencia 3.3</option></select></label>
<label>Error<select id="met"><option value="cv">CV(RMSE)</option><option value="wape">WAPE</option></select></label>
<label>Edificios<select id="filtro"><option value="todos">Todos</option><option value="cambios">Solo cambios de modelo</option></select></label>
<label>Orden<select id="orden"><option value="peor">Mayor deterioro</option><option value="mejor">Mayor mejora</option><option value="id">Edificio</option></select></label>
<p id="muestra"></p>
<section><table><thead><tr><th>Edificio</th><th>Elegido</th><th>Común</th><th>Elegido (%)</th><th>Cambio (puntos)</th></tr></thead><tbody id="filas"></tbody></table></section>
<p><small>Los errores son medianas de cinco semillas. El cambio se calcula primero en cada semilla y después se toma la mediana. Un valor negativo indica mejora. La opción prudente exige ganar al menos tres trimestres y reducir el error medio en 0,5 puntos o más.</small></p>
<script>
const datos=__DATOS__, el=id=>document.getElementById(id);
const f=x=>x.toLocaleString("es-ES",{minimumFractionDigits:2,maximumFractionDigits:2});
function render(){
 const m=el("met").value,p=el("politica").value,o=el("orden").value;
 const ref=Object.fromEntries(datos.filter(x=>x.politica==="comun").map(x=>[x.edificio,x]));
 const a=datos.filter(x=>x.politica===p&&(el("filtro").value==="todos"||ref[x.edificio].modelo!==x.modelo));
 const d=x=>x["delta_"+m];
 a.sort((x,y)=>o==="id"?x.edificio.localeCompare(y.edificio):(o==="peor"?-1:1)*(d(x)-d(y)));
 el("muestra").textContent="Común: "+Object.values(ref)[0].modelo+" · "+a.length+" edificios · "+a.filter(x=>d(x)<0).length+" mejoran · "+a.filter(x=>d(x)>0).length+" empeoran";
 el("filas").innerHTML=a.map(x=>'<tr><td>'+x.edificio+'</td><td>'+x.modelo+'</td><td>'+f(ref[x.edificio][m])+' %</td><td>'+f(x[m])+' %</td><td class="'+(d(x)<0?'mejor':d(x)>0?'peor':'')+'">'+f(d(x))+'</td></tr>').join("")||'<tr><td colspan="5">Sin cambios de modelo</td></tr>';
}
for(const id of ["politica","met","filtro","orden"])el(id).onchange=render;
render();
</script></html>"""


if __name__ == "__main__":
    datos = pd.read_csv(RUTA / "edificios.csv")
    if not datos.edificio.str.fullmatch(r"ED-\d{3}").all() or not datos.modelo.str.fullmatch("[a-z_0-9]+").all():
        raise ValueError("Identificador inesperado")
    (RUTA / "seleccion.html").write_text(HTML.replace("__DATOS__", datos.to_json(orient="records")),
                                          encoding="utf8")
