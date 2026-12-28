"""gaps.py SHOW HOLD [names]: launches scenes and reports every moment in which the picture stood still (no GPU jobs)."""
import glob,json,os,re,subprocess,sys,threading,time,urllib.request
B="http://127.0.0.1:8090"
def call(p,b=None): return json.loads(urllib.request.urlopen(urllib.request.Request(B+p,None if b is None else json.dumps(b).encode(),{"Content-Type":"application/json"}),timeout=60).read())
pid=subprocess.run(["pgrep","-f","[s]haderdesk/desk.py"],capture_output=True,text=True).stdout.split()[0]
files=[]
for f in glob.glob("/proc/%s/fd/*"%pid):
    try:
        if "/dev/dri" in os.readlink(f): files.append(f.replace("/fd/","/fdinfo/"))
    except OSError: pass
def jobs():
    n=0
    for f in files:
        m=re.search(r"v3d-jobs-render:\s*(\d+)",open(f).read()); n=max(n,int(m[1]) if m else 0)
    return n
if not jobs(): sys.exit("no job counter: "+open(files[0]).read())
log=[]; run=True
def watch():
    last,t=jobs(),time.time()
    while run:
        time.sleep(.03); j=jobs(); now=time.time()
        if j!=last:
            if now-t>.2: log.append((t,now-t))
            last,t=j,now
threading.Thread(target=watch,daemon=True).start()
st=call("/api/project",{"action":"load","name":sys.argv[1]}); call("/api/transport",{"action":"stop"}); time.sleep(3); log.clear(); total=0
names=sys.argv[3].split(",") if len(sys.argv)>3 else [s["name"] for s in st["show"]["scenes"]]
b0=call("/api/state").get("prepare",{}).get("built")
for n in names:
    a=time.time(); call("/api/scene",{"action":"launch","name":n}); time.sleep(float(sys.argv[2])); g=[round(d,2) for t,d in log if t>=a-.1]; total+=sum(g); print("%-22s still: %s"%(n,g or "-"),flush=True)
print("== picture still %.1f s in all, longest %.1f s; programs built %s"%(total,max([d for _,d in log] or [0]),(call("/api/state").get("prepare",{}).get("built") or 0)-(b0 or 0)))
