"use strict";
const $ = id => document.getElementById(id);
const esc = x => String(x).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const fmt = (x,d=2) => x==null?"—":Number(x.toFixed(d)).toLocaleString("en-US",{maximumFractionDigits:d});
const signed = x => (x>0?"+":"")+fmt(x);
const clock = t => t.slice(8,10)+(" "+({4:"Apr",5:"May",11:"Nov",12:"Dec"})[+t.slice(5,7)]+" ")+t.slice(11,16);
const options = (items,index) => items.map((x,i)=>`<option value="${i}" ${i===index?"selected":""}>${esc(x)}</option>`).join("");
let catalog, archivePair, report, request=0, episode=0, peer=0, filter="", sort="absolute", ascending=false;
const source="https://github.com/Vonter/india-cpcb-aqi";
const limitation="Station sample only. No official AQI, causal diagnosis or inferred replacement.";
const station = s => esc(catalog.network.names[s]);
let playback, liveTimer;
function mode(investigation,label) {
  clearInterval(playback);
  clearTimeout(liveTimer);
  document.querySelector("footer").hidden=false;
  document.querySelectorAll("nav button").forEach(b=>b.setAttribute("aria-pressed",false));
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
function download(type,evidence=report) {
  const payload={...evidence.data,execution:$("runtime").textContent,exported_utc:new Date().toISOString()};
  let text=JSON.stringify(payload,null,2);
  if(type==="csv"){
    const quote=v=>{
      const value=typeof v==="string" && /^[\s]*[=+@-]/.test(v)?"'"+v:v;
      return '"'+String(value??"").replaceAll('"','""')+'"';
    };
    const meta=Object.entries(payload).filter(([,v])=>typeof v!=="object");
    const rows=evidence.rows.map(row=>({...Object.fromEntries(meta),...row}));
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
  const seasonText=ep.season==="winter"?"Nov–Dec":"Apr–May";
  const local=catalog.episodes.filter(r=>r.city===ep.city && r.season===ep.season);
  const index=local.findIndex(r=>r.id===item.id);
  const labels=ep.channels.map(c=>c.time);
  const channels=[["pm10","PM10","µg/m³"],["no2","NO₂","µg/m³"],["temperature","Temp.","°C"],["humidity","Humidity","%"]];
  $("view").innerHTML=`
  <div class="title"><div><div class="flex"><h1>${name}, ${esc(ep.city)}</h1><span class="badge">Repeated readings</span></div>
  <p>${clock(ep.first_label)} – ${clock(ep.last_label)} IST · ${esc(ep.site)}</p></div>
  <label>Review episode · ${index+1} of ${local.length}<br><select id="episodes">${options(local.map(r=>catalog.network.names[r.site]+" · "+clock(r.first_label)+" · "+r.n_quarters/4+"h"),index)}</select></label></div>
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
  $("episodes").onchange=e=>{episode=+local[+e.target.value].id;peer=0;investigate().then(()=>$("episodes")?.focus())};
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
    plot([{values:series,name:"Peer median"},{values:ep.channels.map(c=>c.pm),name:catalog.network.names[ep.site]}],labels,"PM2.5");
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
    $("mode").textContent=(exclude?"Exclusion scenario":"Archive")+` · ${ep.city} · ${seasonText} 2025 · IST · µg/m³`;
    publish({mode:exclude?"exclusion":"archive",site:ep.site,selected_peer:peers[peer]?.[0],episode:ep,policy:"12 identical quarters · 4/4 hourly peers"},ep.channels,
      `${ep.label}, ${clock(ep.first_label)} – ${clock(ep.last_label)} 2025 IST. ${ep.n_quarters} consecutive readings of ${ep.pm} µg/m³. ${ep.hours_with_divergence}/${hours.length} full hours with unusual peer differences.`+(exclude?` Largest mean change on exclusion: ${signed(peak.exclusion_delta)} µg/m³.`:""));
  }
  if(peers.length){
    $("peers").innerHTML=`<label>Historically correlated station<select id="peer">${options(peers.map(([s,list])=>catalog.network.names[s]+" · "+list.length+"h"),peer)}</select></label><div id="edge"></div>`;
    function edge(){
      const list=peers[peer][1], max=list.reduce((a,b)=>a.residual>b.residual?a:b);
      $("edge").innerHTML=`<small>Feb–Mar 2025 · ${max.support} shared hours · r = ${fmt(max.rho,3)}</small>
      <div class="line"><b>Largest deviation · ${clock(max.hour)}</b><p>Residual ${fmt(max.residual,3)} exceeds the historical 99th percentile of ${fmt(max.cutoff,3)}.</p></div>
      <details><summary>How is this measured?</summary><p>Absolute distance from the historical median log ratio of (1 + PM2.5) at the two sites. Nearby pollution sources can also explain a difference.</p></details>`;
    }
    const network=document.createElement("div");
    $("peers").append(network);
    function graph(){
      const top=peers.slice(0,5);
      if(peer>=5)top[4]=peers[peer];
      const height=top.length*36;
      network.innerHTML=`<h3 class="line">Historical links</h3>
        <small>Hours above the cutoff per peer · up to five shown</small>
        <div class="linkTree"><svg viewBox="0 0 70 ${height}" aria-hidden="true">
        ${top.map(([id,list],i)=>`<path d="M10 ${height/2} C38 ${height/2},30 ${18+i*36},66 ${18+i*36}" fill="none" stroke="${peers[peer][0]===id?"#00796d":"#a1bfbd"}" stroke-width="${1+4*list.length/hours.length}"/><circle cx="66" cy="${18+i*36}" r="3" fill="#00796d"/>`).join("")}
        <circle cx="10" cy="${height/2}" r="8" fill="#bf501e"/></svg>
        <div>${top.map(([id,points])=>`<button class="linkRow" data-peer="${peers.findIndex(p=>p[0]===id)}" aria-pressed="${peers[peer][0]===id}"><span>${station(id)}</span><b>${points.length}h</b></button>`).join("")}</div></div>
        <small>Orange node · ${name}. Thicker links show more unusual hours.</small>`;
      network.querySelectorAll("button").forEach(btn=>btn.onclick=()=>{
        $("peer").value=btn.dataset.peer;
        $("peer").onchange({target:$("peer")});
        network.querySelector('[aria-pressed="true"]').focus({preventScroll:true});
      });
    }
    $("peer").onchange=e=>{peer=+e.target.value;edge();graph();draw()};
    graph();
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
async function requestAudit(pair,kind){
    const sim=catalog.simulation;
    const [start,end]=kind==="archive"?pair:[sim.start,sim.end];
    const res=kind==="masked"
      ? await fetch("/simulate",{method:"POST",headers:{"Content-Type":"application/json"},
          body:JSON.stringify({start,end,shared:true,hidden:sim.hidden})})
      : await fetch("/audit?"+new URLSearchParams({start,end,mode:kind}));
    if(!res.ok)throw Error();
    const result=await res.json();
    return {res,result};
}

async function morningReview(stage=0){
  const titles=["Did pollution rise before sunrise?","The reporting stations changed","Same stations, opposite trend","What shifted the average?","Start with complete coverage","Simulated outage","Coverage restored"];
  const steps=["Check the readings","Compare the same stations","Explain the reversal","Test a dropout","Hide 7 readings","Restore 7 readings","Replay a station"];
  const kind=stage===5?"masked":stage>=4?"control":"archive";
  page("review",stage<4?"Historical review · Delhi · November 2025 · IST":"Controlled test · Delhi · November 2025 · IST");
  const token=request;
  const view=$("view");
  const error=()=>{view.innerHTML='<section>Could not calculate this comparison. <button id="tryAgain">Try again</button></section>';
    $("tryAgain").onclick=()=>morningReview(stage)};
  function frame(body){
    view.innerHTML=`<div id="morning" class="stack">
      <div class="flex"><div><div class="label teal">MORNING REVIEW &nbsp; / &nbsp; ${stage+1} OF 7</div><h1 tabindex="-1">${titles[stage]}</h1></div>
      <div class="transport">${stage?'<button id="previousStep">← Back</button>':""}<button class="primary" id="nextStep">${steps[stage]} →</button></div></div>
      ${body}</div>`;
    if(stage)$("previousStep").onclick=()=>morningReview(stage-1);
    $("nextStep").onclick=()=>stage===6?replayView():morningReview(stage+1);
    window.scrollTo(0,0);
    view.querySelector("h1").focus({preventScroll:true});
  }
  if(stage===0){
    frame(`<section class="opening"><div class="label">DELHI &nbsp; / &nbsp; 03 NOV 2025 &nbsp; / &nbsp; MORNING SHIFT</div>
      <h2>One winter bulletin.<br>Two ways to read the air.</h2>
      <p>You’re reviewing Delhi’s PM2.5 trend before the morning bulletin. Compare the stations behind each average before you describe the change.</p>
      <div class="morningSteps"><b>01 &nbsp; Check coverage</b><b>02 &nbsp; Compare like for like</b><b>03 &nbsp; Test an outage</b></div>
      </section>`);
    return;
  }
  const buttons=view.querySelectorAll("#morning button");
  buttons.forEach(b=>b.disabled=true);
  try{
    const {res,result:r}=await requestAudit(catalog.lead,kind);
    if(token!==request)return;
    trace(res);
    const [a,b,c]=r.counts, [first,last,sameFirst,sameLast]=r.means;
    const showMatch=stage>=2;
    const marks=kind=>r.rows.filter(row=>row.kind===kind).map(row=>`<i title="${esc(row.name)}"></i>`).join("");
    const slots=`<div class="memberDots" aria-hidden="true">${marks("matched")}<span class="leftDots">${marks("exit")}</span><span class="newDots">${marks("entry")}</span></div>`;
    const card=(name,x,y,change,count)=>`<section class="resultCard"><div class="label">${name}</div>
      <strong class="${change>5?"amber":change< -5?"teal":"muted"}">${signed(change)} <small>µg/m³</small></strong>
      <p>${fmt(x)} → ${fmt(y)} &nbsp; · &nbsp; ${count}</p></section>`;
    const conclusion=stage===1?"A rise in the sample. But did the same places report twice?":
      stage===2?"The same locations show a decline. Both changes exceed the ±5 µg/m³ threshold.":
      stage===3?"Flag the reversal in the bulletin. A changing mix of stations can reverse the direction of a reported trend.":
      stage===4?"A separate night with a shared set of stations. Hide the seven highest later readings to test the effect of lost coverage.":
      stage===5?"Direction uncertain. The apparent dip is within ±5 µg/m³. The same-station trend still rises.":
      "Both calculations agree again. Next, check what happens when a station keeps sending the same number.";
    frame(`<div class="flex"><b>${clock(r.start)} → ${clock(r.end)} IST</b>
      <span class="badge">${stage===5?"Simulated · 7 later readings hidden":stage>=4?"Control · Complete shared sample":"Recorded · CPCB archive"}</span></div>
      <div class="twins">${card("All reporting stations",first,last,r.observed,a+" → "+b+" stations")}
      ${showMatch?card("Same stations only",sameFirst,sameLast,r.matched,c+" shared stations"):
        `<section class="resultCard"><div class="label">Stations reporting at each hour</div><strong>${a} → ${b}</strong><p>Four valid quarter-hours per station</p></section>`}</div>
      <section class="coverageBand"><div class="flex"><div><h2>Who reported?</h2>
        <p>${c} in both hours &nbsp; · &nbsp; ${a-c} earlier only &nbsp; · &nbsp; ${b-c} later only</p></div>${slots}</div>
        ${stage>=3?`<div class="mathRow">${[["Same stations",r.matched],["Departures",r.exit],["Arrivals",r.entry],["Total change",r.observed]].map(([label,val])=>`<div><small>${label}</small><b>${signed(val)}</b></div>`).join("")}</div>
        <p>Coverage effect &nbsp; <b>${signed(r.turnover)} µg/m³</b> &nbsp; · &nbsp; Departures + arrivals</p>`:""}
      </section>
      <div class="reviewConclusion"><b>${conclusion}</b></div>
      <div class="flex"><small>Sample means only · No missing values filled</small><button id="fullAudit">Inspect station contributions</button></div>`);
    $("fullAudit").onclick=()=>trend(catalog.lead,kind);
  }catch{if(token===request)error()}
}

async function trend(pair,kind="archive",focus=""){
  const token=++request;
  mode(false,kind==="masked"?"Simulation":kind==="control"?"Shared sample":"Archive");
  filter="";
  $("view").textContent="Calculating the two panels…";
  try{
    const {res,result}=await requestAudit(pair,kind);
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
    trace(response);catalogRuntime=$("runtime").textContent;
    archivePair=catalog.lead;
    $("investigate").onclick=investigate;
    $("replay").onclick=()=>replayView();
    $("review").onclick=()=>morningReview();
    $("live").onclick=liveView;
    $("network").onclick=networkView;
    $("explore").onclick=explorer;
    $("lab").onclick=labView;
    $("trend").onclick=()=>trend(archivePair);
    document.querySelector("nav").addEventListener("click",()=>window.scrollTo(0,0));
    if(location.hash==="#live")liveView();
    else if(location.hash==="#review")morningReview();
    else networkView();
  }catch{
    $("view").innerHTML='Could not load the archive. <button id="reload">Reload</button>';
    $("reload").onclick=()=>location.reload();
  }
}

// Natural Earth 1:50m populated places, projected into the coastline SVG in index.html.
const cities={Delhi:[168,64],Mumbai:[120,179],Bengaluru:[171,252],Hyderabad:[181,199],
              Kolkata:[290,137],Lucknow:[208,86]};
const pct=n=>fmt(n*100,1)+"%";
let city="Delhi",season="winter",browseCity="All",browseSeason="winter",labScenario="block6";
function page(tab,label){
  request++;
  mode(false,label);
  $("trend").setAttribute("aria-pressed",false);
  $(tab).setAttribute("aria-pressed",true);
  $("mode").textContent=label;
  $("runtime").textContent=catalogRuntime;
}
function openRun(id){
  episode=Number(id);
  peer=0;
  window.scrollTo(0,0);
  investigate();
}
function networkView(){
  page("network","Historical archive · India · 2025 · IST");
  const net=catalog.network, rows=net.comparisons;
  const current=rows.filter(r=>r.season===season);
  const total=f=>current.reduce((n,r)=>n+f(r),0);
  const compare=(c,s)=>rows.find(r=>r.city===c&&r.season===s);
  const r=compare(city,season);
  const cases=catalog.episodes.filter(e=>e.city===city&&e.season===season);
  const longest=cases[0];
  const evidence=net.strata.filter(v=>v.city===city&&v.season===season);

  const stats=net.graph.find(x=>x.city===city&&x.season===season);
  const range=season==="winter"?"November – December":"April – May";
  const cards=[[total(x=>x.stations),"Monitoring stations"],[total(x=>x.episodes),"Repeated-value episodes"],
    [total(x=>x.strict.distortion_ge10),"Turnover effects ≥10 µg/m³"],[total(x=>x.both_end_ist_and_rising.length),"Reversals under both rules"]];
  $("view").innerHTML=`<div class="title"><div><h1>Can you trust the air-quality trend?</h1><p>Six cities · ${range} 2025 · PM2.5 monitoring</p></div>
    <div class="switch"><button id="summer" aria-pressed="${season==="summer"}">Apr–May</button><button id="winter" aria-pressed="${season==="winter"}">Nov–Dec</button></div></div>
    <div class="stack"><div class="tiles">${cards.map(([n,title])=>`<section><b class="big">${n}</b><span>${title}</span></section>`).join("")}</div>
    <div class="networkGrid">
    <section class="map"><h2>Monitoring network</h2><p>Select a city to inspect its evidence</p>
    <div class="geo">${$("geography").innerHTML}
    ${Object.entries(cities).map(([loc,[x,y]])=>`<button class="pin" style="left:${100*x/396}%;top:${100*y/348}%" aria-pressed="${city===loc}" data-city="${loc}"><span class="${["Mumbai","Delhi"].includes(loc)?"west":""}">${loc}</span></button>`).join("")}</div>
    <small>City locations · Natural Earth · No station coordinates</small></section>
    <section class="cityReport"><div class="flex"><h2>${city}</h2><span class="badge">${r.stations} stations</span></div>
    <p>${fmt(r.station_hours)} station-hours · ${pct(r.incomplete/r.station_hours)} incomplete</p>
    <div class="feature"><div class="label">${longest?"Longest repeated reading":"Channel review"}</div>
    ${longest?`<h2>${station(longest.site)}</h2><div class="big">${longest.n_quarters/4} h <small>at ${fmt(longest.pm)} µg/m³</small></div>
    <p>${longest.n_quarters} consecutive readings · ${clock(longest.first_label)}</p>
    <button id="featured" class="primary">Investigate episode →</button>`:"No run reached 12 identical labels."}</div>
    <div class="flex"><b>${r.episodes} flagged episodes</b><button id="browse">View episodes →</button></div>
    <div class="line"><h3>Missing quarters by peer pollution</h3>
    <div class="twins">${evidence.map(e=>`<div><small>${e.high?"Highest fifth":"Lower four fifths"}</small><b class="big">${fmt(100*e.fraction_missing,2)+"%"}</b></div>`).join("")}</div>
    <small>Peer threshold ${fmt(evidence[0].threshold)} µg/m³ · Association only</small></div></section>
    <section class="seasonPanel"><h2>Seasonal comparison</h2><p>Hours with at least 10 µg/m³ of change from station turnover</p>
    <div class="legend"><span class="teal">Nov–Dec</span><span class="amber">Apr–May</span></div>
    ${Object.keys(cities).map(loc=>`<button class="compareCity" data-city="${loc}" aria-pressed="${loc===city}"><b>${loc}</b><div>${["winter","summer"].map(s=>{
      const count=compare(loc,s).strict.distortion_ge10;
      return `<div class="track"><i style="width:${100*count/Math.max(...rows.map(v=>v.strict.distortion_ge10))}%"></i><span>${count}</span></div>`;
    }).join("")}</div></button>`).join("")}
    <small>Counts use four quarters per hour. Available comparisons differ by city.</small></section>
    </div>
    <section><h2>${city} · Evidence behind the numbers</h2>
    <div class="twins"><div><p>Panel changes reached 10 µg/m³ in <b>${r.strict.distortion_ge10} of ${fmt(r.strict.comparable)}</b> supported adjacent hours. Allowing three valid quarters changes that to <b>${r.min3.distortion_ge10} of ${fmt(r.min3.comparable)}</b>.</p>
    <p>${r.strict.reversals} material direction reversals under the strict rule. ${r.both_end_ist_and_rising.length} also held under the relaxed rule.</p></div>
    <div><p>${stats?`${stats.evaluated_edges} historical station pairs · ${fmt(stats.exceedances)} of ${fmt(stats.pair_hours)} pair-hours exceeded their historical thresholds.`:"No qualifying historical pairs."}</p>
    <p>Real local variation can also explain unusual readings. A flag calls for review and cannot identify a faulty sensor.</p></div></div>
    <details><summary>How to read the comparison</summary><p>Both seasons use the same stations with source rows in at least 90% of hours in each season. A repeat is at least 12 consecutive identical quarter-hour readings. Turnover is the difference between all-reporting and same-site changes. A reversal requires opposite signs, both beyond ±5 µg/m³. The peer proxy excludes the target and requires three available peers with at least three valid quarters each.</p></details></section></div>`;
  document.querySelectorAll("[data-city]").forEach(btn=>btn.onclick=()=>{
    const selector=btn.classList.contains("pin")?".pin":".compareCity";
    city=btn.dataset.city;networkView();
    document.querySelector(selector+'[aria-pressed="true"]').focus({preventScroll:true});
  });
  for(const id of ["winter","summer"])$(id).onclick=()=>{season=id;networkView();$(id).focus()};
  if(longest)$("featured").onclick=()=>openRun(longest.id);
  $("browse").onclick=()=>{browseCity=city;browseSeason=season;explorer();window.scrollTo(0,0)};
  publish({mode:"network",season,city,comparisons:current,policy:"4/4 strict · 3/4 sensitivity"},
    current.map(v=>({location:v.city,stations:v.stations,episodes:v.episodes,incomplete:v.incomplete,
      station_hours:v.station_hours,strict_effects:v.strict.distortion_ge10,strict_pairs:v.strict.comparable,
      relaxed_effects:v.min3.distortion_ge10,relaxed_pairs:v.min3.comparable,robust_reversals:v.both_end_ist_and_rising.length})),
    `${city} · ${range} 2025. ${r.episodes} flagged episodes across ${r.stations} stations. ${r.strict.distortion_ge10} of ${r.strict.comparable} adjacent comparisons reached an absolute turnover effect of 10 µg/m³.`);
}
function explorer(){
  page("explore","Episode archive · India · 2025 · IST");
  $("view").innerHTML=`<div class="title"><div><h1>Repeated readings</h1><p>Explore runs of at least 12 consecutive identical PM2.5 readings.</p></div></div>
    <section><div class="filters"><label>City<select id="cities">${["All",...Object.keys(cities)].map(c=>`<option ${c===browseCity?"selected":""}>${c}</option>`).join("")}</select></label>
    <label>Period<select id="period"><option value="winter">Nov–Dec</option><option value="summer">Apr–May</option><option value="all">Both periods</option></select></label>
    <label>Station<input type="search" id="search" placeholder="Name or station ID"></label>
    <label>Review signals<select id="signals"><option value="">All repeats</option><option value="multiple signals">Multiple signals</option><option value="repeat">Repeat only</option></select></label></div>
    <p>Multiple signals means a repeat, a varying companion channel and an unusual historical peer difference.</p>
    <div id="runs"></div></section>`;
  $("period").value=browseSeason;
  function list(){
    browseCity=$("cities").value;browseSeason=$("period").value;
    const q=$("search").value.toLowerCase().trim();
    const results=catalog.episodes.filter(r=>(browseCity==="All"||r.city===browseCity)
      &&(browseSeason==="all"||r.season===browseSeason)&&(!$("signals").value||r.review===$("signals").value)
      &&(catalog.network.names[r.site]+" "+r.site).toLowerCase().includes(q)).sort((a,b)=>b.n_quarters-a.n_quarters);
    $("runs").innerHTML=`<p class="line" role="status">${results.length} episodes · longest first</p>`+
      (results.length?`<div class="scroll"><table><thead><tr><th>Station</th><th>City</th><th>First label</th><th>µg/m³</th><th>Duration</th><th>Unusual peer hours</th><th>Review</th></tr></thead><tbody>
      ${results.map(r=>`<tr><td><button data-run="${r.id}">${station(r.site)} ↗</button></td><td>${r.city}</td><td>${clock(r.first_label)}</td><td>${fmt(r.pm)}</td><td>${r.n_quarters/4} h</td><td>${r.hours_with_divergence}</td><td>${r.review}</td></tr>`).join("")}</tbody></table></div>`:"<p>No matches. Try another period or a shorter station name.</p>");
    document.querySelectorAll("[data-run]").forEach(b=>b.onclick=()=>openRun(b.dataset.run));
    if(results.length)publish({mode:"episodes",results,policy:"12 or more identical quarters"},results.map(r=>({...r,name:catalog.network.names[r.site]})),`${results.length} archived episodes for ${browseCity}, ${browseSeason} 2025, matching the selected filters.`);
    else $("actions").hidden=true;
  }
  for(const id of ["period","signals","cities","search"])$(id).oninput=list;
  list();
}
const scenarios={random10:"Random 10%",random30:"Random 30%",block3:"3-hour outage",block6:"6-hour outage",
  block12:"12-hour outage",shared6:"Three related sites · 6h",peak20:"Highest fifth missing"};
const methods={last:"Last reading",median:"Peer median",weighted:"Weighted peers"};
let catalogRuntime="",sample=0;
function labView(){
  page("lab","Offline experiment · Delhi · 15–31 Dec 2025 · IST");
  const lab=catalog.network.lab;
  if(!lab){
    $("view").textContent="No trial archive. Run python -m evaluation.reconstruct and rebuild the dashboard.";
    return;
  }
  const result=lab.trials[labScenario];
  const trial=result.examples[sample];
  const metrics=result.metrics;
  const scores=metrics.common;
  const smallest=Math.min(...Object.values(scores).map(m=>m.mae));
  const gate=lab.gate;
  $("view").innerHTML=`<div class="title"><div><h1>Reconstruction lab</h1><p>Hide recorded readings and compare three estimates against the original.</p></div>
    <span class="badge">Experimental · excluded from audits</span></div>
    <div class="stack"><section class="filters"><label>Loss scenario<select id="scenario">${Object.entries(scenarios).map(([key,v])=>`<option value="${key}" ${key===labScenario?"selected":""}>${v}</option>`).join("")}</select></label>
    <label>Archived test case<select id="sample">${options(result.examples.map((v,i)=>`${i+1}. ${catalog.network.names[v.site]} · ${clock(v.time)}`),sample)}</select></label></section>
    <div class="grid"><section><div class="flex"><h2>${station(trial.site)} · ${clock(trial.time)}</h2><small>Seed ${trial.seed}</small></div>
    <p>${trial.peers} fitted peers available · ${trial.age===null?"No recent reading":trial.age+"h since last visible reading"}</p>
    <div id="trial"></div></section>
    <section><h2>Mean absolute error</h2><p>Lower is better · ${fmt(scores.last.total)} shared targets</p>
    ${Object.entries(methods).map(([key,label])=>`<div class="line"><div class="flex"><b>${label}</b><b class="${scores[key].mae===smallest?"teal":""}">${fmt(scores[key].mae)} µg/m³</b></div>
    <div class="gauge"><i style="width:${100*scores[key].mae/Math.max(...Object.values(scores).map(m=>m.mae))}%"></i></div><small>Answered ${fmt(metrics.all[key].answered)} / ${fmt(metrics.all[key].total)}</small></div>`).join("")}</section></div>
    <section><h2>Where reconstruction breaks down</h2>
    <p>Across ${fmt(lab.targets)} attempted estimates at ${fmt(lab.distinct)} distinct station-hours, the answer depends on which observations disappear. Select a loss scenario to replay it.</p>
    <div class="scroll"><table><thead><tr><th>Scenario</th><th>Last MAE</th><th>Median MAE</th><th>Weighted MAE</th><th>Weighted bias</th><th>Interval coverage</th></tr></thead>
    <tbody>${Object.entries(scenarios).map(([key,label])=>{
      const v=lab.trials[key].metrics;
      return `<tr><td><button data-scenario="${key}" aria-pressed="${key===labScenario}">${label}</button></td>
      ${Object.keys(methods).map(m=>`<td>${fmt(v.common[m].mae)}</td>`).join("")}
      <td>${signed(v.all.weighted.bias)}</td><td>${pct(v.all.weighted.coverage)}</td></tr>`;
    }).join("")}</tbody></table></div>
    <p>MAE uses cases answered by every method. Bias and interval coverage use all weighted answers. Errors in µg/m³. The intervals target 90% coverage.</p>
    <div class="soft"><b>Why the estimates stay separate</b><p>On validation blocks, weighted peers reduced error from ${fmt(gate.block_mae.scores.median)} to ${fmt(gate.block_mae.scores.weighted)} µg/m³. They misclassified ${pct(gate.direction_error.scores.weighted)} of trend directions versus ${pct(gate.direction_error.scores.matched)} for the same-site comparison.</p></div>
    <small>38 stations fitted on November data. Twelve evenly spaced examples per scenario replay stored predictions. No naturally missing label has a known answer.</small></section></div>`;
  function draw(state){
    const reveal=state===2,masked=state===1;
    const max=Math.max(1,...Object.keys(methods).map(m=>trial.bands[m]?.[1]??trial[m]??0),reveal?trial.truth:0);
    const action=["Hide & compare","Reveal original","Reset trial"][state];
    $("trial").innerHTML=`<div class="soft flex"><div><small>Recorded concentration</small><b class="big">${masked?"Hidden":fmt(trial.truth)+" µg/m³"}</b></div>
      <button id="advance" class="primary">${action}</button></div>`+
      (!state?"<p>The experiment withheld this measurement before estimating it. Replay the saved trial to inspect each answer.</p>":
      Object.entries(methods).map(([m,label])=>{
        const value=trial[m], band=trial.bands[m];
        if(value==null)return `<p>${label} abstained · ${esc(trial.abstention[m])}</p>`;
        return `<div class="line"><div class="flex"><b>${label}</b><b>${fmt(value)} µg/m³</b></div>
        <div class="interval">${band?`<i style="left:${100*band[0]/max}%;width:${100*(band[1]-band[0])/max}%"></i>`:""}<b style="left:${100*value/max}%"></b>${reveal?`<em style="left:${100*trial.truth/max}%"></em>`:""}</div>
        <small>${band?"90% interval "+fmt(band[0])+"–"+fmt(band[1])+(band[2]==="pooled"?" · pooled":""):"Interval unavailable"}${reveal?" · error "+signed(value-trial.truth):""}</small></div>`;
      }).join("")+`<p>Dot = estimate · shaded band = empirical interval${reveal?" · orange line = recorded value":""}</p>`);
    $("advance").onclick=()=>{draw((state+1)%3);$("advance").focus({preventScroll:true})};
    $("actions").hidden=true;
    if(reveal)publish({mode:"holdout",scenario:labScenario,trial,metrics,policy:"Offline synthetic loss · 38 training sites"},
      Object.keys(methods).map(m=>({method:m,time:trial.time,site:trial.site,truth:trial.truth,estimate:trial[m],lower:trial.bands[m]?.[0],upper:trial.bands[m]?.[1]})),
      `${scenarios[labScenario]} · ${trial.site} · ${trial.time}. Recorded ${fmt(trial.truth)} µg/m³. Estimates are offline tests only.`);
  }
  draw(0);
  function select(key){labScenario=key;sample=0;labView();$("scenario").focus()}
  $("scenario").onchange=e=>select(e.target.value);
  $("sample").onchange=e=>{sample=+e.target.value;labView();$("sample").focus()};
  document.querySelectorAll("[data-scenario]").forEach(b=>b.onclick=()=>{select(b.dataset.scenario);window.scrollTo(0,0)});
}

function replayChart(rows, label=clock){
  const top=Math.ceil(Math.max(1,...rows.flatMap(r=>[r.pm,r.other_median]))/50)*50;
  const x=i=>44+620*i/Math.max(1,rows.length-1);
  const y=v=>176-156*v/top;
  function line(key,color){
    let path="",connected=false,points="";
    rows.forEach((r,i)=>{
      if(r[key]==null){connected=false;return}
      path+=(connected?"L":"M")+x(i)+" "+y(r[key]);
      connected=true;
      if(rows.length<25 || i===rows.length-1 || rows[i+1][key]==null)points+=`<circle cx="${x(i)}" cy="${y(r[key])}" r="3" fill="${color}"/>`;
    });
    return `<path d="${path}" fill="none" stroke="${color}" stroke-width="3"/>${points}`;
  }
  return `<svg viewBox="0 0 684 210" width="100%" role="img" aria-label="PM2.5 and the same-time median across other Delhi stations, through the selected time">
    ${[0,top/2,top].map(v=>`<path stroke="#d9e4e4" d="M44 ${y(v)}H664"/><text x="36" y="${y(v)+5}" text-anchor="end">${v}</text>`).join("")}
    ${line("other_median","#8495ac")}${line("pm","#00816f")}
    ${rows.map((r,i)=>r.event==="opened"?`<path stroke="#ba5a10" stroke-dasharray="5 4" d="M${x(i)} 10V176"/>`:"").join("")}
    <text x="44" y="202">${label(rows[0].time)}</text><text x="664" text-anchor="end" y="202">${label(rows.at(-1).time)}</text>
  </svg>`;
}

async function replayView(key="alipur"){
  page("replay","Historical replay · Delhi · 2025 · IST");
  const token=request;
  $("view").textContent="Preparing quarter-hour replay…";
  let data;
  try{
    const res=await fetch("/episodes?replay="+key);
    if(!res.ok)throw Error();
    data=await res.json();
    if(token!==request)return;
    trace(res);
  }catch{
    if(token===request)$("view").textContent="Replay unavailable. Select Replay to retry.";
    return;
  }
  const {frames,site,threshold}=data;
  $("view").innerHTML=`<div class="stack">
    <div class="title"><h1>When should we investigate?</h1>
      <select id="windowChoice" aria-label="Replay window">
        <option value="alipur">Alipur · 18 Nov</option><option value="rohini">Rohini · 14 Dec</option>
        <option value="control">Alipur · 11 Nov · Control</option>
      </select></div>
    <section><div class="flex"><b id="ticker"></b>
      <div class="transport"><button class="primary" id="play">Play</button><button id="step">+15 min</button>
      <button id="nextEvent">Next event</button><button id="restart">Restart</button>
      <select id="speed" aria-label="Playback speed"><option value="1000">1 slot/s</option><option value="250" selected>4 slots/s</option><option value="62.5">16 slots/s</option></select></div>
    </div><progress id="elapsed" aria-label="Replay progress" max="${frames.length}"></progress>
    <small>Recorded observations · Playback pauses when ${threshold} consecutive quarter-hour PM2.5 readings match exactly. A missing value breaks the sequence.</small></section>
    <div class="grid"><div class="stack"><section><div class="flex"><h2>${station(site)}</h2><small>PM2.5 · µg/m³</small></div>
      <div class="replayNumbers" id="numbers"></div><div id="plotReplay"></div>
      <small>Median across other reporting Delhi stations at each step, shown with at least three readings. A dashed marker indicates an alert.</small></section>
      <section id="channelsReplay"></section></div>
      <aside class="stack"><section><div id="statusReplay" role="status"></div><div id="handoff"></div></section>
      <section><h2>Incident timeline</h2><div id="timeline"></div></section></aside></div></div>`;
  let index=0,playing=false;
  $("windowChoice").value=key;
  $("windowChoice").onchange=e=>replayView(e.target.value);
  function pause(){
    clearInterval(playback);
    playing=false;
    $("play").textContent="Play";
  }
  function render(){
    const rows=frames.slice(0,index+1), current=rows.at(-1), done=index===frames.length-1;
    const events=rows.filter(r=>r.event), opened=events.findLast(r=>r.event==="opened");
    if(done || current.event==="opened")pause();
    $("ticker").textContent=clock(current.time)+" IST"+(done?" · Complete":"");
    $("elapsed").value=rows.length;
    for(const id of ["play","step","nextEvent"])$(id).disabled=done;
    $("numbers").innerHTML=`<div><small class="teal">● Station</small><b class="big teal">${fmt(current.pm)}</b></div>
      <div><small>● Median · ${current.other_sites} sites</small><b class="big">${fmt(current.other_median)}</b></div>
      <div><small>Identical readings</small><b class="big">${current.count}</b></div>`;
    $("plotReplay").innerHTML=replayChart(rows);
    const active=current.count>=threshold;
    const lastRun=opened&&!active?rows.findLast(r=>r.count>=threshold):current;
    $("channelsReplay").innerHTML=`<h2>Companion channels</h2><p>${lastRun.count?
      `Distinct values over ${lastRun.count} readings at ${fmt(lastRun.pm)} µg/m³ · ${clock(lastRun.run_start)} to ${clock(lastRun.time)}`:"Waiting for a PM2.5 reading"}</p>
      <div class="flex">${["PM10","NO₂","Temperature","Humidity"].map((label,i)=>
        `<span>${label} <b>${lastRun[["pm10","no2","temperature","humidity"][i]+"_distinct"]}</b></span>`).join("")}</div>`;
    const status=opened?"Review required":done?"No alert in this window":"Monitoring";
    $("statusReplay").innerHTML=`<h2 class="${opened?"amber":"teal"}">${status}</h2>`+
      (opened?`<b>${opened.incident}</b><p>${active?"PM2.5 is repeating.":"The sequence stopped. The incident remains open."} Compare the other channels and verify the station log before excluding any readings.</p>`:
        `<p>${current.pm==null?"No PM2.5 reading at this time.":`${current.count} of ${threshold} matching readings.`} A repeat is a review signal, not a fault diagnosis.</p>`);
    const labels={opened:"Review opened",continued:"Still repeating",interrupted:"Gap · continuity lost",changed:"Value changed"};
    $("timeline").innerHTML=events.slice().reverse().map(r=>`<div class="replayEvent"><small>${clock(r.time)} IST</small><br><b>${labels[r.event]}</b>
      ${r.count>=threshold?`<br>${r.count} readings at ${fmt(r.pm)} µg/m³`:""}</div>`).join("")||"<small>No events yet.</small>";
    if(done && opened){
      const run=catalog.episodes.find(r=>r.site===site && r.first_label===opened.run_start);
      if(run){
        $("handoff").innerHTML='<button class="primary" id="fullRun">Investigate full episode →</button>';
        $("fullRun").onclick=()=>openRun(run.id);
      }
    }else if(opened){
      $("handoff").innerHTML='<button id="checkLive">Check live stations →</button>';
      $("checkLive").onclick=()=>{window.scrollTo(0,0);liveView()};
    }else $("handoff").replaceChildren();
    publish({mode:"historical-replay",site,threshold,status,frames:rows},rows,
      `${station(site)} · ${current.time} IST · ${status} · ${opened?opened.incident:"No incident"} · ${current.count} consecutive matching readings. Historical replay only.`);
  }
  function play(){
    playing=true;
    $("play").textContent="Pause";
    playback=setInterval(()=>{if(token===request){index++;render()}},Number($("speed").value));
  }
  $("play").onclick=()=>playing?pause():play();
  $("speed").onchange=()=>{if(playing){pause();play()}};
  $("step").onclick=()=>{pause();index++;render()};
  $("nextEvent").onclick=()=>{
    pause();
    do{index++}while(index<frames.length-1&&!frames[index].event);
    render();
  };
  $("restart").onclick=()=>{pause();index=0;render()};
  render();
}

const localTime=new Intl.DateTimeFormat("en-GB",{day:"numeric",month:"short",hour:"2-digit",minute:"2-digit",timeZone:"Asia/Kolkata"});
const ist=t=>t?localTime.format(new Date(t)):"—";
const minutes=n=>n==null?"—":fmt(n,1)+" min";
function channelPlot(channel){
  if(!channel.count)return "";
  const {series,minimum,maximum}=channel;
  const x=i=>series.length===1?75:4+142*i/(series.length-1);
  const y=v=>minimum===maximum?19:34-30*(v-minimum)/(maximum-minimum);
  const dots=series.map((v,i)=>v==null?"":`<circle cx="${x(i)}" cy="${y(v)}" r="2"/>`).join("");
  return `<svg viewBox="0 0 150 38" aria-hidden="true" width="100%">
    <path d="${path(series,x,y)}" fill="none" stroke="currentColor" stroke-width="2"/>${dots}</svg>`;
}

function companionPanel(c){
  const e=c.companions;
  if(!e)return '<p class="muted">No companion evidence saved for this incident yet.</p>';
  const {times,channels}=e;
  const varied=channels.filter(ch=>ch.distinct>1).length;
  const comparable=channels.filter(ch=>ch.count>=2).length;
  const reporting=channels.filter(ch=>ch.count>0).length;
  const repeat=c.kind==="repeat";
  const finding=repeat?(comparable?`${varied} of ${comparable} comparable channels varied while PM2.5 repeated.`:
    "Too few aligned readings to assess variation."):
    `${reporting} of ${channels.length} channels reported during the PM2.5 gap.`;
  const header=`<h3>Companion channels</h3><b>${finding}</b>
    <p>${ist(times[0])} – ${ist(times.at(-1))} IST · ${times.length} quarter-hours · Same location</p>
    ${e.cutoff!==c.last_seen?`<p class="amber">Using earlier evidence from ${ist(e.cutoff)} IST.</p>`:""}`;
  return `<div class="companion">${header}
    ${channels.map(ch=>`<div class="channelLine">
      <div><b>${esc(ch.label)}</b><small>${ch.count?`${fmt(ch.minimum)}${ch.maximum===ch.minimum?"":` to ${fmt(ch.maximum)}`} ${esc(ch.units)}`:esc(ch.status)}</small></div>
      <div>${channelPlot(ch)}</div>
      <div><b>${ch.count}/${times.length}</b><small>${ch.count?`${ch.distinct} distinct`:"Unavailable"}</small></div>
    </div>`).join("")}
    <small>Each line has its own scale. Gaps indicate unavailable observations. These comparisons cannot establish the cause.</small>
    <details><summary>Inspect aligned readings</summary><div class="scroll"><table>
      <thead><tr><th>End · IST</th><th>PM2.5</th>${channels.map(ch=>`<th>${esc(ch.label)}<br>${esc(ch.units)}</th>`).join("")}</tr></thead>
      <tbody>${times.map((t,i)=>`<tr><td>${ist(t)}</td><td>${repeat?fmt(c.pm25):"—"}</td>${channels.map(ch=>`<td>${fmt(ch.series[i])}</td>`).join("")}</tr>`).join("")}</tbody>
    </table></div>
    <small>PM2.5 in µg/m³ · Source poll ${ist(e.cutoff)} IST<br>${esc(e.archive)}</small>
    </details></div>`;
}

function briefing(c){
  if(!c.brief)return "";
  const b=c.brief, m=b.comparison;
  const ref=esc(c.pk+"/"+c.id);
  return `<div class="analyst" data-case="${ref}">
    <div class="flex"><h3>Analyst briefing</h3><small>${b.assessment==="current"?"Assessed":"Earlier evidence"} · ${ist(c.last_seen)} IST</small></div>
    <ul>${b.findings.map(t=>`<li>${esc(t)}</li>`).join("")}</ul>
    <div class="nextCheck"><b>Next check</b><p>${esc(b.action)}</p></div>
    <small>${esc(b.limitation)}</small>
    ${m?`<details class="briefSources"><summary>How the comparison was calculated</summary>
      <p>${m.method==="exit contribution"?
        `The last complete hour at ${ist(m.start)} averaged ${fmt(m.target_pm25)} µg/m³ at this location. Its departure contributed ${signed(m.effect)} to the network change of ${signed(m.observed)} µg/m³ by ${ist(m.end)}.`:
        `At ${ist(m.end)}, the mean across ${m.counts[1]} locations was ${fmt(m.mean)} µg/m³. Removing this location’s ${fmt(m.target_pm25)} leaves ${fmt(m.without)} µg/m³.`}</p>
      ${m.nearby.length?`<h4>Nearest reporting locations · ${ist(m.end)}</h4>
        ${m.nearby.map(r=>`<div class="briefRow"><span>${esc(r.name)}</span><b>${fmt(r.km,1)} km · ${fmt(r.pm25)} µg/m³</b></div>`).join("")}`:""}
      ${m.peers.length?`<h4>Historical peers · ${ist(m.peer_hour)}</h4>
        <p>Against this location’s ${fmt(m.target_pm25)} µg/m³. Orange labels mark differences above the pair’s historical 99th percentile on the log scale.</p>
        ${m.peers.map(r=>`<div class="briefRow"><span>${esc(r.name)}<small>Correlation ${fmt(r.rho,3)} · ${r.support} training hours</small></span>
         <b class="${r.unusual?"amber":""}">${fmt(r.pm25)} µg/m³<small>${r.unusual?"Above threshold":"Within threshold"}</small></b></div>`).join("")}`:""}
      <small>February–March 2025 reference · Matched by station and operator. Historical relationships can change.</small>
    </details>`:""}
    <div class="briefButtons"><button data-brief="copy">Copy briefing</button><button data-brief="json">Evidence JSON ↓</button>
    ${m?'<button data-brief="audit">Inspect hour pair ↑</button>':""}</div>
  </div>`;
}

function incidentCard(c,cutoff){
  const repeat=c.kind==="repeat", peak=c.peak;
  const note=repeat
    ?`${c.count} readings at ${fmt(c.pm25)} µg/m³ from ${ist(c.start)} to ${ist(c.last_end)}. Threshold reached ${ist(c.threshold_end)}.`
    :`Measurement age at assessment was ${minutes(c.age_minutes)}. Median across ${c.peer_sites} other locations was ${minutes(c.peer_age_minutes)}.`;
  return `<div class="caseNote"><div class="flex"><b>${repeat?"Repeated PM2.5":"Reporting delay"}</b>
    <span class="badge">${esc(c.status)}</span></div>${briefing(c)}
    ${c.brief?"":`<p>${note}</p>`}
    ${peak?`<p>Largest difference ${signed(peak.difference)} µg/m³ at ${ist(peak.end)} against a median of ${fmt(peak.peer_pm25)} across ${peak.peer_sites} locations.</p>`:""}
    ${c.status==="interrupted"?'<p>A gap broke the sequence. Recovery is unconfirmed.</p>':""}
    <small>First seen ${ist(c.first_seen)} · Last seen ${ist(c.last_seen)} · ${c.polls} ${c.polls===1?"check":"checks"}</small>
    ${c.status==="active"&&c.last_seen!==cutoff?'<p class="amber">Awaiting a fresh assessment.</p>':""}
    ${companionPanel(c)}
    <details><summary>Evidence references</summary><small>${esc(c.pk)} / ${esc(c.id)}<br>First poll · ${esc(c.first_archive)}<br>Latest evidence · ${esc(c.archive)}</small></details></div>`;
}

function liveView(){
  page("live","Live monitor · Delhi · IST · CPCB via OpenAQ");
  document.querySelector("footer").hidden=true;
  const token=request;
  let snapshot, selected, inspectTime, busy=false;
  $("runtime").textContent="";
  $("view").innerHTML=`<div class="stack" id="monitor">
    <div class="flex"><div><h1>Delhi station health</h1><p id="sync">Reading the latest poll…</p></div>
    <button class="primary" id="refresh">Refresh now</button></div>
    <div id="feedError" role="status" hidden></div>
    <details id="pipeline" hidden><summary>How AWS runs this check</summary>
      <div class="pipelineGrid">
        <div><small>01 · Schedule</small><b>EventBridge Scheduler</b>Triggers a poll every 15 minutes.</div>
        <div><small>02 · Check</small><b>AWS Lambda</b>Checks Delhi readings from OpenAQ.</div>
        <div><small>03 · Save</small><b>S3 + DynamoDB</b>Stores the poll and updates incidents.</div>
        <div><small>04 · Review</small><b>API Gateway + Lambda</b>Returns the assessment through a signed request.</div>
      </div>
      <p id="pipelineStatus"></p>
    </details>
    <div id="liveBody" hidden><div class="stack">
      <div id="feedWarning" hidden class="warning"></div>
      <div class="tiles" id="feedStats"></div>
      <section id="impact"></section>
      <div id="queue"></div>
      <div class="liveGrid">
        <section class="stationPanel"><div class="flex"><h2>Stations</h2><small id="matches"></small></div>
          <div class="liveFilters"><input type="search" id="stationQuery" placeholder="Find a station" aria-label="Find a station">
            <select id="healthFilter" aria-label="Filter stations"><option value="all">All sensors</option>
            <option value="active">Active incidents</option><option value="old">3 h or older</option><option value="missing">No reading</option></select></div>
          <div class="liveRow liveHeading"><span>Station</span><span>µg/m³</span><span>Age</span></div>
          <div id="stationList"></div></section>
        <section id="stationFocus"></section>
      </div>
      <small>PM2.5 · µg/m³ · Measurement periods end at the displayed IST times. All ages are calculated at refresh.
      A delay or repeat calls for review and cannot establish a sensor fault.</small>
    </div></div></div>`;
  let pinnedEnd=null, currentImpact=null;
  function stationImpact(){
    const el=$("stationImpact");
    if(!el)return;
    const s=snapshot.sensors.find(r=>r.sensor===selected);
    el.textContent="";
    if(!s||!currentImpact?.supported)return;
    const {start,end,rows}=currentImpact;
    const row=rows.find(r=>r.site===s.location);
    const role=row?({exit:"Earlier hour only",entry:"Later hour only",matched:"Present in both hours"})[row.kind]:"Neither hour complete";
    el.textContent=ist(start)+" → "+ist(end)+" · "+role+
      (row?" · "+signed(row.delta)+" µg/m³ contribution to the observed change.":".");
  }
  function showImpact(){
    const {pairs,locations,minimum}=snapshot.impact;
    const supported=pairs.filter(p=>p.supported);
    const latest=supported[0];
    const largest=supported.reduce((a,b)=>!a||Math.abs(b.turnover)>Math.abs(a.turnover)?b:a,null);
    const expired=pinnedEnd&&!pairs.some(p=>p.end===pinnedEnd);
    if(expired)pinnedEnd=null;
    const pair=pairs.find(p=>p.end===pinnedEnd)||latest||pairs[0];
    currentImpact=pair;
    stationImpact();
    const panel=$("impact");
    const open=$("impactDetail")?.open;
    const sharedOpen=$("sharedImpact")?.open;
    const label=p=>ist(p.start)+" → "+ist(p.end);
    panel.innerHTML=`<div class="flex"><div><h2>Did station coverage change the trend?</h2>
      <small>Delhi · PM2.5 in µg/m³ · Hours ending in IST</small></div>
      <div class="impactControls"><select id="impactPair" aria-label="Compare hours">
      <option value="">Latest supported hours</option>
      ${pairs.map(p=>`<option value="${p.end}">${label(p)}${p.supported?"":" · Limited"}</option>`).join("")}
      </select><button id="largestImpact" ${largest?"":"disabled"}>Largest coverage effect</button></div></div>
      <div id="impactResult"></div>`;
    $("impactPair").value=pinnedEnd||"";
    $("impactPair").onchange=e=>{pinnedEnd=e.target.value||null;showImpact();$("impactPair").focus()};
    $("largestImpact").onclick=()=>{pinnedEnd=largest.end;showImpact();$("largestImpact").focus()};
    const out=$("impactResult");
    if(!pair){out.textContent="Waiting for two complete hours.";return}
    const [a,b,c]=pair.counts;
    const selection=`<div class="impactPeriod"><b>${label(pair)}</b> · ${a} → ${b} of ${locations} locations · ${c} in both hours</div>`;
    const rules=`Each location needs all four quarter-hours. Both hours need at least ${minimum} locations, with at least five shared and 50% overlap across the union. Late readings can revise the comparison.`;
    if(!pair.supported){
      out.innerHTML=selection+`<p class="warning">Insufficient coverage for a reliable comparison.</p><p>${rules}</p>`;
      return;
    }
    const [x,y,u,v]=pair.means;
    const delta=(n,base)=>`${signed(n)}${base>0?` <small>(${signed(100*n/base)}%)</small>`:""}`;
    const changes=pair.rows.filter(r=>r.kind!=="matched");
    const names=new Map(snapshot.sensors.map(s=>[s.location,s.name]));
    const full=pair.rows.map(r=>({...r,station:names.get(r.site)}));
    const count=kind=>changes.filter(r=>r.kind===kind).length;
    const outcome=pair.reversal?"Direction reverses when coverage is held fixed.":
      pair.status==="direction uncertain"?"Direction uncertain. At least one change is within ±5 µg/m³.":
      `Both comparisons show a ${pair.observed>0?"rise":"fall"}.`;
    const explanation=changes.length===0?"The same locations reported in both hours.":
      Math.abs(pair.turnover)<0.005?"Entries and exits had a negligible net effect.":
      `Changing coverage shifted the all-location change ${pair.turnover>0?"up":"down"} by ${fmt(Math.abs(pair.turnover))} µg/m³.`;
    const siteTable=rows=>`<div class="scroll"><table><thead><tr><th>Location</th><th>Coverage</th><th>Earlier</th><th>Later</th><th>Contribution</th></tr></thead>
      <tbody>${rows.map(r=>`<tr><td><button data-location="${r.site}">${esc(r.station)}</button></td>
        <td>${({matched:"Both",exit:"Earlier only",entry:"Later only"})[r.kind]}</td>
        <td data-heading="Earlier">${fmt(r.before)}</td><td data-heading="Later">${fmt(r.after)}</td><td data-heading="Contribution"><b>${signed(r.delta)}</b></td></tr>`).join("")}</tbody></table></div>`;
    out.innerHTML=selection+`
      ${expired?'<p>The selected hours left the rolling window. Showing the latest supported pair.</p>':""}
      ${!pinnedEnd&&pair!==pairs[0]?'<small>Newer hours have insufficient coverage.</small>':""}
      <div class="impactMetrics">
      <div>All reporting locations<b class="big">${delta(pair.observed,x)}</b><small>${fmt(x)} → ${fmt(y)} µg/m³</small></div>
      <div>Same locations only<b class="big">${delta(pair.matched,u)}</b><small>${fmt(u)} → ${fmt(v)} µg/m³</small></div>
      <div>Coverage effect<b class="big">${signed(pair.turnover)}</b><small>${count("exit")} left (${signed(pair.exit)}) · ${count("entry")} joined (${signed(pair.entry)})</small></div></div>
      <p class="impactVerdict"><b>${outcome}</b> ${explanation}</p>
      <details id="impactDetail" ${open?"open":""}><summary>Inspect contributions · ${changes.length} locations changed coverage</summary>
      <p>Same-location change + departures + arrivals = all-location change. Each percentage uses its own earlier mean. Select a location to inspect its readings.</p>
      ${changes.length?siteTable(full.filter(r=>r.kind!=="matched")):""}
      <details id="sharedImpact" ${sharedOpen?"open":""}><summary>Shared locations · ${c}</summary>${siteTable(full.filter(r=>r.kind==="matched"))}</details>
      <p>${rules} Entries and exits describe data availability. No missing value is estimated.</p>
      <div class="impactControls"><button id="impactCsv">Contributions CSV ↓</button><button id="impactJson">Evidence JSON ↓</button></div>
      </details>`;
    out.querySelectorAll("[data-location]").forEach(button=>button.onclick=()=>{
      const sensor=snapshot.sensors.find(s=>s.location===Number(button.dataset.location));
      select(sensor.sensor);
      $("stationFocus").scrollIntoView({block:"start"});
    });
    const evidence={data:{mode:"live-impact",source:"CPCB via OpenAQ v3",units:"PM2.5 µg/m³",timezone:"UTC",
      cutoff:snapshot.cutoff,locations,minimum,policy:rules,...pair,rows:full},rows:full};
    $("impactCsv").onclick=()=>download("csv",evidence);
    $("impactJson").onclick=()=>download("json",evidence);
  }
  function active(id){return snapshot.incidents.some(c=>c.sensor_id===id&&c.status==="active")}
  function select(id){
    selected=id;
    inspectTime=null;
    renderList();
    detail();
    if(matchMedia("(max-width:860px)").matches)$("stationFocus").scrollIntoView({block:"start"});
  }
  function renderList(){
    const filter=$("healthFilter").value, query=$("stationQuery").value.trim().toLowerCase();
    const rows=snapshot.sensors.filter(s=>s.name.toLowerCase().includes(query)&&
      (filter==="all"||filter==="active"&&active(s.sensor)||filter==="old"&&s.age>=180||filter==="missing"&&s.value==null));
    $("matches").textContent=rows.length+" of "+snapshot.sensors.length;
    $("stationList").innerHTML=rows.map(s=>`<button class="liveRow" data-sensor="${s.sensor}" aria-pressed="${s.sensor===selected}">
      <span>${esc(s.name.split(",")[0])}<small>${active(s.sensor)?"Active incident":!s.assessed?"Assessment pending":s.status!=="ok"?"Unavailable":s.age>=180?"Older reading":ist(s.latest)}</small></span>
      <b>${fmt(s.value)}</b><span class="${s.age>=180?"amber":""}">${minutes(s.age)}</span></button>`).join("")||"<p>No stations match.</p>";
  }
  function detail(){
    const s=snapshot.sensors.find(r=>r.sensor===selected);
    const cases=snapshot.incidents.filter(c=>c.sensor_id===selected);
    if(!s){
      $("stationFocus").innerHTML=`<h2>Absent from the latest poll</h2><p>Sensor ${selected}</p>`+
        cases.map(c=>incidentCard(c,snapshot.cutoff)).join("");
      return;
    }
    const rows=snapshot.times.map((time,i)=>({time,pm:s.pm[i],other_median:s.typical[i]}));
    $("stationFocus").innerHTML=`<div class="flex"><h2>${esc(s.name)}</h2>
      <a href="https://explore.openaq.org/locations/${s.location}" target="_blank" rel="noopener">OpenAQ ↗</a></div>
      <div class="replayNumbers"><div><small>Latest PM2.5</small><b class="big teal">${fmt(s.value)}</b></div>
      <div><small>Reading age</small><b class="big">${minutes(s.age)}</b></div>
      <div><small>Internal gaps</small><b class="big">${fmt(s.gaps)}</b></div></div>
      <small>Period end ${ist(s.latest)} · Sensor ${s.sensor} · ${s.assessed?"Assessed":"Assessment pending"}</small>
      ${s.aligned?`<div class="monitorChart">${replayChart(rows,ist)}</div><div class="flex"><b class="teal">● Station</b><span class="peerKey">● Other locations’ median</span><small>24 hours</small></div>
        <input id="inspectTime" type="range" min="0" max="95" aria-label="Inspect measurement period"><output id="pointReading" for="inspectTime"></output><p>Each point uses the same quarter-hour. The median requires five other locations. Blank periods have no usable value.</p>`:
        `<p class="warning">${s.status==="ok"?"Cadence differs from the 15-minute grid.":s.status==="no_usable_data"?"No usable measurements in this poll.":"Source check unsuccessful."}</p>`}
      <h3 class="evidenceTitle">Location contribution</h3><p id="stationImpact"></p>
      <h3 class="evidenceTitle">Incident evidence</h3>
      ${cases.map(c=>incidentCard(c,snapshot.cutoff)).join("")||"<p>No active or recently observed incidents.</p>"}`;
    stationImpact();
    const slider=$("inspectTime");
    if(slider){
      const show=()=>{
        const r=rows[Number(slider.value)];
        $("pointReading").textContent=ist(r.time)+" IST · Station "+fmt(r.pm)+" · Median "+fmt(r.other_median)+" µg/m³";
      };
      slider.value=Math.max(0,snapshot.times.indexOf(inspectTime||s.latest));
      slider.oninput=()=>{inspectTime=snapshot.times[Number(slider.value)];show()};
      show();
    }
  }
  function render(){
    const {sensors,incidents,cutoff,poll_age}=snapshot;
    sensors.sort((a,b)=>Number(active(b.sensor))-Number(active(a.sensor))||(b.age??Infinity)-(a.age??Infinity)||a.name.localeCompare(b.name));
    if(!sensors.some(s=>s.sensor===selected)&&!incidents.some(c=>c.sensor_id===selected))
      selected=incidents[0]?.sensor_id??sensors[0]?.sensor;
    const count=incidents.filter(c=>c.status==="active").length;
    const available=sensors.filter(s=>s.value!=null).length;
    const cards=[[available+" / "+sensors.length,"Sensors with readings"],[minutes(snapshot.median_age),"Median reading age"],
      [sensors.filter(s=>s.age>=180).length,"Readings ≥ 3 h old"],[count,"Active incidents"]];
    $("feedStats").innerHTML=cards.map(([v,name])=>`<section><b class="big">${v}</b>${name}</section>`).join("");
    $("sync").textContent=`Poll ${ist(cutoff)} IST · Checked ${ist(snapshot.read_at)} · Refreshes every minute`;
    $("pipeline").hidden=false;
    $("pipelineStatus").textContent="Mumbai · "+sensors.filter(s=>s.assessed).length+" of "+sensors.length+" sensors assessed for the "+ist(cutoff)+" IST poll. "+$("runtime").textContent;
    const warnings=[];
    if(poll_age>=30)warnings.push(`Last poll was ${poll_age} minutes ago. Data may be stale.`);
    if(sensors.some(s=>!s.assessed))warnings.push("Some incident assessments are pending.");
    if(snapshot.missing_focus.length)warnings.push("A monitored focus station is missing from discovery.");
    if(incidents.some(c=>c.status==="active"&&c.last_seen!==cutoff))warnings.push("Some active incidents have older evidence.");
    $("feedWarning").hidden=!warnings.length;
    $("feedWarning").textContent=warnings.join(" ");
    $("queue").innerHTML=`<h2>Active and recently observed incidents</h2><div class="caseStrip">`+
      (incidents.map(c=>`<button data-sensor="${c.sensor_id}" class="${c.status==="active"?"urgent":""}">
      <b>${esc(c.station.split(",")[0])}</b> · ${c.kind==="delay"?"Reporting delay":"Repeated PM2.5"} · ${esc(c.status)}</button>`).join("")||"<small>No signals in the last 24 hours.</small>")+"</div>";
    showImpact();
    const expanded=[...document.querySelectorAll("#stationFocus details")].map(d=>d.open);
    renderList();
    detail();
    document.querySelectorAll("#stationFocus details").forEach((d,i)=>d.open=!!expanded[i]);
    $("liveBody").hidden=false;
  }
  async function refresh(){
    if(busy||request!==token)return;
    busy=true;
    clearTimeout(liveTimer);
    $("refresh").disabled=true;
    $("refresh").textContent="Checking…";
    try{
      const res=await fetch("/live",{cache:"no-store",signal:AbortSignal.timeout(20000)});
      const data=await res.json();
      if(request!==token)return;
      if(!res.ok||!data.sensors?.length)throw Error(data.error);
      snapshot=data;
      trace(res);
      render();
      $("feedError").hidden=true;
    }catch(err){
      if(request!==token)return;
      $("feedError").hidden=false;
      $("feedError").className="warning";
      $("feedError").textContent=snapshot?"Refresh failed. Showing the last successful snapshot and its original ages.":
        err.message==="offline"?"Live data requires the signed AWS dashboard on port 8046.":"Could not load the live feed. Check the AWS connection and retry.";
      if(!snapshot)$("sync").textContent="Live readings unavailable";
    }finally{
      if(request===token){
        busy=false;
        $("refresh").disabled=false;
        $("refresh").textContent="Refresh now";
        liveTimer=setTimeout(refresh,60000);
      }
    }
  }
  $("stationQuery").oninput=renderList;
  $("healthFilter").onchange=renderList;
  $("liveBody").onclick=async e=>{
    const action=e.target.closest("button[data-brief]");
    if(action){
      const ref=action.closest("[data-case]").dataset.case;
      const c=snapshot.incidents.find(item=>item.pk+"/"+item.id===ref);
      if(!c)return;
      const b=c.brief;
      if(action.dataset.brief==="audit"){
        pinnedEnd=b.comparison.end;
        showImpact();
        $("impactDetail").open=true;
        $("impact").scrollIntoView({block:"start"});
      }else if(action.dataset.brief==="json"){
        const pair=snapshot.impact.pairs.find(p=>p.end===b.comparison?.end);
        download("json",{data:{mode:"incident-"+c.sensor_id,incident:c,audit:pair,
          source:"CPCB via OpenAQ v3",historical_source:source,units:"PM2.5 µg/m³",cutoff:snapshot.cutoff}});
      }else{
        const text=[c.station+" · "+c.status+" · "+ist(c.last_seen)+" IST",...b.findings,
          b.action,b.limitation,ref,c.archive,"CPCB via OpenAQ · "+b.cutoff].join("\n");
        try{await navigator.clipboard.writeText(text);action.textContent="Copied"}
        catch{window.prompt("Copy analyst briefing",text)}
      }
      return;
    }
    const button=e.target.closest("button[data-sensor]");
    if(button)select(Number(button.dataset.sensor));
  };
  $("refresh").onclick=refresh;
  refresh();
}
start();
