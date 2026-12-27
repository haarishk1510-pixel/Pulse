import telemetry as t
from urllib.request import urlopen
"""RabbitMQ order coordinator and independent domain workers."""
import json, sys, threading, time, traceback
from pathlib import Path
import pika
import pulse as p

QUEUES = ('inventory', 'payment', 'invoice', 'gateway')

def init_worker(role):
    with p.transaction() as q:
        q('create table if not exists results(seq integer primary key, result text)')
        if role == 'inventory':
            q('create table if not exists reserved(id integer primary key)')
            p.migrate(q,'reserved',dict(units='integer default 1'))
            q('create table if not exists usage(id integer primary key, units integer not null)')
            q('insert or replace into usage select 1, coalesce(sum(units),0) from reserved')
            q('''create trigger if not exists reserve_count after insert on reserved
                 begin update usage set units=units+new.units where id=1; end''')
            q('''create trigger if not exists release_count after delete on reserved
                 begin update usage set units=units-old.units where id=1; end''')
        else:
            q('create table if not exists ledger(id integer primary key, amount integer)')

def operate(q, role, m):
    i = m['id']
    if role == 'inventory':
        if m['stage'] == 'release':
            q('delete from reserved where id=?',(i,))
            return 'released'
        if q('select units from usage where id=1').fetchone()[0]+m.get('units',1) > p.CAPACITY:
            return 'sold out'
        q('insert into reserved values(?,?)',(i,m.get('units',1)))
        return 'reserved'
    if role == 'payment' and m['mode'] == 'decline':
        return 'decline'
    if role == 'invoice' and m['mode'] == 'outage':
        return 'failed'
    q('insert into ledger values(?,?)',(i,m.get('amount',2499)))
    return 'paid' if role == 'payment' else 'invoiced'

def process(role,m):
    # Cache the outcome in the same commit as the domain change.
    with p.transaction() as q:
        row = q('select result from results where seq=?',(m['seq'],)).fetchone()
        if row:
            return row[0],True
        result = operate(q,role,m)
        q('insert into results values(?,?)',(m['seq'],result))
        return result,False

def apply_reply(m):
    with p.transaction() as q:
        if m.get('drill'):
            i=m['id']
            now=time.time()
            if m['result']=='injected':
                q('update drills set hit=? where id=? and hit is null',(now,i))
                q('insert into events values(null,?,?,?)',(i,'Injected '+m['drill'],now))
                return
            q('update drills set ended=coalesce(ended,?) where id=?',(now,i))
            if m.get('cached'):
                q('update drills set dedup=dedup+1 where id=?',(i,))
                q('insert into events values(null,?,?,?)',(i,'Duplicate suppressed • reused committed result',now))
        row = q('select * from outbox join orders using(id) where seq=?',(m['seq'],)).fetchone()
        if not row:
            return  # stale or duplicate reply
        i, result = row['id'], m['result']
        q('delete from outbox where seq=?',(m['seq'],))
        def advance(*args):
            p.move(q,i,*args)
        if result == 'reserved':
            q('update stock set available=available-?',(row['units'],))
            advance('payment',f"{row['units']} reserved")
        elif result == 'sold out':
            advance('sold out','No stock • payment skipped')
        elif result == 'decline':
            advance('release','Payment declined • releasing stock')
        elif result == 'released':
            q('update stock set available=available+?',(row['units'],))
            advance('declined','Stock released')
        elif result == 'paid':
            q('insert into payments values(?,?)',(i,row['amount']))
            advance('invoice','Simulated payment approved')
        elif result == 'failed':
            n = row['failures'] + 1
            if n < 3:
                advance('invoice',f'Invoice failed • retry in {2**n}s',n,2**n)
            else:
                advance('blocked','Invoice failed 3 times • awaiting replay',n)
        elif result == 'invoiced':
            advance('complete','Invoice recorded')
        else:
            raise ValueError(result)

def publish(ch,queue,data):
    with t.tracer.start_as_current_span(queue+' publish',kind=t.trace.SpanKind.PRODUCER) as span:
        span.set_attribute('pulse.order.id',str(data['id']))
        ch.basic_publish('',queue,json.dumps(data),mandatory=True,
                     properties=pika.BasicProperties(delivery_mode=2,headers=t.carrier()))

def dispatch(ch):
    with p.transaction(False) as q:
        rows=q("""select id,seq,stage,mode,units,amount,parent,target,fault,seconds from orders join outbox using(id) left join drills using(id)
                  where sent=0 and due<=? order by seq limit 20""",(time.time(),)).fetchall()
    for row in rows:
        target = 'inventory' if row['stage']=='release' else row['stage']
        data=dict(row)
        parent=data.pop('parent')
        ctx=t.propagate.extract({'traceparent':parent} if parent else {})
        with t.tracer.start_as_current_span('order dispatch',context=ctx) as span:
            span.set_attribute('pulse.order.id',str(row['id']))
            if data['target']==target:
                with p.transaction(False) as q:
                    enabled=q('select 1 from drills where id=? and stopped is null',(data['id'],)).fetchone()
                if enabled:
                    data['drill']=data['fault']
                    publish(ch,'gateway',dict(id=data['id'],seq=data['seq'],result='injected',drill=data['fault']))
                    if data['fault']=='duplicate':
                        publish(ch,target,data)
            publish(ch,target,data)
    # Mark only after all confirms. On interruption the worker's sequence
    # cache handles redelivery of any already-published prefix.
    if rows:
        with p.transaction() as q:
            q('update outbox set sent=1 where seq in ('+','.join('?' for _ in rows)+')',
              tuple(row['seq'] for row in rows))
    return len(rows)

def monitor():
    # A separate connection keeps probes off the order consumer's channel.
    while True:
        conn=None
        try:
            conn=pika.BlockingConnection(pika.ConnectionParameters(
                'broker',socket_timeout=2,stack_timeout=4,blocked_connection_timeout=3))
            ch=conn.channel()
            while True:
                sample={}
                for name in QUEUES:
                    status=ch.queue_declare(name,passive=True).method
                    sample[name]=dict(ready=status.message_count,consumers=status.consumer_count)
                t.snapshot(sample)
                p.queues=(time.monotonic(),sample)
                conn.sleep(1)
        except (pika.exceptions.AMQPError,OSError):
            p.queues=(0,None)
        finally:
            if conn and conn.is_open:
                conn.close()
        time.sleep(2)

def hold(m):
    # A monotonic deadline releases the worker even if the controller disappears.
    deadline=time.monotonic()+min(m['seconds'],15)
    while time.monotonic()<deadline:
        try:
            with urlopen("http://gateway:8767/hold/"+str(m['id']),timeout=.4) as r:
                if not json.load(r)['hold']:
                    return False
        except (OSError,ValueError):
            return False
        time.sleep(.2)
    return True

def run(role):
    p.persistent_connection()
    def receive(ch,method,props,body):
        m=json.loads(body)
        with t.consume(role,props.headers,m) as span:
            if role=='gateway':
                apply_reply(m)
                result='reply'
            else:
                fault=m.get('drill')
                if fault:
                    span.set_attribute('pulse.drill',fault)
                if fault=='delay' and not method.redelivered:
                    hold(m)
                result,cached=process(role,m)
                span.set_attribute('pulse.cached',cached)
                span.set_attribute('messaging.redelivered',method.redelivered)
                if fault=='requeue' and not cached and not method.redelivered and hold(m):
                    ch.basic_nack(method.delivery_tag,requeue=True)
                    span.add_event('Requeued after commit')
                    t.messages.labels('requeued').inc()
                    return
                publish(ch,'gateway',dict(id=m['id'],seq=m['seq'],result=result,drill=fault,cached=cached))
            span.set_attribute('pulse.result',result)
            if result=='failed':
                span.set_status(t.trace.StatusCode.ERROR,'Simulated invoice outage')
            ch.basic_ack(method.delivery_tag)
            t.messages.labels('cached' if role!='gateway' and cached else result).inc()

    while True:
        conn=None
        try:
            conn=pika.BlockingConnection(pika.ConnectionParameters('broker',blocked_connection_timeout=15))
            ch=conn.channel()
            for queue in QUEUES:
                ch.queue_declare(queue,durable=True)
            ch.confirm_delivery()
            ch.basic_qos(prefetch_count=64 if role=="gateway" else 12)
            ch.basic_consume(role,receive)
            print(role,'connected')
            if role=='gateway':
                while conn.is_open:
                    sent=dispatch(ch)
                    conn.process_data_events(time_limit=0 if sent else .05)
            else:
                ch.start_consuming()
        except pika.exceptions.AMQPError as exc:
            print('Reconnecting',repr(exc))
        except Exception:
            traceback.print_exc()
        finally:
            if conn and conn.is_open:
                conn.close()
        time.sleep(2)

if __name__=='__main__':
    role=sys.argv[1]
    t.start(role)
    p.telemetry=t
    p.DB=Path('/data/service.db')
    with p.sqlite3.connect(p.DB) as db:
        db.execute('pragma journal_mode=WAL')
    db.close()
    if role=='gateway':
        p.DISTRIBUTED=True
        p.PORT=8767
        p.init()
        threading.Thread(target=monitor,daemon=True).start()
        threading.Thread(target=run,args=(role,),daemon=True).start()
        p.ThreadingHTTPServer(('0.0.0.0',p.PORT),p.Handler).serve_forever()
    else:
        init_worker(role)
        run(role)
