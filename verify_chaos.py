"""Run only on an idle Phase 6 lab. Uses four units of simulated inventory."""
import time, uuid
from drill import api, wait

def test_drills():
    before=api()
    assert before['stock']>=4
    for target,fault in [('payment','requeue'),('inventory','duplicate'),('invoice','delay')]:
        body=dict(target=target,fault=fault,seconds=3,token=uuid.uuid4().hex)
        i=api('/drill',**body)['id']
        assert api('/drill',**body)['id']==i
        wait(i,'complete')
        d=api('/ops')['drills'][0]
        assert d['id']==i and d['hit'] and d['ended']
        assert d['dedup']==int(fault!='delay')
        if fault!='duplicate':
            assert d['ended']-d['hit']>=2.9
    wait(api('/orders',mode='normal',token=uuid.uuid4().hex)['id'],'complete')
    after=api()
    assert after['stock']==before['stock']-4
    assert after['paid']==before['paid']+4
    assert len(after['orders'])==len(before['orders'])+4

if __name__=='__main__':
    test_drills()
