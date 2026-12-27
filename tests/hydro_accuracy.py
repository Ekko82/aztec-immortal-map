"""Two different accuracy checks for the published river geometry.

1. Measure shift relative to selected original un-generalised HydroSHEDS v2
vertices. Reproduce Canvas rounding of internal bends before measuring.
2. In fixed wide-river windows, sample the edited lines against WorldCover
permanent water. A distance to water is NOT bank, centreline or historical
position accuracy. Narrow and seasonal channels may have no matching mask.

python tests/hydro_accuracy.py WORK_DIR SELECTED_NPZ WORLDCOVER_DIR REPORT_JSON
"""
from pathlib import Path
import sys,sqlite3,json,math
import numpy as np
import shapely as sh
from scipy.spatial import cKDTree
import rasterio
from rasterio.windows import Window
from drainage import reaches
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from vectors import decode,SCALES
from build import assets,jread,INDEX

# Inset boxes, not fitting controls. Avoid coastal editing areas and the ancient
# lake. Reporting every selected vertex avoids finding only the best bends.
BOXES={
 'Atitlan south':(-91.33,14.09,-90.98,14.57),
 'Balsas':(-102.44,17.995,-101.59,18.59),
 'Lerma':(-101.69,19.76,-100.85,20.39),
 'Usumacinta':(-92.80,18.01,-91.60,18.48),
 'Fraser':(-122.94,49.11,-122.25,49.28),
 'Peten':(-90.10,16.90,-89.15,17.95)
}
SURVEY=[
 ('Balsas lower','N15W105',(-102.29,17.968,-102.12,17.996),5),
 ('Usumacinta lower','N18W093',(-92.54,18.055,-92.175,18.43),5),
 ('Fraser lower','N48W123',(-122.89,49.11,-122.53,49.28),5),
 ('Grijalva','N18W093',(-92.95,18.035,-92.64,18.28),4),
]
def scale_at(box):
    return np.array((111195*math.cos(math.radians((box[1]+box[3])/2)),111195))
def stats(d):
    if not len(d):return {'n':0}
    p=np.percentile(d,[50,95,99,100])
    return dict(n=len(d),median=round(p[0],1),p95=round(p[1],1),p99=round(p[2],1),max=round(p[3],1))
def clip(points,box):
    x,y=points.T
    return (x>=box[0])&(x<=box[2])&(y>=box[1])&(y<=box[3])
def curve(q):
    if len(q)<3:return q
    q=q.copy()
    q[:,1]=np.rad2deg(np.arcsinh(np.tan(np.radians(q[:,1]))))
    a=q[:-2];b=q[1:-1];c=q[2:]
    v=a-b;u=c-b
    m=np.hypot(v[:,0],v[:,1]);n=np.hypot(u[:,0],u[:,1])
    d=np.minimum(np.minimum(m,n)*.42,.00040)
    d[np.abs(v[:,0]*u[:,1]-v[:,1]*u[:,0])<m*n*.035]=0
    before=v*(d/np.maximum(m,1e-15))[:,None];after=u*(d/np.maximum(n,1e-15))[:,None]
    blocks=np.stack([b+before*(1-t)**2+after*t*t for t in (0,.25,.5,.75,1)],axis=1)
    out=np.vstack((q[:1],blocks.reshape((-1,2)),q[-1:]))
    out[:,1]=np.rad2deg(np.arctan(np.sinh(np.radians(out[:,1]))))
    return out
def river_lines(modern=False):
    windows=jread(ROOT/'data/river-extents.json')
    allboxes=list(BOXES.values())+[b for _,_,b,_ in SURVEY]
    def visible(w,s,e,n):
        return any(w<r and e>l and s<t and n>b for l,b,r,t in allboxes)
    for name,buf in assets(jread(INDEX)):
        if not name.startswith('river_') or not visible(*windows[name[6:]]):continue
        for tag,points in decode(buf):
            if (tag%200>=100 and not modern) or (tag>=2000 and modern):continue
            q=np.asarray(points)/SCALES['river']
            if not visible(*q.min(axis=0),*q.max(axis=0)):continue
            yield tag//200%10,curve(q)
def map_lines(lines,box,minrank=1):
    s=scale_at(box);out=[]
    for rank,l in lines:
        if rank<minrank:continue
        lo=l.min(axis=0);hi=l.max(axis=0)
        if lo[0]>box[2] or lo[1]>box[3] or hi[0]<box[0] or hi[1]<box[1]:continue
        out.append(sh.LineString(l*s))
    return out
def compare(src,ids,db,lines,box):
    mask=(src[:,0]>box[0]-.18)&(src[:,0]<box[2]+.18)&(src[:,1]>box[1]-.18)&(src[:,1]<box[3]+.18)
    pts=[sh.get_coordinates(shapes) for _,shapes in reaches(db,ids[mask])]
    if not pts:return {'n':0}
    pts=np.vstack(pts);pts=pts[clip(pts,box)]
    if not len(pts):return {'n':0}
    s=scale_at(box)
    segments=map_lines(lines,box)
    assert segments
    tree=sh.STRtree(segments)
    (ij,d)=tree.query_nearest(sh.points(pts*s),return_distance=True,all_matches=False)
    result=stats(d)
    result['worstLocation']=np.round(pts[ij[0,np.argmax(d)]],5).tolist()
    return result
def mask_test(folder,tile,box,rank,lines):
    s=scale_at(box)
    bounds=sh.box(*(np.asarray(box)*np.tile(s,2)))
    shape=sh.intersection(map_lines(lines,box,rank),bounds)
    coords=sh.get_coordinates(sh.segmentize(shape,50))
    if not len(coords):return {'n':0}
    # 50 m spacing along the mapped line, independent of generalisation density.
    pts=[]
    for ln in sh.get_parts(shape):
        if ln.length>0:pts.append(sh.get_coordinates(sh.line_interpolate_point(ln,np.arange(0,ln.length,50))))
    sample=np.vstack(pts)
    path=next(f for f in (folder/(tile+'.tif'),folder/'estuary'/(tile+'.tif'),folder/'cover'/(tile+'.tif')) if f.exists())
    with rasterio.open(path) as c:
        x0,y0,x1,y1=box
        left,bottom,right,top=c.bounds
        block=c.window(max(left,x0-.01),max(bottom,y0-.01),min(right,x1+.01),min(top,y1+.01)).round_offsets().round_lengths()
        a=c.read(1,window=block)
        r,k=np.where(a==80)
        tf=c.window_transform(block)
        targets=np.column_stack((tf.c+(k+.5)*tf.a,tf.f+(r+.5)*tf.e))*s
        d,_=cKDTree(targets).query(sample)
    result=stats(d)
    result['inside100mPercent']=round(float(100*(d<=100).mean()),1)
    result['worstLocation']=np.round(sample[np.argmax(d)]/s,5).tolist()
    return result
if __name__=='__main__':
    directory,keep,cover,dest=map(Path,sys.argv[1:5])
    a=np.load(directory/'na.npz');keep=np.load(keep);ids=np.sort(keep['id'])
    src=np.column_stack((a['x'][ids-1],a['y'][ids-1]))
    db=sqlite3.connect((directory/'na.sqlite').resolve().as_uri()+'?mode=ro',uri=True)
    lines=list(river_lines())
    offset={key:compare(src,ids,db,lines,box) for key,box in BOXES.items()}
    db.close()
    # Only this window has a different modern alignment. Compare the same
    # 2021 surface independently to both depictions and report both values.
    recent=list(river_lines(True))
    mask={name:mask_test(cover,tile,box,rank,recent) for name,tile,box,rank in SURVEY}
    name,tile,box,rank=SURVEY[-1]
    mask[name+' (uncertain historical)']=mask_test(cover,tile,box,rank,lines)
    out=json.dumps({'sourceToDisplayMetres':offset,'mapToPermanentWaterMetres':mask},indent=2)
    print(out)
    dest.write_text(out,encoding='utf8')
