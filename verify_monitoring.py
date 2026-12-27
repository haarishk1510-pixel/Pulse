"""Run against an idle local stack. Creates one outage order and uses one unit."""
import json, time, uuid
from urllib.request import urlopen
from urllib.parse import urlencode
from drill import api, wait

def read(port,path):
    with urlopen(f'http://127.0.0.1:{port}'+path,timeout=6) as r:
        return json.load(r)

def check(i):
    row=next(o for o in api('/ops')['orders'] if o['id']==i)
    trace=read(16686,'/api/traces/'+row['trace_id'])['data'][0]
    roles={v['serviceName'] for v in trace['processes'].values()}
    spans=trace['spans']
    print(i,row['trace_id'],roles,len(spans),flush=True)
    assert roles=={'pulse-'+s for s in ('inventory','invoice','payment','gateway')}
    names=[s['operationName'] for s in spans]
    assert names.count('invoice process')==4 and names.count('payment process')==1
    assert 'invoice replay' in names
    ids={s['spanID'] for s in spans}
    assert sum(not s['references'] for s in spans)==1
    assert all(r['spanID'] in ids for s in spans for r in s['references'])
    dashboard=read(3300,'/api/dashboards/uid/pulse')['dashboard']
    for panel in dashboard['panels']:
        expr=panel['targets'][0]['expr']
        results=read(9090,'/api/v1/query?'+urlencode({'query':expr}))['data']['result']
        print(panel['title'],len(results))
        assert results
        if expr.startswith('up{'):
            assert len(results)==4 and all(r['value'][1]=='1' for r in results)

if __name__=='__main__':
    i=api('/orders',token=uuid.uuid4().hex,mode='outage')['id']
    wait(i,'blocked')
    api('/replay',id=i)
    wait(i,'complete')
    time.sleep(7)
    check(i)
