"use strict";
const $=id=>document.getElementById(id);
const E=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const VIEWS={ops:"Operations",mission:"Mission planner",vision:"Vision",science:"Science",hardware:"Hardware",graph:"ROS graph",console:"Diagnostics & logs",launches:"Launch files",connection:"Rover connection"};
const ICONS={idmo:"▦",abex:"◇",recon:"⌖",auto:"△"};
const CAMERA_LABELS={lenovo:"Lenovo",logi_1080p:"Logitech 1080p",asus_black:"Asus Black",logi_720p:"Logitech 720p",black:"Black camera",logiblack:"LogiBlack C270"};
let boot, state={}, view="ops", mission="recon", mapMode="lidar", zoom=1, selectedTopic=null, track=[], previewGoal=null, busy=0, syncing=false, noticeTimer, resolveConfirm, visionKey="", streamLoaded=false, lastNotice=null,opsCameraName=null;
const timeFmt=t=>{t=Math.max(0,Number(t)||0);return [Math.floor(t/3600),Math.floor(t/60)%60,Math.floor(t)%60].map(x=>String(x).padStart(2,"0")).join(":");};
const markupCache=new Map(),inFlight=new Set();
let feed=null,feedMeta={transport:"poll",rate:null},history=[],historyAt=0;
function put(id,v){const el=$(id),next=String(v??"—");if(el.textContent!==next)el.textContent=next;}
function mount(id,markup){if(markupCache.get(id)!==markup){$(id).innerHTML=markup;markupCache.set(id,markup);}}
function transportName(){return feedMeta.transport==="push"?"Server push":feedMeta.transport==="preview"?"Offline preview":"Polling";}
function syncTransport(){feed?.suspendPush(!!(streamLoaded||opsCameraName));}
function fmt(v,n=1,suffix=""){return typeof v==="number"&&Number.isFinite(v)?v.toFixed(n)+suffix:"—";}
function pill(id,text,kind=""){$(id).textContent=text;$(id).className="status-chip"+(kind?" "+kind:"");}
function alertUser(message,error=false){$("alert").textContent=message;$("alert").className="alert"+(error?" error":"");$("alert").hidden=false;clearTimeout(noticeTimer);noticeTimer=setTimeout(()=>{$("alert").hidden=true;},10000);}
async function api(path,body){const opts=body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json","X-Varuna-Token":boot.token},body:JSON.stringify(body)};const r=await fetch(path,opts);const j=await r.json();if(!r.ok||!j.ok)throw Error(j.error||"Request failed.");return j.data;}
function resultMessage(r){
 const rows=Object.entries(r.results||{}).map(([k,v])=>(boot.services[k]?.label||k)+": "+v);
 return [r.message||(!rows.length? r.output?String(r.output).slice(0,600):"Action completed.":""),...rows,...(r.warnings||[])].filter(Boolean).join("\n");
}
function reportOperation(a,kw,r,error){
 const id=a==="prepare"?"mission-report":kw.id&&boot.services[kw.id]?.launch?"launch-report":null;
 if(!id)return;
 const title=error?"Action failed":r.partial?"Partial result":"Action result";
 const rows=Object.entries(r.results||{}).map(([k,v])=>'<div class="report-row '+(/skipped|failed/i.test(v)?"report-warn":"")+'"><strong>'+E(boot.services[k]?.label||k)+'</strong><span>'+E(v)+'</span></div>').join("");
 mount(id,'<div class="report-head"><strong>'+E(title)+'</strong><span>'+E(new Date().toLocaleTimeString("en-GB"))+'</span></div><p>'+E(error||r.message||"Inspect process logs for child health.")+'</p>'+rows+(r.warnings||[]).map(w=>'<p class="report-warn">'+E(w)+'</p>').join(""));
 $(id).hidden=false;
}
async function action(a,kw={},quiet=false){
 const lock=a+":"+(kw.id||""),mutating=!["logs","diagnostic"].includes(a);
 if(mutating&&inFlight.has(lock))return null;
 if(mutating){inFlight.add(lock);$("action-status").hidden=false;put("action-status-text",({start:"Starting",stop:"Stopping",prepare:"Preparing",halt:"Stopping controllers",stop_all:"Stopping stack",reset:"Resetting",arm:"Unlocking",shell:"Executing"}[a]||"Working")+" "+(boot.services[kw.id]?.label||boot.profiles[kw.id]?.label||""));render();}
 busy++;
 try{
  const r=await api("/api/action",{action:a,...kw});
  reportOperation(a,kw,r,null);
  if(!quiet)alertUser(resultMessage(r),!!r.partial||r.code!==undefined&&r.code!==0);
  return r;
 }catch(e){reportOperation(a,kw,{},e.message);alertUser(e.message,true);return null;}
 finally{busy--;if(mutating){inFlight.delete(lock);$("action-status").hidden=!inFlight.size;}render();refresh();}
}
function available(){return ["demo","live"].includes(state.mode)&&!state.stale;}
function live(){return state.mode==="live"&&!state.stale;}
function running(k){return state.jobs?.[k]?.state==="running";}
function coveredBy(k){return Object.keys(boot?.services||{}).find(x=>running(x)&&boot.services[x].owns?.includes(k));}
function provided(k){return running(k)||!!coveredBy(k);}
function samples(){return state.telemetry?.samples||{};}
function fresh(k,limit=3){const s=samples()[k];return s&&s.value!==null&&s.value!==undefined&&s.age<=limit&&!state.stale?s.value:null;}
function scanSample(){return fresh("rado_scan")||fresh("scan");}
function selected(){return boot.profiles[mission];}
function activeController(){return Object.keys(boot.services).find(k=>boot.services[k].motion&&running(k));}
function actualCamera(){return ["idmo","abex","recon","auto"].find(p=>provided("camera_"+p));}
function statusDot(kind){return '<span class="signal-dot '+E(kind)+'"></span>';}
function rowStatus(k){const owner=coveredBy(k);if(owner)return '<span class="row-status covered" title="Launch wrapper running; child health unverified">via launch</span>';const v=state.jobs?.[k]?.state||(!available()?"unknown":"stopped");return '<span class="row-status '+(v==="running"?"good":"")+'">'+statusDot(v==="running"?"good":v==="exited"?"bad":"")+E(v)+'</span>';}
function disabled(b){return b?" disabled":"";}
function serviceRow(k,compact=false){const s=boot.services[k],on=running(k),owner=coveredBy(k);const controls=owner?'<button class="btn compact" data-view="launches">Launch</button><button class="btn compact" data-log="'+owner+'">Log</button>':'<button class="btn compact" data-service="'+k+'" data-act="'+(on?"stop":"start")+'"'+disabled(!available()||inFlight.has((on?"stop":"start")+":"+k))+'>'+(on?"Stop":"Start")+'</button><button class="btn compact" data-log="'+k+'">Log</button>';return '<div class="service-row"><div><strong>'+E(s.label)+'</strong><small>'+E(s.note)+'</small></div>'+rowStatus(k)+'<div class="service-actions">'+controls+'</div></div>';}
function checkRow(title,desc,kind){return '<div class="check-row"><span class="check-icon '+kind+'">'+(kind==="good"?"✓":kind==="warn"?"!":"·")+'</span><span><strong>'+E(title)+'</strong><small>'+E(desc)+'</small></span></div>';}
function setView(next){if(!VIEWS[next])return;if($("quick-dialog").open)$("quick-dialog").close();view=next;document.querySelectorAll(".view").forEach(el=>el.classList.toggle("active",el.id===view));document.querySelectorAll("#nav .nav-item").forEach(el=>el.classList.toggle("active",el.dataset.view===view));put("top-view",VIEWS[view]);if(view!=="vision")clearVideo();if(view!=="ops")clearOpsCamera();if(view==="connection")fillConnection();render();window.scrollTo(0,0);}
function setMission(next){if(!boot.profiles[next])return;mission=next;renderTabs();render();if(view==="vision")renderVision();}
function renderTabs(){const html=Object.entries(boot.profiles).map(([k,p])=>'<button class="mission-tab '+(k===mission?"selected":"")+'" data-mission="'+k+'" aria-pressed="'+(k===mission)+'"><span class="mission-glyph">'+ICONS[k]+'</span><span><strong>'+E(p.label)+'</strong><small>'+E(p.subtitle)+'</small></span></button>').join("");$("mission-tabs").innerHTML=html;$("planner-tabs").innerHTML=html;}
function updateTrack(){const gps=fresh("gps");if(gps&&gps.fix&&Number.isFinite(gps.lat)&&Number.isFinite(gps.lon)){const last=track.at(-1);if(!last||Math.abs(last.lat-gps.lat)+Math.abs(last.lon-gps.lon)>.0000001){track.push({lat:gps.lat,lon:gps.lon});if(track.length>300)track.shift();}}}
function acceptState(s,meta){
 if(state.mode!==s.mode){track=[];previewGoal=null;history=[];historyAt=0;clearVideo();clearOpsCamera();visionKey="";}
 state=s;feedMeta=meta;updateTrack();
 if(s.notice&&s.notice!==lastNotice){lastNotice=s.notice;if(s.mode==="live"&&/watchdog|Error/i.test(s.notice))alertUser(s.notice,true);}
 const now=Date.now();
 if(now-historyAt>=1000){historyAt=now;history.push({rtt:live()?s.rtt_ms:null,cpu:available()?s.health?.cpu:null});if(history.length>60)history.shift();}
 render();
}
function transportError(e){state={...state,stale:true,error:"Base-server request failed: "+e.message};feedMeta={transport:"poll",rate:null};render();}
async function readState(){
 if(window.VARUNA_PREVIEW||typeof AbortController==="undefined")return api("/api/state");
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),2000);
 try{const r=await fetch("/api/state",{signal:controller.signal}),j=await r.json();if(!r.ok||!j.ok)throw Error(j.error||"State unavailable");return j.data;}finally{clearTimeout(timer);}
}
async function refresh(){return feed?.refresh();}
function drawSpark(id,values,color,maxValue){
 const canvas=$(id),ctx=canvas.getContext("2d"),w=canvas.width,h=canvas.height;
 ctx.clearRect(0,0,w,h);
 const known=values.filter(Number.isFinite);if(known.length<2)return;
 const max=Math.max(1,maxValue||Math.max(...known)*1.15);
 ctx.strokeStyle=color;ctx.lineWidth=2;ctx.lineJoin="round";ctx.lineCap="round";ctx.beginPath();
 let started=false;
 values.forEach((v,i)=>{if(!Number.isFinite(v)){started=false;return;}const x=4+i*(w-8)/Math.max(1,values.length-1),y=h-5-Math.min(1,Math.max(0,v/max))*(h-10);if(started)ctx.lineTo(x,y);else{ctx.moveTo(x,y);started=true;}});
 ctx.stroke();
}
function renderInsights(){
 put("rtt-value",live()?fmt(state.rtt_ms,1," ms"):"—");
 put("feed-rate",available()?fmt(feedMeta.rate,1," Hz"):"—");
 put("feed-mode",available()?transportName():"No live feed");
 document.querySelectorAll(".signal-bars i").forEach((el,i)=>el.classList.toggle("active",available()&&Number(feedMeta.rate)>i*.9+.2));
 put("snapshot-age",available()?fmt(state.age,2," s"):"—");
 const t=state.telemetry||{};put("graph-summary",available()?Object.keys(t.graph||{}).length+" topics · "+(t.nodes||[]).length+" nodes":"ROS graph unavailable");
 drawSpark("rtt-history",history.map(x=>x.rtt),"#76b6ff");
 drawSpark("cpu-history",history.map(x=>x.cpu),"#6ee9cd",100);
}
function renderHeader(){
 const isDemo=state.mode==="demo",isLive=live(),off=!isDemo&&!isLive;
 $("session-badge").className="session-badge "+(isLive?"live":off?"offline":"");$("session-badge").innerHTML=statusDot(isDemo?"demo":isLive?"good":"bad")+(isDemo?"SIMULATION":isLive?"SSH ONLINE":state.mode==="connecting"?"CONNECTING":"SSH OFFLINE");
 $("mode-strip").className="mode-strip "+(isLive?"live":off?"offline":"");put("mode-title",isDemo?(window.VARUNA_PREVIEW?"OFFLINE PREVIEW":"TRAINING MODE"):isLive?"LIVE NUC SESSION":"ROVER LINK UNAVAILABLE");
 put("mode-detail",isDemo?(window.VARUNA_PREVIEW?"Explore the simulated cockpit. Use the Python server for live SSH.":"Simulated readings. No commands are sent to the rover."):isLive?"Authenticated SSH · telemetry "+fmt(state.age,1," s")+" since last update":state.error||"No recent state. Check the rover network and SSH credentials.");
 put("connect-btn",isLive?"Connection settings ↗":"Connect to NUC ↗");
 $("rail-dot").className="signal-dot "+(isDemo?"demo":isLive?"good":"bad");put("rail-status",isDemo?"Training session":isLive?"SSH session online":"NUC disconnected");
 put("rail-target",state.config?.target||"rover@192.168.1.25");put("footer-state",isDemo?"Training session · no rover connection":isLive?"SSH tunnel · ROS "+state.config.ros:"Offline · use physical stop if moving");
 $("halt-btn").disabled=!(state.mode==="live"||state.mode==="demo");
 put("transport-label",available()?transportName()+(feedMeta.rate!=null?" · "+fmt(feedMeta.rate,1," Hz"):""):"Feed unavailable");
}
function renderOps(){
 const p=selected(),h=state.health||{},n=p.services.filter(provided).length,total=p.services.length,ctrl=activeController(),gps=fresh("gps"),scan=scanSample(),head=fresh("heading");
 put("uptime",h.uptime!==undefined?timeFmt(h.uptime):"—");put("link-val",state.mode==="demo"?"Training":live()?"Online":"Offline");$("link-dot").className="signal-dot "+(state.mode==="demo"?"demo":live()?"good":"bad");
 put("link-sub",state.mode==="demo"?"Local simulation":live()?h.host||"NUC connected":"No active SSH state");
 put("svc-count",available()?String(n).padStart(2,"0"):"—");put("svc-total","/"+String(total).padStart(2,"0"));
 put("gps-stat",gps?.fix?"Valid fix":gps?"No fix":"No data");put("gps-sub",gps?.fix?"/fix · fresh":"/fix · unavailable");
 put("cpu-stat",fmt(h.cpu,0,"%"));$("cpu-bar").style.width=(Number.isFinite(h.cpu)?h.cpu:0)+"%";put("motion-stat",ctrl?"Active":state.armed?"Unlocked":"Locked");$("motion-stat").className=ctrl?"green":"amber";put("motion-sub",ctrl?boot.services[ctrl].label:"No managed controller");
 put("nearest",fmt(scan?.min,2," m"));put("heading",fmt(head,0,"°"));put("lat",gps?.fix?fmt(gps.lat,5,"°"):"—");put("lon",gps?.fix?fmt(gps.lon,5,"°"):"—");
 put("mission-title",p.label);put("mission-description",p.detail);const via=p.services.some(k=>coveredBy(k));pill("mission-state",n===total?(via?"VIA LAUNCH":"PREPARED"):n?"PARTIAL":"NOT STARTED",n===total&&!via?"good":n?"warn":"");
 put("progress-text",n+" / "+total);$("mission-progress").style.width=(n/total*100)+"%";
 const freshSignals=p.signals.filter(k=>k==="scan"?scanSample()!==null:fresh(k)!==null).length;
 mount("checklist",checkRow("NUC & workspace",available()&&!h.overlay_error?"SSH/ROS environment available":h.overlay_error||"Connect and verify workspace",available()&&!h.overlay_error?"good":"warn")+
 checkRow("Infrastructure",via?n+" of "+total+" covered by managed jobs; verify launch child health":n===total?"All managed mission processes running":n+" of "+total+" processes running",n===total&&!via?"good":n?"warn":"")+
 checkRow("Telemetry",freshSignals+" of "+p.signals.length+" required/mission signals received",freshSignals===p.signals.length?"good":"warn")+
 checkRow("Controller",ctrl?boot.services[ctrl].label+" is running":state.armed?"Unlocked · explicit start required":"Locked · start via planner",ctrl?"good":"warn"));
 $("live-guard").hidden=state.mode!=="live"||state.allow_motion;
 $("prepare-btn").disabled=!available()||n===total||!!ctrl||inFlight.has("prepare:"+mission);put("prepare-btn",n===total?(via?"Stack covered by launch jobs":"Mission stack prepared"):"Prepare mission stack →");
 const cam=actualCamera()||mission;const camNames=boot.cameras[cam];mount("camera-summary",camNames.map((name,i)=>'<button class="camera-channel" data-camera="'+E(name)+'"><div class="cam-icon-block"><small>USB '+E(boot.ports[name])+'</small><strong>▣</strong></div><div class="cam-caption"><strong>'+E(CAMERA_LABELS[name]||name)+'</strong><span>'+E(state.mode==="demo"?"SIMULATED":actualCamera()?"AVAILABLE TO LOAD":"OFFLINE")+'</span></div></button>').join(""));
 const events=state.events||[];
 mount("events",events.length?events.slice(0,10).map(e=>'<div class="event '+(e.level==="error"?"error":"")+'"><time>'+E(e.time)+'</time><span class="event-text">'+E(e.text)+'</span></div>').join(""):'<div class="event"><time>SESSION</time><span class="event-text">'+(state.mode==="demo"?"Training stack prepared. No rover commands.":"Awaiting operator commands.")+'</span></div>');
 renderInsights();drawNavigation();
}
function renderPlan(){
 const p=selected(),n=p.services.filter(provided).length,ctrl=activeController(),c=p.controller,h=state.health||{};
 put("plan-title","Prepare "+p.label);put("plan-description",p.detail+" Starts available infrastructure; missing or conflicting components are reported individually. Board resets remain separate.");pill("plan-ready",n+" / "+p.services.length,n===p.services.length&&!p.services.some(k=>coveredBy(k))?"good":"warn");
 mount("plan-services",p.services.map(k=>serviceRow(k)).join(""));$("plan-prepare").disabled=!available()||n===p.services.length||!!ctrl||inFlight.has("prepare:"+mission);put("plan-prepare",n===p.services.length?(p.services.some(k=>coveredBy(k))?"Stack covered by launch jobs":"Mission stack prepared"):"Prepare "+p.label+" stack");
 mount("plan-signals",p.signals.map(k=>{const s=k==="scan"?(fresh("rado_scan")||fresh("scan")):fresh(k);return '<div class="signal-row"><div><strong>'+E(boot.topics[k])+'</strong><small>'+E(k==="scan"?"Accepts /scan or /ldlidar_node/scan":k==="rado_scan"?"Exact topic required by rado_final":"Read-only ROS subscriber")+'</small></div><span class="row-status '+(s!==null?"good":"")+'">'+statusDot(s!==null?"good":"bad")+(s!==null?"FRESH":"MISSING / STALE")+'</span></div>';}).join(""));
 put("controller-title",boot.services[c].label);pill("controller-state",running(c)?"ACTIVE":state.armed?"UNLOCKED":"LOCKED",running(c)?"good":"warn");
 $("goal-form").hidden=mission!=="auto";
 put("controller-hint",mission==="auto"?"RADO uses /fix, /imu_data, /ldlidar_node/scan and /cone_coordinates. Enter the cone class and goal coordinates before starting.":mission==="abex"?"Uses /joy1 and /joy2; publishes /stepper_cmd as well as drive and arm commands. Stepper release behavior is not verified by the repository.":"The existing 2ps4 executable routes /joy1 to drive and /joy2 to arm. Verify pad neutral and array lengths first.");
 put("controller-status-text",ctrl?boot.services[ctrl].label+" active":state.armed?"Motion unlocked":"Motion locked");put("controller-status-detail",state.mode==="live"&&!state.allow_motion?"Restart with --allow-motion only for an isolated bench test.":ctrl?"Stop controller before changing mission":"Start requires fresh inputs, no conflicting publisher and confirmation");
 $("unlock-btn").disabled=!available()||!state.allow_motion||!!ctrl;put("unlock-btn",state.armed?"Lock motion":"Unlock motion");
 $("start-controller").disabled=!available()||!state.allow_motion||!state.armed||!!ctrl;put("start-controller","Start "+boot.services[c].label);
 $("stop-controller").disabled=!available();$("stop-stack-btn").disabled=!available();
 mount("joy-monitor",["joy1","joy2"].map((k,i)=>{const s=fresh(k,1.5),a=s?.axes||[];return '<div class="joy-item"><div><strong>PS4 '+(i?"ARM":"DRIVE")+'</strong><small>/'+k+' · '+(s?"fresh input":"no input")+'</small></div>'+(s?'<div class="axis-bars"><span class="axis"><i data-axis="'+E(a[1]??0)+'"></i></span><span class="axis"><i data-axis="'+E(a[3]??0)+'"></i></span></div>':'<span class="status-chip">OFFLINE</span>')+'</div>';}).join(""));
 document.querySelectorAll("[data-axis]").forEach(el=>el.style.left=(Math.max(-1,Math.min(1,Number(el.dataset.axis)))*48+48)+"%");
}
function clearVideo(){document.querySelectorAll(".video-screen img").forEach(i=>{i.removeAttribute("src");i.remove();});streamLoaded=false;syncTransport();}
function renderVision(){const active=actualCamera(),p=active||mission,names=boot.cameras[p],key=p+"|"+state.mode+"|"+active;
 put("vision-profile",boot.profiles[p].label+" camera server");put("vision-hint",active?"Managed camera service running · actual stream health is checked when loaded.":"Start the camera service or prepare the selected mission. Port 5000 is shared.");
 $("vision-start").disabled=!available()||!!active;put("vision-start",active?"Camera service running":"Start camera service");
 $("vision-load").disabled=!live()||!active;
 if(visionKey!==key){clearVideo();visionKey=key;$("vision-grid").innerHTML=names.map((name,i)=>'<article class="panel video-card"><div class="video-screen" data-name="'+E(name)+'"><span class="channel-overlay">CH '+String(i+1).padStart(2,"0")+' · USB '+E(boot.ports[name])+'</span><span class="camera-icon">▣</span><span class="video-info">'+(state.mode==="demo"?"Simulation · no camera footage":"Awaiting live stream")+'</span></div><div class="panel-header"><h2>'+E(CAMERA_LABELS[name]||name)+'</h2><button class="btn compact" data-feed="'+E(name)+'"'+disabled(!live()||!active)+'>Load feed</button><button class="icon-btn" data-fullscreen="'+E(name)+'" title="Full screen" aria-label="Full screen">⛶</button></div></article>').join("");}
 const cones=fresh("cones");pill("cone-state",cones===null?"NO SAMPLE":cones.length?cones.length+" DETECTIONS":"NO DETECTION",cones===null?"warn":"good");
 mount("detections",cones===null?'<p class="hint">No recent cone array. Start RADO Auto perception to inspect detections.</p>':cones.length?cones.map(c=>'<div class="detection-row"><strong>'+E(boot.classes[c.cls]||"Unknown class")+'</strong><span>x '+E(fmt(c.x,0," px"))+'</span><span>y '+E(fmt(c.y,0," px"))+'</span></div>').join(""):'<p class="hint">Four-zero no-detection message received.</p>');
}
function loadFeed(name){if(!live()){alertUser("Live SSH required.");return;}const screen=document.querySelector('.video-screen[data-name="'+CSS.escape(name)+'"]');if(!screen)return;screen.querySelector("img")?.remove();const img=document.createElement("img");img.alt=CAMERA_LABELS[name]+" live video";screen.querySelector(".video-info").textContent="Connecting to NUC port 5000…";img.onerror=()=>{img.remove();screen.querySelector(".video-info").textContent="Stream unavailable · check USB path / server logs";};img.src="/api/video/"+encodeURIComponent(name)+"?t="+Date.now();screen.appendChild(img);streamLoaded=true;syncTransport();}
function metric(label,value,unit,note){return '<article class="panel metric-card"><span class="label">'+E(label)+'</span><div class="metric-value">'+E(value)+(unit?' <span class="unit">'+E(unit)+'</span>':'')+'</div><small>'+E(note)+'</small></article>';}
function renderScience(){const a=fresh("science"),names=["MQ135 raw","Air temperature","Humidity","Pressure","Soil moisture","Soil temperature","Conductivity","Soil pH"],units=["raw","°C","%","hPa","%","°C","µS/cm",""];pill("science-health",a&&a.length>=11?"SAMPLE FRESH":"NO VALID SAMPLE",a&&a.length>=11?"good":"warn");mount("science-cards",names.map((n,i)=>metric(n,fmt(a?.[i],i===0?0:1),units[i],"Array index "+i)).join(""));const vals=[a?.[8],a?.[9],a?.[10]],largest=Math.max(1,...vals.filter(Number.isFinite));mount("nutrients",["Nitrogen","Phosphorus","Potassium"].map((n,i)=>'<div class="nutrient"><div class="pair"><span>'+n+'</span><strong>'+E(fmt(vals[i],1))+'</strong></div><div class="nutrient-track"><i data-width="'+(Number.isFinite(vals[i])?Math.max(0,vals[i]/largest*100):0)+'"></i></div></div>').join("")+'<p class="hint">Relative raw readings, not agronomic recommendations. Units must be confirmed against firmware.</p>');document.querySelectorAll("[data-width]").forEach(el=>el.style.width=el.dataset.width+"%");put("raw-science",a?JSON.stringify(a,null,2):"Waiting for a valid 11-element science array.");}
function renderHardware(){const h=state.health||{},dev=h.devices||{},boards=[1,2,3,4,5];mount("health-grid",[metric("NUC CPU",fmt(h.cpu,0),"%","Current load"),metric("Memory",fmt(h.ram,0),"%","RAM used"),metric("Temperature",fmt(h.temp,1),"°C","Thermal zone"),metric("Disk",fmt(h.disk,0),"%","Workspace filesystem")].join(""));pill("boards-status",boards.filter(i=>dev["/dev/esp"+i]).length+" / 5 aliases",boards.every(i=>dev["/dev/esp"+i])?"good":"warn");
 mount("board-grid",boards.map(i=>{const k="esp"+i,on=running(k),owner=coveredBy(k),present=dev["/dev/"+k];return '<div class="board"><div class="board-label"><h3>ESP32 '+String(i).padStart(2,"0")+'</h3>'+statusDot(present?"good":"bad")+'</div><div class="path">/dev/'+k+'</div><div class="board-status"><span class="'+(present?"green":"amber")+'">'+(present?"Serial alias present":"Alias absent / unknown")+'</span>'+rowStatus(k)+'</div><div class="board-actions"><button class="btn compact" data-service="'+k+'" data-act="'+(on?"stop":"start")+'"'+disabled(!available()||!!owner)+'>'+(on?"Stop":"Agent")+'</button><button class="btn compact" data-reset="'+k+'"'+disabled(!available()||on||!!owner||!present)+'>Reset</button><button class="btn compact" data-log="'+(owner||k)+'">Log</button></div></div>';}).join(""));
 mount("hardware-sensors",Object.keys(boot.services).filter(k=>boot.services[k].section==="sensors").map(k=>serviceRow(k)).join(""));
 mount("hardware-vision",Object.keys(boot.services).filter(k=>boot.services[k].section==="vision").map(k=>serviceRow(k)).join(""));$("hardware-stop").disabled=!available();
}
function renderGraph(){const graph=state.telemetry?.graph||{},nodes=state.telemetry?.nodes||[],filter=$("topic-search").value.toLowerCase();pill("graph-count",Object.keys(graph).length+" TOPICS / "+nodes.length+" NODES");let graphMarkup='<div class="topic-header"><span>NAME / TYPE</span><span>PUB</span><span>SUB</span></div>'+Object.entries(graph).filter(([k,v])=>(k+" "+(v.types||[]).join(" ")).toLowerCase().includes(filter)).sort().map(([k,v])=>'<button class="topic-line '+(k===selectedTopic?"selected":"")+'" data-topic="'+E(k)+'"><span class="topic-name"><strong>'+E(k)+'</strong><small>'+E((v.types||[]).join(" · "))+'</small></span><span>'+E(v.pub)+'</span><span>'+E(v.sub)+'</span></button>').join("");
 if(!Object.keys(graph).length)graphMarkup+='<p class="empty-state">'+E(state.telemetry?.probe_error||"No live graph received.")+'</p>';
 mount("topic-table",graphMarkup);
 mount("node-list",nodes.length?nodes.map(n=>'<div class="node-row">'+statusDot("good")+E(n)+'</div>').join(""):'<p class="empty-state">No nodes received.</p>');
 if(selectedTopic){put("topic-title",selectedTopic);const key=Object.keys(boot.topics).find(k=>boot.topics[k]===selectedTopic);const s=key?samples()[key]:null;let value=s?{age_seconds:s.age,value:s.value}:graph[selectedTopic];if(value?.value?.points)value={...value,value:{...value.value,points:value.value.points.slice(0,12),point_count:value.value.points.length}};put("topic-data",value?JSON.stringify(value,null,2):"No sample or discovered endpoints yet.");}}
function renderConnection(){
 const demo=state.mode==="demo",connected=live(),h=state.health||{};
 put("connection-state",connected?h.host||"Rover connected":demo?"Training mode":state.mode==="connecting"?"Connecting…":"Disconnected");
 pill("connection-pill",connected?"ONLINE":demo?"SIMULATION":"OFFLINE",connected?"good":"warn");
 mount("connection-checks",checkRow("Secure rover link",connected?"Authenticated":demo?"Not connected in training":"Waiting for connection",connected?"good":"warn")+checkRow("ROS workspace",connected?h.overlay_error||"Workspace overlay sourced":"Checked after connection",connected&&!h.overlay_error?"good":"warn")+checkRow("ROS graph",connected?state.telemetry?.probe_error||Object.keys(state.telemetry?.graph||{}).length+" discovered topics":"Live data requires connected NUC",connected&&!state.telemetry?.probe_error?"good":"warn"));
}
function claimList(k){return [k,...(boot.services[k].owns||[])];}
function conflicts(a,b){return claimList(a).some(x=>claimList(b).some(y=>x===y||(boot.services[x].conflict&&boot.services[x].conflict===boot.services[y].conflict)||(x==="detector"&&boot.services[y].cameras?.includes("logi_1080p"))||(y==="detector"&&boot.services[x].cameras?.includes("logi_1080p"))));}
function missingHardware(service){
 const h=state.health||{},missing=[];
 if(!available()||!h.devices||!h.cameras)return missing;
 for(const name of service.owns||[]){
  const c=boot.services[name];
  if(c.device&&!h.devices[c.device])missing.push(c.device);
  for(const cam of c.cameras||[])if(!h.cameras[boot.ports[cam]])missing.push("USB camera "+boot.ports[cam]);
  if(name==="detector"&&!h.cameras["3"])missing.push("Detector USB 3");
 }
 return [...new Set(missing)];
}
function renderLaunches(){
 const query=$("launch-search").value.toLowerCase();
 const entries=Object.entries(boot.services).filter(([k,s])=>s.launch&&(s.label+" "+s.argv.join(" ")).toLowerCase().includes(query));
 put("launch-count",entries.length+" launch files");
 const markup=entries.map(([k,s],i)=>{
  const on=running(k),owners=s.owns||[],blocked=Object.keys(boot.services).filter(x=>x!==k&&running(x)&&conflicts(k,x));
  const missing=missingHardware(s),warnings=state.jobs?.[k]?.warnings||[],pending=inFlight.has("start:"+k)||inFlight.has("stop:"+k);
  return '<article class="panel launch-card launch-color-'+(i%5)+(on?" launch-running":"")+'"><div class="launch-top"><div class="launch-icon">'+(on?"Ⅱ":"▷")+'</div><div class="launch-title"><span class="label">'+E(s.argv[2])+'</span><h2>'+E(s.label)+'</h2></div>'+rowStatus(k)+'</div><code class="launch-command">'+E(s.argv.join(" "))+'</code><p>'+E(s.note)+'</p><div class="launch-tags">'+owners.map(x=>{const v=boot.services[x],bad=v.device&&missing.includes(v.device)||v.cameras?.some(n=>missing.includes("USB camera "+boot.ports[n]))||x==="detector"&&missing.includes("Detector USB 3");return '<span class="'+(bad?"tag-missing":"")+'">'+E(v.label)+'</span>';}).join("")+'</div>'+
  (s.reset_boards?'<div class="launch-warning">Board reset · physical isolation required</div>':'')+
  (missing.length?'<div class="launch-warning advisory"><strong>'+missing.length+' missing hardware paths · launch still allowed</strong><small>'+E(missing.join(" · "))+'</small></div>':"")+
  (warnings.length?'<details class="launch-last"><summary>Last-start warnings ('+warnings.length+')</summary><p>'+E(warnings.join(" · "))+'</p></details>':"")+
  (blocked.length&&!on?'<div class="launch-warning conflict">Stop '+E(blocked.map(x=>boot.services[x].label).join(", "))+' first.</div>':'')+
  '<div class="launch-actions"><button class="btn '+(on?"danger-outline":"primary")+'" data-launch="'+k+'"'+disabled(!available()||!!activeController()||pending||(!on&&blocked.length>0))+'>'+(pending?"Working…":on?"■ Stop launch":"▷ Run launch")+'</button><button class="btn" data-log="'+k+'">View log</button></div></article>';
 }).join("");
 mount("launch-grid",markup||'<p class="empty-state">No matching launch files.</p>');$("launch-stop-all").disabled=!available();
}
function renderConsole(){pill("shell-mode",state.mode==="demo"?"SIMULATION":state.allow_shell?"SHELL ENABLED":"DIAGNOSTICS ONLY",state.mode==="demo"?"warn":state.allow_shell?"good":"");$("shell-command").disabled=!available()||!state.allow_shell;$("shell-run").disabled=!available()||!state.allow_shell;}
function render(){if(!boot)return;renderHeader();if(view==="ops")renderOps();if(view==="mission")renderPlan();if(view==="vision")renderVision();if(view==="science")renderScience();if(view==="hardware")renderHardware();if(view==="graph")renderGraph();if(view==="console")renderConsole();if(view==="connection")renderConnection();if(view==="launches")renderLaunches();}
function clearOpsCamera(){const old=$("ops-camera-image").querySelector("img");if(old){old.removeAttribute("src");old.remove();}opsCameraName=null;syncTransport();put("ops-camera-info","Choose a camera channel below.");}
function switchMap(next){if(mapMode==="camera"&&next!=="camera")clearOpsCamera();mapMode=next;zoom=1;document.querySelectorAll("[data-map]").forEach(x=>x.classList.toggle("seg-active",x.dataset.map===mapMode));drawNavigation();}
function showOpsCamera(name){switchMap("camera");clearOpsCamera();opsCameraName=name;syncTransport();put("ops-camera-info",state.mode==="demo"?"SIMULATION · no live camera footage":"Connecting to "+(CAMERA_LABELS[name]||name)+"…");if(live()&&actualCamera()){const img=document.createElement("img");img.alt=CAMERA_LABELS[name]+" live stream";img.onerror=()=>{img.remove();put("ops-camera-info","Stream unavailable · check camera source / USB path");};img.src="/api/video/"+encodeURIComponent(name)+"?t="+Date.now();$("ops-camera-image").append(img);}drawNavigation();}
function canvasSize(){const canvas=$("nav-canvas"),rect=canvas.getBoundingClientRect(),dpr=Math.min(window.devicePixelRatio||1,2);if(rect.width>0&&rect.height>0){const w=Math.round(rect.width*dpr),h=Math.round(rect.height*dpr);if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;}}return [canvas,canvas.getContext("2d"),canvas.width,canvas.height,dpr];}
function drawNavigation(){
 $("ops-camera").hidden=mapMode!=="camera";$("nav-canvas").hidden=mapMode==="camera";document.querySelector(".map-actions").hidden=mapMode==="camera";
 if(mapMode!=="lidar")$("radar-sweep").hidden=true;
 if(mapMode==="camera"){put("scan-status",opsCameraName?CAMERA_LABELS[opsCameraName]||opsCameraName:"Select a camera channel");$("scan-dot").className="signal-dot "+(live()&&actualCamera()?"good":"demo");put("map-scale",state.mode==="demo"?"Simulation · no camera footage":"NUC MJPEG over encrypted SSH");return;}
 const [canvas,ctx,w,h,dpr]=canvasSize();const cx=w*.5,cy=h*.51,scaleFactor=dpr,base=Math.min(w,h);
 if(mapMode==="lidar"){
  drawRadar(ctx,w,h,dpr);
 }else{
 ctx.fillStyle="#0d1528";ctx.fillRect(0,0,w,h);ctx.lineWidth=scaleFactor;
 const grid=25*dpr;ctx.strokeStyle="#25354e";
 ctx.beginPath();for(let x=cx%grid;x<w;x+=grid){ctx.moveTo(x,0);ctx.lineTo(x,h);}for(let y=cy%grid;y<h;y+=grid){ctx.moveTo(0,y);ctx.lineTo(w,y);}ctx.stroke();
 ctx.font=10*dpr+"px monospace";ctx.textAlign="center";
 const gps=fresh("gps"),goal=previewGoal||state.goal,fix=gps?.fix&&Number.isFinite(gps.lat)&&Number.isFinite(gps.lon)?gps:null;
 const origin=track[0]||fix||goal;
 if(origin){const meters=p=>[(p.lon-origin.lon)*111320*Math.cos(origin.lat*Math.PI/180),(p.lat-origin.lat)*110540];const coords=track.map(meters);const g=goal&&Number.isFinite(goal.lat)&&Number.isFinite(goal.lon)?meters(goal):null;let all=[...coords,...(g?[g]:[])];let max=Math.max(12,...all.map(p=>Math.hypot(...p)*1.2));const scale=(base*.42)/Math.max(2,max/zoom);
 ctx.strokeStyle="#496c95";ctx.beginPath();ctx.moveTo(cx,0);ctx.lineTo(cx,h);ctx.moveTo(0,cy);ctx.lineTo(w,cy);ctx.stroke();ctx.strokeStyle="#63eddd";ctx.lineWidth=2*dpr;ctx.beginPath();coords.forEach(([x,y],i)=>i?ctx.lineTo(cx+x*scale,cy-y*scale):ctx.moveTo(cx+x*scale,cy-y*scale));ctx.stroke();
 const current=coords.at(-1)||[0,0];drawRover(ctx,cx+current[0]*scale,cy-current[1]*scale,dpr);
 if(g){ctx.strokeStyle="#f3c16c";ctx.setLineDash([6*dpr,5*dpr]);ctx.beginPath();ctx.moveTo(cx+current[0]*scale,cy-current[1]*scale);ctx.lineTo(cx+g[0]*scale,cy-g[1]*scale);ctx.stroke();ctx.setLineDash([]);ctx.fillStyle="#f3c16c";ctx.beginPath();ctx.arc(cx+g[0]*scale,cy-g[1]*scale,5*dpr,0,Math.PI*2);ctx.fill();ctx.fillText("GOAL",cx+g[0]*scale,cy-g[1]*scale-10*dpr);}
 ctx.fillStyle="#a6b8a7";ctx.textAlign="center";ctx.fillText("N",cx,15*dpr);ctx.fillText("E",w-12*dpr,cy+13*dpr);put("map-scale","Local GPS plot · "+fmt(max/zoom,0," m range"));
 }else{ctx.fillStyle="#9aad9d";ctx.font=13*dpr+"px system-ui";ctx.fillText("Waiting for a GPS fix or goal",cx,cy);put("map-scale","Local GPS plot · no basemap");}
 put("scan-status",fix?(state.mode==="demo"?"SIM · ":"")+"GPS fix · "+track.length+" points":"No valid fix");$("scan-dot").className="signal-dot "+(fix?"good":"bad");
 }}
// Projection keeps the original ROS sensor axes. Range is radial, never rectangular.
function radarPoint(p,cx,cy,radius,maxRange){
 if(!Array.isArray(p)||p.length<2||!Number.isFinite(p[0])||!Number.isFinite(p[1]))return null;
 const distance=Math.hypot(p[0],p[1]);
 if(distance<=0||distance>maxRange)return null;
 const scale=radius/maxRange;
 return {x:cx-p[1]*scale,y:cy-p[0]*scale,distance};
}
function drawRadar(ctx,w,h,dpr){
 const s=scanSample(),points=s?.points||[],maxRange=8/zoom;
 const cx=w/2,cy=h/2,r=Math.max(10*dpr,Math.min(w/2-39*dpr,h/2-42*dpr)),tau=2*Math.PI;
 ctx.fillStyle="#0b1223";ctx.fillRect(0,0,w,h);
 const glow=ctx.createRadialGradient(cx,cy,0,cx,cy,r*1.35);
 if(glow){glow.addColorStop(0,"#14473d");glow.addColorStop(.64,"#12273c");glow.addColorStop(1,"#0b1223");ctx.fillStyle=glow;ctx.fillRect(0,0,w,h);}
 ctx.save();ctx.lineWidth=dpr;ctx.font=11*dpr+"px system-ui";ctx.textAlign="center";ctx.textBaseline="middle";
 ctx.strokeStyle="#71dec721";ctx.beginPath();ctx.arc(cx,cy,r+7*dpr,0,tau);ctx.stroke();
 // Four equal distance rings, so zoom always has clearly readable units.
 for(let i=1;i<=4;i++){
  const rr=r*i/4;ctx.strokeStyle=i===4?"#75d8cd88":"#6ba9bd49";ctx.beginPath();ctx.arc(cx,cy,rr,0,tau);ctx.stroke();
  if(i<4){ctx.fillStyle="#9db8cf";ctx.textAlign="left";ctx.fillText(fmt(maxRange*i/4, maxRange<4?2:1," m"),cx+7*dpr,cy-rr+9*dpr);}
 }
 ctx.textAlign="center";
 for(let i=0;i<72;i++){
  const a=i*tau/72,major=i%6===0,xx=Math.sin(a),yy=-Math.cos(a);
  ctx.strokeStyle=major?"#86aecb80":"#52738e6b";ctx.beginPath();
  ctx.moveTo(cx+xx*(r-(major?9:4)*dpr),cy+yy*(r-(major?9:4)*dpr));ctx.lineTo(cx+xx*r,cy+yy*r);ctx.stroke();
  if(major){ctx.strokeStyle=i%18===0?"#7fc1d970":"#5d83a131";ctx.beginPath();ctx.moveTo(cx,cy);ctx.lineTo(cx+xx*r,cy+yy*r);ctx.stroke();}
 }
 // Angle labels are counter-clockwise, as in the LaserScan sensor frame.
 ctx.fillStyle="#b2c5df";for(const [angle,label] of [[0,"0° / +X"],[90,"90° / +Y"],[180,"180°"],[270,"270°"]]){
  const t=angle*Math.PI/180,rr=r+18*dpr,px=cx-Math.sin(t)*rr,py=cy-Math.cos(t)*rr;
  ctx.fillText(label,Math.max(35*dpr,Math.min(w-35*dpr,px)),py);
 }
 let nearest=null,visible=0;const plotted=[];
 for(const p of points){const q=radarPoint(p,cx,cy,r,maxRange);if(!q)continue;plotted.push(q);visible++;if(!nearest||q.distance<nearest.distance)nearest=q;}
 // Draw measured points in two bounded batches. Amber is proximity only, not collision prediction.
 for(const close of [false,true]){
  ctx.fillStyle=close?"#ffc075":"#72f0d6";ctx.beginPath();
  for(const q of plotted){if((q.distance<1.5)!==close)continue;const dot=1.8*dpr;ctx.moveTo(q.x+dot,q.y);ctx.arc(q.x,q.y,dot,0,tau);}
  ctx.fill();
 }
 if(nearest){ctx.strokeStyle="#ffd18f";ctx.lineWidth=1.5*dpr;ctx.beginPath();ctx.arc(nearest.x,nearest.y,6*dpr,0,tau);ctx.stroke();}
 drawRover(ctx,cx,cy,dpr);ctx.restore();
 const sweep=$("radar-sweep");sweep.style.width=2*r/dpr+"px";sweep.style.height=2*r/dpr+"px";sweep.hidden=!s||visible===0;
 if(!s||!visible){ctx.fillStyle="#b1c5df";ctx.font=12*dpr+"px system-ui";ctx.textAlign="center";ctx.fillText(!s?"No fresh LiDAR scan":"No returns in selected range",cx,cy+r*.59);}
 const key=fresh("rado_scan")?"rado_scan":"scan";
 put("scan-status",s?(state.mode==="demo"?"SIM · ":"")+(s.frame||"sensor")+" · "+visible+"/"+points.length+" in view":"No fresh scan");
 $("scan-dot").className="signal-dot "+(s?"good":"bad");
 put("map-scale","Sensor frame · "+fmt(maxRange,1," m")+(s?" · "+boot.topics[key]:"")+" · visual sweep");
}
function drawRover(ctx,x,y,dpr){ctx.save();ctx.translate(x,y);ctx.fillStyle="#d4f8ff";ctx.strokeStyle="#63eddd";ctx.lineWidth=1.5*dpr;ctx.beginPath();ctx.moveTo(0,-9*dpr);ctx.lineTo(6*dpr,7*dpr);ctx.lineTo(0,4*dpr);ctx.lineTo(-6*dpr,7*dpr);ctx.closePath();ctx.fill();ctx.beginPath();ctx.arc(0,0,12*dpr,0,Math.PI*2);ctx.stroke();ctx.restore();}
function ask(title,text,label="I confirm the rover is physically isolated, a hardware stop is available, and a spotter is present."){
 put("confirm-title",title);put("confirm-text",text);put("confirm-label",label);$("confirm-check").checked=false;$("confirm-yes").disabled=true;$("confirm-dialog").showModal();return new Promise(r=>resolveConfirm=r);}
function finish(v){$("confirm-dialog").close();if(resolveConfirm){resolveConfirm(v);resolveConfirm=null;}}
function fillConnection(){const f=$("connection-form");const c=state.config||{target:"rover@192.168.1.25",workspace:"~/Varuna-27",ros:"jazzy",domain:0,port:22,overlays:[]};for(const [k,v] of Object.entries(c)){if(k!=="password"&&f.elements[k])f.elements[k].value=Array.isArray(v)?v.join("\n"):v;}if(f.elements.password)f.elements.password.value="";put("auth-backend",window.VARUNA_PREVIEW?"Offline preview · use the local server for password login.":boot?.password_auth===true?"Password login available · backend "+(boot.build||"updated"):"Older backend detected · restart the updated Python server before password login.");$("connect-error").hidden=true;sshHint();}
function configDialog(){setView("connection");}
function sshHint(){const f=$("connection-form");put("ssh-preview","ssh -p "+f.elements.port.value+" "+f.elements.target.value);}
async function prepare(){await action("prepare",{id:mission});}
async function stopAll(){if(await ask("Stop managed stack","All dashboard-owned controllers, camera servers, agents and sensors will be stopped. This is not a physical emergency stop.","I want to stop all managed processes."))await action("stop_all");}
function goalInput(){const cone=$("cone-select").value,lat=$("goal-lat").value,lon=$("goal-lon").value;if(!cone||!lat.trim()||!lon.trim())throw Error("Enter the cone class and both coordinates.");const g={cone:Number(cone),lat:Number(lat),lon:Number(lon)};if(!Number.isFinite(g.lat)||!Number.isFinite(g.lon)||g.lat< -80||g.lat>84||g.lon< -180||g.lon>180)throw Error("Invalid UTM-compatible goal coordinates.");return g;}
async function startController(){let g;try{if(mission==="auto")g=goalInput();}catch(e){alertUser(e.message,true);return;}const label=boot.services[selected().controller].label;if(await ask("Start "+label,"This starts a ROS controller that can command physical drive / arm outputs."+(g?"\nGoal: "+g.lat+", "+g.lon+" · "+boot.classes[g.cone]:"")+"\nUse only after your team's physical bench checks.")){await action("start",{id:selected().controller,confirmed:true,...(g?{goal:g}:{})});}}
async function loadLogs(){const r=await action("logs",{id:$("log-select").value},true);if(r){put("log-output",r.output);$("log-output").scrollTop=$("log-output").scrollHeight;}}
document.addEventListener("click",async e=>{const b=e.target.closest("button");if(!b)return;
 if(b.dataset.view){setView(b.dataset.view);return;}
 if(b.dataset.mission){setMission(b.dataset.mission);return;}
 if(b.dataset.map){switchMap(b.dataset.map);return;}
 if(b.dataset.close){$(b.dataset.close).close();return;}
 if(b.dataset.log){$("log-select").value=b.dataset.log;setView("console");loadLogs();return;}
 if(b.dataset.camera){showOpsCamera(b.dataset.camera);return;}
 if(b.dataset.feed){loadFeed(b.dataset.feed);return;}
 if(b.dataset.topic){selectedTopic=b.dataset.topic;renderGraph();return;}
 if(b.dataset.fullscreen){const screen=document.querySelector('.video-screen[data-name="'+CSS.escape(b.dataset.fullscreen)+'"]');if(screen?.requestFullscreen)screen.requestFullscreen().catch(e=>alertUser(e.message,true));else alertUser("Full screen is not supported in this browser.",true);return;}
 if(b.dataset.launch){const k=b.dataset.launch,s=boot.services[k];if(running(k)){await action("stop",{id:k});return;}const ok=await ask("Run "+s.argv.at(-1),s.argv.join(" ")+"\n\n"+s.note+(missingHardware(s).length?"\n\nMissing hardware: "+missingHardware(s).join(", ")+". The original launch will still be attempted.":""),s.reset_boards?"I confirm the rover is physically isolated, controllers are stopped and board resets are safe.":"I want to run this launch file in the selected workspace.");if(ok)await action("start",{id:k,confirmed:true});return;}
 if(b.dataset.service){b.disabled=true;await action(b.dataset.act,{id:b.dataset.service});return;}
 if(b.dataset.reset){if(await ask("Reset "+b.dataset.reset.toUpperCase(),"This opens the matching serial device and toggles the board reset lines. Ensure its agent and controllers are stopped."))await action("reset",{id:b.dataset.reset,confirmed:true});return;}
 if(b.dataset.diag){const r=await action("diagnostic",{id:b.dataset.diag},true);if(r)put("shell-output","$ "+b.dataset.diag+"\n"+r.output+"\n[exit "+r.code+"]");return;}
});
$("settings-btn").onclick=$("rail-connect").onclick=$("connect-btn").onclick=configDialog;
$("connection-form").addEventListener("input",sshHint);
$("copy-ssh").onclick=async()=>{try{await navigator.clipboard.writeText($("ssh-preview").textContent);alertUser("Command copied.");}catch(e){alertUser("Select the command text to copy it.",true);}};
$("connection-form").onsubmit=async e=>{e.preventDefault();const b=$("ssh-connect");b.disabled=true;put("ssh-connect","Connecting…");$("connect-error").hidden=true;try{const settings=Object.fromEntries(new FormData(e.target));if(e.target.elements.password)e.target.elements.password.value="";if(settings.password&&boot?.password_auth!==true)throw Error("The running backend is an older build. Stop it safely, start the updated server and reload this page before entering your password again.");await api("/api/connect",settings);alertUser("NUC session authenticated.");setView("ops");}catch(err){put("connect-error",err.message);$("connect-error").hidden=false;}finally{b.disabled=false;put("ssh-connect","Connect to rover →");refresh();}};
$("demo-btn").onclick=async()=>{try{await api("/api/demo",{});alertUser("Training mode selected.");setView("ops");}catch(e){alertUser(e.message,true);}refresh();};
$("confirm-check").onchange=()=>{$("confirm-yes").disabled=!$("confirm-check").checked;};$("confirm-yes").onclick=()=>finish(true);$("confirm-no").onclick=$("confirm-x").onclick=()=>finish(false);$("confirm-dialog").addEventListener("cancel",e=>{e.preventDefault();finish(false);});
$("halt-btn").onclick=$("stop-controller").onclick=()=>action("halt");
$("prepare-btn").onclick=$("plan-prepare").onclick=prepare;$("stop-stack-btn").onclick=$("hardware-stop").onclick=$("launch-stop-all").onclick=stopAll;
$("unlock-btn").onclick=async()=>{if(state.armed)return action("halt");if(await ask("Unlock controller interlock","This permits a separate, explicitly confirmed controller start. It is not a hardware safety interlock."))await action("arm",{confirmed:true});};
$("start-controller").onclick=startController;
$("preview-goal").onclick=()=>{try{previewGoal=goalInput();mapMode="gps";document.querySelectorAll("[data-map]").forEach(x=>x.classList.toggle("seg-active",x.dataset.map==="gps"));zoom=1;setView("ops");alertUser("Goal preview only. Nothing sent to the rover.");}catch(e){alertUser(e.message,true);}};
$("vision-start").onclick=()=>action("start",{id:"camera_"+mission});
$("vision-load").onclick=()=>document.querySelectorAll(".video-screen").forEach(s=>loadFeed(s.dataset.name));
$("topic-search").oninput=renderGraph;$("launch-search").oninput=renderLaunches;
function quickResults(){
 const q=$("quick-search").value.trim().toLowerCase();
 mount("quick-results",Object.entries(VIEWS).filter(([k,v])=>v.toLowerCase().includes(q)).map(([k,v])=>'<button class="quick-result" data-view="'+E(k)+'"><span>'+E(v)+'</span><span>↗</span></button>').join("")+(!q||"topic monitor".includes(q)?'<a class="quick-result" href="'+E(document.querySelector("a.topic-link")?.href||"/topics")+'" target="_blank" rel="noopener"><span>Topic monitor</span><span>↗</span></a>':""));
}
function openQuick(){if(!boot)return;$("quick-search").value="";quickResults();$("quick-dialog").showModal();$("quick-search").focus?.();}
$("quick-open").onclick=openQuick;$("quick-close").onclick=()=>$("quick-dialog").close();$("quick-search").oninput=quickResults;
document.addEventListener("keydown",e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"){e.preventDefault();if(!$("quick-dialog").open)openQuick();}});

$("log-refresh").onclick=loadLogs;$("log-select").onchange=loadLogs;
$("shell-run").onclick=async()=>{const command=$("shell-command").value.trim();if(!command)return;if(await ask("Execute unrestricted NUC command",command+"\n\nThis can bypass all dashboard interlocks and modify the NUC.","I understand and authorize this exact command.")){const r=await action("shell",{command,confirmed:true},true);if(r)put("shell-output","$ "+command+"\n"+r.output+"\n[exit "+r.code+"]");}};
$("zoom-in").onclick=()=>{zoom=Math.min(4,zoom*1.3);drawNavigation();};$("zoom-out").onclick=()=>{zoom=Math.max(.35,zoom/1.3);drawNavigation();};$("map-reset").onclick=()=>{zoom=1;drawNavigation();};
window.addEventListener("resize",()=>{if(view==="ops"&&boot)drawNavigation();});
(async()=>{try{
 boot=await api("/api/bootstrap");put("revision",boot.revision.slice(0,7));$("repo-link").href=boot.source;
 $("cone-select").innerHTML='<option value="">Select cone class</option>'+Object.entries(boot.classes).map(([k,v])=>'<option value="'+E(k)+'">'+E(k)+" · "+E(v)+'</option>').join("");
 $("log-select").innerHTML=[["telemetry","Read-only telemetry"],...Object.entries(boot.services).map(([k,s])=>[k,s.label])].map(([k,v])=>'<option value="'+E(k)+'">'+E(v)+'</option>').join("");
 $("diagnostics").innerHTML=boot.diagnostics.map(k=>'<button class="btn compact" data-diag="'+E(k)+'">'+E(({host:"Host details",usb:"USB devices",devices:"Serial aliases",disk:"Disk space",packages:"ROS executables",graph:"ROS topics",workspace:"Git status"})[k]||k)+'</button>').join("");
 renderTabs();feed=stateFeed({read:readState,accept:acceptState,fail:transportError,enabled:boot.push===true});await feed.start();window.addEventListener("pagehide",()=>feed?.close());window.addEventListener("pageshow",e=>{if(e.persisted)window.location.reload();});setInterval(()=>put("clock",new Date().toLocaleTimeString("en-GB",{hour12:false})),1000);put("clock",new Date().toLocaleTimeString("en-GB",{hour12:false}));setInterval(()=>{if(view==="console"&&$("log-follow").checked&&!busy)loadLogs();},1800);
 }catch(e){alertUser("Startup failed: "+e.message,true);}})();
