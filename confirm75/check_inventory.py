"""Execute with Python in the optimized worker image. Uses a temporary DB."""
import services as s
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as tmp:
    s.p.DB=Path(tmp)/'check.db'
    s.p.CAPACITY=3
    with s.p.transaction() as q:
        q('create table reserved(id integer primary key, units integer)')
        q('insert into reserved values(1,2)')
    s.init_worker('inventory')
    s.p.persistent_connection()
    def call(seq,i,qty,stage='inventory'):
        return s.process('inventory',dict(seq=seq,id=i,units=qty,stage=stage))
    assert call(1,2,2)==('sold out',False)
    assert call(2,1,2,'release')==('released',False)
    assert call(2,1,2,'release')==('released',True)
    assert call(3,3,3)==('reserved',False)
    assert call(3,3,3)==('reserved',True)
    s.init_worker('inventory')
    assert call(4,4,1)==('sold out',False)
    with s.p.transaction(False) as q:
        assert q('select units from usage').fetchone()[0]==3
    print('PASS: migration, reservation, rollback on decline via release, duplicates and restart')
