"""Runs on the Pi. pim.py scenes "SHOW" [hold] [name,name]   launch every scene, frames counted from the journal
             pim.py walk "SHOW"                     the walk of Get the show ready: duration, memory, programs
             pim.py set SHOW SCENE JSONFILE         a list of [label, path, body]: fps after each"""
import json,subprocess,sys,time,urllib.request,re
B="http://127.0.0.1:8090"
def call(p,b=None):
    r=urllib.request.Request(B+p,None if b is None else json.dumps(b).encode(),{"Content-Type":"application/json"})
    try: return json.loads(urllib.request.urlopen(r,timeout=60).read())
    except urllib.error.HTTPError as e: sys.exit("%s %s %s"%(p,e.code,e.read().decode()[:300]))
def pid():
    return subprocess.run(["pgrep","-f","[s]haderdesk/desk.py"],capture_output=True,text=True).stdout.split()[0]
def mem():
    rss=sum(int(l.split()[1]) for l in open("/proc/%s/status"%pid()) if l.startswith(("VmRSS","VmSwap")))//1024
    m={l.split(":")[0]:int(l.split()[1])//1024 for l in open("/proc/meminfo")}
    return "desk %d MB (ram+swap), available %d MB, swap used %d MB"%(rss,m["MemAvailable"],m["SwapTotal"]-m["SwapFree"])
def frames(t0,t1):
    out=subprocess.run(["journalctl","-u","kuboshow","--no-pager","-o","short-unix","--since","@%d"%(t0-4),"--until","@%d"%(t1+3)],capture_output=True,text=True).stdout
    return [(float(m[1]),int(m[2])) for m in re.finditer(r"^(\d+\.\d+) .*Rendered (\d+) frames",out,re.M)]
def window(pts,a,b):
    """(steady fps over the last seconds of the window, seconds lost to freezes in it)"""
    seg=[(x[0]-y[0],x[1]-y[1],y[0]) for y,x in zip(pts,pts[1:]) if x[0]>a and y[0]<b]
    if not seg: return 0,0
    tail=[s for s in seg if s[2]>=a+ (b-a)*.3] or seg[-1:]
    from statistics import median
    fps=median(s[1]/s[0] for s in tail)
    lost=sum(max(0,s[0]-s[1]/max(fps,1)) for s in seg if s[1]/s[0]<fps*.85)
    return fps,lost
mode=sys.argv[1]
if mode in("scenes",):
    show=sys.argv[2]; hold=float(sys.argv[3]) if len(sys.argv)>3 else 7; only=sys.argv[4].split(",") if len(sys.argv)>4 else None
    st=call("/api/project",{"action":"load","name":show}); call("/api/scene",{"action":"auto","on":False}); call("/api/transport",{"action":"stop"})
    marks=[]; errs=set()
    for sc in st["show"]["scenes"]:
        if only and sc["name"] not in only: continue
        a=time.time(); call("/api/scene",{"action":"launch","name":sc["name"]}); time.sleep(hold)
        s=call("/api/state"); marks.append((sc["name"],a,time.time(),s["performance"]["fps"]))
        if s["render"].get("error"): errs.add(sc["name"]+": "+str(s["render"]["error"]))
    time.sleep(2.5); pts=frames(marks[0][1],marks[-1][2])
    tot=0; res=[]
    for n,a,b,f in marks:
        fps,lost=window(pts,a,b); tot+=lost; res.append(fps); print("%-26s %5.1f fps  frozen %.1f s%s"%(n[:26],fps,lost,"  <25" if fps<25 else ""),flush=True)
    print("== %s: %d scenes, lowest %.1f fps, frozen %.1f s in all; errors %s; %s"%(show,len(res),min(res),tot,sorted(errs) or "none",mem()))
elif mode=="walk":
    call("/api/project",{"action":"load","name":sys.argv[2]}); time.sleep(3); print("before:",mem(),flush=True)
    t=time.time(); r=call("/api/prepare",{"action":"start"})
    while True:
        time.sleep(2); s=call("/api/state").get("prepare") or {}
        if not s.get("running"): break
        if int(time.time()-t)%20<2: print("%4.0f s"%(time.time()-t),{k:v for k,v in s.items() if not isinstance(v,(list,dict))},flush=True)
        if time.time()-t>520: break
    print("walk took %.0f s"%(time.time()-t)); print(json.dumps(s)[:3000]); print("after:",mem())
elif mode=="set":
    show,scene,steps=sys.argv[2],sys.argv[3],json.load(open(sys.argv[4]))
    call("/api/project",{"action":"load","name":show}); call("/api/transport",{"action":"stop"}); call("/api/scene",{"action":"launch","name":scene}); time.sleep(6)
    marks=[]
    for label,path,body in steps:
        a=time.time()
        if path: call(path,body)
        time.sleep(6.5); marks.append((label,a,time.time()))
    time.sleep(2.5); pts=frames(marks[0][1],marks[-1][2])
    for n,a,b in marks:
        fps,lost=window(pts,a,b); print("%-34s %5.1f fps  frozen %.1f s"%(n,fps,lost))
    print(mem())

elif mode=="play":                                 # play SHOW FROM SECONDS: the timeline as the audience sees it
    from statistics import median
    show,start,secs=sys.argv[2],float(sys.argv[3]),float(sys.argv[4])
    call("/api/project",{"action":"load","name":show}); call("/api/transport",{"action":"stop"})
    call("/api/transport",{"action":"seek","position":start}); call("/api/transport",{"action":"play"})
    a=time.time(); time.sleep(secs); b=time.time(); time.sleep(2.2); pts=[x for x in frames(a,b) if a<x[0]<b+2]
    seg=[((x[1]-y[1])/(x[0]-y[0]),x[0]-y[0],x[1]-y[1]) for y,x in zip(pts,pts[1:])]
    m=median(x[0] for x in seg); lost=sum(max(0,d-n/m) for f,d,n in seg if f<m*.8)
    print("play %s %g-%g s: median %.1f fps, %d of %d pieces of 2 s below 25, longest gap %.1f s, frozen about %.1f s; %s"%(show,start,start+secs,m,sum(f<25 for f,_,_ in seg),len(seg),max(d for _,d,_ in seg),lost,mem()))
    print("   ",[round(x[0]) for x in seg])
