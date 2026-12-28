"""Visor de episodios de Helsinki con explicación SHAP y enlace a la hora del pico."""
import json

import pandas as pd

from informe_35 import ETIQUETAS, RUTA as SHAP

RUTA = SHAP.parent / "bloque36"
HTML = """<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EnerSight · Revisión de alertas</title>
<style>
body{margin:3vw auto;max-width:980px;padding:0 16px 40px;color:#18354a;background:#f2f6f9;font:16px/1.5 system-ui}
strong,a{color:#006758}h1{font-size:clamp(23px,4vw,36px);line-height:1.15}
label{display:inline-grid;margin:6px 12px 6px 0;font-size:14px;gap:4px;max-width:100%}
select{font:inherit;padding:9px;background:white;border:1px solid #8a9db0;border-radius:6px;max-width:100%;min-width:0}
section{background:white;border-radius:12px;padding:16px;margin:12px 0}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
td{padding:7px;text-align:right;border-bottom:1px solid #e0e7ef}td:first-child{text-align:left}
small{color:#40566c}h2{font-size:19px;margin:0}#datos{display:flex;flex-wrap:wrap;gap:16px}
b{display:block;font-size:21px}.critica{color:#a03915}
</style>
<strong>EnerSight · Helsinki · 3.6</strong>
<h1>Revisión de anomalías</h1>
<p>Enero–noviembre de 2026 · Los filtros sirven para priorizar la revisión. Ninguna alerta se ha descartado por estas señales.</p>
<label>Edificio<select id="ed"><option value="">Todos</option></select></label>
<label>Gravedad<select id="nivel"><option value="">Todas</option><option value="critica">Crítica</option><option value="atencio">Atención</option></select></label>
<label>Sentido<select id="signo"><option value="">Ambos</option><option value="exces">Exceso</option><option value="defecte">Consumo inferior</option></select></label>
<label>Revisión<select id="tipo"><option value="">Todas</option><option value="prioridad">Colectivas y sensibles</option>
<option value="colectiva">Colectivas</option><option value="sensible">Sensibles al umbral</option>
<option value="vacaciones">Vacaciones escolares</option><option value="horas_interpoladas">Lectura interpolada</option>
<option value="respaldo">Respaldo semanal</option><option value="nueva">Sin coincidencia anterior</option></select></label>
<p id="recuento"></p>
<label>Episodios por desviación absoluta<select id="episodio"></select></label>
<main id="panel">
<section><h2 id="titulo"></h2><p id="datos"></p><p id="contexto"></p><p id="antes"></p></section>
<section><h2>¿Cómo se ha estimado el consumo esperado?</h2>
<table id="shap"></table><p id="variable"></p><a id="detalle">Abrir la explicación de la hora de mayor desviación en σ</a></section>
<small>Las contribuciones SHAP se suman durante el episodio y explican la estimación del modelo. No prueban el motivo de la desviación. La variable destacada ya está incluida en su grupo. Los redondeos pueden producir diferencias pequeñas.</small>
</main>
<script>
const datos=__DATOS__,nombres=__NOMBRES__,el=id=>document.getElementById(id);
let lista=[];
const f=x=>x.toLocaleString("es-ES",{minimumFractionDigits:2,maximumFractionDigits:2}),s=x=>(x>0?"+":"")+f(x);
const ed=el("ed"),episodio=el("episodio");
for(const e of [...new Set(datos.map(r=>r.building_id))].sort())ed.add(new Option(e,e));
function filtrar(){
 const tipo=el("tipo").value, nivel=el("nivel").value, signo=el("signo").value;
 lista=datos.filter(r=>(!ed.value||r.building_id===ed.value)&&(!nivel||r.gravetat===nivel)&&(!signo||r.signe===signo)&&
 (!tipo||(tipo==="prioridad"?r.colectiva&&r.sensible:tipo==="nueva"?!r.solapes:r[tipo])));
 el("recuento").textContent=lista.length+" de "+datos.length+" episodios · "+lista.filter(r=>r.gravetat==="critica").length+" críticos";
 episodio.replaceChildren(...lista.map((r,i)=>new Option(r.building_id+" · "+r.inici.slice(0,16)+" · "+s(r.exces_kwh)+" kWh",i)));
 episodio.disabled=el("panel").hidden=!lista.length;
 if(lista.length)ver();
}
function ver(){
 const r=lista[episodio.selectedIndex],crit=r.gravetat==="critica";
 el("titulo").textContent=(crit?"Crítica":"Atención")+" · "+r.building_id+" · "+r.hores+" h · Pico de "+f(r.desviacio_max_sigma)+" σ";
 el("titulo").className=crit?"critica":"";
 el("datos").innerHTML=[["Real",f(r.real)],["Esperado",f(r.esperado)],["Diferencia",s(r.exces_kwh)]].map(([k,v])=>'<span>'+k+'<b>'+v+' kWh</b></span>').join("");
 const notas=[];
 if(r.colectiva)notas.push(r.coincidencias+" edificios iniciaron alertas del mismo signo ese día.");
 if(r.sensible)notas.push("Con 0,25 σ más no quedaría una racha de tres horas.");
 if(r.vacaciones)notas.push(r.vacaciones+" h en vacaciones escolares.");
 if(r.respaldo)notas.push(r.respaldo+" h con respaldo semanal.");
 if(r.horas_interpoladas)notas.push(r.horas_interpoladas+" h con lecturas interpoladas.");
 el("contexto").textContent=notas.join(" ")||"Sin indicios adicionales de calendario, calidad, coincidencia o sensibilidad.";
 el("antes").textContent="v1.2.0 · "+(r.solapes?r.solapes+" coincidencias del mismo signo, "+(r.sigue_critica?"alguna crítica.":"solo de atención."):"Sin coincidencias del mismo signo.");
 el("shap").innerHTML=[["Base acumulada",r.base],["Historial",r.Historial],["Calendario y horarios",r["Calendario y horarios"]],["Meteorología",r["Meteorología"]],["Corrección por mínimo cero",r.ajuste],["Total esperado",r.esperado]].map(([k,v])=>'<tr><td>'+k+'</td><td>'+s(v)+' kWh</td></tr>').join("");
 el("variable").textContent="Mayor contribución neta individual · "+nombres[r.principal]+" ("+s(r.aporte)+" kWh).";
 el("detalle").href="../bloque35/explicaciones.html#ed="+r.building_id+"&fecha="+r.pico.slice(0,10)+"&hora="+r.pico.slice(11,16);
}
for(const id of ["ed","nivel","signo","tipo"])el(id).onchange=filtrar;
episodio.onchange=ver;filtrar();
const ejemplo=lista.findIndex(r=>r.building_id==="ED-005"&&r.inici==="2026-02-16 07:00:00");
if(ejemplo>=0){episodio.selectedIndex=ejemplo;ver()}
</script></html>"""


if __name__ == "__main__":
    df = pd.read_csv(RUTA / "episodios.csv").sort_values("exces_kwh", key=abs, ascending=False)
    if not df.building_id.str.fullmatch(r"ED-\d{3}").all() or not df.principal.isin(ETIQUETAS).all():
        raise ValueError("Identificador o variable desconocidos")
    datos = df.to_json(orient="records").replace("<", "\\u003c")
    html = HTML.replace("__DATOS__", datos).replace("__NOMBRES__", json.dumps(ETIQUETAS))
    (RUTA / "alertas.html").write_text(html, encoding="utf8")
