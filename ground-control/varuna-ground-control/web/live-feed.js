"use strict";
// Current-state push with bounded fallback, not an event backlog. When all
// camera feeds are open the main tab deliberately polls to reserve an HTTP
// connection slot for commands and the independent monitor.
function stateFeed({read,accept,fail,enabled=true}){
 let source=null,opened=0,lastPush=0,lastRead=0,lastGood=0,retryAt=0,polling=false,revision=0,suspended=false,closed=false,times=[];
 let timer=null,mode="poll";
 function emit(value,kind){
  const now=Date.now();lastGood=now;mode=kind;times.push(now);times=times.filter(t=>t>=now-3000);
  const rate=times.length>1?Math.round((times.length-1)*10000/Math.max(1,now-times[0]))/10:null;
  accept(value,{transport:kind,rate});
 }
 function closePush(){if(source){source.close();source=null;}lastPush=0;opened=0;}
 function connect(){
  if(closed||suspended||!enabled||window.VARUNA_PREVIEW||typeof EventSource==="undefined"||source||Date.now()<retryAt)return;
  opened=Date.now();const stream=new EventSource("/api/events");source=stream;
  stream.onmessage=e=>{if(source!==stream)return;try{const value=JSON.parse(e.data);lastPush=Date.now();revision++;emit(value,"push");}catch(err){closePush();retryAt=Date.now()+2500;}};
  stream.onerror=()=>{if(source!==stream)return;closePush();retryAt=Date.now()+2500;poll();};
 }
 async function poll(){
  if(closed||polling)return;
  polling=true;lastRead=Date.now();const received=revision;
  try{const value=await read();if(received===revision&&!closed)emit(value,window.VARUNA_PREVIEW?"preview":"poll");}
  catch(error){if(received===revision&&!closed&&Date.now()-lastGood>1800)fail(error);}
  finally{polling=false;}
 }
 function tick(){
  if(closed)return;
  const now=Date.now();
  if(source&&now-(lastPush||opened)>2200){closePush();retryAt=now+2500;}
  if(!source)connect();
  if((!source||!lastPush||suspended)&&now-lastRead>=(window.VARUNA_PREVIEW?700:550))poll();
 }
 return {
  async start(){await poll();connect();timer=setInterval(tick,180);},
  refresh(){if(!source||!lastPush||Date.now()-lastPush>800)return poll();},
  suspendPush(yes){if(suspended===yes)return;suspended=yes;if(yes){closePush();poll();}else{retryAt=0;connect();}},
  close(){closed=true;closePush();if(timer!==null)clearInterval(timer);}
 };
}
