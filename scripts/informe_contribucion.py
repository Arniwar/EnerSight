"""Vista local interactiva de los resultados de contribucion_variables.py."""
import argparse
import json
from pathlib import Path

import pandas as pd


def generar(ruta):
    datos = {}
    for fuente in ("helsinki", "bdg2"):
        df = pd.read_csv(ruta / f"{fuente}_edificios.csv")
        tabla = pd.read_csv(ruta / f"{fuente}_resumen.csv")
        datos[fuente] = {"Todos": tabla.to_dict("records")}
        datos[fuente].update({e: g.to_dict("records") for e, g in df.groupby("edificio")})
    contenido = json.dumps(datos, allow_nan=False, ensure_ascii=False).replace("<", "\\u003c")
    (ruta / "contribucion.html").write_text(HTML.replace("__DATOS__", contenido), encoding="utf8")


HTML = """<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EnerSight · Contribución de las variables</title>
<style>
body{background:#f4f7fa;color:#172d42;font:16px/1.5 system-ui;margin:4vw auto;max-width:980px;padding:0 16px}
h1{font-size:clamp(24px,4vw,36px);line-height:1.15;margin:12px 0}
strong{color:#006857}label{display:inline-grid;gap:4px;margin:6px 12px 6px 0;font-size:14px}
select{padding:9px;font:inherit;border:1px solid #9cadbd;border-radius:6px;background:white}
section{padding:14px 18px;background:white;border-radius:12px;margin:14px 0}
h2{font-size:18px;margin:0 0 12px}
.row{display:grid;grid-template-columns: minmax(100px,32%) 1fr 85px;align-items:center;font-size:14px;
padding:5px 0;border-top:1px solid #edf1f5;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}
.track{background:linear-gradient(to right,transparent 24.7%,#9fb0bf 24.7% 25%,transparent 25%);height:22px}
.bar{height:14px;position:relative;top:4px;border-radius:2px}
.num{text-align:right}small{color:#475f72}
</style>
<strong>EnerSight · Experimento 3.1</strong>
<h1>¿Qué cambia al retirar una variable?</h1>
<p>El modelo se vuelve a entrenar sobre las mismas horas. Un cambio <strong>positivo</strong> indica que el error aumenta al retirar la información. Un cambio <b style="color:#a24511">negativo</b> indica que el error disminuye.</p>
<label>Fuente<select id="fuente"><option value="helsinki">Helsinki · XGBoost</option><option value="bdg2">BDG2 · Ridge</option></select></label>
<label>Edificio<select id="edificio"></select></label>
<label>Periodo<select id="periodo"><option value="prova">Prueba</option><option value="validacio">Validación</option></select></label>
<label>Error<select id="metrica"><option value="cv">CV(RMSE)</option><option value="wape">WAPE</option></select></label>
<p id="base"></p><div id="graficos"></div>
<small>En «Todos» se muestra la mediana de los cambios por edificio, en puntos porcentuales. Cada gráfico tiene su propia escala. Las contribuciones no son aditivas. Las variables individuales solo se evaluaron en prueba. Datos y modelos de referencia de EnerSight v1.2.0 en Docker.</small>
<script>
const datos=__DATOS__, el=id=>document.getElementById(id);
function cambiar(){
  el('edificio').replaceChildren(...Object.keys(datos[el('fuente').value]).map(e=>new Option(e,e)));
  render();
}
function render(){
  const rows=datos[el('fuente').value][el('edificio').value].filter(r=>r.periodo===el('periodo').value);
  const met=el('metrica').value, key='delta_'+met, ref=rows.find(r=>r.sin==='completo');
  el('base').textContent='Modelo completo · '+ref[met].toLocaleString('es-ES',{maximumFractionDigits:2})+' % · '+(ref.horas??ref.n).toLocaleString('es-ES')+' horas de edificio';
  const graficos=el('graficos');graficos.replaceChildren();
  for(const [titulo,filas] of [['Grupos',rows.slice(1,4)],['Variables individuales',rows.slice(4)]]){
    if(!filas.length)continue;
    const sec=document.createElement('section'),h=document.createElement('h2');
    h.textContent=titulo+' · cambio en puntos porcentuales';sec.append(h);
    const escala=Math.max(.001,...filas.map(r=>r[key]>0?r[key]/74:-r[key]/24));
    for(const r of filas.sort((a,b)=>b[key]-a[key])){
      const row=document.createElement('div'),v=r[key],w=Math.abs(v)/escala;
      row.className='row';
      row.innerHTML='<span></span><div class="track"><div class="bar"></div></div><div class="num"></div>';
      row.firstChild.textContent=r.sin;
      row.lastChild.textContent=v.toLocaleString('es-ES',{signDisplay:'exceptZero',minimumFractionDigits:3,maximumFractionDigits:3});
      Object.assign(row.querySelector('.bar').style,{background:v>=0?'#007761':'#b7521b',left:(v>=0?25:25-w)+'%',width:w+'%'});
      sec.append(row);
    }
    graficos.append(sec);
  }
}
el('fuente').onchange=cambiar;
for(const id of ['edificio','periodo','metrica'])el(id).onchange=render;
cambiar();
</script></html>"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ruta", type=Path, default=Path("reports/fase3"))
    generar(parser.parse_args().ruta)
