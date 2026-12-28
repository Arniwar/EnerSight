"""Vista local de los días con mayor deterioro del error cuadrático."""
import json

import pandas as pd

from informe_33 import RUTA


def preparar(ruta):
    aux = pd.read_csv(ruta / "respaldo.csv").query("variante == 'conjunto'")
    datos = {}
    for ed, grupo in aux.groupby("edificio"):
        filas = []
        for semilla in grupo.semilla:
            nombre = f"{ed}_{semilla}.parquet"
            df = pd.read_parquet(ruta / nombre)
            mod = pd.read_parquet(ruta / ("respaldo_" + nombre))
            pd.testing.assert_series_equal(df.timestamp, mod.timestamp)
            df["respaldo"] = mod.respaldo.to_numpy()
            filas.append(df)
        df = pd.concat(filas)
        dias = pd.read_csv(ruta / f"diagnostico_{ed}.csv").groupby("dia").exceso.sum().nlargest(10)
        horas = df.groupby("timestamp")[["consum_kwh", "base", "conjunto", "respaldo", "lag7"]].mean()
        datos[ed] = {}
        for dia in dias.index:
            h = horas.loc[dia].astype(float).round(2)
            h.insert(0, "hora", h.index.hour)
            datos[ed][dia] = json.loads(h.to_json(orient="values", date_format="iso"))
    return datos


HTML = """<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EnerSight · Diagnóstico horario</title>
<style>
body{max-width:970px;margin:3vw auto;padding:16px;font:16px/1.5 system-ui;color:#173248;background:#f3f6f9}
h1{font-size:clamp(24px,4vw,36px);line-height:1.15}strong{color:#006858}
select{font:inherit;padding:8px;margin:4px 16px 4px 0;border-radius:6px;border:1px solid #8da1aa}
section{padding:12px;background:white;border-radius:12px;overflow:auto}
svg,table{width:100%;min-width:610px}table{border-collapse:collapse;font-variant-numeric:tabular-nums}
th,td{text-align:right;padding:6px;border-bottom:1px solid #dae3e9}th{font-size:14px}
span{display:inline-block;margin-right:18px;font-weight:600}small{color:#40566c}
</style>
<strong>EnerSight · Helsinki · 3.3</strong>
<h1>¿Cuándo se desvía la predicción?</h1>
<p>Los diez días de cada edificio con mayor aumento del error cuadrático frente a v1.2.0, ordenados de mayor a menor. Las predicciones son medias de cinco semillas.</p>
<label>Edificio <select id="ed"></select></label><label>Fecha <select id="dia"></select></label>
<p id="leyenda"></p><section><svg viewBox="0 0 920 300" role="img" aria-label="Consumo horario en kWh" id="graf"></svg>
<p id="nota"></p>
<table><thead><tr><th>Hora</th><th>Real</th><th>v1.2.0</th><th>Conjunto</th><th>Con respaldo</th><th>Hace 7 días</th></tr></thead>
<tbody id="tabla"></tbody></table></section>
<p><small>Horas locales de Helsinki. Todas las lecturas en kWh. Si falta la de hace siete días, el respaldo usa la mediana disponible de esa hora de las cuatro semanas anteriores. Las horas sin consumo válido se omiten.</small></p>
<script>
const datos=__DATOS__, el=id=>document.getElementById(id);
const ed=el('ed'),dia=el('dia'),col=['#162b40','#7563ab','#c34919','#00775d'];
const fmt=x=>x===null?'Sin dato':x.toLocaleString('es-ES',{minimumFractionDigits:2,maximumFractionDigits:2});
el('leyenda').innerHTML=['Real','v1.2.0','Conjunto','Con respaldo'].map((t,i)=>'<span style="color:'+col[i]+'">● '+t+'</span>').join('');
function dibujar(){
 const a=datos[ed.value][dia.value],max=Math.ceil(Math.max(1,...a.flatMap(r=>r.slice(1,5)))/4)*4;
 const x=h=>60+h*36,y=v=>256-228*v/max;
 let svg='<text x="8" y="16">kWh</text>';
 for(let i=0;i<=4;i++){
  const v=i*max/4;
  svg+='<path stroke="#d7e1e9" d="M50 '+y(v)+'H910"/><text x="44" text-anchor="end" y="'+(y(v)+5)+'">'+v+'</text>';
 }
 for(let h=0;h<24;h+=2)svg+='<text x="'+x(h)+'" y="286" text-anchor="middle">'+h+' h</text>';
 for(let j=1;j<=4;j++){
  const trazo=a.map((r,i)=>(i&&a[i-1][0]+1===r[0]?'L':'M')+x(r[0])+' '+y(r[j])).join(' ');
  svg+='<path fill="none" stroke="'+col[j-1]+'" stroke-width="'+(j===1?4:2.5)+'" stroke-dasharray="'+(j===4?'6 5':'none')+'" d="'+trazo+'"/>';
  for(const r of a)svg+='<circle cx="'+x(r[0])+'" cy="'+y(r[j])+'" r="3" fill="'+col[j-1]+'"><title>'+r[0]+' h · '+fmt(r[j])+' kWh</title></circle>';
 }
 el('graf').innerHTML=svg;
 el('nota').textContent=a.filter(r=>r[5]===null).length+' de '+a.length+' horas sin lectura a siete días. Con lectura disponible, las dos últimas curvas coinciden.';
 el('tabla').innerHTML=a.map(r=>'<tr><td>'+r[0]+':00</td>'+r.slice(1).map(v=>'<td>'+fmt(v)+'</td>').join('')+'</tr>').join('');
}
function fechas(){dia.replaceChildren(...Object.keys(datos[ed.value]).map(d=>new Option(d,d)));dibujar()}
for(const id of Object.keys(datos))ed.add(new Option(id,id));
ed.value='ED-018';ed.onchange=fechas;dia.onchange=dibujar;fechas();
</script></html>"""


if __name__ == "__main__":
    datos = json.dumps(preparar(RUTA), allow_nan=False).replace("<", "\\u003c")
    (RUTA / "horas.html").write_text(HTML.replace("__DATOS__", datos), encoding="utf8")
