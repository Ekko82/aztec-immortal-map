"""Rebuild eight Natural Earth joins against modern SWORD v17c centre lines.
Run against data/ from the unmodified v1.8.0 release. Output is staged separately.
Inputs: original Natural Earth 1:10m rivers, atlas packs, SWORD v17c EU23 and AS43
(https://doi.org/10.5281/zenodo.23870877, CC BY 4.0). Indices are zero-based.
All points in 'insert' use the atlas river scale 10000. SWORD is modern, not
evidence that historic channels had these exact positions or were navigable.
"""
from pathlib import Path
import argparse, json, math
from hashlib import sha256
from vectors import decode, encode, SCALES
from build import jread, compact
import numpy as np
import shapefile
import shapely as sh
from shapely.ops import substring

# slug, description, arc A, NE feature.part, arc B, NE feature.part, source,
# final end of B to replace (None = retain both ends of B as the main stem),
# survey feature sequences. A flows out through its last vertex in all cases.
CASES=[
 ('marne','马恩河汇入塞纳河','river_5_45_3:1','811.0','river_0_45_3:7','978.0','eu23',None,[[3023],[2868],[2867]]),
 ('jing','泾河汇入渭河','river_105_35_3:2','269.0','river_100_30_3:1','260.0','as43',None,[[965],[1038],[964]]),
 ('yalong','雅砻江汇入金沙江','river_95_30_3:1','455.0','river_95_25_3:7','760.1','as43',None,[[12397],[12753],[12396]]),
 ('malian','马莲河汇入泾河','river_105_35_3:0','67.0','river_105_35_3:2','269.0','as43',None,[[1027],[1004],[1003]]),
 ('elbe','易北河同一要素分段','river_15_50_3:2','954.1','river_10_50_3:1','954.2','eu23','head',[[5015]]),
 ('dordogne','多尔多涅河同一要素分段','river_0_45_3:1','821.1','river_0_40_3:2','821.0','eu23','head',[[1832,1831,1830,1829,1828]]),
 ('jinsha','金沙江上游同一要素分段','river_95_30_3:7','760.0','river_95_25_3:7','760.1','as43','head',[[12848,12847,12846]]),
 ('han','汉水中上游同一要素分段','river_105_30_3:2','552.0','river_110_30_3:5','552.2','as43','end',[[5620,5619,5618]]),
]
def xy(coords):
    a=np.asarray(coords,dtype=float)
    a[:,1]=np.degrees(np.arcsinh(np.tan(np.radians(a[:,1]))))
    return a
def geo(line):
    a=sh.get_coordinates(line)
    a[:,1]=np.degrees(np.arctan(np.sinh(np.radians(a[:,1]))))
    return a
def lonlat(point):return np.round(geo(point)[0],8).tolist()
def quant(line):
    result=[]
    for pt in np.rint(geo(line)*10000).astype('i4').tolist():
        if not result or result[-1]!=pt:result.append(pt)
    return result
def measured(line,other,last=True):
    pts=[q for q in sh.get_parts(sh.intersection(line,other)) if q.geom_type=='Point' and not q.is_empty]
    if not pts:raise ValueError('No measured intersection')
    return (max if last else min)(pts,key=line.project)
def source(branches,reader,code):
    meta=[];routes=[]
    for indices in branches:
        pts=[];m=[]
        for i in indices:
            rec=reader.shape(i)
            if len(rec.parts)!=1:raise ValueError('Multipart survey')
            q=rec.points[::-1];r=dict(index=i)
            if code=='as43':
                info=reader.record(i,fields=['reach_id','rid_dn_m','type','lakeflag','river_name'])
                r.update(reach=int(info.reach_id),next=int(info.rid_dn_m or 0),lake=info.lakeflag,type=info.type,name=info.river_name)
                assert r['lake']==0 and r['type']==1, r
                if m:assert m[-1]['next']==r['reach']
            if pts:assert tuple(pts[-1])==tuple(q[0])
            pts.extend(q if not pts else q[1:]);m.append(r)
        meta.append(m);routes.append(sh.LineString(xy(pts)))
    if len(routes)==3:
        assert routes[0].coords[-1]==routes[1].coords[-1]==routes[2].coords[0]
        if code=='as43':assert meta[0][-1]['next']==meta[1][-1]['next']==meta[2][0]['reach']
    return routes,meta
def window(points,old,left,right,insert):
    # Integer edits refer to the ORIGINAL (before all cases) row, never to a
    # previously shortened line. This also supports two distant edits on one row.
    chain=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(np.array(old.coords),axis=0),axis=1))]
    lo=0 if left is None else int(np.searchsorted(chain,old.project(left)-1e-11))
    hi=len(chain) if right is None else int(np.searchsorted(chain,old.project(right)+1e-11,'right'))
    if lo>0 and points[lo-1]==insert[0]:lo-=1
    if hi<len(chain) and points[hi]==insert[-1]:hi+=1
    if not (lo<=hi and len(insert)>=2):raise ValueError((lo,hi,insert))
    return dict(start=lo,stop=hi,insert=insert)
def read(data,decode):
    keys={p.split(':')[0] for c in CASES for p in [c[2],c[4]]}
    store={}
    for pack,parts in json.loads((data/'pack-index.json').read_bytes()).items():
        if not any(k in keys for k,n in parts):continue
        pos=0
        with (data/'packs'/(pack+'.bin')).open('rb') as f:
            for k,n in parts:
                if k in keys:
                    f.seek(pos)
                    store[k]=[(t,[list(p) for p in q]) for t,q in decode(f.read(n))]
                pos+=n
    assert set(store)==keys
    return store
def pick(records,key0,marker,ne):
    i,j=map(int,marker.split('.'));f=ne.shape(i)
    orig=np.split(np.array(f.points),list(f.parts[1:]))[j]
    expected=np.rint(orig[[0,-1]]*10000).astype('i4').tolist()
    name,n=key0.split(':');index=int(n)
    hits=[i for i,(_,p) in enumerate(records[name]) if [p[0],p[-1]]==expected]
    if hits!=[index]:raise ValueError((key0,expected,hits))
    tag,pts=records[name][index]
    line=sh.LineString(xy(np.array(pts)/10000))
    meta=dict(key=name,row=index,tag=int(tag),count=len(pts),head=pts[0],end=pts[-1],ne=marker,rivernum=int(ne.record(i,fields=['rivernum']).rivernum))
    return meta,pts,line,sh.LineString(xy(orig))
def proposal(case,records,ne,surveys):
    slug,desc,keya,ma,keyb,mb,code,side,seq=case
    am,a,A,X=pick(records,keya,ma,ne)
    bm,b,B,Y=pick(records,keyb,mb,ne)
    assert am['tag']%100>=bm['tag']%100
    p=sh.Point(A.coords[-1]);per=111195.08*math.cos(math.radians(a[-1][1]/10000))
    routes,evidence=source(seq,surveys[code],code)
    U=routes[0];pi=measured(U,A)
    if slug=='jing':
        # The last NE/Jing crossing lies just 17 metres above the junction.
        # Its incoming NE segment crosses the measured Wei another 70 m west.
        # Start at the preceding measured intersection to keep a single node.
        pts=sorted((q for q in sh.get_parts(U.intersection(A)) if q.geom_type=='Point'),key=U.project)
        assert len(pts)>=2 and (U.length-U.project(pts[-1]))*per<25
        pi=pts[-2]
    if side is None:
        V,W=routes[1:]
        pin=sh.Point(U.coords[-1]);lu=measured(V,B);rv=measured(W,B,False)
        reachA=substring(U,U.project(pi),U.length)
        reachB=substring(V,V.project(lu),V.length)
        reachC=substring(W,0,W.project(rv))
        if slug=='jing':
            # Last ~42 m of incoming 1038 and 965 are the same centreline.
            # The former retains one sample missing in the latter. Use that
            # sample as the confluence and keep the shared tail exactly once.
            # Independent rounding would otherwise leave a narrow triangle.
            point=sh.Point(V.coords[-2])
            gap=point.distance(U)*per
            assert gap<.1 and 35<point.distance(pin)*per<50
            onA=U.project(point)
            assert onA>U.project(pi)
            reachA=substring(U,U.project(pi),onA)
            assert quant(reachA)[-1]==quant(point)[0]
            pin=point
        trunk=quant(reachB)+quant(reachC)[1:]
        if B.project(lu)>B.project(rv):lu,rv,trunk=rv,lu,trunk[::-1]
        newB=window(b,B,lu,rv,trunk)
        anchors=[pi,lu,rv];lengthB=(reachB.length+reachC.length)*per
    else:
        assert am['rivernum']==bm['rivernum'] and ma.split('.')[0]==mb.split('.')[0]
        po=measured(U,B,False)
        lo,hi=U.project(pi),U.project(po)
        assert hi>lo
        section=substring(U,lo,hi)
        tip=sh.Point(B.coords[0 if side=='head' else -1])
        # The division point, like the rest of the splice, belongs to the survey.
        near=sh.Point((np.array(p.coords[0])+tip.coords[0])/2)
        pxy=np.array(section.coords)[1:-1]
        pin=sh.Point(pxy[np.argmin(np.linalg.norm(pxy-near.coords[0],axis=1))])
        reachA=substring(U,lo,U.project(pin))
        reachB=substring(U,U.project(pin),hi)
        newB=window(b,B,None,po,quant(reachB)) if side=='head' else window(b,B,po,None,quant(reachB)[::-1])
        anchors=[pi,po];lengthB=reachB.length*per
    am.update(window(a,A,pi,None,quant(reachA)))
    bm.update(newB)
    point=quant(pin)[0]
    assert point==am['insert'][-1] and point in bm['insert']
    return dict(id=slug,description=desc,mode=side or 'junction',survey=code,reachChains=evidence,
        inputGapM=round(p.distance(B)*per,1),rawGapM=round(sh.Point(X.coords[-1]).distance(Y)*per,1),
        joins=point,junction=lonlat(pin),intersections=[lonlat(k) for k in anchors],
        **(dict(sharedMetres=round(sh.Point(U.coords[-1]).distance(pin)*per,2),
                separationMetres=round(gap,5),sharedEnd=lonlat(sh.Point(U.coords[-1]))) if slug=='jing' else {}),
        surveyLengthsM=[round(reachA.length*per,1),round(lengthB,1)],edits=[am,bm])
def apply(rows,cases,split=True):
    """Map key -> [(tag,integer points)]. Return updated rows without modifying the input.
    Splitting and appending at confluences preserves existing record ordinals and makes
    bankCurve keep the common vertex fixed. Rebuild the usual extents and counts afterwards.
    """
    by={};cuts={}
    for case in cases:
        for which,edit in enumerate(case['edits']):
            k=(edit['key'],edit['row']);by.setdefault(k,[]).append(edit)
            if split and which==1 and case['mode']=='junction':cuts.setdefault(k,[]).append(tuple(case['joins']))
    result={k:list(v) for k,v in rows.items()}
    for loc in sorted(by):
        k,i=loc;tag,original=rows[k][i]
        p=list(map(tuple,original));stop=len(p)
        for e in sorted(by[loc],key=lambda a:-a['start']):
            assert (int(tag),len(original),list(original[0]),list(original[-1]))==(e['tag'],e['count'],e['head'],e['end'])
            assert e['stop']<=stop
            p[e['start']:e['stop']]=list(map(tuple,e['insert']));stop=e['start']
        assert len(p)>=2 and all(u!=v for u,v in zip(p,p[1:]))
        nodes=[0]+sorted(p.index(v) for v in cuts.get(loc,[]))+[len(p)-1]
        assert all(x<y for x,y in zip(nodes,nodes[1:]))
        result[k][i]=tag,p[:nodes[1]+1]
        for x,y in zip(nodes[1:],nodes[2:]):
            result[k].append((tag,p[x:y+1]))
    return result
def build(data,ne,eu23,as43,decode):
    rows=read(data,decode)
    with shapefile.Reader(str(ne),encodingErrors='replace') as r,shapefile.Reader(str(eu23)) as eu,shapefile.Reader(str(as43),encodingErrors='replace') as a:
        results=[proposal(case,rows,r,dict(eu23=eu,as43=a)) for case in CASES]
    return rows,results

def apply_coarse(rows,edits):
    out=list(rows)
    for q in edits:
        i=q['row'];tag,pts=out[i]
        assert tag==q['tag'] and tuple(pts[0])==tuple(q['head']) and tuple(pts[-1])==tuple(q['end'])
        pts=list(map(tuple,pts))
        x=q['pos']
        pts[x]=tuple(q['point'])
        assert all(a!=b for a,b in zip(pts,pts[1:]))
        out[i]=(tag,pts)
    return out

def stage(data,ne,eu23,as43,output):
    rows,cases=build(data,ne,eu23,as43,decode)
    changes=apply(rows,cases)
    files=jread(data/'pack-index.json')
    bounds=jread(data/'river-extents.json')
    packets={}
    layers={l:jread(data/'mobile'/l/'index.json') for l in ('river','rworld')}
    def put(key,values):
        layer=key.split('_')[0]
        blob=encode(values)
        vertices=[p for _,pts in values for p in pts]
        if layer=='river':
            xs,ys=zip(*vertices)
            bounds[key[6:]]=[v/SCALES[layer] for v in [min(xs),min(ys),max(xs),max(ys)]]
        row,=[r for r in layers[layer] if '_'.join(map(str,r[:-2]))==key.split('_',1)[1]]
        row[-2:]=[len(blob),len(vertices)]
        packets[key]=blob
    for k,r in changes.items():
        put(k,r)
    # In the simplified world overview only the three same-river pairs
    # exist as distinct fragments. Move each pair to the common surveyed
    # point at the coarser precision. No high zoom bends are copied here.
    joins=[]
    for name,parts in list(files.items()):
        if not any(k in packets or k=='rworld_0_0' for k,n in parts):continue
        src=(data/'packs'/(name+'.bin')).read_bytes()
        assert sha256(src).hexdigest()[:16]==name.split('-')[1]
        blob=bytearray();info=[];i=0
        for key,size in parts:
            b=src[i:i+size];i+=size
            if key=='rworld_0_0':
                rr=list(decode(b))
                for case in cases:
                    if case['mode']=='junction' or case['edits'][0]['tag']%100>5:continue
                    target=np.rint(np.array(case['junction'])*SCALES['rworld']).astype(int).tolist()
                    for order,edit in enumerate(case['edits']):
                        orig=np.array([edit['head'],edit['end']])/SCALES['river']
                        j,=[n for n,(_,p) in enumerate(rr) if np.max(np.abs(np.array([p[0],p[-1]])/SCALES['rworld']-orig))<.000301]
                        t,p=rr[j]
                        pos=-1 if not order or case['mode']=='end' else 0
                        joins.append(dict(id=case['id'],row=j,tag=t,head=p[0],end=p[-1],pos=pos,point=target))
                assert len(joins)==6
                put(key,apply_coarse(rr,joins))
            b=packets.get(key,b)
            blob.extend(b);info.append([key,len(b)])
        new=name.split('-')[0]+'-'+sha256(blob).hexdigest()[:16]
        (output/'packs').mkdir(parents=True,exist_ok=True)
        (output/'packs'/(new+'.bin')).write_bytes(blob)
        del files[name]
        files[new]=info
    for key,item in [('pack-index',files),('river-extents',bounds),('cases',cases),('overview',joins)]+[
            ('mobile/'+l+'/index',rows)for l,rows in layers.items()]:
        path=output/(key+'.json')
        path.parent.mkdir(exist_ok=True,parents=True)
        path.write_text(compact(item)+'\n',encoding='utf-8',newline='\n')
    print('Connected',len(cases),'sites in',len(changes),'detail blocks and',len(joins)//2,'overview pairs.')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ('data','ne','eu23','as43','output'):
        parser.add_argument(arg,type=Path)
    stage(**vars(parser.parse_args()))
