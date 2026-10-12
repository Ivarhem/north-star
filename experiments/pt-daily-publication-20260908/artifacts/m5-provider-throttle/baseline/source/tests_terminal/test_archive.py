import hashlib
import sqlite3
import tracemalloc
import unittest
from contextlib import closing
from pathlib import Path
from terminal import archive, service
from terminal.migration import register
from tests_terminal.support import temporary
from tests_terminal.fixtures import NOW
from unittest.mock import patch
from fastapi.testclient import TestClient
from terminal.auth import Auth
from terminal.web import create_app


class Archive(unittest.TestCase):
    def setUp(self):
        self.tmp=temporary();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.r=self.root/'read.db';self.a=self.root/'analysis.db'
        service.initialize(self.a,self.r)
        self.source=self.root/'backup.db'
        with closing(sqlite3.connect(self.source)) as db,db:
            db.execute('CREATE TABLE paper_trades(id INTEGER PRIMARY KEY,symbol TEXT,price REAL,opaque BLOB)')
            db.executemany('INSERT INTO paper_trades VALUES(?,?,?,zeroblob(2048))',((i,'합성'*400,1.25) for i in range(12000)))
            db.execute('CREATE TABLE opaque_corrections(original INTEGER,revision BLOB)')
            db.execute("INSERT INTO opaque_corrections VALUES(1,x'00ff')")
            db.execute('CREATE TABLE positions(symbol TEXT PRIMARY KEY,quantity REAL) WITHOUT ROWID')
            db.executemany('INSERT INTO positions VALUES(?,?)',((str(i),i) for i in range(12)))
        self.source.chmod(0o444)
        tracemalloc.start()
        self.receipt=register(self.source,self.r,kind='main',snapshot_at=NOW)
        self.registration_peak=tracemalloc.get_traced_memory()[1];tracemalloc.stop()

    def test_large_shape_bounded_registration_and_keyset_pages(self):
        self.assertGreater(self.source.stat().st_size,20_000_000)
        self.assertLess(self.registration_peak,4_000_000)
        self.assertLess(self.a.stat().st_size,200_000)
        tracemalloc.start()
        first=archive.page(self.r,self.receipt['id'],'paper_trades',limit=100)
        second=archive.page(self.r,self.receipt['id'],'paper_trades',cursor=first['next_cursor'],limit=100)
        peak=tracemalloc.get_traced_memory()[1];tracemalloc.stop()
        self.assertLess(peak,2_000_000)
        self.assertEqual([r['id'] for r in first['rows']],list(range(100)))
        self.assertEqual([r['id'] for r in second['rows']],list(range(100,200)))
        self.assertEqual(second,archive.page(self.r,self.receipt['id'],'paper_trades',cursor=first['next_cursor'],limit=100))
        self.assertEqual(len(first['rows'][0]['symbol']),512)
        self.assertNotIn('opaque',first['rows'][0])
        for limit in (0,101,True):
            with self.assertRaises(ValueError):archive.page(self.r,self.receipt['id'],'paper_trades',limit=limit)
        with self.assertRaises(ValueError):archive.page(self.r,self.receipt['id'],'opaque_corrections')

    def test_cancel_timeout_retry_identity_and_separate_databases(self):
        key=self.receipt['id']
        for kwargs in ({'cancelled':lambda:True},{'timeout':0}):
            with self.assertRaisesRegex(ValueError,'cancelled'):archive.page(self.r,key,'paper_trades',**kwargs)
        first=archive.page(self.r,key,'paper_trades',limit=1)
        other=register(self.source,self.r,kind='evidence',snapshot_at=NOW)
        self.assertNotEqual(key,other['id']);self.assertFalse(other['cross_database_atomic'])
        with self.assertRaisesRegex(ValueError,'cursor'):archive.page(self.r,other['id'],'paper_trades',cursor=first['next_cursor'])
        self.source.chmod(0o644)
        with closing(sqlite3.connect(self.source)) as db,db:db.execute('UPDATE paper_trades SET price=2 WHERE id=0')
        self.source.chmod(0o444)
        with self.assertRaisesRegex(ValueError,'identity_changed'):archive.page(self.r,key,'paper_trades')

    def test_primary_key_cursor_and_no_source_writes(self):
        before=hashlib.sha256(self.source.read_bytes()).hexdigest()
        key=self.receipt['id'];rows=[];cursor=None
        while True:
            p=archive.page(self.r,key,'positions',cursor=cursor,limit=3)
            rows.extend(r['symbol'] for r in p['rows']);cursor=p['next_cursor']
            if not cursor:break
        self.assertEqual(rows,sorted(str(i) for i in range(12)))
        self.assertEqual(before,hashlib.sha256(self.source.read_bytes()).hexdigest())
        self.assertFalse(Path(str(self.source)+'-wal').exists())
        self.assertNotIn('path',archive.catalog(self.r)['archives'][0])

    def test_authenticated_http_pages_never_write_collect_or_spawn(self):
        auth=Auth('synthetic-secret-long-enough-123456789',users={'reader':{'active':True,'roles':['viewer']}})
        app=create_app(self.r,auth=auth,secure_cookie=False)
        endpoint='/api/history/'+self.receipt['id']+'/paper_trades'
        with TestClient(app) as client:
            self.assertEqual(client.get(endpoint).status_code,401)
            client.cookies.set('pt_session',auth.token({'username':'reader','roles':['viewer'],'source':'local'}))
            before=self.r.read_bytes()
            with patch('subprocess.Popen',side_effect=AssertionError('GET spawn')),patch('urllib.request.urlopen',side_effect=AssertionError('GET network')):
                first=client.get(endpoint+'?limit=2');self.assertEqual(first.status_code,200)
                second=client.get(endpoint,params={'limit':2,'cursor':first.json()['next_cursor']})
                self.assertEqual(second.json()['rows'][0]['id'],2)
                self.assertEqual(client.get(endpoint+'?limit=101').status_code,409)
                self.assertEqual(client.get(endpoint.replace('paper_trades','opaque_corrections')).status_code,409)
                overview=client.get('/api/performance').json()
                self.assertNotIn('history',overview);self.assertNotIn('rows',overview['archives'][0])
            self.assertEqual(self.r.read_bytes(),before)

if __name__=='__main__':unittest.main()
