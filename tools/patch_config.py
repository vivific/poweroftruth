"""Patch the verified single-object Rays 7.0.1 Android Unity config."""
import argparse, hashlib, struct, re
from pathlib import Path
from urllib.parse import urlsplit
NAME='aad7c77b46764d64eab8dd91a0e83ed1'
SHA='bf5b7060915d5075c06325d597a7029bc7719c461d735db985019fd76d9071e1'
OLD_API=b'https://rays.toco.tales-ch.jp'
OLD_CDN=b'https://s3-ap-northeast-1.amazonaws.com/toco-rays'
def pack(s):
    return struct.pack('<I',len(s))+s+b'\0'*((-len(s))%4)
def validate_url(s):
    s=s.rstrip('/')
    u=urlsplit(s)
    if u.scheme not in ('http','https') or not u.hostname or u.username or u.password or u.query or u.fragment:
        raise ValueError('Supply an HTTP(S) base URL without credentials, query or fragment')
    return s.encode('ascii')
def patch(a,api,cdn):
    if hashlib.sha256(a).hexdigest()!=SHA: raise ValueError('Not the verified pristine config; restore original first')
    assert struct.unpack_from('>Q',a,24)[0]==len(a)
    assert struct.unpack_from('>Q',a,32)[0]==4096
    assert struct.unpack_from('<I',a,128)[0]==len(a)-4096
    old=pack(OLD_API)+pack(OLD_CDN)
    assert a.count(old)==1 and a.index(old)==4172
    a=bytearray(a.replace(old,pack(validate_url(api))+pack(validate_url(cdn)),1))
    struct.pack_into('>Q',a,24,len(a))
    struct.pack_into('<I',a,128,len(a)-4096)
    return bytes(a)
def main():
    p=argparse.ArgumentParser();p.add_argument('decoded',type=Path);p.add_argument('--api',required=True);p.add_argument('--cdn');p.add_argument('--allow-http',action='store_true');args=p.parse_args()
    files=list(args.decoded.rglob(NAME));
    if len(files)!=1: p.error('Expected exactly one config file, found %d'%len(files))
    f=files[0]; new=patch(f.read_bytes(),args.api,args.cdn or args.api)
    manifest=args.decoded/'AndroidManifest.xml'; xml=None
    if args.allow_http:
        xml=manifest.read_text(encoding='utf-8');m=re.search(r'<application\b[^>]*>',xml,re.S)
        if not m or 'android:networkSecurityConfig' in m.group():p.error('Manifest has unusual network settings; inspect manually')
        tag=m.group();tag=re.sub(r'\s+android:usesCleartextTraffic\s*=\s*"[^"]*"','',tag);tag=tag[:-1]+' android:usesCleartextTraffic="true">';xml=xml[:m.start()]+tag+xml[m.end():]
    elif any(u.startswith('http://') for u in (args.api,args.cdn or args.api)):
        p.error('HTTP test endpoint requires --allow-http (local test builds only)')
    f.write_bytes(new)
    if xml is not None:manifest.write_text(xml,encoding='utf-8')
    print('Patched',f,'(%d bytes)'%len(new));print('No native code changes. Rebuild and sign the APK.')
if __name__=='__main__':main()
