"""Check both scales and the fourth journey. Supply both WorldCover windows for raster checks."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from build import DATA,INDEX,assets,jread
from vectors import decode
from tongjiang import BLOCK,MINOR,WORLD,START,END,item,WINDOW,UPPER

def check():
    keys={BLOCK,MINOR,WORLD}
    packs={k:v for k,v in jread(INDEX).items()if any(n in keys for n,size in v)}
    data={k:list(decode(raw)) for k,raw in assets(packs)if k in keys}
    for name,scale,joint in [(WORLD,2000,(265063,95426)),(BLOCK,10000,(1325314,477132))]:
        rows=data[name]
        def pick(xy,at=0):
            return rows[item(rows,xy,scale,at,1003)][1]
        south=pick(START['south'])
        west=pick(START['west'])
        east=pick(END,-1)
        upper=pick((1317710,476781))
        incoming=pick((1319130,476851))
        assert upper[-1]==incoming[0] and incoming[-1]==west[0]
        assert south[-1]==west[-1]==east[0]==joint
        assert pick(END)[0]==east[-1]
    branch,=[p for t,p in rows if t==607 and p[0]==(1322797,477250)]
    assert branch[0] in west and branch[-1] in west
    for layer,name in [(MINOR,'small'),(BLOCK,'north')]:
        r=data[layer]
        assert r[item(r,START[name],10000)][1][-1] in west
    town=jread(DATA/'story.json')['P'][264]['co']
    route=jread(DATA/'guides.json')['routes'][3]
    assert town==[n/10000 for n in joint]
    assert not any(b==town for a,b in route['access'])
    path=route['path'][0]
    arc=path[path.index([132.39019,47.53558]):path.index([132.63923,47.84602])+1]
    assert arc.count(town)==1 and len(arc)==95
    assert arc[1:-1]==[[x/10000,y/10000]for x,y in
        south[south.index((1323902,475356))+1:]+east[1:]+pick(END)[1:3]]
    print('Amur, Songhua and tributaries meet at both scales. Route 4 follows the river.')
    if len(sys.argv)==1:return
    import numpy as np,shapely as sh
    with np.load(sys.argv[1])as a,np.load(sys.argv[2])as b:
        assert tuple(a['origin'])==WINDOW[:2] and tuple(b['origin'])==UPPER[:2]
        masks=[a['classes']==80,b['classes']==80]
    def samples(points,braid=False):
        xy=sh.get_coordinates(sh.segmentize(sh.LineString(points),.000035))
        for w,origin,wet,i in [(132,WINDOW,masks[0],xy[:,0]>=132),(129,UPPER,masks[1],xy[:,0]<132)]:
            x,y=xy[i].T
            r=np.floor((48-y)*12000-origin[1]).astype(int)
            c=np.floor((x-w)*12000-origin[0]).astype(int)
            assert (r>=0).all() and (c>=0).all()
            missing=~wet[r,c]
            if braid:
                assert missing.sum()<=1
                for u,v in zip(r[missing],c[missing]):assert wet[u-1:u+2,v-1:v+2].any()
            else:assert not missing.any(),int(missing.sum())
        return len(xy)
    total=sum(samples(np.array(p)/10000)for p in [upper,incoming,west,south[south.index((1323902,475356)):],east])
    print('WorldCover water probes:',total,'trunk,',samples(arc),'route,',samples(np.array(branch)/10000,True),'braid.')

if __name__=='__main__':check()
