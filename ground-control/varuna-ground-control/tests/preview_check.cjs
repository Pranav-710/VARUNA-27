// Dependency-free simulated DOM/runtime checks. No browser or rover required.
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict"),path=require("node:path");
function load(name){
 const html=fs.readFileSync(path.resolve(__dirname,"../..",name),"utf8");
 const ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(x=>x[1]),elements={};
 const canvas=new Proxy({}, {get:(o,k)=>o[k]??(()=>{}),set:(o,k,v)=>(o[k]=v,true)});
 function element(id){
  if(elements[id])return elements[id];
  const classes=new Set();
  return elements[id]={id,textContent:"",innerHTML:"",value:"",dataset:{},style:{},hidden:false,disabled:false,checked:false,open:false,
   classList:{toggle(k,v){const next=v===undefined?!classes.has(k):v;next?classes.add(k):classes.delete(k);return next;},contains:k=>classes.has(k),add:k=>classes.add(k),remove:k=>classes.delete(k)},
   querySelector:()=>null,querySelectorAll:()=>[],getBoundingClientRect:()=>({width:700,height:420}),getContext:()=>canvas,width:150,height:80,
   addEventListener(){},append(){},remove(){},close(){this.open=false},showModal(){this.open=true},focus(){},scrollHeight:0,setAttribute(){},removeAttribute(){},
   elements:Object.fromEntries(["target","workspace","ros","domain","port","overlays","password"].map(k=>[k,{value:""}]))};
 }
 ids.forEach(element);
 const document={getElementById:id=>{assert(elements[id],"Missing ID "+id);return elements[id]},querySelectorAll:()=>[],querySelector:selector=>element("fake:"+selector),addEventListener(){},createElement:()=>element("created")};
 const sandbox={console,structuredClone,document,window:null,Date,Math,URL,Blob,navigator:{clipboard:{writeText:async()=>{}}},setInterval(){},clearInterval(){},setTimeout(){},clearTimeout(){},addEventListener(){},scrollTo(){},CSS:{escape:x=>x}};
 sandbox.window=sandbox;const context=vm.createContext(sandbox);
 for(const script of html.matchAll(/<script>([\s\S]*?)<\/script>/g))vm.runInContext(script[1],context);
 return {sandbox,context,elements};
}
const delay=()=>new Promise(r=>setTimeout(r,30));
module.exports=(async()=>{
 const main=load("VARUNA-27-preview.html");await delay();
 assert.equal(main.elements["mission-title"].textContent,"RADO RECON",main.elements.alert.textContent);
 assert.equal(main.elements["feed-mode"].textContent,"Offline preview");
 // Radar coordinates: sensor +X up, +Y left, exact radial clipping.
 const evaluate=code=>vm.runInContext(code,main.context);
 assert.equal(evaluate('radarPoint([2,0],100,100,80,8).y'),80);
 assert.equal(evaluate('radarPoint([0,2],100,100,80,8).x'),80);
 assert.equal(evaluate('radarPoint([0,-2],100,100,80,8).x'),120);
 assert.equal(evaluate('radarPoint([-2,0],100,100,80,8).y'),120);
 assert.equal(evaluate('radarPoint([8,8],100,100,80,8)'),null);
 assert.equal(evaluate('radarPoint([NaN,1],100,100,80,8)'),null);
 assert.equal(evaluate('radarPoint([0,0],100,100,80,8)'),null);
 assert.equal(evaluate('radarPoint([0,2],100,100,80,4).x'),60);
 assert.equal(main.elements["radar-sweep"].hidden,false);
 evaluate('switchMap("gps")');assert.equal(main.elements["radar-sweep"].hidden,true);
 evaluate('switchMap("camera")');assert.equal(main.elements["radar-sweep"].hidden,true);
 evaluate('switchMap("lidar")');
 evaluate('let priorState=state;state={...state,stale:true};drawNavigation()');
 assert.equal(main.elements["radar-sweep"].hidden,true);
 assert.equal(main.elements["scan-status"].textContent,"No fresh scan");
 evaluate('state=priorState;drawNavigation()');
 assert.equal(main.elements["radar-sweep"].hidden,false);

 for(const view of ["mission","vision","science","hardware","graph","console","connection","launches","ops"]){
  vm.runInContext("setView("+JSON.stringify(view)+")",main.context);
 }
 vm.runInContext('setView("launches");openQuick()',main.context);
 assert(main.elements["quick-results"].innerHTML.includes("Launch files"));
 assert(main.elements["launch-grid"].innerHTML.includes("rado_sensors.launch.py"));
 main.elements["launch-search"].value="sensors";main.elements["launch-search"].oninput();
 assert.equal(main.elements["launch-count"].textContent,"1 launch files");
 main.elements["launch-search"].value="";main.elements["launch-search"].oninput();
 const fx=main.sandbox.fetch,call=async(action,extra={})=>(await(await fx("/api/action",{body:JSON.stringify({action,...extra})})).json());
 const partial=await call("prepare",{id:"auto"});assert(partial.ok&&partial.data.partial);
 assert.equal((await call("start",{id:"launch_sensors",confirmed:true})).ok,false);
 assert.equal((await call("stop_all")).ok,true);
 await vm.runInContext('action("start",{id:"launch_sensors",confirmed:true})',main.context);await delay();
 assert(main.elements["launch-report"].innerHTML.includes("started"));
 assert.equal((await call("start",{id:"esp1"})).ok,false);
 const mon=load("VARUNA-27-topic-monitor-preview.html");await delay();
 assert.equal(mon.elements["watch-count"].textContent,"6 / 32",mon.elements["monitor-notice"].textContent);
 assert.equal((mon.elements["watched"].innerHTML.match(/class="panel watch-card"/g)||[]).length,6);
 await vm.runInContext('updateSelection([])',mon.context);await delay();
 await mon.elements["watch-shown"].onclick();await delay();
 assert.equal(mon.elements["watch-count"].textContent,"6 / 32");
 await vm.runInContext('updateSelection(["/fix"])',mon.context);await delay();
 assert(mon.elements["watched"].innerHTML.includes("21.1467"));
 mon.elements["density"].onclick();assert(mon.elements["watched"].classList.contains("dense"));
 mon.elements["focus-mode"].onclick();assert.equal(mon.elements["focus-mode"].textContent,"Show registry");
 // Test push/poll switching with synthetic transport callbacks, not a browser.
 const code=fs.readFileSync(path.resolve(__dirname,"../web/live-feed.js"),"utf8"),streams=[],events=[];
 class MockEventSource{constructor(url){this.url=url;streams.push(this)}close(){this.closed=true}}
 const sandbox={window:{},Date,EventSource:MockEventSource,setInterval:()=>1,clearInterval(){},read:async()=>({value:1}),accept:(s,m)=>events.push([s,m.transport]),fail:e=>{throw e}};
 vm.createContext(sandbox);vm.runInContext(code+"\nlet stream=stateFeed({read,accept,fail});",sandbox);
 await vm.runInContext("stream.start()",sandbox);assert.equal(events.at(-1)[1],"poll");
 streams[0].onmessage({data:'{"value":2}'});assert.equal(events.at(-1)[0].value,2);assert.equal(events.at(-1)[1],"push");
 vm.runInContext("stream.suspendPush(true)",sandbox);await delay();assert(streams[0].closed);assert.equal(events.at(-1)[1],"poll");
 vm.runInContext("stream.suspendPush(false);stream.close()",sandbox);assert(streams[1].closed);
 console.log("JS runtime checks passed: all cockpit views, radar geometry and stale/mode transitions, navigation, filtering, partial prepare, launch report, 32-topic monitor, compact/focus modes, transport switching.");
 return true;
})().catch(e=>{if(require.main!==module)throw e;console.error(e);process.exitCode=1});
