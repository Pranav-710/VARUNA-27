// Offline-only preview transport. No actual command, network or hardware request.
(function(){
 const B=window.PREVIEW_BOOTSTRAP, initial=window.PREVIEW_STATE;
 const defaultWatches=window.VARUNA_TOPIC_PREVIEW?Object.keys(initial.telemetry.graph).slice(0,B.watch_limit):[];
 let D=structuredClone(initial), current="recon", start=Date.now(),watch=[...defaultWatches],watchCount=0;
 const owned=k=>D.jobs[k]?.state==="running";
 const active=k=>owned(k)||Object.entries(B.services).some(([x,v])=>owned(x)&&v.owns?.includes(k));
 function mark(k,on){D.jobs[k]={state:on?"running":"stopped",pid:on?1200+Object.keys(B.services).indexOf(k):null};}
 function note(msg){D.events.unshift({time:new Date().toLocaleTimeString("en-GB"),text:"[PREVIEW] "+msg,level:"info"});D.events=D.events.slice(0,50);}
 function halt(){for(const [k,v] of Object.entries(B.services))if(v.motion)mark(k,false);D.armed=false;}
 function claims(k){return [k,...(B.services[k].owns||[])];}
 function conflict(k,o){return claims(k).some(a=>claims(o).some(b=>a===b||(B.services[a].conflict&&B.services[a].conflict===B.services[b].conflict)||(a==="detector"&&B.services[b].cameras?.includes("logi_1080p"))||(b==="detector"&&B.services[a].cameras?.includes("logi_1080p"))));}
 function assertStart(k,pending=[]){const s=B.services[k];if(!s)throw Error("Unknown process");if(owned(k))return;for(const [o,v] of Object.entries(B.services)){if(o!==k&&(owned(o)||pending.includes(o))&&conflict(k,o))throw Error("Resource conflict: stop "+v.label+" first.");}}
 function snapshot(){let samples={}; const seed=initial.telemetry.samples;const put=(k,v)=>samples[k]={age:.1,value:v};
  if(active("gps")){samples.gps=seed.gps;samples.heading=seed.heading;}
  if(active("lidar")){samples.scan=seed.scan;samples.rado_scan=seed.rado_scan;}
  if(active("joy")){samples.joy1=seed.joy1;samples.joy2=seed.joy2;}
  if(active("detector"))put("cones",[{index:1,x:316,y:278,cls:3}]);
  if(current==="abex"&&Object.keys(D.jobs).some(k=>k.startsWith("esp")&&active(k)))put("science",[124,26.4,54.8,1012.7,34.2,24.1,320,6.8,12,8,14]);
  D.telemetry.samples=samples;D.telemetry.graph={};for(const k of Object.keys(samples))D.telemetry.graph[B.topics[k]]=initial.telemetry.graph[B.topics[k]]||{types:[k==="science"||k==="cones"?"std_msgs/msg/Float32MultiArray":"sensor_msgs/msg/LaserScan"],pub:1,sub:1};
  D.telemetry.watch_topics=watch;D.telemetry.watched={};D.telemetry.watch_errors={};watchCount++;
  for(const [k,n] of Object.entries(B.topics))if(watch.includes(n)&&samples[k])D.telemetry.watched[n]={age:.1,value:samples[k].value,count:watchCount,hz:null,publishers:["/offline_preview"],subscribers:["/varuna_ground_station_readonly"]};
  D.telemetry.nodes=["/offline_preview",...Object.keys(D.jobs).filter(active).map(k=>"/"+k)];
  D.health.uptime=3240+Math.round((Date.now()-start)/1000);return structuredClone(D);
 }
 function result(action,x){
  const k=x.id;let msg;
  if(action==="halt"){halt();msg="Preview controllers stopped and locked.";}
  else if(action==="stop_all"){halt();for(const key of Object.keys(D.jobs))mark(key,false);msg="Preview stack stopped.";}
  else if(action==="prepare"){const p=B.profiles[k];if(!p)throw Error("Unknown profile.");if(Object.keys(D.jobs).some(o=>B.services[o].motion&&active(o)))throw Error("Stop motion first.");const keys=p.services.filter(k=>!Object.entries(B.services).some(([x,v])=>owned(x)&&v.owns?.includes(k)));const results={};for(const key of keys){try{assertStart(key);mark(key,true);results[key]="started";}catch(e){results[key]="skipped/failed: "+e.message;}}current=k;const partial=Object.values(results).some(v=>v.startsWith("skipped"));msg=p.label+(partial?" · partial preview stack":" preview stack prepared.");note(msg);return {message:msg,results,partial};}
  else if(action==="arm"){if(!x.confirmed)throw Error("Confirm first.");D.armed=true;msg="Preview motion unlocked.";}
  else if(action==="start"){assertStart(k);const s=B.services[k];if(s.launch){if(!x.confirmed)throw Error("Confirm launch first.");if(Object.keys(D.jobs).some(o=>B.services[o].motion&&active(o)))throw Error("Stop motion first.");if(k==="launch_abex")current="abex";}if(s.motion){if(!D.armed||!x.confirmed)throw Error("Unlock and confirm first.");if(k==="auto_ctrl"){if(!x.goal||![1,2,3,4,5,6,7,9].includes(x.goal.cone)||!Number.isFinite(x.goal.lat)||!Number.isFinite(x.goal.lon))throw Error("Enter valid goal coordinates and cone class.");if(!active("gps")||!active("lidar")||!active("detector"))throw Error("Prepare Auto sensors first.");D.goal=x.goal;}else if(!active("joy"))throw Error("Prepare joystick input first.");}mark(k,true);msg=s.label+" started (preview).";}
  else if(action==="stop"){if(B.services[k].motion)halt();else{if(Object.keys(D.jobs).some(o=>B.services[o].motion&&active(o)))throw Error("Stop controllers first.");mark(k,false);}msg=B.services[k].label+" stopped (preview).";}
  else if(action==="reset"){if(!x.confirmed||active(k)||Object.keys(D.jobs).some(o=>B.services[o].motion&&active(o)))throw Error("Confirm reset and stop motion/agent.");msg=k+" reset simulated.";}
  else if(action==="watch_topics"){if(!Array.isArray(x.topics)||x.topics.length>B.watch_limit||x.topics.some(n=>!snapshot().telemetry.graph[n]))throw Error("Select up to "+B.watch_limit+" discovered topics.");watch=[...new Set(x.topics)];return {message:"Preview watch selection updated.",topics:watch};}
  else if(action==="logs")return {output:"[OFFLINE PREVIEW] "+(B.services[k]?.label||"ROS sampler")+"\nState: "+(D.jobs[k]?.state||"training")+"\nNo NUC contacted."};
  else if(action==="diagnostic"||action==="shell")return {code:0,output:"[OFFLINE PREVIEW] No remote command executed."};else throw Error("Unknown action.");
  note(msg);return {message:msg};
 }
 window.fetch=async function(path,opt={}){const response=(ok,data)=>({ok,json:async()=>ok?{ok:true,data}:{ok:false,error:data}});try{const x=opt.body?JSON.parse(opt.body):{};if(path==="/api/bootstrap")return response(true,B);if(path==="/api/state")return response(true,snapshot());if(path==="/api/action")return response(true,result(x.action,x));if(path==="/api/demo"){D=structuredClone(initial);current="recon";watch=[...defaultWatches];return response(true,snapshot());}if(path==="/api/connect")throw Error("This standalone preview cannot connect to the NUC. Extract the server ZIP, run ./start.sh, and open http://127.0.0.1:8088.");throw Error("Offline preview only.");}catch(e){return response(false,e.message);}};
})();
