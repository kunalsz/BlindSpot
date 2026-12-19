"""Self-contained, local demonstration of the controlled dropout."""
import json

HTML = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>BlindSpot | Controlled dropout</title>
<style>
body{font:18px/1.55 system-ui;color:#143036;background:#f4f8f6;margin:6vh auto;padding:1rem;max-width:48rem}
small{letter-spacing:.1em;color:#8a410b;font-weight:700} button{font:inherit;border:1px solid #17605a;
background:white;color:#14564d;border-radius:.4rem;padding:.45rem .85rem;margin:.25rem}
button:first-child{background:#14564d;color:white}button:disabled{opacity:.55}
output{display:block;background:white;border-left:5px solid #157e70;padding:1rem;font-size:1.3rem}
table{width:100%;border-collapse:collapse}td,th{border-bottom:1px solid #cad8d4;text-align:right}
td:first-child,th:first-child{text-align:left}
</style>
<small>BLINDSPOT / SIMULATED DROPOUT · ARCHIVED DELHI DATA</small>
<h1>What happens when high readings disappear?</h1>
<p id="context"></p>
<p>The baseline uses sites complete in both hours. Hide the sites with the highest first-hour
readings from the second hour only. Original measurements stay intact.</p>
<output aria-live="polite" id="stats"></output>
<p><button id="hide">Simulate dropout</button><button id="reset">Reset</button></p>
<p>Means describe this station sample. A change within ±5 µg/m³ is inconclusive under this audit policy.</p>
<table><thead><tr><th>Station ID</th><th>Earlier</th><th>Later</th></tr></thead><tbody></tbody></table>
<script>
const data=PAYLOAD;
const el=id=>document.getElementById(id);
el('context').textContent=data.start+' → '+data.end+' IST · PM2.5 in µg/m³';
function show(mask){
 const r=mask?data.masked:data.original;
 el('stats').textContent=(mask?'Simulated':'Original')+' · '+r.counts[1]+' sites reporting later · '+
 'Available change '+r.observed.toFixed(2)+' · Same-site change '+r.matched.toFixed(2)+' µg/m³';
 el('hide').disabled=mask;
 el('reset').disabled=!mask;
 const body=document.querySelector('tbody');
 body.replaceChildren();
 for(const row of r.rows){
   const tr=body.insertRow();
   for(const x of [row.site,row.before.toFixed(2),row.after===null?'Hidden':row.after.toFixed(2)])
      tr.insertCell().textContent=x;
 }
}
el('hide').onclick=()=>show(true);
el('reset').onclick=()=>show(false);
show(false);
</script></html>"""


def render(simulation):
    return HTML.replace("PAYLOAD", json.dumps(simulation, default=str).replace("<", r"\u003c"))
