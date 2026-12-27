import json
import io
import tempfile
import threading
from pathlib import Path
from http.client import HTTPConnection
import unittest
import zipfile
from concurrent.futures import ThreadPoolExecutor
import os
from wake import wake
from portal import take,save,server,read,finish,validate
from slides import pptx_text

URL='https://classroom.msa.buaa.edu.cn/livingroom?tenant_code=21&course_id=11&sub_id=22'
class TestPortal(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root=Path(td.name)
        self.http=server(self.root,0)
        threading.Thread(target=self.http.serve_forever,daemon=True).start()
        self.addCleanup(self.http.server_close)
        self.addCleanup(self.http.shutdown)
    def req(self,path='/api/jobs',data=None,**headers):
        conn=HTTPConnection(self.http.host,timeout=4)
        h={'Origin':'http://'+self.http.host,'X-Lesson':URL,'Content-Type':'application/octet-stream'}
        h.update(headers)
        conn.request('GET' if data is None else 'POST',path,data,h)
        r=conn.getresponse()
        return r.status,r.read()
    def test_input(self):
        for k,v,code in [('Host','bad',403),('Origin','https://example.org',403),('X-Lesson',URL+'&sub_id=99',400),('X-Lesson','https://example.org',400),('X-Format','pptx',400)]:
            self.assertEqual(self.req(data=b'abc',**{k:v})[0],code)
        self.assertEqual(self.req('/../job.json')[0],404)
        self.assertEqual(self.req(data=b'%PDF-1.5',**{'X-Format':'pdf'})[0],201)
        self.assertEqual(self.req(data=b'bad',**{'X-Format':'ppt'})[0],400)
    def test_flow(self):
        st,raw=self.req(data=b'',**{'X-Lesson':URL+'&note_play=500&unwanted=ignore'})
        self.assertEqual(st,201)
        j=json.loads(raw)
        self.assertEqual(j['url'],URL)
        p=self.root/j['id']
        source=p/'review.json'
        d=dict(version=2,url=URL+'5',duration=3800,clips=1,title='测试',lead='演示',note='练习',intro='例',cards=[dict(title='知识点',ref='a',summary='说明')],evidence=[dict(id='a',kind='asr',basis='课堂例题',t=3700)])
        source.write_text(json.dumps(d))
        with self.assertRaises(ValueError): finish(p,source)
        d['url']=URL
        source.write_text(json.dumps(d))
        route=finish(p,source)
        self.assertIn(b'note_play=3700',self.req(route)[1])
        self.assertEqual(read(p)['state'],'done')
        self.assertEqual(self.req(route+'/job.json')[0],404)
        with self.assertRaises(ValueError): finish(p,source)
    def test_per_clip_maps_and_public_files(self):
        from mapbook import read_book
        from test_mindmap import lesson
        p=self.root/json.loads(self.req(data=b"")[1])["id"]
        source=p/"review.json"
        first=lesson()
        del first["url"]
        first["intro"]="分段测试"
        first["duration"]=125
        second=dict(first,duration=120,title="第二段")
        record=dict(version=2,url=URL,title="模拟课",clips=2,parts=[first,second])
        source.write_text(json.dumps(record))
        with self.assertRaises(ValueError):
            finish(p,source)
        self.assertFalse(list(p.glob("index*")))
        second["duration"]=180
        source.write_text(json.dumps(record))
        route=finish(p,source)
        self.assertEqual(self.req(route)[0],302)
        self.assertEqual(read(p)["count"],6)
        def page(name):
            status,body=self.req(route+"/"+name)
            self.assertEqual(status,200)
            self.assertNotIn(b"work-only",body)
            return body
        self.assertIn(b"index-02.html",page("index.html"))
        self.assertEqual(len(read_book(io.BytesIO(page("index.xmind")))),3)
        for number in ("01","02"):
            self.assertNotIn(b"note_play=",page("index-"+number+".html"))
            self.assertEqual(len(read_book(io.BytesIO(page("index-"+number+".xmind")))),1)
        for name in ["index-00.xmind","index-03.html","index-1.xmind","review.json","job.json","slides.pdf","../index.xmind"]:
            self.assertEqual(self.req(route+"/"+name)[0],404)

    def test_native_download_inside_single_page(self):
        from test_mindmap import lesson
        p=self.root/json.loads(self.req(data=b"")[1])["id"]
        source=p/"review.json"
        record=dict(lesson(),version=2,url=URL,duration=125,clips=1,intro="课堂模拟")
        source.write_text(json.dumps(record))
        route=finish(p,source)
        html=self.req(route)[1]
        self.assertIn(b"data:application/octet-stream;base64,",html)
        self.assertTrue((p/"index.xmind").exists())
        self.assertNotIn(b"work-only",html)

    def test_web_event(self):
        calls=[]
        def send(thread,job):
            calls.append(job)
            return '已通知'
        marker=self.root/'.submitted'
        self.req()
        self.req(data=b'invalid')
        self.assertFalse(marker.exists())
        first=json.loads(self.req(data=b'')[1])
        self.assertTrue(marker.exists())
        before=marker.stat().st_mtime_ns
        self.req()
        self.req('/task/'+first['id'])
        self.assertEqual(marker.stat().st_mtime_ns,before)
        with ThreadPoolExecutor(5) as pool:
            list(pool.map(lambda _:wake(self.root,'test',send),range(5)))
        self.assertEqual(calls,[first['id']])
        second=json.loads(self.req(data=b'')[1])
        self.assertIsNone(take(self.root,True,second['id']))
        self.assertEqual(take(self.root,True,first['id'])['id'],first['id'])
        wake(self.root,'test',send)
        self.assertEqual(len(calls),1)
        save(self.root/first['id']/'job.json',dict(first,state='done'))
        wake(self.root,'test',send)
        self.assertEqual(calls,[first['id'],second['id']])
    def test_dispatch(self):
        self.assertIsNone(take(self.root,True))
        self.assertFalse(json.loads(self.req()[1])['automatic'])
        first,second=[json.loads(self.req(data=b'')[1]) for _ in range(2)]
        with ThreadPoolExecutor(6) as pool:
            results=list(pool.map(lambda _: take(self.root,True),range(6)))
        self.assertEqual([x['id'] for x in results if x],[first['id']])
        path=self.root/first['id']
        route='/api/retry/'+first['id']
        self.assertEqual(self.req(route,b'')[0],400)
        save(path/'job.json',dict(first,state='login'))
        self.assertEqual(self.req(route,b'',Origin='https://example.org')[0],403)
        self.assertEqual(self.req(route,b'')[0],200)
        self.assertEqual(take(self.root,True)['attempt'],2)
        os.utime(path/'job.json',(1,1))
        self.assertEqual(take(self.root,True)['id'],second['id'])
        self.assertEqual(read(path)['state'],'failed')

    def test_deck(self):
        data=io.BytesIO()
        with zipfile.ZipFile(data,'w') as z:
            z.writestr('ppt/presentation.xml','<r xmlns:a="urn:id"><sldIdLst><sldId a:id="z"/><sldId a:id="y"/></sldIdLst></r>')
            z.writestr('ppt/_rels/presentation.xml.rels','<r><i Id="z" Type="a/slide" Target="slides/slide2.xml"/><i Id="y" Type="a/slide" Target="slides/slide1.xml"/></r>')
            for n in (1,2):
                z.writestr(f'ppt/slides/slide{n}.xml',f'<s><p><t>测试{n}</t></p></s>')
        st,raw=self.req(data=data.getvalue(),**{'X-Format':'pptx'})
        self.assertEqual(st,201)
        p=self.root/json.loads(raw)['id']/'slides.pptx'
        self.assertEqual(list(pptx_text(p)),['测试2','测试1'])
        self.assertEqual(self.req('/'+p.parent.name+'/slides.pptx')[0],404)
if __name__=='__main__': unittest.main()
