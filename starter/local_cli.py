"""Manual queue and verified staging. No Unreal mutations or network calls."""
import argparse, json, uuid, zipfile, stat, tempfile, os
from pathlib import Path
from protocol import canonical, sha, validate_spec, validate_job, OUTPUTS
MAX_BYTES=64*1024*1024

def prepare(spec_path, queue):
    spec=validate_spec(json.loads(Path(spec_path).read_text(encoding='utf-8')))
    job={'version':1,'job_id':uuid.uuid4().hex,'spec':spec}
    dest=Path(queue)/job['job_id']; dest.mkdir(parents=True,exist_ok=False)
    (dest/'job.json').write_bytes(canonical(job)); return dest/'job.json'

def verify(archive, job_path, stage):
    job=validate_job(json.loads(Path(job_path).read_text(encoding='utf-8')))
    expected=OUTPUTS[job['spec']['recipe']]; archive=Path(archive)
    if archive.stat().st_size>MAX_BYTES: raise ValueError('archive too large')
    with zipfile.ZipFile(archive) as z:
        infos=z.infolist(); names=[i.filename for i in infos]
        if len(names)!=len(set(names)) or set(names)!=expected|{'manifest.json'}: raise ValueError('unexpected archive members')
        if sum(i.file_size for i in infos)>MAX_BYTES: raise ValueError('expanded archive too large')
        for i in infos:
            if i.is_dir() or stat.S_ISLNK(i.external_attr>>16) or i.flag_bits & 1: raise ValueError('unsafe archive entry')
        if z.getinfo('manifest.json').file_size>65536: raise ValueError('manifest too large')
        m=json.loads(z.read('manifest.json'))
        if not isinstance(m,dict) or m.get('version')!=1 or m.get('job_id')!=job['job_id'] or m.get('job_sha256')!=sha(canonical(job)): raise ValueError('manifest identity mismatch')
        if m.get('backend')!=job['spec']['backend']: raise ValueError('backend mismatch')
        hashes=m.get('files');
        if not isinstance(hashes,dict) or set(hashes)!=expected: raise ValueError('manifest file mismatch')
        payload={name:z.read(name) for name in expected}
        if any(sha(data)!=hashes[name] for name,data in payload.items()): raise ValueError('hash mismatch')
        # Cheap magic checks; production must fully decode and validate geometry/images.
        for name,data in payload.items():
            if name.endswith('.png') and not data.startswith(b'\x89PNG\r\n\x1a\n'): raise ValueError('invalid PNG signature')
            if name.endswith('.obj') and not data.startswith(b'# UCCB'): raise ValueError('unexpected OBJ header')
        root=Path(stage); root.mkdir(parents=True,exist_ok=True); dest=root/job['job_id']
        # Exclusive directory creation; incomplete writes never receive VERIFIED marker.
        dest.mkdir(exist_ok=False)
        for name,data in payload.items(): (dest/name).write_bytes(data)
        (dest/'manifest.json').write_bytes(canonical(m))
        (dest/'VERIFIED').write_text('Integrity checks passed; human asset review still required.\n',encoding='utf-8')
        return dest

def main():
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('prepare'); a.add_argument('spec'); a.add_argument('--queue',required=True)
    a=sub.add_parser('verify'); a.add_argument('archive'); a.add_argument('--job',required=True); a.add_argument('--stage',required=True)
    args=p.parse_args()
    try: print(prepare(args.spec,args.queue) if args.cmd=='prepare' else verify(args.archive,args.job,args.stage))
    except (ValueError,OSError,zipfile.BadZipFile,KeyError,TypeError) as e: p.exit(1,f'ERROR: {e}\n')
if __name__=='__main__': main()
