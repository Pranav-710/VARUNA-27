"""Read-only telemetry node, run on the NUC in its actual ROS environment."""
import json
import time
import math
import sys
import queue
import threading
from collections import deque
from rosidl_runtime_py.utilities import get_message
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data, QoSProfile, ReliabilityPolicy, DurabilityPolicy
from sensor_msgs.msg import LaserScan, NavSatFix, Joy, Imu
from geometry_msgs.msg import Twist
from std_msgs.msg import Int32, Int8, Float32MultiArray
from nav_msgs.msg import Odometry

WATCH_LIMIT = 32
WATCH_PAYLOAD_BUDGET = 64000  # approx. JSON bytes across all watched values per snapshot

def num(v): return round(float(v),7) if math.isfinite(v) else None
def vec(v): return [num(v.x),num(v.y),num(v.z)]
# Bounded field inspection: never transfer full camera images or huge point clouds.
def compact(value,depth=0,budget=None):
    if budget is None:budget=[1800]
    budget[0]-=1
    if budget[0]<0:return "[field budget limited]"
    if depth>8:return "[depth limited]"
    if value is None or isinstance(value,(bool,int)):return value
    if isinstance(value,float):return value if math.isfinite(value) else str(value)
    if isinstance(value,str):return value[:1000]+("… [truncated]" if len(value)>1000 else "")
    if hasattr(value,"get_fields_and_field_types"):
        return {k:compact(getattr(value,k),depth+1,budget) for k in list(value.get_fields_and_field_types())[:60]}
    if isinstance(value,(bytes,bytearray,memoryview)):return {"length":len(value),"first_bytes":list(value[:32]),"truncated":len(value)>32}
    try:
        n=len(value)
        limit=64 if depth<3 else 16
        out=[compact(value[i],depth+1,budget) for i in range(min(n,limit))]
        return out if n<=limit else {"length":n,"first":out,"truncated":True}
    except (TypeError,IndexError,KeyError):return str(value)[:500]

class Probe(Node):
    def __init__(self):
        super().__init__('varuna_ground_station_readonly')
        self.samples = {}
        self.subs = []
        self.watch_subs={};self.watch_values={};self.watch_errors={};self.watch_counts={};self.watch_times={};self.watch_endpoints={};self.graph_cache={};self.nodes_cache=[];self.graph_at=0
        for key,typ,topic,fn in [
            ("gps",NavSatFix,"/fix",lambda m:dict(lat=num(m.latitude),lon=num(m.longitude),alt=num(m.altitude),fix=m.status.status>=0,cov=list(map(num,m.position_covariance)))),
            ("heading",Int32,"/imu_data",lambda m:int(m.data)),
            ("scan",LaserScan,"/scan",self.scan),
            ("rado_scan",LaserScan,"/ldlidar_node/scan",self.scan),
            ("cones",Float32MultiArray,"/cone_coordinates",self.cones),
            ("science",Float32MultiArray,"/sensor_data_live",lambda m:list(map(num,m.data[:11])) if len(m.data)>=11 and all(math.isfinite(v) for v in m.data[:11]) else None),
            ("joy1",Joy,"/joy1",self.joy),("joy2",Joy,"/joy2",self.joy),
            ("drive",Twist,"/cmd_vel1",self.twist),("arm",Twist,"/cmd_vel2",self.twist),
            ("stepper",Int8,"/stepper_cmd",lambda m:int(m.data)),
            ("odom",Odometry,"/odom",self.odom),("odom1",Odometry,"/odom1",self.odom),
            ("imu",Imu,"/imu/data_raw",lambda m:dict(angular=vec(m.angular_velocity),acceleration=vec(m.linear_acceleration))),
        ]:
            self.subs.append(self.create_subscription(typ,topic,lambda m,k=key,f=fn:self.put(k,f,m),qos_profile_sensor_data))
        # Publish no messages. Topic subscription alone does not command hardware.
    def watch(self,names):
        graph=dict(self.get_topic_names_and_types())
        for name in list(self.watch_subs):
            if name not in names:
                self.destroy_subscription(self.watch_subs.pop(name))
                self.watch_values.pop(name,None);self.watch_counts.pop(name,None);self.watch_times.pop(name,None);self.watch_endpoints.pop(name,None)
        self.watch_errors={}
        for name in names:
            if name in self.watch_subs:continue
            try:
                types=graph.get(name,[])
                if len(types)!=1:raise ValueError("Topic type unavailable or ambiguous.")
                typ=get_message(types[0])
                self.watch_times[name]=deque(maxlen=1000);self.watch_counts[name]=0
                publishers=self.get_publishers_info_by_topic(name)
                # Request retained data for static/latched topics when all known publishers offer it.
                retained=bool(publishers) and all(p.qos_profile.durability==DurabilityPolicy.TRANSIENT_LOCAL for p in publishers)
                qos=QoSProfile(depth=5,reliability=ReliabilityPolicy.BEST_EFFORT,durability=DurabilityPolicy.TRANSIENT_LOCAL if retained else DurabilityPolicy.VOLATILE)
                self.watch_subs[name]=self.create_subscription(typ,name,lambda m,n=name:self.receive_watch(n,m),qos)
            except Exception as e:self.watch_errors[name]=str(e)[:300]
    def receive_watch(self,name,msg):
        now=time.monotonic();times=self.watch_times[name]
        self.watch_counts[name]+=1
        times.append(now)
        while len(times)>1 and times[0]<now-5:times.popleft()
        old=self.watch_values.get(name)
        # Count callbacks independently of display serialization. With many watches,
        # lower serialization frequency to protect the SSH control channel.
        period=max(.25,len(self.watch_subs)/32)
        if old and now-old[0]<period:return
        try:
            v=compact(msg,budget=[max(180,1800*4//max(4,len(self.watch_subs)))])
            v=self.bounded_value(v)
            self.watch_values[name]=(now,v)
        except Exception as e:self.watch_errors[name]=str(e)[:300]
    def bounded_value(self,value):
        limit=min(24000,WATCH_PAYLOAD_BUDGET//max(1,len(self.watch_subs)))
        encoded=json.dumps(value,allow_nan=False,separators=(",",":"))
        if len(encoded.encode("utf-8"))<=limit:return value
        # Keep a safe, escaped JSON-text prefix; account for JSON escaping overhead.
        prefix=encoded[:max(0,(limit-400)//3)]
        result={"truncated":True,"preview":prefix,"note":"Message preview limited to protect the shared telemetry link."}
        while len(json.dumps(result,ensure_ascii=True).encode("utf-8"))>limit and result["preview"]:
            result["preview"]=result["preview"][:len(result["preview"])//2]
        return result
    def watch_snapshot(self,now):
        data={}
        for name in self.watch_subs:
            old=self.watch_values.get(name)
            times=[t for t in self.watch_times[name] if t>=now-5]
            hz=(len(times)-1)/(times[-1]-times[0]) if len(times)>1 and times[-1]>times[0] else None
            cached=self.watch_endpoints.get(name)
            if not cached or now-cached[0]>3:
                endpoints={}
                for kind,fn in (("publishers",self.get_publishers_info_by_topic),("subscribers",self.get_subscriptions_info_by_topic)):
                    try:endpoints[kind]=sorted({e.node_namespace.rstrip("/")+"/"+e.node_name for e in fn(name)})[:20]
                    except Exception:endpoints[kind]=[]
                self.watch_endpoints[name]=(now,endpoints)
            else:endpoints=cached[1]
            data[name]=dict(age=round(now-old[0],2) if old else None,value=self.bounded_value(old[1]) if old else None,count=self.watch_counts[name],hz=round(hz,2) if hz is not None else None,**endpoints)
        return data
    def put(self,key,fn,msg):
        try:
            self.samples[key] = (time.monotonic(),fn(msg))
        except (ValueError,TypeError,IndexError,OverflowError):
            self.samples[key] = (time.monotonic(),None)
    @staticmethod
    def scan(m):
        pts=[]; minimum=None; stride=max(1,math.ceil(len(m.ranges)/420))
        for i,r in enumerate(m.ranges):
            if math.isfinite(r) and m.range_min<=r<=m.range_max and r>0:
                minimum=r if minimum is None else min(minimum,r)
                if i%stride==0:
                    a=m.angle_min+i*m.angle_increment
                    pts.append([round(r*math.cos(a),3),round(r*math.sin(a),3)])
        return dict(points=pts,min=num(minimum) if minimum is not None else None,
                    frame=m.header.frame_id,range_max=num(m.range_max))
    @staticmethod
    def cones(m):
        a=list(m.data)
        if len(a)%4: return None
        if a==[0,0,0,0]: return []
        return [dict(index=num(a[i]),x=num(a[i+1]),y=num(a[i+2]),cls=num(a[i+3]))
                for i in range(0,min(len(a),400),4)]
    @staticmethod
    def joy(m): return dict(axes=list(map(num,m.axes)),buttons=list(map(int,m.buttons)))
    @staticmethod
    def twist(m): return dict(linear=vec(m.linear),angular=vec(m.angular))
    @staticmethod
    def odom(m): return dict(position=vec(m.pose.pose.position),speed=num(m.twist.twist.linear.x),frame=m.header.frame_id)
    def snapshot(self):
        now=time.monotonic()
        # Discover the graph at 2 Hz; faster sample snapshots at 4 Hz do
        # not need to enumerate all endpoints and nodes again.
        if now-self.graph_at>=.5:
            self.graph_cache={name:{"types":types,"pub":self.count_publishers(name),"sub":self.count_subscribers(name)} for name,types in self.get_topic_names_and_types()}
            self.nodes_cache=sorted({ns.rstrip("/")+"/"+name for name,ns in self.get_node_names_and_namespaces()})
            self.graph_at=now
        return dict(samples={k:dict(age=round(now-t,2),value=v) for k,(t,v) in self.samples.items()},
                    graph=self.graph_cache,watched=self.watch_snapshot(now),watch_errors=self.watch_errors,watch_topics=list(dict.fromkeys([*self.watch_subs,*self.watch_errors])),nodes=self.nodes_cache)

def main():
    rclpy.init(); probe=Probe(); next_emit=0
    commands=queue.Queue(maxsize=8)
    def input_loop():
        for line in sys.stdin:
            try:
                names=json.loads(line)
                if isinstance(names,list) and len(names)<=WATCH_LIMIT and all(isinstance(n,str) for n in names):
                    try:commands.put_nowait(names)
                    except queue.Full:pass
            except (ValueError,TypeError):pass
    threading.Thread(target=input_loop,daemon=True).start()
    try:
        while rclpy.ok():
            try:
                while True:probe.watch(commands.get_nowait())
            except queue.Empty:pass
            rclpy.spin_once(probe,timeout_sec=.035)
            if time.monotonic()>=next_emit:
                print(json.dumps(probe.snapshot(),allow_nan=False,separators=(",",":")),flush=True)
                next_emit=time.monotonic()+.25
    finally:
        probe.destroy_node();rclpy.shutdown()
if __name__=="__main__": main()
