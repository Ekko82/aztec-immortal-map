"""Check native resolution and shared profiles of the additional close-up TINs."""
from collections import Counter
import math
from pathlib import Path
import sys
import zlib

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build import DATA, MOBILE, INDEX, assets, jread


def profile(body,row):
    n=row[3]
    stride=n+1
    last=stride**2-1
    raw=zlib.decompress(body[4:],-15)
    assert len(raw)==int.from_bytes(body[:4],'little') and 1<<raw[0]==n and raw[1]==row[4]
    cursor=3
    height=[None]*(last+1)
    trees=bytearray(last+1)
    land=bytearray(last+1)
    biome=len(raw)-row[6] if raw[2]&2 else len(raw)
    state=bytearray(last+1)

    def read():
        nonlocal cursor
        result=shift=0
        while True:
            b=raw[cursor];cursor+=1
            result|=(b&127)<<shift
            if b<128:return result
            shift+=7

    def mark(i,prediction=0):
        nonlocal biome
        code=read()-1
        if code<0:
            state[i]=1
            return
        if raw[2]&1:
            trees[i]=code&3
            code>>=2
        if raw[2]&2:
            land[i]=raw[biome]
            biome+=1
        height[i]=prediction+((code>>1)^-(code&1))
        state[i]=2

    def visit(a,b,c,limit):
        if limit:
            m=(a+b)//2
            if not state[m]:
                mark(m,(height[a]+height[b])//2)
            if state[m]==2:
                visit(c,a,m,limit-1)
                visit(b,c,m,limit-1)

    for i in (0,n,last,last-n):
        mark(i)
    visit(0,last,n,raw[0]*2)
    visit(last,0,last-n,raw[0]*2)
    assert state.count(2)==row[6]
    assert biome==len(raw)
    assert cursor+(row[6] if raw[2]&2 else 0)==len(raw)
    return [[(height[i]*row[4],trees[i],land[i]) for i in indices] for indices in (
        range(0,last+1,stride),range(n,last+1,stride),range(n+1),range(last-n,last+1))]


def test():
    spec=jread(DATA/'terrain-detail.json')
    extra={tuple(row[:3]):row for row in spec['patches']}
    rows={tuple(r[:3]):r for r in jread(MOBILE/'mesh/index.json')}
    pairs=set()
    counts=Counter()
    for key,(x,y,s,res,area) in extra.items():
        r=rows[key]
        assert r[3]/s<=3600/(res/30) and (s!=.125 or res==30)
        counts[round(111195*s/r[3])]+=1
        for dx,dy in [(s,0),(-s,0),(0,s),(0,-s)]:
            other=(x+dx,y+dy,s)
            if other in rows:
                pairs.add(tuple(sorted((key,other))))
    nearby=set(extra)|{k for pair in pairs for k in pair}
    names={'mesh_'+'_'.join(f'{x:g}' for x in k):k for k in nearby}
    edges={names[name]:profile(b,rows[names[name]]) for name,b in
           assets({g:r for g,r in jread(INDEX).items() if g.startswith('mesh-')}) if name in names}
    assert edges.keys()==nearby
    mismatch=[];knots=0
    for a,b in sorted(pairs):
        h,j=(1,0) if a[0]<b[0] else (2,3)
        x,y=edges[a][h],edges[b][j]
        stride=math.gcd(len(x)-1,len(y)-1)
        samples=list(zip(x[::(len(x)-1)//stride],y[::(len(y)-1)//stride]))
        knots+=len(samples)
        error=[sum(k[i]!=l[i] for k,l in samples) for i in range(3)]
        if any(error):mismatch.append((a,b,error))
    print('North-south grid interval in metres',dict(counts),'TINs',len(extra),'vertices',sum(rows[k][6] for k in extra))
    print('Shared edges',len(pairs),'paired vertices',knots,'different',len(mismatch),flush=True)
    if mismatch:
        print('Height, tree and land class differences',sorted(mismatch,key=lambda t:-sum(t[2]))[:8])
    assert not mismatch


if __name__=='__main__':
    test()
