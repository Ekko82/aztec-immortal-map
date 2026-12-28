"""Tongjiang, the Songhua–Amur junction at the scale of the atlas.

python tools/tongjiang.py fetch east.npz --west west.npz
python tools/tongjiang.py build east.npz STAGE --west west.npz

Modern river reference only. 2021 permanent surface water is neither a
historical shoreline nor a shipping lane. The source and dependency conventions
match tools/songhua.py, with scikit-image for paths through observed water.
© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data
(2021) processed by ESA WorldCover consortium. CC BY 4.0.
"""
from pathlib import Path
import argparse

WEST,NORTH=132,48
SCALE=12000
WINDOW=(0,1680,8160,5640)
UPPER=(31200,2048,36000,4992)
BLOCK='river_130_45_3'
MINOR='river_132_46_8'
WORLD='rworld_0_0'


def fetch(out,upstream):
    import songhua
    songhua.WEST,songhua.NORTH,songhua.WINDOW=WEST,NORTH,WINDOW
    songhua.URL=songhua.URL.replace('N42E126','N45E132')
    songhua.fetch(out)
    if upstream:
        songhua.WEST,songhua.WINDOW=WEST-3,UPPER
        songhua.URL=songhua.URL.replace('N45E132','N45E129')
        songhua.fetch(upstream)


def make(tile):
    import numpy as np
    import shapely as sh
    from scipy.ndimage import distance_transform_edt,gaussian_filter1d
    from skimage.graph import MCP_Geometric
    with np.load(tile)as src:
        assert tuple(src['origin'])==WINDOW[:2]
        wet=src['classes']==80
    left,top,right,bottom=WINDOW
    assert wet.shape==(bottom-top,right-left)
    # 3 rows by 4 columns, approximately square cells here. Prefer the
    # wider channels. Enforce the original full-resolution mask afterward.
    dy,dx=3,4
    x0=WEST+(left+.5)/SCALE
    y0=NORTH-(top+.5)/SCALE
    cos=np.cos(np.radians(47.7))
    def cell(pt):
        return round((y0-pt[1])*SCALE/dy),round((pt[0]-x0)*SCALE/dx)
    def coords(path):
        r,c=np.array(path).T
        return np.c_[x0+c*dx/SCALE,y0-r*dy/SCALE]
    m=wet[::dy,::dx]
    step=[dy*111200/SCALE,dx*111200*cos/SCALE]
    clearance=distance_transform_edt(m,sampling=step)
    weights=np.where(m,1+(230/(clearance+15))**2,np.inf)
    # Fixed points are existing source vertices already in open water.
    west=cell((132.1092,47.7015))
    south=cell((132.3902,47.5356))
    east=cell((132.6333,47.8343))
    north=cell((132.2905,47.7517))
    small=cell((132.262,47.7062))
    inlet=cell((132.3368,47.6894))
    # Pick the widest confirmed open-water node in the surveyed
    # confluence, not the story marker or a guessed river mouth.
    r,c=cell((132.48,47.725))
    v,u=cell((132.552,47.69))
    patch=clearance[r:v,c:u]
    point=tuple(np.array([r,c])+np.unravel_index(patch.argmax(),patch.shape))
    main=MCP_Geometric(weights,sampling=step)
    main.find_costs([point],[west,south,north,small,inlet,east])
    def trace(cell):
        p=main.traceback(cell)[::-1]
        assert m[tuple(np.asarray(p).T)].all()
        return p
    amur=trace(west)
    exit_path=trace(east)[::-1]
    def branch(start):
        p=trace(start)
        join=next(i for i,x in enumerate(p)if x in nodes)
        return p[:join+1],nodes[p[join]]
    nodes={q:i for i,q in enumerate(amur)}
    song,j=branch(south)
    upper,n=branch(north)
    lower,k=branch(small)
    side,h=branch(inlet)
    assert j==len(amur)-1 and k<n<j
    # The old westward meander is separated by dry gaps in class 80.
    # Keep the connected braid around the island, on its own later level.
    # Follow the narrow braid at native resolution to avoid skipping it.
    west_in=(amur[k][0]*dy,amur[k][1]*dx)
    east_in=(inlet[0]*dy,inlet[1]*dx)
    top,left=west_in[0]-110,west_in[1]-125
    clip=wet[top:east_in[0]+110,left:east_in[1]+1]
    cells=[(r-top,c-left)for r,c in [west_in,east_in]]
    room=distance_transform_edt(clip)
    cost=np.where(clip,1+7/(room+1),np.inf)
    side_graph=MCP_Geometric(cost,sampling=[1.,cos])
    side_graph.find_costs([cells[0]],[cells[1]])
    path=side_graph.traceback(cells[1])
    braid=[((r+top)/dy,(c+left)/dx)for r,c in path[:-1]]+side
    g=k
    left,top=WINDOW[:2]
    assert g<h and len(set(braid))==len(braid),(g,h,len(braid),len(set(braid)))
    anchors={'west':(132.1092,47.7015),'south':(132.3902,47.5356),
             'north':(132.2905,47.7517),'small':(132.262,47.7062),
             'exit':(132.6333,47.8343)}
    raw={'west':amur,'south':song,'north':upper,'small':lower,'exit':exit_path,'braid':braid}
    paths={}
    for name,p in raw.items():
        pts=coords(p)
        if name=='exit':pts[-1]=anchors[name]
        elif name!='braid':pts[0]=anchors[name]
        pins=sorted({0,len(pts)-1}|({k,n,g,h}if name=='west'else set()))
        line=[]
        for a,b in zip(pins,pins[1:]):
            segment=pts[a:b+1]
            sigma=1.15 if name in ('braid','north','small') else 3.
            adjusted=gaussian_filter1d(segment,sigma,axis=0,mode='nearest')
            adjusted[0],adjusted[-1]=segment[0],segment[-1]
            approx=sh.LineString(adjusted).simplify(.00005 if name=='braid'else .00014)
            line.extend(list(approx.coords)[1 if line else 0:])
        paths[name]=np.array(line)
    for name,arr in paths.items():
        p=sh.LineString(np.round(arr,4))
        assert p.is_simple,name
        xy=sh.get_coordinates(sh.segmentize(p,.000035))
        rows=np.floor((NORTH-xy[:,1])*SCALE-top).astype(int)
        cols=np.floor((xy[:,0]-WEST)*SCALE-left).astype(int)
        dry=np.count_nonzero(~wet[rows,cols])
        print(name,len(arr),arr[0],arr[-1],dry,'dry of',len(xy))
        if name!='braid':assert dry==0
        else:
            # Native class pixels are ~6 x 9 m, the packed grid is
            # ~7.5 x 11 m. A curve on a diagonal edge may round one
            # pixel away. Require neighbouring water for every sample.
            for r,c in zip(rows,cols):
                assert wet[r-1:r+2,c-1:c+2].any()
    return paths


# Existing upstream survey nodes. Keep all river reaches outside the
# confluence and the lead-in to each first verified wet crossing.
START={'west':(1320568,477152),'south':(1322978,474722),
       'north':(1321453,477786),'small':(1321817,476689)}
END=(1326333,478343)


def item(rows,xy,scale,which=0,tag=None):
    if xy==START['west']:
        # Derive the stream division from the preceding reach. The old
        # dividing point was on dry land, not a confluence.
        i=item(rows,(1319130,476851),scale,0,1003)
        xy=tuple(round(c*10000/scale)for c in rows[i][1][-1])
    matches=[i for i,(t,p) in enumerate(rows) if (tag is None or t==tag)
             and max(abs(a*10000/scale-b) for a,b in zip(p[which],xy))<3.1]
    if len(matches)!=1:raise ValueError(('Unexpected river node',xy,matches))
    return matches[0]


def update(blocks,curves):
    import numpy as np
    from vectors import SCALES
    def quant(xy,scale):
        data=[]
        for u,v in np.rint(xy*scale).astype(int):
            pt=int(u),int(v)
            if not data or data[-1]!=pt:data.append(pt)
        return data
    fine={k:quant(v,10000) for k,v in curves.items()}
    prefix={}
    for name,head in START.items():
        rows=blocks[MINOR if name=='small' else BLOCK]
        t,p=rows[item(rows,head,10000)]
        prefix[name]=p[:p.index(fine[name][0])]
    for key in (BLOCK,WORLD):
        rows=blocks[key]
        factor=SCALES[key.split('_')[0]]
        # Traverse backwards from the preserved east contact, taking
        # only old grade-3 reaches up to the two named input nodes.
        last=item(rows,END,factor,-1,1003)
        starts={item(rows,START[k],factor,0,1003) for k in ('west','south')}
        remove=set()
        todo=[last]
        while todo:
            i=todo.pop()
            if i in remove:continue
            remove.add(i)
            if i not in starts:
                parents=[j for j,(t,line)in enumerate(rows)if t==1003 and line[-1]==rows[i][1][0]]
                if not parents:raise ValueError('Old Amur network changed')
                todo.extend(parents)
        assert starts<=remove and len(remove)in (3,25),(key,len(remove))
        combined=[]
        for name in ('west','south','exit'):
            p=quant(curves[name],factor)
            if name=='exit':p[-1]=rows[last][1][-1]
            else:
                start=item(rows,START[name],factor)
                lead=quant(np.array(prefix[name])/10000,factor)
                lead[0]=rows[start][1][0]
                p=lead+p
            combined.append((1003,p))
        assert combined[0][1][-1]==combined[1][1][-1]==combined[2][1][0]
        if key==BLOCK:
            for name,k in [('north',BLOCK),('small',MINOR)]:
                stream=blocks[k]
                i=item(stream,START[name],factor)
                stream[i]=(stream[i][0],prefix[name]+fine[name])
                assert stream[i][1][-1] in combined[0][1]
            minor=(607,fine['braid'])
            assert minor[1][0] in combined[0][1] and minor[1][-1] in combined[0][1]
            if minor in rows:remove.add(rows.index(minor))
            combined.append(minor)
        first=min(remove)
        blocks[key]=rows[:first]+combined+[p for i,p in enumerate(rows[first:],first)if i not in remove]
    return blocks


def amend_guide(story,guides,rows=None):
    """Apply to the route after SWORD regeneration, using the visible line."""
    import shapely as sh
    from build import DATA,jread
    from vectors import decode
    from ming_rivers import parts
    if rows is None:
        body=parts(jread(DATA/'pack-index.json'),{BLOCK})[BLOCK]
        rows=list(decode(body))
    south=rows[item(rows,START['south'],10000)][1]
    east=rows[item(rows,END,10000,-1)][1]
    assert south[-1]==east[0]
    next_part=rows[item(rows,END,10000)][1]
    route=guides['routes'][3]
    path=route['path'][0]
    # Preserve the exact adjacent station-leg vertices. The projected
    # waypoint and its short access line move, not the story marker.
    a=path.index([132.39019,47.53558])
    b=path.index([132.63923,47.84602],a)
    arc=south[south.index((1323902,475356))+1:]+east[1:]+next_part[1:3]
    pts=[path[a]]+[[x/10000,y/10000] for x,y in arc]+[path[b]]
    g=sh.LineString(pts)
    town=story['P'][264]['co']
    q=g.interpolate(g.project(sh.Point(town)))
    bank=[round(q.x,5),round(q.y,5)]
    if bank not in pts:
        i=min(range(len(pts)-1),key=lambda i:sh.LineString(pts[i:i+2]).distance(q))
        pts.insert(i+1,bank)
    assert sh.LineString(pts).is_simple
    path[a:b+1]=pts
    access,=[p for p in route['access']if p[-1]==town]
    access[0]=bank
    print('Route 4',a,b,len(pts),'bank',bank)


def upper(blocks,tile,upstream):
    """Keep the measured tributary contact at 131.913,47.6851."""
    import numpy as np
    import shapely as sh
    from scipy.ndimage import distance_transform_edt,gaussian_filter1d
    from skimage.graph import MCP_Geometric
    from vectors import SCALES
    l,t,r,b=UPPER
    with np.load(upstream) as left,np.load(tile) as right:
        assert tuple(left['origin'])==(l,t) and left['classes'].shape==(b-t,r-l)
        wet=np.hstack((left['classes'],right['classes'][t-WINDOW[1]:b-WINDOW[1],:1500]))==80
    x0,y0=WEST-3+l/SCALE,NORTH-t/SCALE
    cos=np.cos(np.radians(47.7))
    def trace(u,v):
        left=int((u[0]-x0)*SCALE)-70
        right=int((v[0]-x0)*SCALE)+70
        top=int((y0-47.775)*SCALE)
        bottom=int((y0-47.625)*SCALE)
        dy,dx=3,4
        m=wet[top:bottom:dy,left:right:dx]
        clearance=distance_transform_edt(m,sampling=[dy*111200/SCALE,dx*111200*cos/SCALE])
        weights=np.where(m,1+(230/(clearance+15))**2,np.inf)
        solver=MCP_Geometric(weights,sampling=[dy,dx*cos])
        def cell(q):
            return round(((y0-q[1])*SCALE-top-.5)/dy),round(((q[0]-x0)*SCALE-left-.5)/dx)
        a,b=cell(u),cell(v)
        solver.find_costs([a],[b])
        row,col=np.array(solver.traceback(b)).T
        xy=np.c_[x0+(col*dx+left+.5)/SCALE,y0-(row*dy+top+.5)/SCALE]
        xy=gaussian_filter1d(xy,3.,axis=0,mode='nearest')
        xy[0],xy[-1]=u,v
        g=sh.LineString(np.round(sh.get_coordinates(sh.LineString(xy).simplify(.00014)),4))
        pts=sh.get_coordinates(sh.segmentize(g,.000035))
        assert g.is_simple and wet[((y0-pts[:,1])*SCALE).astype(int),((pts[:,0]-x0)*SCALE).astype(int)].all()
        print('upstream',u,v,len(pts),'wet probes')
        return list(g.coords)
    a=trace((131.771,47.6781),(131.913,47.6851))
    b=trace((131.913,47.6851),(132.1092,47.7015))
    k=min(range(len(b)),key=lambda i:abs(b[i][0]-132.0568))
    for name in BLOCK,WORLD:
        rows=blocks[name]
        scale=SCALES[name.split('_')[0]]
        def points(path):
            return [(round(x*scale),round(y*scale))for x,y in path]
        i=item(rows,(1317710,476781),scale,0,1003)
        j=item(rows,(1319130,476851),scale,0,1003)
        h=item(rows,START['west'],scale,0,1003)
        p,q,s=[rows[index][1] for index in (i,j,h)]
        assert p[-1]==q[0] and q[-1]==s[0]
        cut=s.index(points([b[-1]])[0])
        rows[i]=1003,[p[0]]+points(a[1:-1])+[q[0]]
        rows[j]=1003,[q[0]]+points(b[1:k+1])
        rows[h]=1003,points(b[k:-1])+s[cut:]


def build(tile,stage,upstream):
    from build import DATA,jread,compact
    from ming_rivers import parts,publish
    from vectors import decode
    from paths import check
    index=jread(DATA/'pack-index.json')
    blocks={k:list(decode(v)) for k,v in parts(index,{WORLD,BLOCK,MINOR}).items()}
    update(blocks,make(tile))
    if upstream:upper(blocks,tile,upstream)
    guides=jread(DATA/'guides.json')
    story=jread(DATA/'story.json')
    amend_guide(story,guides,blocks[BLOCK])
    check(story,jread(DATA/'navigation.json'),guides)
    publish(stage,index,blocks)
    (stage/'data/guides.json').write_bytes(compact(guides).encode())


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='action',required=True)
    get=sub.add_parser('fetch')
    get.add_argument('tile',type=Path)
    get.add_argument('--west',type=Path)
    cmd=sub.add_parser('build')
    cmd.add_argument('tile',type=Path)
    cmd.add_argument('stage',type=Path)
    cmd.add_argument('--west',type=Path)
    args=p.parse_args()
    if args.action=='fetch':fetch(args.tile,args.west)
    else:build(args.tile,args.stage,args.west)
