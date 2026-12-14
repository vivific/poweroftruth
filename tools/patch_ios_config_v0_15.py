"""Rays iOS 7.0.1 v0.15 resource-only patch, Python 3.8+; no dependencies."""
import argparse
import hashlib
import struct
from pathlib import Path
from urllib.parse import urlsplit

SHA = 'c25276b19bafc7d3e71d2175733527f736d630c75b5df83530545f94c8995f0e'
DATA_OFFSET = 4519200
OBJECT_OFFSET = 27331456
TABLE_ENTRY = 3065800
PATH_ID = 125755
SIZE = 260
OLD_API = b'https://rays.toco.tales-ch.jp'
OLD_CDN = b'https://s3-ap-northeast-1.amazonaws.com/toco-rays'

def require(ok, msg):
    if not ok: raise ValueError(msg)

def pack(s):
    return struct.pack('<I', len(s)) + s + b'\0' * (-len(s) % 4)

def url(s):
    s = s.rstrip('/')
    u = urlsplit(s)
    require(u.scheme == 'https' and u.hostname and not u.username and not u.password and u.path in ('', '/ios') and not u.query and not u.fragment and all(32 < ord(c) < 127 for c in s), 'Use an HTTPS origin or /ios base without credentials, query or fragment')
    return s.encode('ascii')

def patch(data, api, cdn):
    require(hashlib.sha256(data).hexdigest() == SHA, 'Not the verified pristine iOS 7.0.1 resources.assets; restore the original')
    require(struct.unpack_from('>I', data, 8)[0] == 22, 'Unexpected serialized format')
    require(struct.unpack_from('>QQ', data, 24) == (len(data), DATA_OFFSET), 'Unexpected header')
    require(struct.unpack_from('<qQII', data, TABLE_ENTRY) == (PATH_ID, OBJECT_OFFSET-DATA_OFFSET, SIZE, 36), 'Unexpected object table entry')
    obj = data[OBJECT_OFFSET:OBJECT_OFFSET+SIZE]
    old = pack(OLD_API) + pack(OLD_CDN)
    require(obj.count(old) == 1 and obj.index(old) == 76, 'Unexpected URL fields')
    new = obj.replace(old, pack(url(api)) + pack(url(cdn)), 1)
    require(len(new) <= SIZE, 'URLs exceed the original object allocation; use shorter hostnames')
    out = bytearray(data)
    # Preserve every other object's offset and the total file size.
    out[OBJECT_OFFSET:OBJECT_OFFSET+SIZE] = new.ljust(SIZE, b'\0')
    struct.pack_into('<I', out, TABLE_ENTRY+16, len(new))
    return bytes(out), len(new)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('target',type=Path,help='resources.assets itself, or an extracted app/Data directory')
    p.add_argument('--api', required=True)
    p.add_argument('--cdn', help='Defaults to API origin')
    p.add_argument('--output',type=Path,help='Write a separate file rather than patch in place')
    args = p.parse_args()
    f = args.target
    if f.is_dir():
        candidates=[x for x in f.rglob('resources.assets') if x.parent.name=='Data']
        if len(candidates)!=1: p.error('Expected exactly one Data/resources.assets, found %d'%len(candidates))
        f=candidates[0]
    try:
        data=f.read_bytes(); result,size=patch(data,args.api,args.cdn or args.api)
        dest=args.output or f
        if dest.resolve()==f.resolve():
            backup=f.with_name(f.name+'.pristine')
            if backup.exists():
                require(hashlib.sha256(backup.read_bytes()).hexdigest()==SHA,'Existing backup differs from original; refusing to overwrite')
            else: backup.write_bytes(data)
            print('Pristine backup:',backup,'(keep outside the IPA when packaging)')
        elif dest.exists():
            raise ValueError('Output already exists; refusing to overwrite')
        dest.write_bytes(result)
        print('Patched:',dest,'object %d -> %d bytes; total file size unchanged'%(SIZE,size))
    except (OSError,ValueError) as exc: p.error(str(exc))
if __name__=='__main__': main()
