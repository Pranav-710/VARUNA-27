import ast, copy, json, os, pathlib, socket, subprocess, sys, tempfile, threading, time, unittest, urllib.request, urllib.error
from unittest.mock import patch,Mock
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import secrets
from password_ssh import PasswordPrompt,validate_password,ssh_auth_options
import catalog as c
import gateway as g
import server as s

class SourceTests(unittest.TestCase):
    def test_github_profile_registry(self):
        for p in c.PROFILES.values():
            self.assertFalse(any(c.SERVICES[k].get("motion") for k in p["services"]))
            self.assertTrue(c.SERVICES[p["controller"]]["motion"])
            self.assertEqual(len([k for k in p["services"] if k.startswith("esp")]),5)
    def test_launch_registry_and_conflicts(self):
        launch={k:v for k,v in c.SERVICES.items() if v.get("launch")}
        self.assertEqual(len(launch),7)
        self.assertEqual(launch["launch_sensors"]["argv"],["ros2","launch","my_launch","rado_sensors.launch.py"])
        self.assertTrue(g.resource_conflict(c.SERVICES,"launch_auto","launch_recon"))
        self.assertTrue(g.resource_conflict(c.SERVICES,"launch_idmo","esp1"))
        self.assertTrue(g.resource_conflict(c.SERVICES,"launch_auto","detector"))
        self.assertFalse(g.resource_conflict(c.SERVICES,"launch_sensors","launch_recon"))
    def test_watch_validation(self):
        graph={"/foo":{},"/bar":{}}
        self.assertEqual(g.watch_names(["/foo","/foo","/bar"],graph),["/foo","/bar"])
        all_topics={f"/demo{i}":{} for i in range(g.WATCH_LIMIT+1)}
        self.assertEqual(len(g.watch_names(list(all_topics)[:g.WATCH_LIMIT],all_topics)),32)
        for invalid in (None,["/unknown"],["/foo"]*(g.WATCH_LIMIT+1),[{}]):
            with self.assertRaises(ValueError):g.watch_names(invalid,graph)
    def test_monitor_limit_consistency(self):
        probe=ast.parse((s.ROOT/"ros_probe.py").read_text())
        limit=next(ast.literal_eval(x.value) for x in probe.body if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="WATCH_LIMIT" for t in x.targets))
        self.assertEqual(limit,g.WATCH_LIMIT)
        self.assertEqual(s.WATCH_LIMIT,32)
    def test_mission_source_labels_and_signals(self):
        self.assertIn("Instrument",c.PROFILES["idmo"]["subtitle"])
        self.assertIn("heading",c.PROFILES["abex"]["signals"])
        self.assertNotIn("heading",c.PROFILES["recon"]["signals"])
        self.assertIn("rado_scan",c.PROFILES["auto"]["signals"])
    def test_auto_stdin(self):self.assertEqual(g.goal_input({"cone":3,"lat":21.1,"lon":79.2}),"3\n21.10000000\n79.20000000\n")
    def test_goal_validation(self):
        for goal in ({},{"cone":8,"lat":0,"lon":0},{"cone":3,"lat":90,"lon":0},{"cone":3,"lat":0,"lon":float("nan")}):
            with self.assertRaises(ValueError):g.goal_input(goal)
    def test_source_valid(self):ast.parse(s.spawn_source({**s.DEFAULT,"allow_motion":False,"allow_shell":False}))
    def test_password_validation_and_config(self):
        dummy=secrets.token_urlsafe(24)
        self.assertEqual(validate_password(dummy),dummy)
        for invalid in (None,["invalid"],"line\nbreak","nul\x00char","x"*1025):
            with self.assertRaises(ValueError):validate_password(invalid)
        config=s.configuration({**s.DEFAULT,"password":dummy})
        self.assertNotIn("password",config)
        self.assertNotIn(dummy,s.spawn_source(config))
        self.assertIn("BatchMode=yes",ssh_auth_options(""))
        self.assertIn("BatchMode=no",ssh_auth_options(dummy))
        self.assertIn("StrictHostKeyChecking=yes",ssh_auth_options(dummy))
        self.assertNotIn(dummy," ".join(ssh_auth_options(dummy)))
    def test_password_helper_one_use(self):
        dummy=secrets.token_urlsafe(24)
        prompt=PasswordPrompt(dummy)
        with prompt as env:
            self.assertFalse(prompt.supplied.is_set())
            helper=pathlib.Path(env["SSH_ASKPASS"])
            root=helper.parent
            self.assertEqual(root.stat().st_mode & 0o777,0o700)
            self.assertNotIn(dummy,str(env));self.assertNotIn(dummy,helper.read_text())
            bad=subprocess.run([str(helper),"Enter passphrase for key:"],env=env,capture_output=True,timeout=5)
            self.assertNotEqual(bad.returncode,0);self.assertFalse(bad.stdout)
            self.assertFalse(prompt.supplied.is_set())
            ok=subprocess.run([str(helper),"test@host's password:"],env=env,capture_output=True,timeout=5)
            self.assertEqual(ok.returncode,0);self.assertEqual(ok.stdout,dummy.encode()+b"\n")
            self.assertTrue(prompt.supplied.is_set())
            repeat=subprocess.run([str(helper),"Password:"],env=env,capture_output=True,timeout=5)
            self.assertNotEqual(repeat.returncode,0);self.assertFalse(repeat.stdout)
        self.assertFalse(root.exists())
    def test_auth_failure_diagnostics(self):
        denied="test@host: Permission denied (publickey,password)."
        self.assertIn("No SSH password was received",s.ssh_failure(denied,False))
        self.assertIn("did not supply it",s.ssh_failure(denied,True,False))
        self.assertIn("supplied the password",s.ssh_failure(denied,True,True))
        for text in ("Host key verification failed.","Connection refused","Permission denied: /some/path"):
            self.assertEqual(s.ssh_failure(text,True,False),text)
    def test_configuration(self):
        x=s.configuration({"overlays":"~/ldlidar_ros2_ws/install/setup.bash","port":"22"})
        self.assertEqual(x["overlays"],["~/ldlidar_ros2_ws/install/setup.bash"])
    def test_invalid_target(self):
        for x in ("-oProxyCommand=bad","rover@host;ls","rover@host\nfoo","rover@-foo"):
            with self.assertRaises(ValueError):s.configuration({"target":x})
    def test_invalid_overlay(self):
        with self.assertRaises(ValueError):s.configuration({"overlays":"~/setup.bash;echo"})
    def test_neutral_guard(self):
        a={"age":0,"value":{"axes":[0,0,0,0],"buttons":[0,0,0,0]}}
        self.assertTrue(g.motion_ready("manual",{"joy1":a,"joy2":a},{}))
        with self.assertRaises(RuntimeError):g.motion_ready("manual",{"joy1":a,"joy2":a},{"/cmd_vel1":{"pub":1}})
        bad={"age":0,"value":{"axes":[0,.8,0,0],"buttons":[0,0,0,0]}}
        with self.assertRaises(RuntimeError):g.motion_ready("manual",{"joy1":a,"joy2":bad},{})
        with self.assertRaises(RuntimeError):g.motion_ready("manual",{"joy1":a},{})
    def test_auto_requires_exact_scan(self):
        samples={k:{"age":0,"value":v} for k,v in [("gps",{"lat":21,"lon":79,"fix":True}),("heading",0),("cones",[]),("scan",{"points":[[1,2]]})]}
        with self.assertRaises(RuntimeError):g.motion_ready("auto_ctrl",samples,{})
        samples["rado_scan"]=samples.pop("scan")
        self.assertTrue(g.motion_ready("auto_ctrl",samples,{}))
        samples["gps"]["age"]=10
        with self.assertRaises(RuntimeError):g.motion_ready("auto_ctrl",samples,{})
    def test_gateway_protocol_no_ros(self):
        with tempfile.TemporaryDirectory() as home:
            config={**s.DEFAULT,"workspace":home,"overlays":[],"allow_motion":False,"allow_shell":False}
            p=subprocess.Popen([sys.executable,"-u","-c",s.spawn_source(config)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env={**os.environ,"HOME":home})
            try:
                first=json.loads(p.stdout.readline())
                self.assertEqual(first["kind"],"hello")
                self.assertFalse(first["data"]["armed"])
                self.assertIn("overlay_error",first["data"]["health"])
                p.stdin.write(json.dumps({"action":"heartbeat","id":"latency-test"})+"\n");p.stdin.flush()
                for _ in range(20):
                    r=json.loads(p.stdout.readline())
                    if r["kind"]=="pong":break
                self.assertEqual(r,{"kind":"pong","id":"latency-test"})
                p.stdin.write(json.dumps({"action":"arm","request_id":"test","confirmed":True})+"\n");p.stdin.flush()
                for _ in range(20):
                    r=json.loads(p.stdout.readline())
                    if r["kind"]=="response":break
                self.assertEqual(r["id"],"test");self.assertFalse(r["ok"])
                p.stdin.close();p.wait(timeout=8);self.assertEqual(p.returncode,0)
            finally:
                if p.poll() is None:p.terminate();p.wait(timeout=5)
                p.stdout.close();p.stderr.close()
    def test_session_cleanup(self):
        p=subprocess.Popen(["sleep","15"],start_new_session=True)
        try:
            birth=g.proc_info(p.pid)[2]
            self.assertTrue(g.members(p.pid,birth))
            self.assertTrue(g.stop_session(p,birth))
            self.assertIsNotNone(p.wait(timeout=2))
        finally:
            if p.poll() is None:p.kill();p.wait()

class PartialHardwareTests(unittest.TestCase):
    def gateway(self):
        v=g.Gateway.__new__(g.Gateway)
        v.services=c.SERVICES;v.profiles=c.PROFILES;v.ports=c.PORTS
        v.last_health={"devices":{},"cameras":{}};v.prefix=Mock(return_value="")
        v.jobs={};v.running=Mock(return_value=False);v.mux=threading.RLock()
        v.halt=threading.Event();v.dead=threading.Event();v.stop_generation=0
        v.c={"allow_motion":False,"allow_shell":False}
        v.sample_view=Mock(return_value={"samples":{},"graph":{}})
        return v
    def test_missing_hardware_advisory_for_wrapper(self):
        v=self.gateway()
        with patch.object(pathlib.Path,"is_char_device",return_value=False),patch.object(g.socket,"socket") as sock:
            sock.return_value.__enter__.return_value.connect_ex.return_value=1
            warnings=v.validate("launch_idmo")
            self.assertTrue(any("/dev/esp1" in w for w in warnings))
            self.assertTrue(any("Camera USB" in w for w in warnings))
            self.assertEqual(len(warnings),6)
            with self.assertRaises(RuntimeError):v.validate("esp1")
            with self.assertRaises(RuntimeError):v.validate("camera_idmo")
            with self.assertRaises(RuntimeError):v.validate("detector")
    def test_launch_collision_still_blocked(self):
        v=self.gateway();v.running.side_effect=lambda key:key=="esp1"
        with self.assertRaisesRegex(RuntimeError,"Resource conflict"):v.validate("launch_sensors")
    def test_launch_occupied_camera_port_still_blocked(self):
        v=self.gateway()
        with patch.object(g.socket,"socket") as sock:
            sock.return_value.__enter__.return_value.connect_ex.return_value=0
            with self.assertRaisesRegex(RuntimeError,"port 5000"):v.validate("launch_recon")
    def test_original_launch_spawn_with_warnings(self):
        v=self.gateway();v.shell=Mock(return_value=["ros2","launch","my_launch","idmo_launch.launch.py"])
        with tempfile.TemporaryDirectory() as td,patch.object(pathlib.Path,"is_char_device",return_value=False),patch.object(g.socket,"socket") as sock,patch.object(g.subprocess,"Popen") as pop,patch.object(g,"proc_info",return_value=("S",101,"birth")),patch.object(g.time,"sleep"):
            v.logs=pathlib.Path(td);sock.return_value.__enter__.return_value.connect_ex.return_value=1
            pop.return_value.pid=101
            v.running.side_effect=lambda key:key in v.jobs
            self.assertEqual(v.start("launch_idmo",confirmed=True),"started")
            v.shell.assert_called_once_with(c.SERVICES["launch_idmo"]["argv"])
            pop.assert_called_once()
            self.assertEqual(len(v.jobs["launch_idmo"]["warnings"]),6)
            self.assertIn("Preflight warning",(v.logs/"launch_idmo.log").read_text())
    def test_board_reset_guard_still_blocks_external_controller(self):
        v=self.gateway();v.validate=Mock(return_value=["Missing hardware"])
        v.sample_view.return_value={"samples":{},"graph":{"/cmd_vel1":{"pub":1}}}
        with self.assertRaisesRegex(RuntimeError,"Controller publisher"):v.start("launch_sensors",confirmed=True)
        v.sample_view.return_value={"probe_error":"Unavailable","samples":{},"graph":{}}
        with self.assertRaisesRegex(RuntimeError,"graph unavailable"):v.start("launch_sensors",confirmed=True)
        with self.assertRaisesRegex(RuntimeError,"Confirm"):v.start("launch_sensors")
    def test_best_effort_prepare(self):
        v=self.gateway()
        def start(k):
            if k=="esp2":raise RuntimeError("Serial missing")
            return "started"
        v.start=Mock(side_effect=start);v.stop=Mock()
        result=v.action({"action":"prepare","id":"recon"})
        self.assertTrue(result["partial"]);self.assertIn("Serial missing",result["results"]["esp2"])
        self.assertEqual(result["results"]["lidar"],"started");self.assertEqual(result["results"]["camera_recon"],"started")
        v.stop.assert_not_called()
        self.assertEqual(v.start.call_count,len(c.PROFILES["recon"]["services"]))
    def test_partial_prepare_honors_stop_request(self):
        v=self.gateway()
        def start(k):
            v.stop_generation+=1
            return "started"
        v.start=Mock(side_effect=start)
        result=v.action({"action":"prepare","id":"recon"})
        self.assertTrue(result["partial"]);self.assertEqual(v.start.call_count,1)
        self.assertIn("stop requested",result["results"]["esp2"])
    def test_latest_snapshot_queue(self):
        import queue
        v=self.gateway();v.pending_state=queue.Queue(maxsize=1)
        v.queue_state({"sample":1});v.queue_state({"sample":2})
        self.assertEqual(v.pending_state.get_nowait(),{"sample":2})

class DemoTests(unittest.TestCase):
    def setUp(self):self.d=s.Demo()
    def test_initial_no_motion(self):
        self.assertFalse(self.d.armed)
        self.assertTrue(self.d.active("lidar"))
        self.assertFalse(any(self.d.active(k) for k,v in c.SERVICES.items() if v.get("motion")))
    def test_camera_conflict(self):
        result=self.d.request("prepare",id="auto")
        self.assertTrue(result["partial"])
        self.assertIn("Resource conflict",result["results"]["camera_auto"])
        self.assertTrue(self.d.active("camera_recon"))
        self.assertFalse(self.d.active("camera_auto"));self.assertFalse(self.d.active("auto_ctrl"))
    def test_mission_switch(self):
        self.d.request("stop_all");self.d.request("prepare",id="auto")
        self.assertTrue(self.d.active("detector"))
        self.assertTrue(self.d.active("camera_auto"))
        self.assertFalse(self.d.active("auto_ctrl"))
    def test_auto_requires_goal_and_arm(self):
        self.d.request("stop_all");self.d.request("prepare",id="auto")
        with self.assertRaises(RuntimeError):self.d.request("start",id="auto_ctrl",confirmed=True,goal={"cone":3,"lat":21,"lon":79})
        self.d.request("arm",confirmed=True)
        with self.assertRaises(ValueError):self.d.request("start",id="auto_ctrl",confirmed=True,goal=None)
        self.d.request("start",id="auto_ctrl",confirmed=True,goal={"cone":3,"lat":21,"lon":79})
        self.assertTrue(self.d.active("auto_ctrl"))
        with self.assertRaises(RuntimeError):self.d.request("start",id="manual",confirmed=True)
        self.d.request("halt")
        self.assertFalse(self.d.active("auto_ctrl"));self.assertFalse(self.d.armed)
    def test_reset_guard(self):
        with self.assertRaises(RuntimeError):self.d.request("reset",id="esp1",confirmed=True)
        self.d.request("stop",id="esp1");self.assertIn("reset",self.d.request("reset",id="esp1",confirmed=True)["message"])
    def test_abex_science(self):
        self.d.request("stop_all");self.d.request("prepare",id="abex");self.assertEqual(len(self.d.snapshot()["telemetry"]["samples"]["science"]["value"]),11)
    def test_stopping_input_requires_halt(self):
        self.d.request("arm",confirmed=True);self.d.request("start",id="manual",confirmed=True)
        with self.assertRaises(RuntimeError):self.d.request("stop",id="joy")
    def test_logs_and_shell_not_real(self):
        self.assertIn("SIM",self.d.request("logs",id="esp1")["output"])
        self.assertIn("No command executed",self.d.request("shell",command="not a real cmd")["output"])
    def test_direct_launch(self):
        with self.assertRaises(RuntimeError):self.d.request("start",id="launch_recon",confirmed=True)
        self.d.request("stop_all")
        with self.assertRaises(RuntimeError):self.d.request("start",id="launch_sensors")
        self.d.request("start",id="launch_sensors",confirmed=True)
        self.assertTrue(self.d.owned("launch_sensors"));self.assertTrue(self.d.active("lidar"))
        self.assertEqual(self.d.snapshot()["jobs"]["lidar"]["state"],"stopped")
        with self.assertRaises(RuntimeError):self.d.request("start",id="esp1")
        with self.assertRaises(RuntimeError):self.d.request("reset",id="esp1",confirmed=True)
        self.d.request("stop",id="launch_sensors");self.assertFalse(self.d.active("lidar"))
    def test_prepare_with_wrapper_coverage(self):
        self.d.request("stop_all")
        self.d.request("start",id="launch_sensors",confirmed=True)
        self.d.request("prepare",id="recon")
        self.assertTrue(self.d.owned("launch_sensors"))
        self.assertFalse(self.d.owned("lidar"))
        self.assertTrue(self.d.owned("camera_recon"))
        self.assertTrue(self.d.owned("joy"))
    def test_watch_many_topics(self):
        names=list(self.d.snapshot()["telemetry"]["graph"])
        self.assertGreater(len(names),4)
        self.d.request("watch_topics",topics=names)
        self.assertEqual(set(self.d.snapshot()["telemetry"]["watched"]),set(names))
    def test_topic_watch(self):
        self.d.request("watch_topics",topics=["/fix","/joy1"])
        t=self.d.snapshot()["telemetry"]
        self.assertEqual(set(t["watched"]),{"/fix","/joy1"})
        self.assertIsNotNone(t["watched"]["/fix"]["value"])
        self.d.request("watch_topics",topics=[]);self.assertEqual(self.d.snapshot()["telemetry"]["watched"],{})
        with self.assertRaises(ValueError):self.d.request("watch_topics",topics=["/no_such_topic"])
    def test_json(self):json.dumps(self.d.snapshot(),allow_nan=False)
class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http=s.ThreadingHTTPServer(("127.0.0.1",0),s.Handler)
        cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True);cls.thread.start()
        cls.url="http://127.0.0.1:"+str(cls.http.server_port)
    @classmethod
    def tearDownClass(cls):cls.http.shutdown();cls.http.server_close();cls.thread.join()
    def call(self,path,body=None,token=True,headers=None):
        h=headers.copy() if headers else {}
        if token:h["X-Varuna-Token"]=s.TOKEN
        req=urllib.request.Request(self.url+path,data=json.dumps(body).encode() if body is not None else None,headers=h)
        try:
            with urllib.request.urlopen(req,timeout=5) as r:return r.status,r.read()
        except urllib.error.HTTPError as e:return e.code,e.read()
    def test_static(self):
        for f in ("/","/style.css","/app.js","/topics","/topics.js","/topics.css","/live-feed.js","/api/bootstrap","/api/state"):self.assertEqual(self.call(f)[0],200)
    def test_auth_backend_capability(self):
        status,body=self.call("/api/bootstrap")
        self.assertEqual(status,200)
        data=json.loads(body)["data"]
        self.assertIs(data["password_auth"],True)
        self.assertIs(data["push"],True)
        self.assertEqual(data["build"],s.BUILD)
    def test_state_push(self):
        self.call("/api/demo",{})
        with urllib.request.urlopen(self.url+"/api/events",timeout=3) as stream:
            self.assertTrue(stream.headers["Content-Type"].startswith("text/event-stream"))
            frames=[]
            started=time.monotonic()
            while len(frames)<4:
                line=stream.readline()
                if line.startswith(b"data: "):frames.append(json.loads(line[6:]))
            self.assertLess(time.monotonic()-started,2.5)
            self.assertTrue(all(f["mode"]=="demo" for f in frames))
            self.assertTrue(all("password" not in f["config"] for f in frames))
    def test_stream_origin(self):
        self.assertEqual(self.call("/api/events",headers={"Origin":"http://bad.example"})[0],403)
    def test_password_separate_from_configuration(self):
        dummy=secrets.token_urlsafe(24)
        with patch.object(s.STATE,"connect",return_value={"mode":"live"}) as connect:
            status,body=self.call("/api/connect",{**s.DEFAULT,"password":dummy})
            self.assertEqual(status,200)
            config,supplied=connect.call_args.args
            self.assertEqual(supplied,dummy);self.assertNotIn("password",config)
            self.assertNotIn(dummy,body.decode())
        status,_=self.call("/api/connect",{**s.DEFAULT,"password":"line\nbreak"})
        self.assertEqual(status,400)
    def test_token(self):self.assertEqual(self.call("/api/action",{"action":"halt"},False)[0],403)
    def test_host(self):self.assertEqual(self.call("/api/bootstrap",headers={"Host":"bad.example"})[0],403)
    def test_origin(self):self.assertEqual(self.call("/api/action",{"action":"halt"},headers={"Origin":"http://bad.example"})[0],403)
    def test_unknown_action(self):self.assertEqual(self.call("/api/action",{"action":"unknown"})[0],400)
    def test_goal_rejected_before_dispatch(self):self.assertEqual(self.call("/api/action",{"action":"start","id":"auto_ctrl","goal":{}})[0],400)
    def test_camera_no_live(self):self.assertEqual(self.call("/api/video/lenovo")[0],503)
    def test_demo_confirm(self):self.assertEqual(self.call("/api/action",{"action":"arm","confirmed":False})[0],400)
    def test_demo_request(self):
        self.assertEqual(self.call("/api/action",{"action":"diagnostic","id":"host"})[0],200)
    def test_watch_http(self):
        self.call("/api/demo",{})
        status,body=self.call("/api/action",{"action":"watch_topics","topics":["/fix"]})
        self.assertEqual(status,200)
        status,body=self.call("/api/state")
        self.assertIn("/fix",json.loads(body)["data"]["telemetry"]["watched"])
        self.assertEqual(self.call("/api/action",{"action":"watch_topics","topics":["/nonexistent"]})[0],400)
        self.call("/api/action",{"action":"watch_topics","topics":[]})
    def test_watch_many_http(self):
        self.call("/api/demo",{})
        status,body=self.call("/api/bootstrap")
        self.assertEqual(json.loads(body)["data"]["watch_limit"],32)
        status,body=self.call("/api/state")
        names=list(json.loads(body)["data"]["telemetry"]["graph"])
        self.assertGreater(len(names),4)
        status,body=self.call("/api/action",{"action":"watch_topics","topics":names})
        self.assertEqual(status,200)
        status,body=self.call("/api/state")
        self.assertEqual(set(json.loads(body)["data"]["telemetry"]["watched"]),set(names))
        self.call("/api/action",{"action":"watch_topics","topics":[]})
    def test_reconnect_demo(self):self.assertEqual(self.call("/api/demo",{})[0],200)
if __name__=="__main__":unittest.main()
