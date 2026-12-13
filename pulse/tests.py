"""Run with python tests.py. Tests operate on an isolated database."""
import tempfile, os, concurrent.futures, unittest
box=tempfile.TemporaryDirectory()
os.environ['PULSE_DATA']=box.name
from app import app,init,organizer,connect
def post(c,path,**body):
    return c.post('/api/'+path,json=body,headers={'X-Pulse':'1'})
class TestPulse(unittest.TestCase):
    def test_end_to_end(self):
        init()
        a,b,staff=[app.test_client() for i in range(3)]
        account=dict(name='Viewer',email='test@example.org',password=os.urandom(16).hex())
        self.assertEqual(post(a,'register',**account).status_code,200)
        self.assertEqual(post(b,'register',**account).status_code,400)
        post(a,'like',id=1)
        post(a,'logout')
        self.assertIsNone(a.get('/api/state').json['user'])
        self.assertEqual(post(a,'login',**account).status_code,200)
        self.assertEqual(a.get('/api/state').json['likes'],[1])
        self.assertEqual(post(b,'guest').status_code,200)
        self.assertEqual(b.get('/api/stats').status_code,400)
        self.assertEqual(post(b,'create').status_code,400)
        self.assertEqual(post(a,'scan',code='x').status_code,400)
        self.assertEqual(a.post('/api/like',json={'id':1}).status_code,400)
        places=[s for s in range(1,97) if s not in a.get('/api/hall/1').json['taken']]
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            codes=list(pool.map(lambda c:post(c,'hold',id=1,seats=places[:2],price=1).status_code,[a,b]))
        self.assertEqual(sorted(codes),[200,400])
        if codes[1]==200:a,b=b,a
        self.assertEqual(post(a,'checkout',id=1,seats=places[:2]).status_code,200)
        self.assertEqual(post(a,'checkout',id=1,seats=places[:2]).status_code,400)
        t,u=a.get('/api/state').json['tickets']
        self.assertEqual(t['amount'],3300)
        code=t['code']
        self.assertEqual(b.get('/api/qr/'+code).status_code,400)
        self.assertTrue(a.get('/api/qr/'+code).data.startswith(b'\x89PNG'))
        self.assertEqual(post(b,'refund',code=code).status_code,400)
        self.assertEqual(post(staff,'login',email='team@pulse.local',password=organizer()).status_code,200)
        self.assertEqual(post(staff,'scan',code=code).status_code,200)
        self.assertEqual(post(staff,'scan',code=code).status_code,400)
        self.assertEqual(post(a,'refund',code=code).status_code,400)
        self.assertEqual(post(a,'refund',code=u['code']).status_code,200)
        self.assertEqual(post(b,'hold',id=1,seats=[u['seat']]).status_code,200)
        db=connect();db.execute('update places set expiry=1 where expiry is not null');db.close()
        self.assertEqual(post(b,'checkout',id=1,seats=[u['seat']]).status_code,400)
        self.assertEqual(post(staff,'create',title='Test gig',genre='Live',venue='A',price=1000,day='2099-12-01',hour='19:00',img=1,info='Music',artists='Group').status_code,200)
        self.assertEqual(len(b.get('/api/state').json['events']),10)
if __name__=='__main__':unittest.main()

