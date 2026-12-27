"""SWOT SWORD v17c reaches in East Asia, with the small-scale world fallback."""
from collections import defaultdict
from pathlib import Path
import math
import json

import numpy as np
from scipy.ndimage import label,distance_transform_edt
from scipy.spatial import cKDTree
from skimage.graph import route_through_array
import rasterio
from rasterio.windows import Window
import shapefile
import shapely as sh
from shapely.ops import substring
from rivers_regional import metres
from rivers_fetch import NE


def observed_join(work,i,p,q):
    """Reconnect a source-linked pair inside a continuous WorldCover water body.

    Both sides must enter the same eight-connected patch. The least-cost
    centreline stays in class 80 and favours clearance from either bank.
    Pixel coordinates and the surveyed endpoints are the only controls.
    """
    u,v=p[-1],q[0]
    w,s=(int(u[0]//3)*3,int(u[1]//3)*3)
    tile=f'N{s:02}'+('E' if w>=0 else 'W')+f'{abs(w):03}'
    def index(pt):
        return np.rint([(s+3-pt[1])*12000,(pt[0]-w)*12000]).astype(int)
    a,b=index(u),index(v)
    top,left=np.minimum(a,b)-120
    bottom,right=np.maximum(a,b)+120
    tile_path=work/(tile+'.tif')
    suffix={35301204326:'-south',35301205086:'-north'}.get(i,'')
    local=work/(tile+suffix+'.part.npz')
    if local.is_file():
        with np.load(local) as f:
            dx=round((f['x0'].item()-w)*12000)
            dy=round((s+3-f['y0'].item())*12000)
            data=f['c'][top-dy:bottom-dy,left-dx:right-dx]
    else:
        uri='https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/'
        path=tile_path if tile_path.exists() else uri+f'ESA_WorldCover_10m_2021_v200_{tile}_Map.tif'
        with rasterio.open(path) as src:
            data=src.read(1,window=Window(left,top,right-left,bottom-top))
    assert data.shape==(bottom-top,right-left)
    components,_=label(data==80,np.ones((3,3)))
    water=components==(1+np.argmax(np.bincount(components.ravel())[1:]))
    def first_wet(xy):
        for j,pt in enumerate(xy[:40]):
            row,col=index(pt)-[top,left]
            if 0<=row<len(data) and 0<=col<data.shape[1] and water[row,col]:
                return j,(row,col)
        raise ValueError(f'No confirmed shore crossing for SWORD {i}')
    k,start=first_wet(p[::-1])
    n,end=first_wet(q)
    clearance=distance_transform_edt(water,sampling=[1.,math.cos(math.radians(u[1]))])
    cost=np.where(water,1+4/(clearance+.2),np.inf)
    cells,_=route_through_array(cost,start,end,fully_connected=True)
    rr,cc=np.asarray(cells).T
    assert water[rr,cc].all()
    route=np.c_[w+(cc+left)/12000,s+3-(rr+top)/12000]
    line=np.vstack((p[:len(p)-k],route[1:-1],q[n]))
    return line,q[n:]


def sword(work,shore,grade):
    rows={}
    fields=['reach_id','rid_dn_m','facc','width','lakeflag','type','main_side']
    for number in (34,35,41,42):
        path=work/f'as_sword_reaches_hb{number}_v17c.shp'
        with shapefile.Reader(str(path),encodingErrors='replace') as reader:
            for row,shape in zip(reader.iterRecords(fields=fields),reader.iterShapes()):
                if row.lakeflag==2:continue
                assert len(shape.parts)==1
                p=np.asarray(shape.points)[::-1]
                # Keep the survey's main and secondary channels. A wide
                # braid can merit detail even with little contributing area.
                size=max(row.facc or 0,12*max(row.width or 0,0))
                z=10-int(np.searchsorted([800,1800,4000,10000,30000,90000,300000],size))
                if row.main_side:z=max(z,8)
                rows[row.reach_id]=[row.rid_dn_m,p,z]
    parents=defaultdict(list)
    for i,(j,p,z) in rows.items():
        if j in rows:parents[j].append(i)
    # No permanent channel spans either of these two breaks. The affected
    # branches are isolated headwater stubs, including one type-5 reach.
    omit=[35123000611,35160100545]
    for i in omit:
        omit.extend(parents.get(i,()))
        rows.pop(i)
    repairs=[42264700081,35136100531,35139001315,35414700441,35414701151]
    for i in repairs:
        j,p,_=rows[i]
        rows[i][1],rows[j][1]=observed_join(work,i,p,rows[j][1])
    # Two tidal outlets end in surveyed open water inside a generalized
    # coastline. Continue only within the same water patch to the land clip.
    tidal={35301204326:(-179.4781,65.4120),35301205086:(-179.6985,65.7865)}
    for i,contact in tidal.items():
        j,p,_=rows[i]
        assert j is None and shore.gap(np.array(contact))[0]==0
        rows[i][1],_=observed_join(work,i,p,np.asarray([contact]))
    # The two upper arms share a lower channel in the survey. Keep one
    # centreline from their first common point onward.
    left,right=35414700441,35414701151
    a,b=rows[left][1],rows[right][1]
    shared={tuple(p):j for j,p in enumerate(b)}
    k=next(k for k,p in enumerate(a) if tuple(p) in shared)
    j=shared[tuple(a[k])]
    trunk=rows[left][0]
    assert trunk==rows[right][0]
    rows[trunk][1]=np.vstack((a[k:-1],rows[trunk][1]))
    rows[left][1]=a[:k+1]
    rows[right][1]=b[:j+1]
    seams=[]
    short=[]
    junctions=defaultdict(list)
    crosslinks=[]
    for i,(j,p,z) in rows.items():
        if j not in rows:continue
        q=rows[j][1]
        u,v=p[-1],q[0]
        if np.array_equal(u,v):continue
        if abs(u[0]-v[0])>180:
            # Split each explicit cross-antimeridian link on the meridian.
            edge=180 if u[0]>0 else -180
            dx=v[0]+edge*2-u[0]
            t=(edge-u[0])/dx if dx else .5
            lat=u[1]+t*(v[1]-u[1])
            rows[i][1]=np.vstack((p,[edge,lat]))
            rows[j][1]=np.vstack(([-edge,lat],q))
            seams.append([i,j,float(lat)])
            continue
        if np.array_equal(p[0],v):
            rows[i][1]=p[::-1]
            continue
        gap=np.linalg.norm((v-u)*metres(u))
        if gap<=200:
            rows[i][1]=np.vstack((p,v))
            short.append(float(gap))
        else:
            # Several delta arms in SWORD meet the opposite end of the
            # nominal next reach. Never span an estuary with a straight line.
            scale=metres(u)
            first,second=sh.LineString(p*scale),sh.LineString(q*scale)
            pair=sh.get_coordinates(sh.shortest_line(first,second))
            separation=float(np.linalg.norm(pair[-1]-pair[0]))
            assert separation<150,(i,j,separation)
            junctions[i].append(pair[0]/scale)
            junctions[j].append(pair[-1]/scale)
            crosslinks.append((i,j,pair/scale,separation))
    # Propagate the displayed level downstream through each main path.
    for i in sorted(rows,key=lambda k:rows[k][2]):
        j,_,z=rows[i]
        while j in rows and rows[j][2]>z:
            rows[j][2]=z
            j=rows[j][0]
    def cell(i):
        x,y=rows[i][1][-1]
        return int(x//5),int(y//5)
    for i in sorted((i for i,(j,p,z) in rows.items() if j is None),key=cell):
        rows[i][1]=shore.coast(rows[i][1])
    print('SWORD',len(rows),'reaches,',len(seams),'meridian crossings,',len(short),'short joins',flush=True)
    stats=dict(selected=len(rows),omitted=omit,surfaceJoins=repairs,seams=seams,tidalJoins=tidal,
               linkedUnder200m=len(short),maxShortJoinM=round(max(short),1),
               deltaContacts=[(i,j,round(d,1)) for i,j,_,d in crosslinks])
    (work/'sword-report.json').write_text(json.dumps(stats,indent=2),encoding='utf8')
    records=[]
    for i,(j,p,z) in rows.items():
        if j in rows:assert rows[j][2]<=z
        x,y=p[0]
        tol=.00016 if 118<x<146 and 31<y<55 else .00065
        line=sh.LineString(p)
        marks=sorted({0.,line.length,*(line.project(sh.Point(pt)) for pt in junctions.get(i,()))})
        for begin,end in zip(marks,marks[1:]):
            if end-begin<1e-9:continue
            part=line if len(marks)==2 else substring(line,begin,end)
            simple=part.simplify(tol,preserve_topology=False)
            records.append((grade(z)*200+z,np.asarray(simple.coords)))
    for i,j,p,d in crosslinks:
        if d>1:
            z=min(rows[i][2],rows[j][2])
            records.append((grade(z)*200+z,p))
    return records


def world(work,asia,grade):
    """Use Natural Earth for regions outside the two high-resolution networks."""
    # Exclude entire named systems represented by SWORD. Cutting the combined
    # river layer at a rectangular regional boundary would leave artificial tips.
    anchors=cKDTree(np.vstack([p[::3] for tag,p in asia]))
    skip=set()
    source=[]
    with shapefile.Reader(str(work/NE),encodingErrors='replace') as reader:
        for feature in reader.iterShapeRecords():
            r=feature.record
            if 'Canal' in r.featurecla or not feature.shape.points:continue
            geom=sh.geometry.shape(feature.shape.__geo_interface__)
            number=r.rivernum
            z=min(10,max(3,round(r.min_zoom or 4)))
            for line in sh.get_parts(geom):
                p=np.asarray(line.coords)
                x,y=p.T
                if np.any((x>=-169.75)&(x<-52.5)&(y>7.2)&(y<83.2)):continue
                if np.any((x>104)&(y>31.6)):
                    pts=np.asarray(sh.segmentize(line,.05).coords)
                    distance,_=anchors.query(pts,distance_upper_bound=.055)
                    if np.mean(np.isfinite(distance))>.25:skip.add(number)
                source.append((number,z,p))
    for number,z,p in source:
        if number not in skip and len(p)>1:
            yield z+grade(z)*200,p
