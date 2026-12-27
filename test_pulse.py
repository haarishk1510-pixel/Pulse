import unittest, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
import pulse as p

class Orders(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db=patch.object(p,'DB',Path(tmp.name)/'test.db')
        db.start()
        self.addCleanup(db.stop)
        p.init()

    def drain(self):
        for _ in range(12):
            with p.transaction() as q:
                q('update orders set due=0')
            if not p.step():
                return
        self.fail('Queue failed to drain')

    def test_replay(self):
        i=p.submit('a','outage')
        self.drain()
        self.assertEqual(p.state()['orders'][0]['stage'],'blocked')
        p.replay(i)
        with self.assertRaises(ValueError):
            p.replay(i)
        self.drain()
        self.assertEqual(p.state()['paid'],1)
        self.assertEqual(p.state()['stock'],99)
        self.assertEqual(p.state()['orders'][0]['stage'],'complete')

    def test_decline(self):
        p.submit('a','decline')
        self.drain()
        self.assertEqual((p.state()['stock'],p.state()['paid']),(100,0))

    def test_contention(self):
        with p.transaction() as q:
            q('update stock set available=1')
        with ThreadPoolExecutor(6) as pool:
            ids=list(pool.map(lambda t:p.submit(t,'normal'),['a']*5+['b']))
        self.assertEqual(len(set(ids)),2)
        p.init()
        self.drain()
        self.assertEqual((p.state()['stock'],p.state()['paid']),(0,1))
        self.assertEqual(sorted(o['stage'] for o in p.state()['orders']),['complete','sold out'])

    def test_cart(self):
        with patch.object(p,'DISTRIBUTED',True):
            i=p.submit('cart','normal',{'ink':2,'sand':1})
            self.assertEqual(i,p.submit('cart','normal',{'sand':1,'ink':2}))
            with self.assertRaises(ValueError):
                p.submit('cart','normal',{'ink':1})
            with p.transaction(False) as q:
                self.assertEqual(tuple(q('select units,amount from orders join outbox using(id)').fetchone()),(3,8497))

    def test_invalid_cart(self):
        for cart in [{},{'ink':True},{'ink':-1},{'ink':11},{'other':1}]:
            with self.assertRaises(ValueError):
                p.submit('bad','normal',cart)
