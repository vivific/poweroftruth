"""Extract only the two public CDN manifests, never accounts or headers."""
import argparse, hashlib
from pathlib import Path
from urllib.parse import urlsplit
DIRECTORY='ZDU4ZDY0NmE5Nzg3MmI5OTNmYmUyZDIyNDljZGM4MzAyOWRmMGZmMzY0MzAxNDk1NDE5ZGU3MzE1ODc3NjgxMw'
PREFIX='/public/7000000/1-'+DIRECTORY+'/AssetBundlesFolder/AndroidHigh/'
def parse(b,p=0):
    q=b.index(b':',p);n=int(b[p:q]);s=q+1;e=s+n;t=b[e:e+1]
    if n<0 or e>=len(b):raise ValueError('Invalid frame')
    if t in (b'}',b']'):
        a=[];i=s
        while i<e:
            v,i=parse(b,i);a.append(v)
        if i!=e:raise ValueError('Invalid container')
        v=dict(zip(a[::2],a[1::2])) if t==b'}' else a
    elif t in (b',',b';'):v=b[s:e]
    elif t==b'#':v=int(b[s:e])
    elif t==b'^':v=float(b[s:e])
    elif t==b'!':v=b[s:e]==b'true'
    elif t==b'~':v=None
    else:raise ValueError('Invalid frame type')
    return v,e+1
def main():
    p=argparse.ArgumentParser();p.add_argument('capture',type=Path);p.add_argument('--out',type=Path,default=Path('cdn'));a=p.parse_args()
    b=a.capture.read_bytes();i=0;found={}
    while i<len(b):
        f,i=parse(b,i)
        if f.get(b'type')!=b'http':continue
        r=f.get(b'request',{});s=f.get(b'response') or {};path=r.get(b'path',b'').split(b'?')[0]
        h={k.lower():v for k,v in r.get(b'headers',[])};host=h.get(b'host',r.get(b'authority') or r.get(b'host'))
        if host!=b'cdn-production-cf.toco.tales-ch.jp' or s.get(b'status_code')!=200:continue
        if path in [(PREFIX+n).encode() for n in ('md_custom_info','ab_expansion')]:
            found[path.decode()]=s[b'content']
    if len(found)!=2:raise SystemExit('Both expected manifests were not found')
    for path,body in found.items():
        dest=a.out/path.lstrip('/');dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(body)
        print(dest.name,len(body),'bytes',hashlib.sha256(body).hexdigest())
if __name__=='__main__':main()
