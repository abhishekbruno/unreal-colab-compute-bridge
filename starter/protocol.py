"""Shared starter protocol; no third-party dependencies."""
import hashlib, json, re
from pathlib import Path

RECIPES = {'terrain': (505,1009), 'texture': (512,1024,2048), 'crate': (1,), 'pbr_texture': (512,1024,2048), 'heightfield_lods': (33,65)}
OUTPUTS = {'terrain': {'heightmap.png'}, 'texture': {'base_color.png','roughness.png','height.png'}, 'crate': {'crate.obj'}, 'pbr_texture': {'base_color.png','roughness.png','height.png','normal.png'}, 'heightfield_lods': {'source.obj','lod1.obj','lod2.obj','normal.png'}}

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode()

def sha(data): return hashlib.sha256(data).hexdigest()

def validate_spec(s):
    if not isinstance(s,dict) or set(s)!={'recipe','size','seed','backend'}: raise ValueError('invalid spec fields')
    if not isinstance(s['recipe'],str) or s['recipe'] not in RECIPES: raise ValueError('unknown recipe')
    if type(s['size']) is not int or s['size'] not in RECIPES[s['recipe']]: raise ValueError('size not permitted')
    if type(s['seed']) is not int or not 0 <= s['seed'] <= 2**31-1: raise ValueError('invalid seed')
    if s['backend'] not in ('cpu','cuda') or (s['recipe'] in ('crate','heightfield_lods') and s['backend']!='cpu'): raise ValueError('unsupported backend')
    return s

def validate_job(j):
    if not isinstance(j,dict) or set(j)!={'version','job_id','spec'} or type(j['version']) is not int or j['version']!=1: raise ValueError('invalid job')
    if not isinstance(j['job_id'],str) or not re.fullmatch('[a-f0-9]{32}',j['job_id']): raise ValueError('invalid ID')
    validate_spec(j['spec']); return j

