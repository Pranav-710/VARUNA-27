"use strict";
const $=id=>document.getElementById(id);
const E=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
let boot,state={},paused=false,syncing=false,pending=false,selection=[],selectionUntil=0,visibleSnapshot={},lastError="",lastWatchMarkup="",lastRegistryMarkup="",lastNodesMarkup="",watchStructure="",feed=null,feedMeta={transport:"poll",rate:null},dense=false,focused=false;
async function api(path,body){const opts=body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json","X-Varuna-Token":boot.token},body:JSON.stringify(body)};const r=await fetch(path,opts),j=await r.json();if(!r.ok||!j.ok)throw Error(j.error||"Request failed.");return j.data;}
function setText(id,v){const e=$(id),next=String(v??"—");if(e.textContent!==next)e.textContent=next;}
function notice(msg,kind=""){$("monitor-notice").textContent=msg;$("monitor-notice").className="monitor-notice "+kind;}
function graph(){return state.telemetry?.graph||{};}
function fmt(x,precision=1){return typeof x==="number"&&Number.isFinite(x)?x.toFixed(precision):"—";}
function limit(){return Number.isInteger(boot?.watch_limit)?boot.watch_limit:4;}
function filteredTopics(){
 const filter=$("filter").value.toLowerCase(),pubOnly=$("published-only").checked;
 return Object.entries(graph()).sort(([a],[b])=>Number(selection.includes(b))-Number(selection.includes(a))||a.localeCompare(b)).filter(([n,v])=>(n+" "+(v.types||[]).join(" ")).toLowerCase().includes(filter)&&(!pubOnly||v.pub>0));
}
function drawRegistry(){
 const entries=filteredTopics();
 $("watch-shown").disabled=pending||selection.length>=limit()||!entries.some(([n])=>!selection.includes(n));
 setText("registry-count",entries.length+" TOPICS");
 const registryMarkup=entries.length?entries.map(([n,v])=>'<button class="monitor-topic '+(selection.includes(n)?"selected":"")+'" data-watch="'+E(n)+'" aria-pressed="'+selection.includes(n)+'"><span><strong>'+(selection.includes(n)?"✓ ":"")+E(n)+'</strong><small>'+E((v.types||[]).join(" · "))+'</small></span><span class="pub">'+E(v.pub)+'</span><span class="sub">'+E(v.sub)+'</span></button>').join(""):'<p class="empty-state">No matching topics.</p>';
 if(registryMarkup!==lastRegistryMarkup){$("registry").innerHTML=registryMarkup;lastRegistryMarkup=registryMarkup;}
 const nodes=(state.telemetry?.nodes||[]).filter(n=>n.toLowerCase().includes($("node-filter").value.toLowerCase()));
 setText("nodes-total",nodes.length+" FOUND");const nodesMarkup=nodes.length?nodes.map(n=>'<div class="node-row"><span class="signal-dot good"></span>'+E(n)+'</div>').join(""):'<p class="empty-state">No matching nodes.</p>';
 if(nodesMarkup!==lastNodesMarkup){$("nodes").innerHTML=nodesMarkup;lastNodesMarkup=nodesMarkup;}
}
function watchValue(n){
 const t=state.telemetry||{},w=visibleSnapshot[n],err=t.watch_errors?.[n],meta=graph()[n],fresh=w?.age!=null&&w.age<3&&!state.stale,mode=state.mode==="demo";
 const data=err?"Subscription unavailable: "+err:w?.age==null?"Waiting for a received message…":JSON.stringify(w.value,null,2);
 return {w,meta,mode,data,tone:err?"bad":fresh?"good":"warn",label:err?"UNAVAILABLE":paused?"PAUSED":fresh?"FRESH":w?.age!=null?"LAST RECEIVED":"WAITING",
  type:(meta?.types||[]).join(" · ")||"Topic not currently discovered",age:fmt(w?.age,2)+(w?.age!=null?" s":""),rate:mode?"SIM":fmt(w?.hz,1)+(w?.hz!=null?" Hz":""),count:mode?"SIM":w?.count??"—",sample:paused?"PAUSED":w?.age!=null?"JSON":"NO SAMPLE",pub:(meta?.pub??"—")+" PUB",sub:(meta?.sub??"—")+" SUB",publishers:w?.publishers?.join("\n")||"—",subscribers:w?.subscribers?.join("\n")||"—"};
}
function watchCard(n,v){
 return '<article class="panel watch-card" data-card="'+E(n)+'"><div class="watch-top"><div class="watch-title"><h3 title="'+E(n)+'">'+E(n)+'</h3><small data-part="type">'+E(v.type)+'</small></div><div class="watch-actions"><span data-part="label" class="status-chip '+v.tone+'">'+v.label+'</span><button class="btn compact icon-control" data-copy="'+E(n)+'" title="Copy JSON" '+(v.w?.age==null?"disabled":"")+'>Copy</button><button class="btn compact icon-control remove-watch" data-watch="'+E(n)+'" title="Remove '+E(n)+'" aria-label="Remove '+E(n)+'">×</button></div></div><div class="watch-stats"><div><span class="label">AGE</span><strong data-part="age">'+E(v.age)+'</strong></div><div><span class="label">RATE</span><strong data-part="rate">'+E(v.rate)+'</strong></div><div><span class="label">COUNT</span><strong data-part="count">'+E(v.count)+'</strong></div></div><div class="sample-label"><span>'+(v.mode?"SIMULATED SUMMARY":"MESSAGE PREVIEW")+'</span><span data-part="sample">'+E(v.sample)+'</span></div><pre data-part="data" class="message-json" data-topic="'+E(n)+'">'+E(v.data)+'</pre><details class="watch-endpoints" data-topic="'+E(n)+'"><summary><span>Endpoints</span><span class="endpoint-count"><i data-part="pub" class="pub-count">'+E(v.pub)+'</i><i data-part="sub" class="sub-count">'+E(v.sub)+'</i></span></summary><div class="endpoint-list"><div><small>PUBLISHER NODES</small><p data-part="publishers">'+E(v.publishers)+'</p></div><div><small>SUBSCRIBER NODES</small><p data-part="subscribers">'+E(v.subscribers)+'</p></div></div></details></article>';
}
function drawWatches(){
 const t=state.telemetry||{},current=t.watched||{};
 if(!paused)visibleSnapshot={...current};
 const structure=JSON.stringify([state.mode,selection]);
 const values=Object.fromEntries(selection.map(n=>[n,watchValue(n)]));
 const cards=[...document.querySelectorAll(".watch-card")];
 if(structure!==watchStructure||cards.length!==selection.length){
  const oldScroll=Object.fromEntries([...document.querySelectorAll(".message-json")].map(e=>[e.dataset.topic,e.scrollTop]));
  const expanded=new Set([...document.querySelectorAll(".watch-endpoints[open]")].map(e=>e.dataset.topic));
  const markup=selection.length?selection.map(n=>watchCard(n,values[n])).join(""):'<div class="monitor-empty"><span>◉</span><h2>Select topics to compare</h2><p>Click topics in the registry or use Watch shown topics to add multiple at once.</p></div>';
  if(markup!==lastWatchMarkup||structure!==watchStructure){$("watched").innerHTML=markup;lastWatchMarkup=markup;}
  watchStructure=structure;
  document.querySelectorAll(".message-json").forEach(e=>e.scrollTop=oldScroll[e.dataset.topic]||0);
  document.querySelectorAll(".watch-endpoints").forEach(e=>{if(expanded.has(e.dataset.topic))e.open=true;});
 }else{
  // Keep card nodes, focus, details and scroll intact while updating data.
  for(const card of cards){
   const v=values[card.dataset.card];if(!v)continue;
   for(const part of ["type","label","age","rate","count","sample","data","pub","sub","publishers","subscribers"]){
    const e=card.querySelector('[data-part="'+part+'"]');const next=String(v[part]);if(e&&e.textContent!==next)e.textContent=next;
    if(part==="label"&&e){const cls="status-chip "+v.tone;if(e.className!==cls)e.className=cls;}
   }
   const copy=card.querySelector("[data-copy]");if(copy)copy.disabled=v.w?.age==null;
  }
 }
 $("clear").disabled=!selection.length||pending;setText("watch-count",selection.length+" / "+limit());setText("watch-limit","Up to "+limit()+" subscriptions");
}
function render(){
 const t=state.telemetry||{},g=graph(),mode=state.mode,live=mode==="live"&&!state.stale,demo=mode==="demo";
 $("monitor-session").className="session-badge "+(live?"live":demo?"":"offline");setText("monitor-session",demo?"SIMULATION":live?"LIVE ROS 2":"OFFLINE");
 if(lastError)notice(lastError,"bad");else if(demo)notice("Training mode · values are simulated summaries, not live ROS messages. Connect the NUC in Ground Control for actual message fields.","demo");else if(live&&!t.probe_error)notice("Connected to "+(state.health?.host||state.config?.target||"NUC")+" · ROS "+(state.config?.ros||"")+" · domain "+(state.config?.domain??"")+" · Read-only discovery and selected topics.");else notice(t.probe_error||state.error||"NUC connection unavailable. Open Ground Control to connect.","bad");
 setText("monitor-feed",demo?(window.VARUNA_PREVIEW?"Preview":"Simulation"):live?(feedMeta.transport==="push"?"Push":"Polling")+(feedMeta.rate!==null?" · "+fmt(feedMeta.rate,1)+" Hz":""):"Disconnected");
 setText("topic-count",Object.keys(g).length);setText("node-count",(t.nodes||[]).length);setText("publisher-count",Object.values(g).reduce((a,v)=>a+(v.pub||0),0));
 drawRegistry();drawWatches();
}
function applyState(next,meta){
 if(state.mode!==next.mode){selection=[];visibleSnapshot={};selectionUntil=0;}
 state=next;feedMeta=meta;if(lastError.startsWith("Base server unavailable:"))lastError="";
 if(!pending&&Date.now()>selectionUntil)selection=[...(state.telemetry?.watch_topics||[])];
 render();
}
function failState(e){state={...state,stale:true};lastError="Base server unavailable: "+e.message;render();}
async function readState(){
 if(window.VARUNA_PREVIEW||typeof AbortController==="undefined")return api("/api/state");
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),2000);
 try{const r=await fetch("/api/state",{signal:controller.signal}),j=await r.json();if(!r.ok||!j.ok)throw Error(j.error||"State unavailable");return j.data;}finally{clearTimeout(timer);}
}
async function refresh(){return feed?.refresh();}
async function updateSelection(next){if(pending)return;if(next.length>limit()){lastError="Select up to "+limit()+" topics; remove one before adding another.";render();return;}pending=true;lastError="";try{const r=await api("/api/action",{action:"watch_topics",topics:next.filter(n=>n in graph())});selection=r.topics;selectionUntil=Date.now()+2500;}catch(e){lastError=e.message;}finally{pending=false;render();refresh();}}
document.addEventListener("click",async e=>{const b=e.target.closest("button");if(!b)return;
 if(b.dataset.watch){const n=b.dataset.watch;await updateSelection(selection.includes(n)?selection.filter(v=>v!==n):[...selection,n]);}
 if(b.dataset.copy){const value=visibleSnapshot[b.dataset.copy]?.value;try{await navigator.clipboard.writeText(JSON.stringify(value,null,2));lastError="";notice("Message JSON copied.");}catch(e){lastError="Clipboard unavailable; select the message text to copy.";render();}}
});
$("clear").onclick=()=>updateSelection([]);
$("density").onclick=()=>{dense=!dense;$("watched").classList.toggle("dense",dense);setText("density",dense?"Tall cards":"Compact cards");};
$("focus-mode").onclick=()=>{focused=!focused;document.querySelector(".monitor-layout").classList.toggle("focus-mode",focused);setText("focus-mode",focused?"Show registry":"Focus mode");};
$("watch-shown").onclick=()=>updateSelection([...new Set([...selection,...filteredTopics().map(([n])=>n)])].slice(0,limit()));
$("pause").onclick=()=>{paused=!paused;setText("pause",paused?"▷ Resume display":"Ⅱ Pause display");drawWatches();};
$("download").onclick=()=>{const data={captured_at:new Date().toISOString(),mode:state.mode,paused,graph:graph(),nodes:state.telemetry?.nodes||[],watched:visibleSnapshot};const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="varuna-topic-snapshot.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
$("filter").oninput=$("node-filter").oninput=$("published-only").onchange=drawRegistry;
(async()=>{try{boot=await api("/api/bootstrap");feed=stateFeed({read:readState,accept:applyState,fail:failState,enabled:boot.push===true});await feed.start();window.addEventListener("pagehide",()=>feed?.close());window.addEventListener("pageshow",e=>{if(e.persisted)window.location.reload();});setInterval(()=>setText("monitor-clock",new Date().toLocaleTimeString("en-GB")),1000);}catch(e){notice("Startup failed: "+e.message,"bad");}})();
