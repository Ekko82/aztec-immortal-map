"""Check every selected DLR reach BEFORE local modelling, shoreline and historical edits.

Usage: python tests/drainage.py path/to/na-folder path/to/selected-na.npz report.json
"""
import sys,sqlite3,json
from pathlib import Path
import numpy as np
import shapely as sh
ZONES={
 'Atitlan south':(-91.35,14.05,-90.95,14.59),
 'Texcoco':(-99.4,19.12,-98.72,19.76),
 'Lerma':(-101.51,19.83,-100.87,20.25),
 'Balsas':(-102.56,17.86,-101.81,18.45),
 'Fraser':(-122.94,49.11,-122.25,49.28),
 'Usumacinta':(-92.64,18.02,-92.08,18.47),
 'Copper':(-145.5,60.38,-144.81,60.75),
 'Hardy':(-127.95,50.42,-127.20,50.95)
}
def reaches(db,ids):
    for start in range(0,len(ids),500):
        choose=ids[start:start+500]
        things=db.execute('SELECT id,wkb FROM streams WHERE id IN ('+','.join('?'*len(choose))+') ORDER BY id',choose.tolist()).fetchall()
        keys,shapes=zip(*things)
        assert np.array_equal(keys,choose)
        yield start,sh.from_wkb(shapes)
def run(folder,selected):
    src=np.load(folder/'na.npz')
    sel=np.load(selected)
    perm=np.argsort(sel['id'])
    ids=sel['id'][perm];rank=sel['zoom'][perm]
    assert np.all(np.diff(ids)>0)
    down=src['down'][ids-1]
    zs=np.full(len(src['id'])+1,99,'u1')
    zs[ids]=rank
    gap=(down>0)&(zs[down]==99)
    late=(down>0)&(zs[down]>rank)&~gap
    x=src['x'];y=src['y']
    dist=np.zeros(len(ids))
    con=sqlite3.connect((folder/'na.sqlite').resolve().as_uri()+'?mode=ro',uri=True)
    multi=0
    for start,shapes in reaches(con,ids):
        num=sh.get_num_geometries(shapes)
        multi+=np.count_nonzero(num>1)
        p=sh.get_point(sh.get_geometry(shapes,-1),-1)
        dn=down[start:start+len(shapes)]
        dx=(sh.get_x(p)-x[dn-1])*np.cos(np.deg2rad(y[dn-1]))
        dy=sh.get_y(p)-y[dn-1]
        dist[start:start+len(shapes)]=np.where(dn>0,111195*np.hypot(dx,dy),0)
    con.close()
    ax=x[ids-1];ay=y[ids-1]
    zones={}
    for name,(w,s,e,n) in ZONES.items():
        mask=(ax>w)&(ax<e)&(ay>s)&(ay<n)
        zones[name]={'reaches':int(mask.sum()),'missing':int((gap&mask).sum()),'downstreamAppearsLater':int((late&mask).sum()),
                     'maxJoinMetres':round(float(np.max(dist[mask])),3)}
    report=dict(reaches=len(ids),joins=int(np.count_nonzero(down>0)),missing=int(gap.sum()),downstreamAppearsLater=int(late.sum()),
        multipleParts=int(multi),joinsOverOneMetre=int(np.count_nonzero(dist>1)),maxJoinMetres=round(float(np.max(dist)),3),
        sampleIds=ids[(dist>1)|gap|late][:16].tolist(),regions=zones)
    return report
if __name__=='__main__':
    root,cache,out=map(Path,sys.argv[1:4])
    report=run(root,cache)
    out.write_text(json.dumps(report,indent=2),encoding='utf8')
    print({k:v for k,v in report.items() if k!='regions'})
