import json, time, sqlite3, urllib.request as http
from concurrent.futures import ThreadPoolExecutor
db=sqlite3.connect('/data/service.db', timeout=15)
base='http://127.0.0.1:8767'
initial=json.load(http.urlopen(base+'/ops'))
assert initial['stock']==10000 and not initial['orders'] and all(x['consumers']==1 for x in initial['queues'].values())
start=time.time()
def send(i):
    token=f'bench-{i:05d}'
    body=json.dumps(dict(token=token,mode='normal',cart={'ink':1})).encode()
    request=http.Request(base+'/checkout',body,{'Content-Type':'application/json','Origin':base})
    errors=[]
    begin=time.time()
    for _ in range(4):
        try:
            with http.urlopen(request,timeout=25) as r:
                assert r.status==202
                return [token,json.load(r)['id'],begin,time.time(),errors]
        except Exception as e:
            errors.append(str(e))
            time.sleep(.2)
    return [token,None,begin,time.time(),errors]
def report():
    counts=dict(db.execute('select stage,count(*) from orders group by stage'))
    print(json.dumps(dict(elapsed=round(time.time()-start,3),counts=counts)),flush=True)
    return counts.get('complete',0)
print(json.dumps(dict(start=start)),flush=True)
with ThreadPoolExecutor(6) as pool:
    for i,result in enumerate(pool.map(send,range(1,10001)),1):
        print(json.dumps(result))
        if i%500==0: report()
    for result in pool.map(send,range(1,101)):
        print(json.dumps(result))
while report()<10000:
    if time.time()-start>1800: raise TimeoutError
    time.sleep(5)
