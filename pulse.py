import os
import json, sqlite3, threading, time, traceback
from contextlib import contextmanager
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'pulse.db'
PORT = 8765
CAPACITY=int(os.getenv('PULSE_INITIAL_STOCK','100'))
DISTRIBUTED = False

connections=threading.local()

def persistent_connection():
    # Only long-running RabbitMQ threads opt in. Never share handles across threads.
    db=sqlite3.connect(DB,timeout=15)
    db.row_factory=sqlite3.Row
    connections.db=db

@contextmanager
def transaction(write=True):
    cached=getattr(connections,"db",None)
    db = cached or sqlite3.connect(DB, timeout=15)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield db.execute
    finally:
        if cached is None:
            db.close()

CATALOG = {
    'ink': ['Studio · Ink',2499],
    'clay': ['Studio · Clay',2499],
    'mist': ['Studio · Mist',2499],
    'moss': ['Studio Plus · Moss',3499],
    'sand': ['Studio Plus · Sand',3499],
    'plum': ['Studio Plus · Plum',3499],
}

def migrate(q,table,columns):
    existing={r['name'] for r in q('pragma table_info('+table+')')}
    for name,spec in columns.items():
        if name not in existing:
            q(f'alter table {table} add column {name} {spec}')

def init():
    with transaction() as q:
        for schema in [
            'drills(id integer primary key,target text,fault text,seconds integer,hit real,stopped real,ended real,dedup integer default 0)',
            'outbox(seq integer primary key, id integer unique, sent integer default 0)',
            'stock(id integer primary key, available integer check(available>=0))',
            'orders(id integer primary key, token text unique, mode text, stage text, failures integer, due real)',
            'payments(id integer primary key, amount integer)',
            'invoices(id integer primary key, amount integer)',
            'events(seq integer primary key, id integer, message text, at real)']:
            q('create table if not exists '+schema)
        q('create index if not exists unsent on outbox(seq) where sent=0')
        migrate(q,'orders',dict(parent="text",items="""text default '{"ink": 1}'""",units='integer default 1',amount='integer default 2499'))
        q('insert or ignore into stock values(1,?)',(CAPACITY,))

def move(q, i, stage, message, failures=0, delay=0.55):
    now = time.time()
    q('update orders set stage=?, failures=?, due=? where id=?',
      (stage, failures, now+delay, i))
    seq = q('insert into events values(null,?,?,?)', (i,message,now)).lastrowid
    if DISTRIBUTED and stage in ('inventory','payment','release','invoice'):
        if telemetry:
            span=telemetry.trace.get_current_span()
            span.set_attribute('pulse.order.id',str(i))
            parent=telemetry.carrier().get('traceparent')
            if parent:
                q('update orders set parent=? where id=?',(parent,i))
        q('insert into outbox(seq,id) values(?,?)',(seq,i))

telemetry=None

def submit(token, mode, cart=None, drill=None):
    if telemetry:
        with telemetry.tracer.start_as_current_span('order submit',kind=telemetry.trace.SpanKind.SERVER):
            return create_order(token,mode,cart,drill)
    return create_order(token,mode,cart,drill)

def create_order(token, mode, cart=None, drill=None):
    if cart is None:
        cart={'ink':1}
    if (not isinstance(cart,dict) or not cart or
        any(k not in CATALOG or type(v)!=int or not 1<=v<=10 for k,v in cart.items())):
        raise ValueError('Invalid basket')
    items=json.dumps(cart,sort_keys=True)
    amount=sum(CATALOG[k][1]*v for k,v in cart.items())
    if mode not in ('normal','decline','outage') or not isinstance(token,str) or not 1<=len(token)<=100:
        raise ValueError('Invalid order')
    with transaction() as q:
        old = q('select * from orders where token=?',(token,)).fetchone()
        if old:
            if old['items']!=items:
                raise ValueError('Order key already used')
            if old['mode'] != mode and (old['mode'],mode) != ('recovered','outage'):
                raise ValueError('Order key already used')
            return old['id']
        if drill is not None:
            target,fault,seconds=drill
            if target not in ('inventory','payment','invoice') or fault not in ('delay','requeue','duplicate') or type(seconds)!=int or seconds not in (3,5,10,15):
                raise ValueError('Invalid drill')
            if q("select 1 from drills join orders using(id) where stage not in ('complete','sold out','declined') and stopped is null").fetchone():
                raise ValueError('Finish or stop the current drill first')
            if q('select available from stock').fetchone()[0]<1:
                raise ValueError('No stock for a test order')
        i = q('insert into orders(token,mode,items,units,amount) values(?,?,?,?,?)',(token,mode,items,sum(cart.values()),amount)).lastrowid
        if drill is not None:
            q('insert into drills(id,target,fault,seconds) values(?,?,?,?)',(i,target,fault,seconds))
        move(q,i,'inventory','Order accepted')
        return i

def step():
    with transaction() as q:
        row = q("""select * from orders where stage in ('inventory','payment','invoice')
                   and due<=? order by due,id limit 1""",(time.time(),)).fetchone()
        if not row:
            return False
        i, stage, mode = row['id'], row['stage'], row['mode']
        if stage == 'inventory':
            if q('update stock set available=available-1 where available>0').rowcount:
                move(q,i,'payment','One unit reserved')
            else:
                move(q,i,'sold out','No stock • payment skipped')
        elif stage == 'payment':
            if mode == 'decline':
                q('update stock set available=available+1')
                move(q,i,'declined','Payment declined • stock released')
            else:
                q('insert into payments values(?,2499)',(i,))
                move(q,i,'invoice','Simulated payment approved')
        elif mode == 'outage':
            n = row['failures']+1
            if n < 3:
                move(q,i,'invoice',f'Invoice failed • retry in {2**n}s',n,2**n)
            else:
                move(q,i,'blocked','Invoice failed 3 times • awaiting replay',n)
        else:
            q('insert into invoices values(?,2499)',(i,))
            move(q,i,'complete','Invoice recorded')
        return True

def replay(i):
    if telemetry:
        with transaction(False) as q:
            row=q('select parent from orders where id=?',(i,)).fetchone()
        ctx=telemetry.propagate.extract({'traceparent':row[0]} if row and row[0] else {})
        with telemetry.tracer.start_as_current_span('invoice replay',context=ctx):
            return restore(i)
    return restore(i)

def restore(i):
    with transaction() as q:
        if not q("update orders set mode='recovered' where id=? and stage='blocked'",(i,)).rowcount:
            raise ValueError('Only blocked invoices can be replayed')
        move(q,i,'invoice','Invoice service restored • replay queued')

queues=(0,None)

def overview():
    sampled,stats=queues
    now=int(time.time())
    with transaction(False) as q:
        rows=[dict(r) for r in q("""
          select id,substr(parent,4,32) trace_id,stage,units,amount,started,latest,attempts from orders join
          (select id,min(at) started,max(at) latest,
           sum(message like 'Invoice failed • retry%') attempts from events group by id)
          using(id) order by id desc""")]
        return dict(now=now,queues=stats if time.monotonic()-sampled<4 else None,
            stock=q('select available from stock').fetchone()[0],
            revenue=q('select coalesce(sum(amount),0) from payments').fetchone()[0],
            pending=q('select count(*) from outbox where sent=0').fetchone()[0],
            drills=[dict(r) for r in q("select drills.*,stage from drills join orders using(id) order by id desc limit 8")],
            orders=rows,
            traffic=[list(r) for r in q('select cast(at as integer),count(*) from events where at>=? group by 1',(now-3599,))],
            events=[dict(r) for r in q('select * from events order by seq desc limit 60')])

def state():
    with transaction(False) as q:
        return dict(distributed=DISTRIBUTED,stock=q('select available from stock').fetchone()[0],
            paid=q('select count(*) from payments').fetchone()[0],
            orders=[dict(r) for r in q('select id,stage from orders order by id desc')],
            events=[dict(r) for r in q('select * from events order by seq desc limit 80')])

def worker():
    while True:
        try:
            if not step():
                time.sleep(.15)
        except Exception:
            traceback.print_exc()
            time.sleep(1)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def reply(self,data,code=200):
        html = isinstance(data,bytes)
        body = data if html else json.dumps(data).encode()
        self.send_response(code)
        self.send_header('Content-Type',('text/html' if html else 'application/json')+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == '/':
            self.reply((ROOT/('ops.html' if DISTRIBUTED else 'index.html')).read_bytes())
        elif self.path == '/shop' and DISTRIBUTED:
            self.reply((ROOT/'shop.html').read_bytes())
        elif self.path == '/catalog' and DISTRIBUTED:
            with transaction(False) as q:
                self.reply(dict(products=CATALOG,stock=q('select available from stock').fetchone()[0]))
        elif DISTRIBUTED and self.path.startswith('/hold/') and self.path[6:].isdigit() and len(self.path)<25:
            with transaction(False) as q:
                hold=bool(q('select 1 from drills where id=? and stopped is null',(int(self.path[6:]),)).fetchone())
            self.reply(dict(hold=hold))
        elif self.path == '/ops' and DISTRIBUTED:
            self.reply(overview())
        elif DISTRIBUTED and self.path.startswith('/trace/') and self.path[7:].isdigit() and len(self.path)<26:
            with transaction(False) as q:
                self.reply([dict(r) for r in q('select message,at from events where id=? order by seq',(int(self.path[7:]),))])
        elif self.path == '/state':
            self.reply(state())
        else:
            self.send_error(404)

    def do_POST(self):
        if self.headers.get('Origin') != f'http://127.0.0.1:{PORT}' or self.headers.get('Content-Type') != 'application/json':
            return self.send_error(403)
        try:
            size = int(self.headers.get('Content-Length',0))
            if not 0<size<=1024:
                raise ValueError('Invalid size')
            data = json.loads(self.rfile.read(size))
            if self.path == '/drill' and DISTRIBUTED:
                drill=(data['target'],data['fault'],data['seconds'])
                self.reply(dict(id=submit(data['token'],'normal',drill=drill)),202)
            elif self.path == '/stop' and DISTRIBUTED:
                with transaction() as q:
                    q('update drills set stopped=? where id=? and stopped is null and ended is null',(time.time(),int(data['id'])))
                self.reply(dict(ok=True))
            elif self.path == '/checkout' and DISTRIBUTED:
                if not data['cart']:
                    raise ValueError('Empty basket')
                self.reply(dict(id=submit(data['token'],data['mode'],data['cart'])),202)
            elif self.path == '/history' and DISTRIBUTED:
                tokens=data['tokens']
                if not isinstance(tokens,list) or not all(isinstance(t,str) for t in tokens):
                    raise ValueError('Invalid history')
                with transaction(False) as q:
                    rows=[]
                    for token in tokens[:20]:
                        r=q('select id,items,amount,stage from orders where token=?',(token,)).fetchone()
                        if r:
                            events=[dict(e) for e in q('select message,at from events where id=? order by seq',(r['id'],))]
                            rows.append(dict(r,events=events))
                self.reply(rows)
            elif self.path == '/orders':
                self.reply(dict(id=submit(data['token'],data['mode'])),202)
            elif self.path == '/replay':
                replay(int(data['id']))
                self.reply(dict(ok=True))
            else:
                self.send_error(404)
        except (ValueError,TypeError,KeyError,OverflowError) as e:
            self.reply(dict(error=str(e)),400)

if __name__ == '__main__':
    init()
    with ThreadingHTTPServer(('127.0.0.1',PORT), Handler) as server:
        threading.Thread(target=worker,daemon=True).start()
        print(f'PULSE http://127.0.0.1:{PORT}',flush=True)
        server.serve_forever()
