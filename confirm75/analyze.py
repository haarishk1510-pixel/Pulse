"""Reconcile the exported data without Docker or external packages."""
import csv, json, math, pathlib, statistics
root=pathlib.Path(__file__).resolve().parent/'results'
def rows(name):
    with (root/(name+'.csv')).open() as f:
        return list(csv.reader(f))[1:]
def percentiles(xs):
    xs=sorted(xs)
    return {key:round(value,5) for key,value in [('mean',statistics.mean(xs)),('p50',xs[len(xs)//2-1]),('p95',xs[math.ceil(len(xs)*.95)-1]),('p99',xs[math.ceil(len(xs)*.99)-1]),('max',xs[-1])]}
log=[json.loads(s) for s in (root/'load.jsonl').read_text().splitlines()]
start=log[0]['start']
requests=[r for r in log if isinstance(r,list)]
primary=requests[:10000]
repeats=requests[10000:]
assert len(primary)==10000 and len(repeats)==100
ids={k:str(i) for k,i,*_ in primary}
assert len(ids)==len(set(ids.values()))==10000
assert set(ids)=={f'bench-{i:05d}' for i in range(1,10001)}
assert all(ids[k]==str(i) for k,i,*_ in repeats)
orders=rows('orders')
assert len(orders)==10000
assert {r[1]:r[0] for r in orders}==ids
assert all(r[2:5]==['complete','1','2499'] and r[-1]=='4' for r in orders)
for name in ('payments','invoices','gateway_payments','reservations'):
    table=rows(name)
    assert len(table)==10000 and dict(table)==dict.fromkeys(ids.values(),'1' if name=='reservations' else '2499'),name
assert rows('stock')==[['0','0']]
events={}
for i,at,message in rows('events'):
    events.setdefault(i,[]).append((float(at),message))
assert all([m for t,m in events[i]]==['Order accepted','1 reserved','Simulated payment approved','Invoice recorded'] for i in ids.values())
samples=[]
for line in (root/'resources.txt').read_text().splitlines():
    if line.isdigit():
        samples.append({'time':int(line),'cpu':0,'mib':0,'count':0})
    elif line.startswith('pulse75repeat'):
        _,cpu,mem,*_=line.split()
        x=samples[-1]
        x['cpu']+=float(cpu[:-1])
        x['mib']+=float(mem[:-3])*{'MiB':1,'KiB':1/1024,'GiB':1024}[mem[-3:]]
        x['count']+=1
ack=max(r[3] for r in primary)-start
finish=max(float(r[6]) for r in orders)
duration=finish-start
samples=[x for x in samples if x['count']==6 and start<=x['time']<=finish]
def write(name,headers,data):
    with (root/name).open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(headers)
        w.writerows(data)
write('resources.csv',['seconds','CPU percent','MiB'],[(round(s['time']-start,2),round(s['cpu'],2),round(s['mib'],2)) for s in samples])
write('progress.csv',['seconds','inventory','payment','invoice','complete'],[[r['elapsed']]+[r['counts'].get(k,0) for k in ['inventory','payment','invoice','complete']] for r in log if isinstance(r,dict) and 'counts' in r])
result=dict(orders=len(orders),matched_repeats=len(repeats),http_errors=sum(len(r[-1]) for r in requests),ack_seconds=ack,accepted_per_second=10000/ack,wall_seconds=duration,completed_per_second=10000/duration,
    http_ms=percentiles([(r[3]-r[2])*1000 for r in primary]),
    order_seconds=percentiles([float(r[6])-float(r[5]) for r in orders]),
    first_completion_seconds=min(float(r[6]) for r in orders)-start,
    stage_seconds={name:percentiles([e[j+1][0]-e[j][0] for e in events.values()]) for j,name in enumerate(['inventory','payment','invoice'])},
    peak_cpu_pct=max(s['cpu'] for s in samples),peak_mib=max(s['mib'] for s in samples),samples=len(samples),integrity='PASS')
print(json.dumps(result,indent=2))
(root/'summary.json').write_text(json.dumps(result,indent=2))
