"""Private NUC-side SSH gateway. Receives newline-delimited JSON on stdin.
The base server injects CONFIG, SERVICES, PROFILES, PORTS, DIAGNOSTICS, PROBE.
Nothing is installed as a root service. All managed jobs are owned by this session.
"""
import contextlib
import fcntl
import glob
import json
import math
import os
from pathlib import Path
import queue
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time

def proc_info(pid):
    try:
        s=Path(f"/proc/{pid}/stat").read_text().rsplit(")",1)[1].split()
        return (s[0],int(s[3]),s[19])  # state, session id, birth
    except (OSError,IndexError,ValueError):return None

def members(pid,birth):
    leader=proc_info(pid)
    if leader and leader[2]!=birth:return []
    out=[]
    for p in Path("/proc").iterdir():
        if not p.name.isdigit():continue
        info=proc_info(int(p.name))
        if info and info[0]!="Z" and info[1]==pid:out.append((int(p.name),info[2]))
    return out

def stop_session(p,birth):
    for sig,delay in ((signal.SIGINT,.7),(signal.SIGTERM,.5),(signal.SIGKILL,.35)):
        living=members(p.pid,birth)
        if not living:break
        for pid,started in living:
            info=proc_info(pid)
            if info and info[1]==p.pid and info[2]==started:
                with contextlib.suppress(ProcessLookupError):os.kill(pid,sig)
        deadline=time.monotonic()+delay
        while members(p.pid,birth) and time.monotonic()<deadline:time.sleep(.05)
    p.poll()
    return not bool(members(p.pid,birth))

def good_number(v):return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)
def goal_input(goal):
    if not isinstance(goal,dict):raise ValueError("Enter a cone class and GPS goal first.")
    cls=goal.get("cone");lat=goal.get("lat");lon=goal.get("lon")
    if not isinstance(cls,int) or cls not in (1,2,3,4,5,6,7,9):raise ValueError("Invalid cone class.")
    if not good_number(lat) or not -80<=lat<=84 or not good_number(lon) or not -180<=lon<=180:
        raise ValueError("Latitude must be -80 to 84 (UTM); longitude -180 to 180.")
    # Exact input order in src/cpp_pubsub/src/rado_final.cpp.
    return f"{cls}\n{lat:.8f}\n{lon:.8f}\n"

def is_fresh(samples,key,age=2.5):
    s=samples.get(key,{})
    return s.get("value") is not None and s.get("age",1e9)<=age

def motion_ready(controller,samples,graph,require_neutral=True):
    if controller=="auto_ctrl":
        for key in ("gps","heading","rado_scan","cones"):
            if not is_fresh(samples,key,3.0):raise RuntimeError(f"Missing/stale {key} sample; RADO requires /fix, /imu_data, /ldlidar_node/scan, /cone_coordinates.")
        gps=samples["gps"]["value"]
        if not gps.get("fix") or not good_number(gps.get("lat")) or not good_number(gps.get("lon")):
            raise RuntimeError("No valid GPS fix.")
        if not samples["rado_scan"]["value"].get("points"):raise RuntimeError("Empty LD19 scan.")
    else:
        for key in ("joy1","joy2"):
            if not is_fresh(samples,key,1.5):raise RuntimeError(f"No fresh /{key} data.")
            v=samples[key]["value"];a=v.get("axes",[]);b=v.get("buttons",[])
            if len(a)<4 or len(b)<4 or not all(good_number(x) for x in (a[1],a[3])):
                raise RuntimeError(f"/{key} arrays invalid; source controller does not validate them.")
            if require_neutral and (max(abs(a[1]),abs(a[3]))>.12 or any(b[:4])):
                raise RuntimeError(f"Release /{key} sticks and buttons before enabling.")
    for topic in ("/cmd_vel1","/cmd_vel2","/stepper_cmd"):
        count=graph.get(topic,{}).get("pub",0)
        if require_neutral and count:raise RuntimeError(f"Existing publisher on {topic}; stop it first.")
        if not require_neutral and count>1:raise RuntimeError(f"Multiple publishers on {topic}.")
    return True

def claims(services,key):
    return {key,*services[key].get("owns",[])}

def resource_conflict(services,a,b):
    left,right=claims(services,a),claims(services,b)
    if left & right:return True
    for x in left:
        for y in right:
            sx,sy=services[x],services[y]
            if sx.get("conflict") and sx["conflict"]==sy.get("conflict"):return True
            if (x=="detector" and "logi_1080p" in sy.get("cameras",[])) or (y=="detector" and "logi_1080p" in sx.get("cameras",[])):return True
    return False

WATCH_LIMIT = 32

def watch_names(names,graph):
    if not isinstance(names,list) or len(names)>WATCH_LIMIT or any(not isinstance(n,str) or len(n)>256 or n not in graph for n in names):
        raise ValueError(f"Select up to {WATCH_LIMIT} discovered topics.")
    return list(dict.fromkeys(names))

class Gateway:
    def __init__(self,c,services,profiles,ports,diagnostics,probe):
        self.c=c;self.services=services;self.profiles=profiles;self.ports=ports;self.diagnostics=diagnostics;self.probe_source=probe
        self.ws=Path(c["workspace"]).expanduser().resolve()
        self.root=Path.home()/".cache/varuna-ground-control"
        self.root.mkdir(parents=True,mode=0o700,exist_ok=True)
        self.logs=self.root/"logs";self.logs.mkdir(mode=0o700,exist_ok=True)
        self.lockfile=(self.root/"station.lock").open("a")
        fcntl.flock(self.lockfile,fcntl.LOCK_EX|fcntl.LOCK_NB)
        self.mux=threading.RLock();self.out=threading.Lock()
        self.dead=threading.Event();self.halt=threading.Event();self.commands=queue.PriorityQueue();self.seq=0;self.pending_state=queue.Queue(maxsize=1);self.stop_generation=0
        self.jobs={};self.armed=False;self.goal=None;self.last_beat=time.monotonic()
        self.probe=None;self.probe_birth=None;self.probe_error=None;self.telemetry={"samples":{},"graph":{},"nodes":[]};self.probe_seen=0
        self.cpu_prev=None;self.cpu=0;self.last_health={};self.notice=None;self.rev=self.revision()

    def revision(self):
        try:return subprocess.check_output(["git","-C",str(self.ws),"rev-parse","--short","HEAD"],stderr=subprocess.DEVNULL,text=True,timeout=3).strip()
        except Exception:return None
    def send(self,kind,**kw):
        try:
            data=json.dumps({"kind":kind,**kw},allow_nan=False,separators=(",",":"))
            with self.out:print(data,flush=True)
        except (BrokenPipeError,OSError):self.dead.set()
    def prefix(self):
        scripts=[Path("/opt/ros")/self.c["ros"]/"setup.bash"]
        scripts += [Path(x).expanduser() for x in self.c.get("overlays",[])]
        scripts += [self.ws/"install/setup.bash"]
        for p in scripts:
            if not p.is_file():raise RuntimeError(f"Setup file missing: {p}")
        return " && ".join("source "+shlex.quote(str(p)) for p in scripts)+f" && export ROS_DOMAIN_ID={int(self.c['domain'])} && cd {shlex.quote(str(self.ws))} && "
    def shell(self,argv):
        return ["bash","-c",self.prefix()+"exec "+shlex.join(argv)]
    def run(self,argv,timeout=16):
        p=subprocess.Popen(self.shell(argv),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)
        info=proc_info(p.pid)
        try:out=p.communicate(timeout=timeout)[0]
        except subprocess.TimeoutExpired as e:
            if info:stop_session(p,info[2])
            out=e.output or b""
            if p.stdout:p.stdout.close()
            return {"code":124,"output":out[-24000:].decode("utf-8","replace")+"\n[command timed out]"}
        return {"code":p.returncode,"output":out[-24000:].decode("utf-8","replace")}
    def probe_start(self):
        try:
            with (self.logs/"telemetry.log").open("wb") as err:
                p=subprocess.Popen(self.shell(["python3","-u","-c",self.probe_source]),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,text=True,bufsize=1,start_new_session=True)
            self.probe=p;info=proc_info(p.pid);self.probe_birth=info[2] if info else None
            threading.Thread(target=self.probe_read,daemon=True).start()
        except Exception as e:self.probe_error=str(e)
    def probe_read(self):
        try:
            for line in self.probe.stdout:
                try:
                    data=json.loads(line)
                    if isinstance(data,dict) and "samples" in data and "graph" in data:
                        self.telemetry=data;self.probe_seen=time.monotonic();self.probe_error=None
                except ValueError:pass
        finally:
            self.probe_error="ROS read-only sampler exited. Check telemetry.log / overlay dependencies."
            self.telemetry={"samples":{},"graph":{},"nodes":[]}
            self.probe_seen=0
    def sample_view(self):
        delta=time.monotonic()-self.probe_seen
        if not self.probe_seen or delta>4:
            return {"samples":{},"graph":{},"nodes":[],"probe_error":self.probe_error or "Waiting for ROS sampler."}
        data=self.telemetry
        return {**data,"samples":{k:{"value":v["value"],"age":round(v["age"]+delta,2)} for k,v in data["samples"].items()},
                "watched":{k:{**v,"age":round(v["age"]+delta,2) if v.get("age") is not None else None} for k,v in data.get("watched",{}).items()},"probe_error":self.probe_error}
    def running(self,k):
        j=self.jobs.get(k)
        return bool(j and members(j["p"].pid,j["birth"]))
    def statuses(self):
        # Single /proc scan per display snapshot. Start/stop still make
        # independent, uncached session membership checks.
        by_session=set();leaders={}
        if self.jobs:
            for entry in Path("/proc").iterdir():
                if not entry.name.isdigit():continue
                pid=int(entry.name);info=proc_info(pid)
                if not info:continue
                leaders[pid]=info[2]
                if info[0]!="Z":by_session.add(info[1])
        result={}
        for k in self.services:
            j=self.jobs.get(k);pid=j["p"].pid if j else None
            on=bool(j and pid in by_session and leaders.get(pid,j["birth"])==j["birth"])
            result[k]=dict(state="running" if on else (j.get("state","exited") if j else "stopped"),
                           pid=pid if on else None,started=j["started"] if j else None,
                           warnings=j.get("warnings",[]) if j else [])
        return result
    def health(self):
        mem={}
        for line in Path("/proc/meminfo").read_text().splitlines():
            if ":" in line:
                k,v=line.split(":",1);mem[k]=int(v.split()[0])
        cpu=list(map(int,Path("/proc/stat").read_text().splitlines()[0].split()[1:]))
        total=sum(cpu[:8]);idle=cpu[3]+cpu[4]
        if self.cpu_prev:
            dt=total-self.cpu_prev[0]
            if dt>0:self.cpu=round(100*(1-(idle-self.cpu_prev[1])/dt),1)
        self.cpu_prev=(total,idle)
        temp=[]
        for p in Path("/sys/class/thermal").glob("thermal_zone*/temp"):
            try:temp.append(float(p.read_text())/1000)
            except (OSError,ValueError):pass
        disk=shutil.disk_usage(self.ws if self.ws.is_dir() else self.root)
        device={p:Path(p).is_char_device() for p in [f"/dev/esp{i}" for i in range(1,6)]+["/dev/gps"]}
        cams={port:Path(f"/dev/v4l/by-path/pci-0000:00:14.0-usb-0:{port}:1.0-video-index0").is_char_device() for port in sorted(set(self.ports.values()))}
        try:self.prefix();setup=None
        except Exception as e:setup=str(e)
        return dict(host=socket.gethostname(),cpu=self.cpu,ram=round(100*(1-mem["MemAvailable"]/mem["MemTotal"]),1),temp=round(max(temp),1) if temp else None,
                    disk=round(100*disk.used/disk.total,1),uptime=int(float(Path("/proc/uptime").read_text().split()[0])),devices=device,cameras=cams,
                    gamepads=sorted(glob.glob("/dev/input/js*")),workspace=self.ws.is_dir(),overlay_error=setup,revision=self.rev)
    def status(self):
        with self.mux:
            return dict(jobs=self.statuses(),armed=self.armed,goal=self.goal,health=self.last_health,telemetry=self.sample_view(),notice=self.notice,allow_motion=self.c["allow_motion"],allow_shell=self.c["allow_shell"])
    def validate(self,key,pending=()):
        if key not in self.services:raise ValueError("Unknown process.")
        if self.running(key):return
        self.prefix()
        for k,o in self.services.items():
            if k==key or not (self.running(k) or k in pending):continue
            if resource_conflict(self.services,key,k):raise RuntimeError(f"Resource conflict: stop {o['label']} first (including shared USB port 3).")
        warnings=[]
        # Hardware checks are advisory only for original launch wrappers:
        # each child is still started by the original ROS launch file.
        for name in sorted(claims(self.services,key)):
            s=self.services[name]
            if s.get("device") and not Path(s["device"]).is_char_device():
                warnings.append(f"{s['device']} missing or unresolved.")
            if s.get("cameras"):
                cams=self.last_health.get("cameras",{})
                missing=[self.ports[n] for n in s["cameras"] if not cams.get(self.ports[n])]
                if missing:warnings.append("Camera USB paths missing/unconfirmed: "+", ".join(missing)+".")
                if not self.services[key].get("launch") and len(missing)==len(s["cameras"]):
                    raise RuntimeError("No configured USB camera paths detected.")
                with socket.socket() as sock:
                    sock.settimeout(.3)
                    if sock.connect_ex(("127.0.0.1",5000))==0:raise RuntimeError("NUC port 5000 is already occupied. Stop the existing camera server.")
            if name=="detector" and not self.last_health.get("cameras",{}).get("3"):
                warnings.append("Detector camera on USB port 3 was not found.")
        if warnings and not self.services[key].get("launch"):
            blocking=[w for w in warnings if not w.startswith("Camera USB paths")]
            if blocking:raise RuntimeError(" ".join(blocking))
        return warnings
    def start(self,key,confirmed=False,goal=None):
        warnings=self.validate(key) or []
        if self.running(key):return "already running"
        s=self.services[key];input_text=None
        if s.get("launch"):
            if not confirmed:raise RuntimeError("Confirm the exact launch command first.")
            if any(self.running(k) for k,v in self.services.items() if v.get("motion")):raise RuntimeError("Stop motion before launching infrastructure.")
            if s.get("reset_boards"):
                data=self.sample_view()
                if data.get("probe_error"):raise RuntimeError("ROS graph unavailable; board-reset launch blocked.")
                if any(data["graph"].get(t,{}).get("pub",0) for t in ("/cmd_vel1","/cmd_vel2","/stepper_cmd")):raise RuntimeError("Controller publisher detected; stop external controllers before board resets.")
        if s.get("motion"):
            if not self.c["allow_motion"] or not self.armed or not confirmed or self.halt.is_set():raise RuntimeError("Motion unavailable: explicit bench enable, unlock and confirmation required.")
            data=self.sample_view()
            if data.get("probe_error") or not self.probe_seen:raise RuntimeError("ROS sampler unavailable.")
            motion_ready(key,data["samples"],data["graph"])
            if key=="auto_ctrl":input_text=goal_input(goal)
        log=self.logs/(key+".log")
        if log.exists() and log.stat().st_size>5_000_000:log.replace(log.with_suffix(".previous.log"))
        with log.open("ab",buffering=0) as f:
            f.write(("\n--- "+time.strftime("%F %T")+" START ---\n").encode())
            for warning in warnings:f.write(("[Preflight warning] "+warning+"\n").encode())
            p=subprocess.Popen(self.shell(s["argv"]),stdin=subprocess.PIPE if input_text is not None else subprocess.DEVNULL,stdout=f,stderr=f,start_new_session=True,close_fds=True)
        info=proc_info(p.pid)
        if not info:raise RuntimeError("Process exited before registration; inspect logs.")
        self.jobs[key]=dict(p=p,birth=info[2],started=time.time(),state="exited",warnings=warnings)
        if input_text is not None:
            try:p.stdin.write(input_text.encode());p.stdin.close()
            except OSError:raise RuntimeError("RADO input failed; inspect logs.")
            self.goal=goal
        time.sleep(.25)
        if not self.running(key):p.poll();raise RuntimeError(f"{s['label']} exited; inspect logs.")
        return "started"
    def stop(self,key):
        if key not in self.services:raise ValueError("Unknown process.")
        j=self.jobs.get(key)
        if not j:return "not running"
        if self.running(key) and not stop_session(j["p"],j["birth"]):raise RuntimeError(f"{key} still running; stop on NUC.")
        j["state"]="stopped"
        return "stopped"
    def stop_motion(self,reason=None):
        self.armed=False;self.halt.set()
        errors=[]
        for k,s in self.services.items():
            if s.get("motion"):
                try:self.stop(k)
                except Exception as e:errors.append(str(e))
        self.notice=reason or "Managed motion stopped and locked. Physical stop is separate."
        if errors:self.notice+=" Errors: "+"; ".join(errors)
        return {"message":self.notice,"errors":errors}
    def stop_all(self):
        self.stop_motion()
        result={}
        for k in reversed(list(self.services)):
            try:result[k]=self.stop(k)
            except Exception as e:result[k]=str(e)
        return {"results":result}
    def logs_for(self,key):
        if key not in self.services and key!="telemetry":raise ValueError("Unknown log.")
        p=self.logs/(key+".log")
        if not p.exists():return "No log for this process yet."
        with p.open("rb") as f:
            f.seek(max(0,p.stat().st_size-36000));return f.read().decode("utf-8","replace")
    def action(self,r):
        a=r["action"];key=r.get("id");confirmed=r.get("confirmed") is True
        # Diagnostics must never block the motion-watchdog lock.
        if a=="diagnostic":
            if key not in self.diagnostics:raise ValueError("Unknown diagnostic")
            return self.run(self.diagnostics[key])
        if a=="shell":
            if not self.c["allow_shell"] or not confirmed:raise RuntimeError("Unrestricted shell requires --allow-shell and confirmation.")
            cmd=r.get("command")
            if not isinstance(cmd,str) or not cmd.strip() or len(cmd)>3000:raise ValueError("Invalid command.")
            return self.run(["bash","-c",cmd],18)
        if a=="logs":return {"output":self.logs_for(key)}
        if a=="watch_topics":
            data=self.sample_view()
            if data.get("probe_error") or not self.probe or not self.probe.stdin:raise RuntimeError("ROS sampler is unavailable.")
            names=watch_names(r.get("topics"),data["graph"])
            self.probe.stdin.write(json.dumps(names)+"\n");self.probe.stdin.flush()
            return {"message":"Read-only subscriptions updated.","topics":names}
        with self.mux:
            if a=="arm":
                if not self.c["allow_motion"] or not confirmed:raise RuntimeError("Motion bench mode is disabled or not confirmed.")
                if self.sample_view().get("probe_error"):raise RuntimeError("ROS telemetry sampler is not ready.")
                self.halt.clear();self.armed=True;self.notice="Motion interlock released; start still requires confirmation."
                return {"message":self.notice}
            if a=="halt":return self.stop_motion()
            if a=="start":
                result=self.start(key,confirmed,r.get("goal"))
                warnings=self.jobs.get(key,{}).get("warnings",[])
                return {"message":self.services[key]["label"]+" "+result+(" · hardware incomplete; inspect logs" if warnings else ""),"warnings":warnings}
            if a=="stop":
                if self.services.get(key,{}).get("motion"):return self.stop_motion()
                if any(self.running(k) for k,s in self.services.items() if s.get("motion")):
                    raise RuntimeError("Stop motion before stopping supporting services.")
                return {"message":self.stop(key)}
            if a=="prepare":
                if key not in self.profiles:raise ValueError("Unknown profile")
                if any(self.running(k) for k,s in self.services.items() if s.get("motion")):raise RuntimeError("Stop motion before changing mission infrastructure.")
                all_keys=self.profiles[key]["services"]
                covering={k:next((x for x,v in self.services.items() if k in v.get("owns",[]) and self.running(x)),None) for k in all_keys}
                keys=[k for k in all_keys if not covering[k]]
                # Keep independent infrastructure even if a different child
                # is missing, conflicting or fails to start.
                self.prefix()
                for i,k in enumerate(keys):
                    if any(resource_conflict(self.services,k,o) for o in keys[i+1:]):
                        raise RuntimeError("Mission contains conflicting services.")
                    if self.services[k].get("motion") or self.services[k].get("launch"):
                        raise RuntimeError("Mission preparation may only start standalone infrastructure.")
                results={k:"covered by launch; inspect child health" for k in all_keys if covering[k]}
                generation=r.get("_generation",self.stop_generation)
                for k in keys:
                    if self.stop_generation!=generation or self.dead.is_set():
                        results[k]="skipped: stop requested";continue
                    try:results[k]=self.start(k)
                    except Exception as e:results[k]="skipped/failed: "+str(e)
                partial=any(v.startswith(("skipped","failed")) for v in results.values())
                return {"message":self.profiles[key]["label"]+(" · partial stack" if partial else " · infrastructure prepared"),"results":results,"partial":partial}
            if a=="stop_all":return self.stop_all()
            if a=="reset":
                if not confirmed:raise RuntimeError("Confirm reset with actuators isolated.")
                if key not in [f"esp{i}" for i in range(1,6)]:raise ValueError("Unknown board")
                if any(self.running(k) for k,s in self.services.items() if s.get("motion")) or any(self.running(k) and key in claims(self.services,k) for k in self.services):raise RuntimeError("Stop motion and this agent or its launch wrapper before reset.")
                if any(self.sample_view()["graph"].get(t,{}).get("pub",0) for t in ("/cmd_vel1","/cmd_vel2","/stepper_cmd")):raise RuntimeError("External controller publisher detected.")
                if not Path(self.services[key]["device"]).is_char_device():raise RuntimeError("Serial alias missing.")
                i=int(key[3:]);suffix="" if i==1 else str(i-1)
                candidates=list(self.ws.glob(f"src/**/py_pubsub/py_pubsub/esp32_rst{suffix}.py"))
                if len(candidates)!=1:raise RuntimeError("Expected exactly one matching reset source.")
                return self.run(["python3",str(candidates[0])],7)
        raise ValueError("Unknown action.")
    def worker(self):
        while not self.dead.is_set():
            try:priority,seq,r=self.commands.get(timeout=.2)
            except queue.Empty:continue
            try:
                if r.get("action") in ("start","prepare","arm","reset") and r.get("_generation",self.stop_generation)!=self.stop_generation:
                    raise RuntimeError("Canceled by a later stop request.")
                self.send("response",id=r["request_id"],ok=True,data=self.action(r))
            except Exception as e:self.send("response",id=r.get("request_id"),ok=False,error=str(e))
    def queue_state(self,data):
        # Keep only the newest unsent snapshot; never block the watchdog on
        # display telemetry or accumulate an unlimited outgoing backlog.
        try:self.pending_state.get_nowait()
        except queue.Empty:pass
        try:self.pending_state.put_nowait(data)
        except queue.Full:pass
    def state_writer(self):
        while not self.dead.is_set():
            try:data=self.pending_state.get(timeout=.2)
            except queue.Empty:continue
            self.send("state",data=data)
    def monitor(self):
        next_health=0;next_send=0
        while not self.dead.wait(.125):
            now=time.monotonic()
            if now-self.last_beat>8:
                self.halt.set();self.dead.set();break
            if now>=next_health:
                try:self.last_health=self.health()
                except Exception as e:self.last_health={"overlay_error":str(e)}
                next_health=now+3
            if self.mux.acquire(blocking=False):
                try:
                    controllers=[k for k,s in self.services.items() if s.get("motion") and self.running(k)]
                    if self.halt.is_set() and controllers:self.stop_motion("Motion halted by operator.")
                    for k in controllers:
                        try:
                            data=self.sample_view();motion_ready(k,data["samples"],data["graph"],False)
                        except Exception as e:
                            self.stop_motion("Input watchdog: "+str(e));break
                    if now>=next_send:
                        self.queue_state(self.status());next_send=now+.25
                finally:self.mux.release()
    def close(self):
        self.dead.set();self.halt.set()
        with self.mux:
            self.stop_all()
            if self.probe and self.probe_birth:stop_session(self.probe,self.probe_birth)
        self.lockfile.close()
    def main(self):
        self.last_health=self.health();self.probe_start()
        self.send("hello",data=self.status())
        threading.Thread(target=self.state_writer,daemon=True).start()
        threading.Thread(target=self.worker,daemon=True).start()
        threading.Thread(target=self.monitor,daemon=True).start()
        def reader():
            for line in sys.stdin:
                if self.dead.is_set():break
                try:r=json.loads(line)
                except ValueError:continue
                if r.get("action")=="heartbeat":
                    self.last_beat=time.monotonic()
                    if isinstance(r.get("id"),str):self.send("pong",id=r["id"])
                    continue
                if r.get("action") in ("halt","stop_all"):
                    self.stop_generation+=1;self.halt.set();self.armed=False
                r["_generation"]=self.stop_generation
                self.seq+=1;self.commands.put((0 if r.get("action") in ("halt","stop_all") else 1,self.seq,r))
            self.dead.set();self.halt.set()
        threading.Thread(target=reader,daemon=True).start()
        try:
            while not self.dead.wait(.2):pass
        finally:self.close()

if __name__=="__main__":
    g=None
    try:
        g=Gateway(CONFIG,SERVICES,PROFILES,PORTS,DIAGNOSTICS,PROBE)
        def finish(*_):g.dead.set();g.halt.set()
        signal.signal(signal.SIGTERM,finish);signal.signal(signal.SIGINT,finish);signal.signal(signal.SIGHUP,finish)
        g.main()
    except Exception as e:
        if g:g.send("fatal",error=str(e))
        else:print(json.dumps({"kind":"fatal","error":str(e)}),flush=True)
