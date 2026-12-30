"""Extend the atlas's reviewed Mexican closed basins with real upstream lines.

Run at the repository root, after building data/river-visibility.json:
    python -B tools/plateau_heads.py north-america_RIV_1s_v2r0.gdb OUT
Requires NumPy, Shapely 2, pyogrio. Full source, CC BY 4.0:
DLR EOC et al., HydroSHEDS v2, North America RIV 1s v2r0 (TanDEM-X).
https://download.geoservice.dlr.de/HYDROSHEDS_v2/files/North_America/

The output contains only additions. One record is [basin, minZoom100,
deltaXY] in 1/10000 degree units, just like routeLine(deltaXY, 1e4).
"""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import json
from pathlib import Path
import sys

import numpy as np
import pyogrio
import shapely as sh


# These 22 original MAIN_BAS IDs drain to the 12 reviewed endpoints. Several
# separate source trees can end at exactly the same coordinate of a playa.
BASINS = {96733,96770,97680,97696,97714,97816,97821,97842,97852,97893,
          97896,97909,97923,98096,98172,98185,98337,98408,98432,98438,98524,98567}
SCALE = 10000


def published(root):
    sys.path.insert(0, str(root / 'tools'))
    from build import INDEX, assets, jread
    from vectors import decode, SCALES
    assert SCALES['river'] == SCALE
    gates = jread(root / 'data/river-visibility.json')
    review = {(k, int(i)): t for k, rows in gates.items()
              for i, t in rows.items() if t[2]}
    bounds = jread(root / 'data/river-extents.json')
    boxes = np.array([bounds[k[6:]] for k,i in review])
    # Restrict pack reads only. The data selection itself follows drainage.
    x,y = boxes[:,:2].min(0)-.7
    u,v = boxes[:,2:].max(0)+.7
    wanted = {'river_'+k for k,(w,s,e,n) in bounds.items()
              if w <= u and s <= v and e >= x and n >= y}
    packs = {k:g for k,g in jread(INDEX).items() if any(f in wanted for f,_ in g)}
    context, picked = [], {}
    for k,block in assets(packs):
        if k not in wanted:
            continue
        for i,(tag,p) in enumerate(decode(block)):
            context.append(sh.LineString(p))
            if (k,i) in review:
                past,present,group = review[k,i]
                picked[k,i] = (group,max(past,present,100*(tag%100)-16),p)
    assert picked.keys() == review.keys() and len(picked) == 170
    return picked, context


def read_source(db, old):
    layer = next(n for n,t in pyogrio.list_layers(db)
                 if 'RIV_STREAMS' in n.upper() and 'Line' in str(t))
    # Spatial prefilter enlarged around every existing vertex. Abort if a
    # connected line touches or crosses its edge; it is not a selection mask.
    q = np.array([p for g,z,pts in old.values() for p in pts]) / SCALE
    box = (*(q.min(0)-.7), *(q.max(0)+.7))
    fields = ['STRM_ID','STRM_DN','MAIN_BAS','UPLAND_SKM',
              'LENGTH_KM','NODE_ID_UP','NODE_ID_DOWN']
    where = 'MAIN_BAS IN ('+','.join(map(str,sorted(BASINS)))+') AND UPLAND_SKM >= 30'
    meta,_,wkb,cols = pyogrio.raw.read(db,layer=layer,columns=fields,
                                        bbox=box,where=where)
    lines = sh.from_wkb(wkb)
    assert meta['crs']=='EPSG:4326' and np.all(sh.get_num_geometries(lines)==1)
    bound = sh.total_bounds(lines)
    assert np.all(bound[:2]>box[:2]) and np.all(bound[2:]<box[2:])
    a = dict(zip(meta['fields'],cols))
    a['points'] = sh.get_coordinates(lines)
    a['off'] = np.r_[0,np.cumsum(sh.get_num_coordinates(lines))]
    return a


def stream_graph(a, old):
    paths,down,area,km,basin,headnode,endnode = ({} for _ in range(7))
    heads = defaultdict(list)
    for j,t in enumerate(a['STRM_ID']):
        i = int(t)
        path = a['points'][a['off'][j]:a['off'][j+1]]
        paths[i] = path
        down[i] = int(a['STRM_DN'][j])
        area[i] = float(a['UPLAND_SKM'][j])
        km[i] = float(a['LENGTH_KM'][j])
        basin[i] = int(a['MAIN_BAS'][j])
        headnode[i] = int(a['NODE_ID_UP'][j])
        endnode[i] = int(a['NODE_ID_DOWN'][j])
        heads[gridpoint(path[0])].append(i)
    assert set(basin.values())==BASINS
    for i,d in down.items():
        if d>0:
            assert d in down and endnode[i]==headnode[d] and basin[i]==basin[d]
            assert np.array_equal(paths[i][-1],paths[d][0])
    # A published polyline may collapse many same-rank source sections.
    retained = {}
    for key,(group,z,p) in old.items():
        seqs = []
        for i in heads[p[0]]:
            trace = []
            while i>0:
                trace.append(i)
                if gridpoint(paths[i][-1])==p[-1]:
                    seqs.append(trace)
                    break
                i=down[i]
        assert len(seqs)==1 and not retained.keys() & set(seqs[0]),key
        retained.update(dict.fromkeys(seqs[0],key))
    assert {basin[i] for i in retained} == BASINS
    assert all(d<=0 or d in retained for i,d in down.items() if i in retained)
    return paths,down,area,km,basin,retained


def gridpoint(p):
    return tuple(np.rint(p*SCALE).astype(int).tolist())


def components(src, old, minimum, heads_only):
    paths,down,area,km,basin,retained = src
    fresh = {i for i in paths if i not in retained and area[i]>=minimum}
    up = defaultdict(list)
    for i in sorted(fresh):
        assert down[i] in fresh or down[i] in retained
        up[down[i]].append(i)
    approved,skipped = {},[]
    for i in sorted(j for j in fresh if down[j] in retained):
        key = retained[down[i]]
        group,gate,p = old[key]
        tip = gridpoint(paths[i][-1])
        tree = [i]
        for k in tree:
            tree.extend(up[k])
        if tip not in p or (heads_only and tip!=p[0]):
            skipped.append((i,len(tree),sum(km[j]for j in tree)))
            continue
        # No nearest-point operation. A missing confluence drops the entire
        # unanchored part, including all its tributaries.
        approved[i] = (key,group,gate,p.index(tip),tree)
    assert sum(len(v[-1]) for v in approved.values())+sum(v[1]for v in skipped)==len(fresh)
    return approved,skipped,len(fresh)


def curves(src, old, roots, tolerance):
    paths,down,area,km,basin,retained = src
    gate,up,chain = {},defaultdict(list),{}
    for root,(_,group,z,_,tree) in roots.items():
        for i in tree:
            chain[i]=root
            gate[i]=max(984 if area[i]>40 else 1084,
                        z if down[i] in retained else gate[down[i]])
            up[down[i]].append(i)
    records=[]
    for i in sorted(chain):
        if len(up[i])==1 and gate[up[i][0]]==gate[i]:
            continue
        seq=[i]
        while down[seq[-1]] in chain:
            d=down[seq[-1]]
            if len(up[d])!=1 or gate[d]!=gate[i]:
                break
            seq.append(d)
        p=np.vstack([paths[i]]+[paths[j][1:]for j in seq[1:]])
        root=chain[i]
        key,group,_,n,_=roots[root]
        xy=reduce_path(p,tolerance)
        records.append(dict(xy=xy,raw=p,ids=seq,group=group,z=gate[i],root=root,
                            anchor=key,vertex=n,km=sum(km[j]for j in seq),
                            main=basin[i],to=down[seq[-1]]))
    assert len(chain)==sum(len(r['ids'])for r in records)
    return records


def reduce_path(path,tolerance):
    line=sh.LineString(path).simplify(tolerance,preserve_topology=False)
    q=np.rint(np.asarray(line.coords)*SCALE).astype('i4')
    q=q[np.r_[True,np.any(q[1:]!=q[:-1],axis=1)]]
    assert len(q)>=2
    assert tuple(q[0])==gridpoint(path[0]) and tuple(q[-1])==gridpoint(path[-1])
    return q


def conflicts(records,context):
    issues=[]
    geos=[sh.LineString(r['xy']) for r in records]
    ends=[{tuple(r['xy'][0]),tuple(r['xy'][-1])}for r in records]
    base=sh.STRtree(context)
    fresh=sh.STRtree(geos)
    for i,g in enumerate(geos):
        if not g.is_simple:
            issues.append((i,-1,'self'))
        for j in fresh.query(g,predicate='intersects'):
            if i>=j:
                continue
            hit=g.intersection(geos[j])
            shared=ends[i]&ends[j]
            if hit.length or hit.geom_type!='Point' or tuple(hit.coords[0]) not in shared:
                issues.append((i,int(j),'new',round(hit.length,3),hit.wkt[:84]))
        for j in base.query(g,predicate='intersects'):
            hit=g.intersection(context[j])
            if hit.length or hit.geom_type!='Point' or tuple(hit.coords[0])!=tuple(records[i]['xy'][-1]):
                issues.append((i,-1,'old',round(hit.length,3),hit.wkt[:84]))
    return issues


def encoded(records):
    data=[]
    for r in records:
        pts=r['xy']
        delta=np.diff(pts,axis=0,prepend=np.zeros((1,2),dtype='i4'))
        assert np.array_equal(np.cumsum(delta,axis=0),pts)
        data.append([r['group'],r['z'],delta.ravel().tolist()])
    return (json.dumps(data,separators=(',',':'))+'\n').encode('ascii')


def checked_output(records, old, context, src, roots, dropped, pool_size, args):
    paths,down,area,km,basin,retained=src
    ids={i for r in records for i in r['ids']}
    assert not ids.intersection(retained)
    assert len(ids)==sum(len(r['ids']) for r in records)
    starts={r['ids'][0]:r for r in records}
    joins={}
    for r in records:
        target=r['to']
        if target in retained:
            group,z,line=old[r['anchor']]
            pt=line[r['vertex']]
            if r['vertex']:
                joins.setdefault(r['anchor'],set()).add(r['vertex'])
        else:
            other=starts[target]
            pt=tuple(other['xy'][0])
            group,z=other['group'],other['z']
        assert group==r['group'] and z<=r['z'] and r['z']>=984
        assert pt==tuple(r['xy'][-1])
        assert all(basin[i]==basin[target] for i in r['ids'])
    issues=conflicts(records,context)
    if issues:
        raise ValueError('Unexpected crossings, overlaps or self-intersections: '+str(issues[:6]))
    data=encoded(records)
    dest=args.output
    dest.mkdir(parents=True,exist_ok=True)
    (dest/'plateau-heads.json').write_bytes(data)
    if not args.audit:
        return
    # Extra provenance is for review, not for the map payload.
    with (dest/'reaches.csv').open('w',encoding='utf8',newline='')as f:
        w=csv.writer(f)
        w.writerow('index basin minZoom mainBas sourceIds nextId terminalRoot publishedBlock publishedOrdinal vertexIndex rawKm headLon4 headLat4 endLon4 endLat4'.split())
        for k,r in enumerate(records):
            w.writerow([k,r['group'],r['z']/100,r['main'],'|'.join(map(str,r['ids'])),
                        r['to'],r['root'],*r['anchor'],r['vertex'],round(r['km'],3),
                        *r['xy'][0],*r['xy'][-1]])
    with (dest/'omitted.csv').open('w',encoding='utf8',newline='')as f:
        w=csv.writer(f)
        w.writerow('root nextId sourceCount rawKm block ordinal tipLon4 tipLat4'.split())
        for i,n,length in dropped:
            w.writerow([i,down[i],n,round(length,3),*retained[down[i]],*gridpoint(paths[i][-1])])
    def report(filename,value):
        (dest/filename).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    report('interior-anchors.json',{k+':'+str(i):sorted(nums)for (k,i),nums in sorted(joins.items())})
    pts=np.vstack([r['xy']for r in records])
    heads={p[0]for _,_,p in old.values()}-{p[-1]for _,_,p in old.values()}
    tips={tuple(r['xy'][-1])for r in records if r['to']in retained}
    not_advanced=sorted(heads-tips)
    report('results.json',dict(minArea=args.min_area,headsOnly=args.heads_only,
         oldCount=len(old),oldSourceCount=len(retained),oldStarts=len(heads),
         extended=len(heads&tips),remainingStarts=not_advanced,
         reviewedSources=pool_size,acceptedSources=len(ids),acceptedRoots=len(roots),
         rejectedRoots=len(dropped),rejectedSources=sum(n for i,n,v in dropped),
         rejectedKm=round(sum(v for i,n,v in dropped),3),
         rawKm=round(sum(km[i]for i in ids),3),rawKmOver115=round(sum(km[i] for i in ids if area[i]>=115),3),
         uniqueTerminals=len(tips),interiorTerminals=sum(len(v)for v in joins.values()),
         rawSectionsOver115=sum(area[i]>=115 for i in ids),checkedExistingLines=len(context),
         polylines=len(records),vertices=len(pts),bounds4=[*pts.min(0).tolist(),*pts.max(0).tolist()],
         byLevel=Counter(r['z']for r in records),byGroup=Counter(r['group']for r in records),
         bytes=len(data),gzip9=len(gzip.compress(data,compresslevel=9,mtime=0)),conflicts=issues))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--root',type=Path,default=Path.cwd())
    p.add_argument('--min-area',type=float,default=30)
    p.add_argument('--heads-only',action='store_true',help='Avoid attachments to interior vertices')
    p.add_argument('--audit',action='store_true',help='Write separate provenance and verification files')
    args=p.parse_args()
    if not 30<=args.min_area<=45:
        p.error('Select an upstream drainage area between 30 and 45 km²')
    old,context=published(args.root)
    src=stream_graph(read_source(args.source,old),old)
    roots,dropped,count=components(src,old,args.min_area,args.heads_only)
    records=curves(src,old,roots,.00018)
    checked_output(records,old,context,src,roots,dropped,count,args)
    print(len(records),'verified tributaries in',args.output)


if __name__=='__main__':
    main()
