"""Run on an idle Phase 2 lab. Restarts the broker and consumes two units."""
import json, subprocess, time, uuid
from urllib.request import Request, urlopen

url='http://127.0.0.1:8767'
def api(path='/state', **data):
    req=Request(url+path,json.dumps(data).encode() if data else None,
                {'Origin':url,'Content-Type':'application/json'})
    with urlopen(req,timeout=5) as r:
        return json.load(r)

def compose(*args):
    subprocess.run(['docker','--context','colima-pulse','compose',*args],check=True)

def wait(i,stage):
    for _ in range(180):
        if any(o==dict(id=i,stage=stage) for o in api()['orders']):
            print(i,stage,flush=True)
            return
        time.sleep(.25)
    raise TimeoutError(api())

def order(mode):
    token=uuid.uuid4().hex
    a=api('/orders',mode=mode,token=token)
    assert api('/orders',mode=mode,token=token)==a
    return a['id']

if __name__=='__main__':
    before=api()
    assert before['distributed'] and before['stock']>=3
    try:
        compose('stop','payment')
        i=order('normal')
        wait(i,'payment')
        time.sleep(2)
        compose('exec','-T','broker','rabbitmqctl','list_queues','name','messages_ready')
        compose('restart','broker')
    finally:
        compose('start','payment')
    wait(i,'complete')
    wait(order('decline'),'declined')
    j=order('outage')
    wait(j,'blocked')
    api('/replay',id=j)
    wait(j,'complete')
    after=api()
    assert after['stock']==before['stock']-2
    assert after['paid']==before['paid']+2
    assert len(after['orders'])==len(before['orders'])+3
    print('PASS',after['stock'],after['paid'])
