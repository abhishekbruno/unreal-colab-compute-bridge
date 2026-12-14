import json, sys, tempfile, unittest, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'starter'))
from protocol import validate_spec, validate_job, canonical, sha
from local_cli import prepare, verify

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        s=self.root/'spec.json'; s.write_text('{"recipe":"crate","size":1,"seed":42,"backend":"cpu"}')
        self.j=prepare(s,self.root/'queue'); self.job=json.loads(self.j.read_text())
    def tearDown(self): self.tmp.cleanup()
    def archive(self, name='crate.obj', data=b'# UCCB sample', hash_data=None, extra=None, job_id=None, job_hash=None):
        path=self.root/'r.zip'; m={'version':1,'job_id':job_id or self.job['job_id'],'job_sha256':job_hash or sha(canonical(self.job)),'backend':'cpu','files':{name:sha(data if hash_data is None else hash_data)}}
        with zipfile.ZipFile(path,'w') as z:
            z.writestr(name,data); z.writestr('manifest.json',canonical(m))
            if extra: z.writestr(extra,b'bad')
        return path
    def test_roundtrip(self):
        d=verify(self.archive(),self.j,self.root/'stage'); self.assertTrue((d/'VERIFIED').exists())
    def test_tampered(self):
        with self.assertRaises(ValueError):verify(self.archive(hash_data=b'wrong'),self.j,self.root/'stage')
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):verify(self.archive(job_id='0'*32),self.j,self.root/'stage')
    def test_wrong_job_hash(self):
        with self.assertRaises(ValueError):verify(self.archive(job_hash='0'*64),self.j,self.root/'stage')
    def test_traversal(self):
        with self.assertRaises(ValueError):verify(self.archive(extra='../bad'),self.j,self.root/'stage')
    def test_bad_spec(self):
        with self.assertRaises(ValueError):validate_spec({'recipe':'texture','size':99999,'seed':1,'backend':'cpu'})
    def test_unknown_field(self):
        with self.assertRaises(ValueError):validate_spec({**self.job['spec'],'cmd':'arbitrary'})
    def test_duplicate_stage(self):
        a=self.archive(); verify(a,self.j,self.root/'stage')
        with self.assertRaises(FileExistsError):verify(a,self.j,self.root/'stage')
    def test_worker_cpu_if_available(self):
        try: from worker import run_job
        except ImportError: self.skipTest('numpy or pillow unavailable')
        from PIL import Image
        s=self.root/'terrain.json'; s.write_text('{"recipe":"terrain","size":505,"seed":42,"backend":"cpu"}')
        j=prepare(s,self.root/'queue'); a=self.root/'terrain.zip'; run_job(json.loads(j.read_text()),a)
        d=verify(a,j,self.root/'stage')
        with Image.open(d/'heightmap.png') as im: self.assertEqual(im.size,(505,505)); self.assertGreater(im.getextrema()[1],255)
if __name__=='__main__':unittest.main()
