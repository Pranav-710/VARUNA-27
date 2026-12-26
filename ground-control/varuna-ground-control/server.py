#!/usr/bin/env python3
"""Local VARUNA-27 ground control. Python 3 + OpenSSH; no pip packages."""
import argparse, atexit, collections, contextlib, copy, http.client, json, math, mimetypes, os, re, secrets, shlex, socket, subprocess, threading, time
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse
from catalog import SERVICES, PROFILES, PORTS, CAMERAS, TOPICS, CONE_CLASSES, DIAGNOSTICS, SOURCE, REVISION
from gateway import goal_input, motion_ready, resource_conflict, claims, watch_names, WATCH_LIMIT
from password_ssh import PasswordPrompt, validate_password, ssh_auth_options

ROOT=Path(__file__).resolve().parent
GATEWAY=(ROOT/"gateway.py").read_text()
PROBE=(ROOT/"ros_probe.py").read_text()
DEFAULT={"target":"rover@192.168.1.25","workspace":"~/Varuna-27","ros":"jazzy","domain":0,"port":22,"overlays":[]}
TOKEN=secrets.token_hex(24)
BUILD="4.2-aurora"
def valid_path(s):
    return isinstance(s,str) and len(s)<300 and re.fullmatch(r"(?:~/|/)[A-Za-z0-9_. /-]+",s) is not None
def configuration(d):
    c={k:d.get(k,v) for k,v in DEFAULT.items()}
    if not isinstance(c["target"],str) or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]*@[A-Za-z0-9][A-Za-z0-9.-]*",c["target"]) is None:
        raise ValueError("SSH target must be user@hostname or user@IPv4.")
    if not valid_path(c["workspace"]):raise ValueError("Workspace must be an absolute path or ~/path.")
    if c["ros"] not in ("jazzy","humble","kilted"):raise ValueError("Select a supported ROS distribution.")
    c["domain"],c["port"]=int(c["domain"]),int(c["port"])
    if not 0<=c["domain"]<=232 or not 1<=c["port"]<=65535:raise ValueError("Invalid port or ROS domain.")
    if isinstance(c["overlays"],str):c["overlays"]=[v.strip() for v in c["overlays"].splitlines() if v.strip()]
    if not isinstance(c["overlays"],list) or len(c["overlays"])>8 or not all(valid_path(v) and v.endswith("setup.bash") for v in c["overlays"]):raise ValueError("Enter setup.bash overlay paths, one per line.")
    return c

def spawn_source(c):
    variables=dict(CONFIG=c,SERVICES=SERVICES,PROFILES=PROFILES,PORTS=PORTS,DIAGNOSTICS=DIAGNOSTICS,PROBE=PROBE)
    return "\n".join(f"{k}={v!r}" for k,v in variables.items())+"\n"+GATEWAY

def ssh_failure(message,password_used,password_supplied=False):
    """Distinguish a missing password handoff from an SSH rejection."""
    if "permission denied (" not in message.lower():
        return message
    if not password_used:
        advice="No SSH password was received by the dashboard backend. Enter your NUC password or use a working SSH key."
    elif not password_supplied:
        advice="The dashboard received your password, but the OpenSSH password helper did not supply it. Check the base-station OpenSSH installation and restart the updated server."
    else:
        advice="The password helper supplied the password to OpenSSH, but SSH authentication failed. Check the exact target, port and authentication method used by your successful terminal connection."
    return advice+"\n"+message

class Remote:
    def __init__(self,c,allow_motion=False,allow_shell=False):
        self.config={**c,"allow_motion":allow_motion,"allow_shell":allow_shell}
        self.proc=None;self.tunnel_port=None
        self.mux=threading.RLock();self.write_lock=threading.Lock()
        self.state=None;self.received=0;self.error=None;self.beat_id=None;self.beat_sent=0;self.rtt_ms=None;self.rtt_seen=0;self.pending={};self.ready=threading.Event();self.dead=threading.Event();self.stderr=collections.deque(maxlen=30)
    def open(self,password=""):
        password=validate_password(password)
        with socket.socket() as s:s.bind(("127.0.0.1",0));self.tunnel_port=s.getsockname()[1]
        c=self.config;cmd=["ssh","-T",*ssh_auth_options(password),"-o","ConnectTimeout=5","-o","ServerAliveInterval=3","-o","ServerAliveCountMax=2","-o","ExitOnForwardFailure=yes","-p",str(c["port"]),"-L",f"127.0.0.1:{self.tunnel_port}:127.0.0.1:5000",c["target"],"python3 -u -c "+shlex.quote(spawn_source(c))]
        # The password is supplied only by OpenSSH's one-use askpass helper,
        # not as command-line text, a config field, or an environment value.
        try:
            prompt=PasswordPrompt(password) if password else None
            with (prompt if prompt else contextlib.nullcontext(None)) as env:
                self.proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,bufsize=1,env=env)
                err_thread=threading.Thread(target=self.read_errors,daemon=True)
                err_thread.start()
                for fn in (self.read,self.heartbeat):threading.Thread(target=fn,daemon=True).start()
                if not self.ready.wait(15) or self.error or self.state is None:
                    if self.dead.is_set():err_thread.join(.3)
                    message=self.error or "".join(self.stderr).strip() or "SSH gateway did not respond. Check rover network, credentials, verified host key and Python 3."
                    if password:message=message.replace(password,"[redacted]")
                    raise RuntimeError(ssh_failure(message[-1400:],bool(password),bool(prompt and prompt.supplied.is_set())))
                return self.snapshot()
        except Exception:
            self.close()
            raise
    def send(self,obj):
        with self.write_lock:
            if self.dead.is_set() or not self.proc or self.proc.poll() is not None:raise RuntimeError("SSH connection is not active.")
            try:self.proc.stdin.write(json.dumps(obj,separators=(",",":"))+"\n");self.proc.stdin.flush()
            except OSError:raise RuntimeError("SSH connection lost.")
    def read_errors(self):
        for line in self.proc.stderr:self.stderr.append(line)
    def read(self):
        try:
            for line in self.proc.stdout:
                try:r=json.loads(line)
                except ValueError:continue
                k=r.get("kind")
                with self.mux:
                    if k in ("hello","state"):
                        self.state=r["data"];self.received=time.monotonic();self.ready.set()
                    elif k=="pong":
                        if self.beat_id is not None and r.get("id")==self.beat_id:
                            self.rtt_ms=round((time.monotonic()-self.beat_sent)*1000,1)
                            self.rtt_seen=time.monotonic()
                    elif k=="response":
                        pending=self.pending.get(r.get("id"))
                        if pending:pending[1].update(r);pending[0].set()
                    elif k=="fatal":
                        self.error=r.get("error","Remote gateway error.");self.ready.set()
        finally:
            self.dead.set();self.ready.set()
            with self.mux:
                for event,result in self.pending.values():result.update(ok=False,error="SSH lost; remote action outcome may be unknown.");event.set()
    def heartbeat(self):
        while not self.dead.wait(1.5):
            try:
                beat_id=secrets.token_hex(8)
                with self.mux:self.beat_id=beat_id;self.beat_sent=time.monotonic()
                self.send({"action":"heartbeat","id":beat_id})
            except RuntimeError:break
    def request(self,action,**kw):
        rid=secrets.token_hex(8);event=threading.Event();result={}
        with self.mux:self.pending[rid]=(event,result)
        try:
            self.send({"request_id":rid,"action":action,**kw})
            if not event.wait(32):raise RuntimeError("Remote command timed out; inspect current state before retrying.")
            if not result.get("ok"):raise RuntimeError(result.get("error","Remote action failed"))
            return result.get("data",{})
        finally:
            with self.mux:self.pending.pop(rid,None)
    def snapshot(self):
        with self.mux:
            age=round(time.monotonic()-self.received,2) if self.received else None
            if self.dead.is_set() or self.state is None:
                return dict(mode="offline",error=self.error or "".join(self.stderr).strip()[-400:] or "SSH disconnected",age=None,jobs={},armed=False,health={},telemetry={"samples":{},"graph":{},"nodes":[]})
            d=copy.deepcopy(self.state)
            d.update(mode="live",age=age,rtt_ms=self.rtt_ms if time.monotonic()-self.rtt_seen<=5 else None)
            for s in d.get("telemetry",{}).get("samples",{}).values():s["age"]+=age or 0
            for sample in d.get("telemetry",{}).get("watched",{}).values():
                if sample.get("age") is not None:sample["age"]+=age or 0
            if age is not None and age>5:d["stale"]=True
            return d
    def close(self):
        self.dead.set()
        if self.proc:
            with self.write_lock:
                try:self.proc.stdin.close()
                except OSError:pass
            try:self.proc.wait(timeout=7)
            except subprocess.TimeoutExpired:self.proc.terminate()
            self.proc=None

class Demo:
    """Explicitly synthetic training data; does not call SSH or ROS."""
    def __init__(self):
        self.armed=False;self.goal=None;self.jobs={k:{"state":"stopped","pid":None,"started":None} for k in SERVICES}
        self.logs={};self.notice=None;self.start_time=time.monotonic();self.profile="recon";self.watch=[];self.watch_count=0
        # Begin with a training stack running, so the UI is testable immediately.
        for k in PROFILES["recon"]["services"]:self.mark(k,True)
    def mark(self,k,on):
        self.jobs[k]=dict(state="running" if on else "stopped",pid=1200+list(SERVICES).index(k) if on else None,started=time.time() if on else None)
        self.logs[k]=self.logs.get(k,"")+f"[SIM] {time.strftime('%H:%M:%S')} {SERVICES[k]['label']} {'started' if on else 'stopped'}\n"
    def owned(self,k):return self.jobs[k]["state"]=="running"
    def active(self,k):return self.owned(k) or any(self.owned(x) and k in v.get("owns",[]) for x,v in SERVICES.items())
    def samples(self):
        t=time.monotonic()-self.start_time;points=[]
        # Virtual room/obstacle boundary, not a map of the real rover location.
        for i in range(260):
            a=2*math.pi*i/260
            x=math.cos(a);y=math.sin(a)
            r=min(6.4/max(abs(x),.05),4.8/max(abs(y),.05))
            if .36<a<.6:r=2.2+.08*math.sin(i)
            elif 2.2<a<2.6:r=3.6+.12*math.sin(i)
            r+=.04*math.sin(i*.8+t*.7)
            points.append([round(r*x,3),round(r*y,3)])
        s={}
        def put(k,v):s[k]={"age":.1,"value":v}
        if self.active("lidar"):
            value=dict(points=points,min=round(min(math.hypot(*p) for p in points),2),frame="demo_laser",range_max=12)
            put("scan",value);put("rado_scan",value)
        if self.active("gps"):put("gps",dict(lat=21.1467,lon=79.0884,alt=310.8,fix=True))
        if self.active("gps"):put("heading",82)
        if self.active("joy"):
            for k in ("joy1","joy2"):put(k,dict(axes=[0.0]*6,buttons=[0]*12))
        if self.active("detector"):put("cones",[dict(index=1,x=316,y=278,cls=3)])
        if self.profile=="abex" and any(self.active(f"esp{i}") for i in range(1,6)):
            put("science",[124,26.4,54.8,1012.7,34.2,24.1,320,6.8,12,8,14])
        if any(self.active(k) for k,v in SERVICES.items() if v.get("motion")):
            put("drive",dict(linear=[0,0,0],angular=[0,0,0]));put("arm",dict(linear=[0,0,0],angular=[0,0,0]))
        return s
    def snapshot(self):
        t=time.monotonic()-self.start_time;s=self.samples()
        types={"gps":"sensor_msgs/msg/NavSatFix","heading":"std_msgs/msg/Int32","scan":"sensor_msgs/msg/LaserScan","rado_scan":"sensor_msgs/msg/LaserScan","joy1":"sensor_msgs/msg/Joy","joy2":"sensor_msgs/msg/Joy","cones":"std_msgs/msg/Float32MultiArray","science":"std_msgs/msg/Float32MultiArray","drive":"geometry_msgs/msg/Twist","arm":"geometry_msgs/msg/Twist"}
        graph={TOPICS[k]:dict(types=[types[k]],pub=1,sub=1+int(TOPICS[k] in self.watch)) for k in s}
        self.watch_count+=1
        watched={name:dict(age=.1,value=s[k]["value"],count=self.watch_count,hz=None,publishers=["/varuna_demo"],subscribers=["/varuna_ground_station_readonly"]) for k,name in TOPICS.items() if name in self.watch and k in s}
        return dict(mode="demo",age=0,armed=self.armed,goal=self.goal,jobs=copy.deepcopy(self.jobs),allow_motion=True,allow_shell=True,notice=self.notice,
                    health=dict(host="Simulated NUC",cpu=round(19+3*math.sin(t/7),1),ram=41.2,temp=49,disk=28.4,uptime=int(t+3240),devices={p:True for p in [f"/dev/esp{i}" for i in range(1,6)]+["/dev/gps"]},cameras={p:True for p in ("2","3","6","7.2")},gamepads=["/dev/input/js0","/dev/input/js1"],workspace=True,overlay_error=None,revision=REVISION[:7]),
                    telemetry=dict(samples=s,graph=graph,watched=watched,watch_topics=self.watch,watch_errors={},nodes=["/varuna_demo"]+[f"/{k}" for k in SERVICES if self.active(k)],probe_error=None))
    def validate(self,k,pending=()):
        if k not in SERVICES:raise ValueError("Unknown process.")
        if self.owned(k):return
        for key,o in SERVICES.items():
            if key==k or not(self.owned(key) or key in pending):continue
            if resource_conflict(SERVICES,k,key):raise RuntimeError("Resource conflict: stop "+o["label"]+" first (including shared USB port 3).")
    def halt(self):
        for k,s in SERVICES.items():
            if s.get("motion") and self.active(k):self.mark(k,False)
        self.armed=False;self.notice="Training motion stopped and locked."
    def request(self,a,**kw):
        k=kw.get("id")
        if a=="watch_topics":
            self.watch=watch_names(kw.get("topics"),self.snapshot()["telemetry"]["graph"])
            return {"message":"Training topic selection updated.","topics":self.watch}
        if a=="arm":
            if not kw.get("confirmed"):raise RuntimeError("Confirm first.")
            self.armed=True;return {"message":"Training motion unlocked."}
        if a=="halt":
            self.halt();return {"message":self.notice}
        if a=="stop_all":
            self.halt()
            for key in SERVICES:self.mark(key,False)
            return {"message":"Training stack stopped."}
        if a=="prepare":
            if k not in PROFILES:raise ValueError("Unknown profile.")
            keys=[x for x in PROFILES[k]["services"] if not any(self.owned(o) and x in v.get("owns",[]) for o,v in SERVICES.items())]
            if any(self.active(x) for x,s in SERVICES.items() if s.get("motion")):raise RuntimeError("Stop motion first.")
            results={}
            for x in keys:
                try:
                    self.validate(x);self.mark(x,True);results[x]="started"
                except Exception as e:results[x]="skipped/failed: "+str(e)
            partial=any(v.startswith("skipped") for v in results.values())
            self.profile=k
            return {"message":PROFILES[k]["label"]+(" · partial training stack" if partial else " · training stack prepared"),"results":results,"partial":partial}
        if a=="start":
            self.validate(k)
            if SERVICES[k].get("launch"):
                if not kw.get("confirmed"):raise RuntimeError("Confirm the launch command.")
                if any(self.active(x) for x,v in SERVICES.items() if v.get("motion")):raise RuntimeError("Stop motion first.")
                if k=="launch_abex":self.profile="abex"
            if SERVICES[k].get("motion"):
                if not self.armed or not kw.get("confirmed"):raise RuntimeError("Unlock and confirm motion.")
                if k=="auto_ctrl":goal_input(kw.get("goal"));self.goal=kw["goal"]
                snap=self.snapshot();motion_ready(k,snap["telemetry"]["samples"],snap["telemetry"]["graph"])
            self.mark(k,True);return {"message":SERVICES[k]["label"]+" started (simulation)."}
        if a=="stop":
            if k not in SERVICES:raise ValueError("Unknown process.")
            if SERVICES[k].get("motion"):self.halt()
            else:
                if any(self.active(x) for x,s in SERVICES.items() if s.get("motion")):raise RuntimeError("Stop motion first.")
                self.mark(k,False)
            return {"message":SERVICES[k]["label"]+" stopped (simulation)."}
        if a=="reset":
            if not kw.get("confirmed") or self.active(k) or any(self.active(x) for x,s in SERVICES.items() if s.get("motion")):raise RuntimeError("Confirm reset; stop motion and agent first.")
            return {"message":k+" reset simulated."}
        if a=="logs":return {"output":self.logs.get(k,"No simulated logs yet.")}
        if a in ("diagnostic","shell"):return {"code":0,"output":"[SIMULATION] No command executed on a real computer.\n"+(kw.get("command") or str(DIAGNOSTICS.get(k,"")))}
        raise ValueError("Unknown action.")

class Station:
    def __init__(self):self.mux=threading.RLock();self.demo=Demo();self.remote=None;self.mode="demo";self.config=DEFAULT.copy();self.events=collections.deque(maxlen=50);self.allow_motion=False;self.allow_shell=False;self.last_error=None
    def note(self,msg,level="info"):
        with self.mux:self.events.appendleft({"time":time.strftime("%H:%M:%S"),"text":str(msg)[:400],"level":level})
    def connect(self,c,password=""):
        with self.mux:
            if self.remote:self.remote.close()
            self.remote=Remote(c,self.allow_motion,self.allow_shell);self.config=c;self.mode="connecting";r=self.remote
        try:r.open(password)
        except Exception as e:
            with self.mux:self.mode="offline";self.last_error=str(e);self.note(e,"error")
            raise
        with self.mux:self.mode="live";self.last_error=None;self.note("Authenticated SSH session: "+c["target"])
        return self.snapshot()
    def disconnect(self):
        with self.mux:
            r=self.remote;self.remote=None;self.mode="demo";self.demo=Demo()
        if r:r.close()
        self.note("Switched to training mode; remote gateway requested to close.")
    def snapshot(self):
        with self.mux:
            if self.mode=="demo":s=self.demo.snapshot()
            elif self.mode=="live" and self.remote:s=self.remote.snapshot()
            else:s=dict(mode=self.mode,error=self.last_error,age=None,jobs={},armed=False,health={},telemetry=dict(samples={},graph={},nodes=[]))
            return {**s,"config":self.config,"events":list(self.events),"allow_motion":s.get("allow_motion",self.allow_motion),"allow_shell":s.get("allow_shell",self.allow_shell)}
    def request(self,a,**kw):
        with self.mux:mode=self.mode;client=self.demo if mode=="demo" else self.remote
        if mode not in ("demo","live") or client is None:raise RuntimeError("Connect to the rover first.")
        if mode=="demo":
            with self.mux:return client.request(a,**kw)
        return client.request(a,**kw)
STATE=Station()
atexit.register(lambda: STATE.remote.close() if STATE.remote else None)

class StateFeed:
    """One coalesced state serializer for all connected local browser tabs."""
    def __init__(self,station):
        self.station=station;self.cv=threading.Condition();self.seq=0
        self.frame=None;self.clients=0;self.closed=False;self.thread=None
    def subscribe(self):
        with self.cv:
            if self.closed or self.clients>=12:return False
            self.clients+=1
            if not self.thread:
                self.thread=threading.Thread(target=self.run,daemon=True);self.thread.start()
            self.cv.notify_all()
            return True
    def unsubscribe(self):
        with self.cv:self.clients=max(0,self.clients-1);self.cv.notify_all()
    def run(self):
        while True:
            with self.cv:
                self.cv.wait_for(lambda:self.closed or self.clients>0)
                if self.closed:return
            started=time.monotonic()
            try:
                snapshot=self.station.snapshot()
                frame=b"data: "+json.dumps(snapshot,allow_nan=False,separators=(",",":")).encode()+b"\n\n"
            except Exception:
                frame=None
            if frame:
                with self.cv:
                    self.frame=frame;self.seq+=1;self.cv.notify_all()
            with self.cv:
                if self.closed:return
                self.cv.wait(timeout=max(.01,.25-(time.monotonic()-started)))
    def next(self,after):
        with self.cv:
            self.cv.wait_for(lambda:self.closed or self.seq!=after,timeout=3)
            if self.closed:return None,None
            if self.seq!=after and self.frame:return self.seq,self.frame
            return after,b": keep-alive\n\n"
    def close(self):
        with self.cv:self.closed=True;self.cv.notify_all()
FEED=StateFeed(STATE)
atexit.register(FEED.close)

class Handler(BaseHTTPRequestHandler):
    server_version="VarunaGround/"+BUILD
    def log_message(self,*args):pass
    def local(self):return self.headers.get("Host","") in (f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}")
    def send(self,n,body,typ="application/json; charset=utf-8"):
        if not isinstance(body,bytes):body=json.dumps(body,allow_nan=False).encode()
        self.send_response(n);self.send_header("Content-Type",typ);self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.send_header("X-Frame-Options","DENY")
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'")
        self.end_headers();self.wfile.write(body)
    def ok(self,data):self.send(200,dict(ok=True,data=data))
    def err(self,e,n=400):self.send(n,dict(ok=False,error=str(e)))
    def do_GET(self):
        if not self.local():return self.err("Localhost only.",403)
        path=urlparse(self.path).path
        try:
            if path=="/":return self.send(200,(ROOT/"web/index.html").read_bytes(),"text/html; charset=utf-8")
            if path=="/topics":return self.send(200,(ROOT/"web/topics.html").read_bytes(),"text/html; charset=utf-8")
            if path in ("/app.js","/style.css","/topics.js","/topics.css","/live-feed.js"):return self.send(200,(ROOT/"web"/path[1:]).read_bytes(),mimetypes.guess_type(path)[0])
            if path=="/api/bootstrap":return self.ok(dict(token=TOKEN,services=SERVICES,profiles=PROFILES,ports=PORTS,cameras=CAMERAS,topics=TOPICS,classes=CONE_CLASSES,diagnostics=list(DIAGNOSTICS),revision=REVISION,source=SOURCE,watch_limit=WATCH_LIMIT,password_auth=True,build=BUILD,push=True))
            if path=="/api/state":return self.ok(STATE.snapshot())
            if path=="/api/events":return self.events_stream()
            if path.startswith("/api/video/"):return self.video(path.rsplit("/",1)[1])
            return self.err("Not found",404)
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception as e:self.err(e,502)
    def events_stream(self):
        if self.headers.get("Origin") not in (None,"http://"+self.headers["Host"]):return self.err("Cross-origin stream rejected",403)
        if not FEED.subscribe():return self.err("Too many dashboard streams; close an unused tab.",503)
        try:
            self.send_response(200);self.send_header("Content-Type","text/event-stream; charset=utf-8")
            self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("X-Accel-Buffering","no");self.end_headers()
            self.connection.settimeout(4)
            with FEED.cv:seq=FEED.seq
            while True:
                seq,frame=FEED.next(seq)
                if frame is None:break
                self.wfile.write(frame);self.wfile.flush()
        except (OSError,ConnectionError):pass
        finally:FEED.unsubscribe();self.close_connection=True
    def video(self,name):
        if name not in PORTS:return self.err("Unknown camera",404)
        with STATE.mux:
            r=STATE.remote
            if STATE.mode!="live" or not r or r.dead.is_set():return self.err("No live camera session",503)
            port=r.tunnel_port
        conn=http.client.HTTPConnection("127.0.0.1",port,timeout=5)
        try:
            conn.request("GET","/video/"+name);resp=conn.getresponse();typ=resp.getheader("Content-Type","")
            if resp.status!=200 or not typ.startswith("multipart/x-mixed-replace"):return self.err("Camera currently unavailable",502)
            self.send_response(200);self.send_header("Content-Type",typ);self.send_header("Cache-Control","no-store");self.end_headers()
            try:
                while chunk:=resp.read1(32768):self.wfile.write(chunk)
            except (OSError,http.client.HTTPException):pass
        finally:conn.close()
    def do_POST(self):
        if not self.local() or self.headers.get("X-Varuna-Token")!=TOKEN:return self.err("Request token / host invalid",403)
        if self.headers.get("Origin") not in (None,"http://"+self.headers["Host"]):return self.err("Cross-origin request rejected",403)
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=35000:raise ValueError("Invalid request size")
            d=json.loads(self.rfile.read(n));path=urlparse(self.path).path
            if not isinstance(d,dict):raise ValueError("Expected object.")
            if path=="/api/connect":
                # Remove the secret from the settings object before any state is stored.
                password=validate_password(d.pop("password",""))
                return self.ok(STATE.connect(configuration(d),password))
            if path=="/api/demo":STATE.disconnect();return self.ok(STATE.snapshot())
            if path!="/api/action":return self.err("Not found",404)
            a=d.get("action")
            if a not in ("arm","halt","stop_all","prepare","start","stop","reset","logs","diagnostic","shell","watch_topics"):raise ValueError("Unknown action.")
            kw={k:d[k] for k in ("id","confirmed","goal","command","topics") if k in d}
            kw["confirmed"]=kw.get("confirmed") is True
            k=kw.get("id")
            if a in ("start","stop","reset") and k not in SERVICES:raise ValueError("Unknown service.")
            if a=="reset" and k not in [f"esp{i}" for i in range(1,6)]:raise ValueError("Unknown board.")
            if a=="prepare" and k not in PROFILES:raise ValueError("Unknown mission.")
            if a=="logs" and k not in set(SERVICES)|{"telemetry"}:raise ValueError("Unknown log.")
            if a=="diagnostic" and k not in DIAGNOSTICS:raise ValueError("Unknown diagnostic.")
            if a=="shell" and (not isinstance(kw.get("command"),str) or not kw["confirmed"] or len(kw["command"])>3000):raise ValueError("Confirm command.")
            if a=="start" and k=="auto_ctrl":goal_input(kw.get("goal"))
            result=STATE.request(a,**kw)
            if a not in ("logs","diagnostic","watch_topics"):STATE.note(result.get("message") or f"{a}: {k or ''}", "error" if result.get("code",0) or result.get("partial") else "info")
            return self.ok(result)
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception as e:STATE.note(e,"error");self.err(e)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--port",type=int,default=8088);p.add_argument("--allow-motion",action="store_true",help="Enable bench controller starts; requires physical safety provisions.");p.add_argument("--allow-shell",action="store_true",help="Enable confirmed unrestricted NUC commands.")
    a=p.parse_args();STATE.allow_motion=a.allow_motion;STATE.allow_shell=a.allow_shell
    s=ThreadingHTTPServer(("127.0.0.1",a.port),Handler)
    print(f"VARUNA-27 Ground Control [{BUILD}] → http://127.0.0.1:{s.server_port}",flush=True)
    try:s.serve_forever()
    except KeyboardInterrupt:pass
    finally:
        FEED.close()
        if STATE.remote:STATE.remote.close()
        s.server_close()
if __name__=="__main__":main()
