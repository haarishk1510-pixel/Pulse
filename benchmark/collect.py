"""Export read-only snapshots after the isolated run finishes."""
import subprocess, pathlib
base=pathlib.Path(__file__).resolve().parent
queries={
 'orders':('gateway','select id,token,stage,units,amount,min(at),max(at),count(*) from orders join events using(id) group by id order by id'),
 'gateway_payments':('gateway','select * from payments order by id'),
 'stock':('gateway','select available,(select count(*) from outbox) from stock'),
 'reservations':('inventory','select * from reserved order by id'),
 'payments':('payment','select * from ledger order by id'),
 'invoices':('invoice','select * from ledger order by id'),
 'events':('gateway','select id,at,message from events order by seq'),
}
for name,(role,query) in queries.items():
    cmd="""import csv,sys,sqlite3
db=sqlite3.connect('file:/data/service.db?mode=ro',uri=True)
rows=db.execute(sys.argv[1])
writer=csv.writer(sys.stdout)
writer.writerow([col[0] for col in rows.description])
writer.writerows(rows)
"""
    with (base/'results'/(name+'.csv')).open('wb') as fp:
        subprocess.run([str(base/'bench'),'exec','-T',role,'python','-c',cmd,query],stdout=fp,check=True)
