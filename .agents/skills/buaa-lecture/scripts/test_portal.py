import json
import io
import tempfile
import threading
from pathlib import Path
from http.client import HTTPConnection
import unittest
import zipfile
from portal import server,read,finish,validate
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
