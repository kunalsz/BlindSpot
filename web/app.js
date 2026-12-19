"use strict";
const $ = id => document.getElementById(id);
const esc = x => String(x).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const fmt = (x,d=2) => x==null?"—":Number(x.toFixed(d)).toLocaleString("en-US",{maximumFractionDigits:d});
const signed = x => (x>0?"+":"")+fmt(x);
const clock = t => t.slice(8,10)+(t.slice(5,7)==="11"?" Nov ":" Dec ")+t.slice(11,16);
const options = (items,index) => items.map((x,i)=>`<option value="${i}" ${i===index?"selected":""}>${esc(x)}</option>`).join("");
let catalog, archivePair, report, request=0, episode=0, peer=0, filter="", sort="absolute", ascending=false;
const source="https://github.com/Vonter/india-cpcb-aqi";
const limitation="Station sample only. No official AQI, causal diagnosis or inferred replacement.";
const station = s => esc(catalog.names[s]);
function mode(investigation,label) {
  $("investigate").setAttribute("aria-pressed",investigation);
  $("trend").setAttribute("aria-pressed",!investigation);
  $("mode").textContent=label+" · Delhi · Nov–Dec 2025 · IST · µg/m³";
  $("notice").textContent="";
  $("runtime").textContent="";
  $("actions").hidden=true;
}
function publish(data,rows,summary) {
  report={data:{...data,summary,source,source_sha256:catalog.sha256,timezone:"Asia/Kolkata",units:"PM2.5 µg/m³",limitation},rows};
  $("actions").hidden=false;
}
function download(type) {
  const payload={...report.data,execution:$("runtime").textContent,exported_utc:new Date().toISOString()};
  let text=JSON.stringify(payload,null,2);
  if(type==="csv"){
    const quote=v=>{
      const value=typeof v==="string" && /^[\s]*[=+@-]/.test(v)?"'"+v:v;
      return '"'+String(value??"").replaceAll('"','""')+'"';
    };
    const meta=Object.entries(payload).filter(([,v])=>typeof v!=="object");
    const rows=report.rows.map(row=>({...Object.fromEntries(meta),...row}));
    const fields=Object.keys(rows[0]);
    text=[fields,...rows.map(row=>fields.map(k=>row[k]))].map(r=>r.map(quote).join(",")).join("\r\n");
  }
  const a=document.createElement("a");
  a.href=URL.createObjectURL(new Blob([text],{type:type==="csv"?"text/csv":"application/json"}));
  a.download="blindspot-"+payload.mode+"."+type;
  a.click(); setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
$("csv").onclick=()=>download("csv");
$("json").onclick=()=>download("json");
$("copy").onclick=async()=>{
  const s=report.data;
  const text=[$("runtime").textContent,s.mode,s.summary,s.policy,limitation,source,new Date().toISOString()].join("\n");
  try{await navigator.clipboard.writeText(text);$("notice").textContent="Evidence copied."}
  catch{window.prompt("Copy evidence",text)}
};
function path(values,x,y) {
  return values.map((v,i)=>v==null?"":(i && values[i-1]!=null?"L":"M")+x(i)+" "+y(v)).join(" ");
}
function spark(values) {
  const valid=values.filter(v=>v!=null);
  if(!valid.length)return "<small>No measurements</small>";
  const lo=Math.min(...valid),hi=Math.max(...valid);
  const d=path(values,i=>i*400/(values.length-1),v=>hi===lo?22:40-36*(v-lo)/(hi-lo));
  return `<svg viewBox="0 0 400 44" preserveAspectRatio="none" aria-hidden="true"><path d="${d}" stroke="#258077" stroke-width="1.7" fill="none" vector-effect="non-scaling-stroke"/></svg>`;
}
function plot(lines,labels,unit) {
  const width=Math.max(260,$("chart").clientWidth), height=226;
  const values=lines.flatMap(l=>l.values).filter(x=>x!=null);
  const lo=Math.max(0,Math.floor(Math.min(...values)*.8)),hi=Math.max(lo+1,Math.ceil(Math.max(...values)*1.08));
  const x=i=>38+i*(width-51)/(labels.length-1);
  const y=v=>height-32-(height-51)*(v-lo)/(hi-lo);
  const first=lines[0].values;
  const ticks=width<480?2:4;
  const tick=(i)=>Math.round(i*(labels.length-1)/ticks);
  const axis=Array.from({length:ticks+1},(_,i)=>`<text x="${x(tick(i))}" y="220" text-anchor="${i===0?"start":i===ticks?"end":"middle"}">${clock(labels[tick(i)])}</text>`).join("");
  const grid=Array.from({length:5},(_,i)=>{
    const v=lo+(hi-lo)*i/4;
    return `<path d="M38 ${y(v)} H${width-13}" stroke="#dbe5e5" stroke-dasharray="3 4"/><text x="32" y="${y(v)+4}" text-anchor="end">${fmt(v,hi-lo<4?1:0)}</text>`;
  }).join("");
  const traces=lines.map((line,i)=>`<path d="${path(line.values,x,y)}" fill="none" stroke="${i?"#c45421":"#007b6e"}" stroke-width="2.8" stroke-linejoin="round" ${i?'stroke-dasharray="7 4"':""}/>`).join("");
  let area="";
  for(let i=0;i<first.length;){
    if(first[i]==null){i++;continue}
    const start=i;
    while(i<first.length && first[i]!=null)i++;
    const segment=path(first.slice(start,i),k=>x(start+k),y);
    area+=`<path fill="url(#wash)" d="${segment} L${x(i-1)} 194 L${x(start)} 194 Z"/>`;
  }
  $("chart").innerHTML=`<svg class="chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(unit)} time series" font-size="11" fill="#526973"><defs><linearGradient id="wash" x2="0" y2="1"><stop stop-color="#33b49a" stop-opacity=".28"/><stop offset="1" stop-color="#33b49a" stop-opacity=".025"/></linearGradient></defs>${grid+area+traces+axis}
    <g id="marker"><path d="M0 19 V194" stroke="#617583" stroke-dasharray="2 3"/>
    <circle id="point" r="5" fill="#00796d" stroke="white" stroke-width="2"/></g></svg>`;
  function inspect(i){
    $("readout").textContent=clock(labels[i])+" · "+lines.map(l=>l.name+" "+fmt(l.values[i])).join(" · ");
    $("cursor").value=i;
    $("cursor").setAttribute("aria-valuetext",$("readout").textContent);
    $("marker").setAttribute("transform",`translate(${x(i)},0)`);
    $("point").setAttribute("cy",y(first[i]??lines[1].values[i]));
    $("point").setAttribute("fill",first[i]==null?"#bf501e":"#00796d");
  }
  $("chart").onpointermove=e=>inspect(Math.max(0,Math.min(labels.length-1,Math.round((e.clientX-$("chart").getBoundingClientRect().left-38)*(labels.length-1)/(width-51)))));
  $("cursor").max=labels.length-1;
  $("cursor").oninput=e=>inspect(+e.target.value);
  inspect(Math.max(0,first.indexOf(Math.max(...first.filter(v=>v!=null)))));
}
function trace(res){
  const id=res.headers.get("X-Request-Id");
  $("runtime").textContent=id ? res.headers.get("X-Runtime")+" · Request "+id : "Local Python server";
}
async function investigate(){
  const token=++request;
  mode(true,"Archive");
  const item=catalog.episodes[episode];
  let ep;
  $("view").textContent="Loading episode evidence…";
  try{
    const res=await fetch("/episodes/"+item.id);
    if(!res.ok)throw Error();
    ep=await res.json();
    if(token!==request)return;
    trace(res);
    if(item.id==="0") {
      try { sessionStorage.setItem("blindspot:"+catalog.sha256,JSON.stringify(ep)); } catch {}
    }
  }catch{
    if(token!==request)return;
    try { if(item.id==="0")ep=JSON.parse(sessionStorage.getItem("blindspot:"+catalog.sha256)); } catch {}
    if(!ep){
      $("view").innerHTML='Could not load the episode. <button id="retry">Retry</button>';
      $("retry").onclick=investigate;
      return;
    }
    $("runtime").textContent="Recorded episode · offline copy";
    $("notice").textContent="Recorded episode from this browser session. Live calculation unavailable.";
  }
  if(!ep){$("view").textContent="No episodes available.";return}
  const name=station(ep.site), hours=ep.full_hours;
  const labels=ep.channels.map(c=>c.time);
  const channels=[["pm10","PM10","µg/m³"],["no2","NO₂","µg/m³"],["temperature","Temp.","°C"],["humidity","Humidity","%"]];
  $("view").innerHTML=`
  <div class="title"><div><div class="flex"><h1>${name}, Delhi</h1><span class="badge">Repeated readings</span></div>
  <p>${clock(ep.first_label)} – ${clock(ep.last_label)} IST · ${esc(ep.site)}</p></div>
  <label>Review episode · ${episode+1} of ${catalog.episodes.length}<br><select id="episodes">${options(catalog.episodes.map(r=>catalog.names[r.site]+" · "+clock(r.first_label)+" · "+r.n_quarters/4+"h"),episode)}</select></label></div>
  <div class="grid"><div class="stack">
  <section><div class="flex"><h2>PM2.5 concentration</h2><small>µg/m³</small></div>
  <div class="metrics"><div><small>Repeated value</small><b class="big amber">${fmt(ep.pm)}</b></div><div><small>Duration</small><b class="big">${ep.n_quarters/4} h</b></div><div><small>Identical readings</small><b class="big">${ep.n_quarters}</b></div></div>
  <div class="legend"><span class="teal">Other stations · hourly median</span><span class="amber">${name} · 15 min</span></div>
  <div id="chart"></div><input id="cursor" aria-label="Inspect timeline" type="range" min="0">
  <small id="readout"></small>
  <p>Peer medians use complete hours only. The first and last labels may fall in partial hours.</p></section>
  <section><h2>Other channels at ${name}</h2><p>Same interval · independent scales · distinct recorded values</p>
  ${channels.map(([key,title,u])=>{
    const values=ep.channels.map(c=>c[key]);
    return `<div class="channel"><div><b>${title}</b><br><small>${u}</small></div>${spark(values)}<small>${new Set(values.filter(v=>v!=null)).size} distinct</small></div>`;
  }).join("")}<div class="flex"><small>${clock(ep.first_label)}</small><small>${clock(ep.last_label)}</small></div></section></div>
  <aside class="stack"><section><h2>Why review this?</h2>
  <p>PM2.5 stayed fixed while ${ep.varying_channels.length} of 4 other channels varied. This can happen when stale readings are republished. The archive cannot establish the cause.</p>
  <div class="soft"><b class="big teal">${ep.hours_with_divergence} / ${hours.length} hours</b>with unusual peer differences</div>
  <div id="peers"></div></section>
  <section><div class="flex"><h2>Impact on the mean</h2><button id="exclude"></button></div><div id="impact"></div></section></aside></div>`;
  $("episodes").onchange=e=>{episode=+e.target.value;peer=0;investigate().then(()=>$("episodes")?.focus())};
  const medians=new Map(hours.map(h=>[h.hour,h.peer_median]));
  const series=labels.map(t=>medians.get(t.slice(0,13)+":00:00")??null);
  const links=new Map();
  for(const h of hours)for(const edge of h.unusual_edges){
    if(!links.has(edge.peer))links.set(edge.peer,[]);
    links.get(edge.peer).push({...edge,hour:h.hour});
  }
  const peers=[...links].sort((a,b)=>b[1].length-a[1].length);
  let exclude=false;
  function draw(){
    plot([{values:series,name:"Peer median"},{values:ep.channels.map(c=>c.pm),name:catalog.names[ep.site]}],labels,"PM2.5");
    const peak=hours.slice().sort((a,b)=>Math.abs(b.exclusion_delta)-Math.abs(a.exclusion_delta))[0];
    $("exclude").textContent=exclude?"Restore original":"Exclude station";
    $("exclude").disabled=!peak;
    $("exclude").setAttribute("aria-pressed",exclude);
    $("impact").innerHTML=peak?`<p>Largest absolute effect · ${clock(peak.hour)}</p><div class="line">Observed · ${peak.peer_count+1} sites <b class="big teal">${fmt(peak.observed_mean)}</b></div>
    ${exclude?`<div class="line">Without ${name} · ${peak.peer_count} sites<b class="big amber">${fmt(peak.excluded_mean)} (${signed(peak.exclusion_delta)})</b></div>`:""}
    <p>Exclusion changes the sample. It cannot recover the true value.</p>`:"No complete peer hours.";
    if(peak){
      const left=hours.map(h=>h.observed_mean),right=hours.map(h=>h.excluded_mean);
      const all=left.concat(right),lo=Math.min(...all),span=Math.max(...all)-lo||1;
      const trace=v=>path(v,i=>4+i*292/Math.max(1,v.length-1),x=>85-76*(x-lo)/span);
      $("impact").innerHTML+=`<div class="legend"><span class="teal">Observed</span>${exclude?'<span class="amber">Excluded</span>':""}</div><svg viewBox="0 0 300 96" role="img" aria-label="Hourly means for complete episode hours" fill="none" stroke-width="2.5"><path d="${trace(left)}" stroke="#00796d"/>${exclude?`<path d="${trace(right)}" stroke="#c45421" stroke-dasharray="5 3"/>`:""}</svg>`;
    }
    $("mode").textContent=(exclude?"Exclusion scenario":"Archive")+" · Delhi · Nov–Dec 2025 · IST · µg/m³";
    publish({mode:exclude?"exclusion":"archive",site:ep.site,selected_peer:peers[peer]?.[0],episode:ep,policy:"12 identical quarters · 4/4 hourly peers"},ep.channels,
      `${ep.label}, ${clock(ep.first_label)} – ${clock(ep.last_label)} 2025 IST. ${ep.n_quarters} consecutive readings of ${ep.pm} µg/m³. ${ep.hours_with_divergence}/${hours.length} full hours with unusual peer differences.`+(exclude?` Largest mean change on exclusion: ${signed(peak.exclusion_delta)} µg/m³.`:""));
  }
  if(peers.length){
    $("peers").innerHTML=`<label>Historically correlated station<select id="peer">${options(peers.map(([s,list])=>catalog.names[s]+" · "+list.length+"h"),peer)}</select></label><div id="edge"></div>`;
    function edge(){
      const list=peers[peer][1], max=list.reduce((a,b)=>a.residual>b.residual?a:b);
      $("edge").innerHTML=`<small>Feb–Mar 2025 · ${max.support} shared hours · r = ${fmt(max.rho,3)}</small>
      <div class="line"><b>Largest deviation · ${clock(max.hour)}</b><p>Residual ${fmt(max.residual,3)} exceeds the historical 99th percentile of ${fmt(max.cutoff,3)}.</p></div>
      <details><summary>How is this measured?</summary><p>Absolute distance from the historical median log ratio of (1 + PM2.5) at the two sites. Nearby pollution sources can also explain a difference.</p></details>`;
    }
    $("peer").onchange=e=>{peer=+e.target.value;edge();draw()};
    edge();
  }else $("peers").textContent="No historical threshold exceeded.";
  $("exclude").onclick=()=>{exclude=!exclude;draw()};
  draw();
  const container=$("chart");
  const observer=new ResizeObserver(()=>{
    if($("chart")!==container){observer.disconnect();return}
    const svg=container.querySelector("svg");
    if(svg && Math.abs(svg.viewBox.baseVal.width-container.clientWidth)>1)draw();
  });
  observer.observe(container);
}
function dates(index,side){
  const t=catalog.hours[index];
  return `<div><b>${side}</b><div class="date">
  <button aria-label="Previous ${side} hour" id="prev${side}" data-change="${side}" value="-1" ${index===0?"disabled":""}>←</button>
  <input type="date" aria-label="${side} date" id="${side}Date" value="${t.slice(0,10)}" min="2025-11-01" max="2025-12-31">
  <select aria-label="${side} hour" id="${side}Time">${options(Array.from({length:24},(_,i)=>String(i).padStart(2,"0")+":00"),+t.slice(11,13))}</select>
  <button aria-label="Next ${side} hour" id="next${side}" data-change="${side}" value="1" ${index===catalog.hours.length-1?"disabled":""}>→</button></div></div>`;
}
function chartGrid(t){
  const i=catalog.hours.indexOf(t);
  const start=i-i%24;
  const key=Object.keys(catalog.names);
  return `<details><summary>Station availability · ${clock(t).slice(0,6)}</summary><p>✓ Complete · × Missing or partial · Original archive, IST</p><div class="scroll"><table>
    <thead><tr><th>Station</th><th>Hours 00 through 23</th></tr></thead><tbody>${key.map(s=>`<tr><td>${station(s)}</td><td class="gridcell">${Array.from(catalog.availability[s].slice(start,start+24),(bit,h)=>`<span title="${h}:00" class="${bit==="0"?"gap":""}">${bit==="1"?"✓":"×"}</span>`).join("")}</td></tr>`).join("")}</tbody>
    </table></div></details>`;
}
function auditView(r){
  const [a,b,c]=r.counts, [early,late,commonA,commonB]=r.means;
  const simulated=r.mode==="masked";
  const ids=[r.start,r.end].map(t=>catalog.hours.indexOf(t));
  const card=(title,v,x,y,n)=>`<section><h2>${title}</h2><b class="big ${v>0?"amber":"teal"}">${signed(v)} ${v==null?"Unavailable":r.status==="limited overlap"?"Limited overlap":v>5?"Rising":v< -5?"Falling":"Inconclusive"}</b><p>${fmt(x)} → ${fmt(y)} µg/m³ · ${n} sites</p></section>`;
  $("view").innerHTML=`<div class="stack"><div class="title"><div><h1>Trend audit</h1><p>Compare two Delhi hours · four valid quarters per station · ±5 µg/m³ deadband</p></div>
  <div>${r.mode!=="archive"?'<button id="back">Back to archive</button>':""}
  <button class="primary" id="mask">${simulated?"Restore original":"Simulate outage"}</button></div></div>
  <section class="flex">${dates(ids[0],"Earlier")}${dates(ids[1],"Later")}<button id="lead">First reversal</button></section>
  ${r.mode!=="archive"?`<div class="warning">${simulated?"Simulated outage · Seven sites with the highest earlier values are hidden from the second hour.":"Restored · All 38 sites in the shared sample are visible."} Fixed 9 Nov example · changing the time returns to the archive.</div>`:""}
  <div class="warning">${esc(r.status)} · ${fmt(100*r.overlap,1)}% overlap · ${c} common sites</div>
  <div class="twins">${card("All reporting stations",r.observed,early,late,a+" → "+b)}${card("Same stations",r.matched,commonA,commonB,c)}</div>
  <section><h2>What moved the average?</h2><p>Same-site change + departures + arrivals = available change. Select a bar to inspect contributors.</p>
  <div id="bars"></div><small>Departures compare the earlier shared and full means. Arrivals compare the later full and shared means. Stripes indicate a negative contribution.</small></section>
  <section><div class="flex"><h2 id="tabletitle"></h2><button id="clear">All sites</button></div><div id="table" class="scroll"></div>
  ${chartGrid(r.end)}</section></div>`;
  $("lead").onclick=()=>trend(catalog.lead);
  $("mask").onclick=()=>trend(archivePair,simulated?"control":"masked","mask");
  if($("back"))$("back").onclick=()=>trend(archivePair);
  function choose(side,step){
    const pair=[r.start,r.end],i=side==="Earlier"?0:1;
    const t=$(side+"Date").value+" "+String($(side+"Time").value).padStart(2,"0")+":00:00";
    const idx=catalog.hours.indexOf(t);
    pair[i]=catalog.hours[idx+step];
    if(idx<0||!pair[i]||pair[0]>=pair[1]){
      $(side+"Date").value=catalog.hours[ids[i]].slice(0,10);
      $(side+"Time").value=+catalog.hours[ids[i]].slice(11,13);
      $("notice").textContent="Choose an earlier hour before the later hour.";
      return;
    }
    trend(pair,"archive",document.activeElement.id);
  }
  for(const s of ["Earlier","Later"])for(const part of ["Date","Time"])$(s+part).onchange=()=>choose(s,0);
  document.querySelectorAll("[data-change]").forEach(el=>el.onclick=()=>choose(el.dataset.change,+el.value));
  if(!r.rows?.length){$("bars").textContent="Insufficient overlapping readings for a breakdown.";return}
  const levels=[0,r.matched,r.matched+r.exit,r.observed,0],extent=Math.max(1,...levels.map(Math.abs));
  const categories=["matched","exit","entry",""];
  $("bars").innerHTML=["Same sites","Departures","Arrivals","Total"].map((name,i)=>{
    const v=[r.matched,r.exit,r.entry,r.observed][i];
    return `<button class="bar" data-kind="${categories[i]}">${name}<i><em class="${v<0?"neg":""}" style="left:${50+Math.min(levels[i],levels[i+1])*49/extent}%;width:${Math.abs(v)*49/extent}%"></em></i><b>${signed(v)}</b></button>`;
  }).join("");
  const keys={name:"Station",kind:"Membership",before:"Earlier",after:"Later",delta:"Contribution"};
  function table(){
    const rows=r.rows.filter(x=>!filter||x.kind===filter);
    if(sort!=="absolute")rows.sort((x,y)=>(ascending?1:-1)*(typeof x[sort]==="string"?x[sort].localeCompare(y[sort]):(x[sort]??-1)-(y[sort]??-1)));
    $("tabletitle").textContent=(filter||"All")+" · "+rows.length+" sites";
    document.querySelectorAll(".bar").forEach(b=>b.setAttribute("aria-pressed",b.dataset.kind===filter));
    $("table").innerHTML=`<table><thead><tr>${Object.keys(keys).map(k=>`<th><button data-sort="${k}">${keys[k]} ${sort===k?(ascending?"↑":"↓"):"↕"}</button></th>`).join("")}</tr></thead><tbody>
    ${rows.map(x=>`<tr><td>${esc(x.name)}</td><td>${x.kind}</td><td>${fmt(x.before)} ${esc(x.earlier_state)}</td><td>${fmt(x.after)} ${esc(x.later_state)}</td><td>${signed(x.delta)}</td></tr>`).join("")}</tbody></table>${rows.length?"":"No sites in this group."}`;
    document.querySelectorAll("[data-sort]").forEach(b=>b.onclick=()=>{
      const key=b.dataset.sort;
      ascending=sort===key?!ascending:true;sort=key;table();
      document.querySelector('[data-sort="'+key+'"]').focus();
    });
  }
  document.querySelectorAll(".bar").forEach(b=>b.onclick=()=>{filter=b.dataset.kind;table()});
  $("clear").onclick=()=>{filter="";table()};
  table();
  publish({...r,policy:"4/4 quarters · minimum 5 common sites and 50% overlap · ±5 µg/m³"},r.rows,
    `Delhi · ${r.start} → ${r.end} IST. Available change ${signed(r.observed)} µg/m³. Same-site change ${signed(r.matched)} µg/m³ across ${c} sites. ${r.status}.`);
}
async function trend(pair,kind="archive",focus=""){
  const token=++request;
  mode(false,kind==="masked"?"Simulation":kind==="control"?"Shared sample":"Archive");
  filter="";
  $("view").textContent="Calculating the two panels…";
  try{
    const sim=catalog.simulation;
    const [start,end]=kind==="archive"?pair:[sim.start,sim.end];
    const res=kind==="masked"
      ? await fetch("/simulate",{method:"POST",headers:{"Content-Type":"application/json"},
          body:JSON.stringify({start,end,shared:true,hidden:sim.hidden})})
      : await fetch("/audit?"+new URLSearchParams({start,end,mode:kind}));
    if(!res.ok)throw Error();
    const result=await res.json();
    if(token!==request)return;
    if(kind==="archive")archivePair=pair;
    trace(res);
    auditView(result);
    if(focus)$(focus)?.focus({preventScroll:true});
  }catch{
    if(token===request){
      $("view").innerHTML='Could not load the audit. <button id="retry">Retry</button>';
      $("retry").onclick=()=>trend(pair,kind);
    }
  }
}
async function start(){
  try{
    const response=await fetch("/catalog");
    if(!response.ok)throw Error();
    catalog=await response.json();
    archivePair=catalog.lead;
    $("investigate").onclick=investigate;
    $("trend").onclick=()=>trend(archivePair);
    investigate();
  }catch{
    $("view").innerHTML='Could not load the archive. <button id="reload">Reload</button>';
    $("reload").onclick=()=>location.reload();
  }
}
start();
