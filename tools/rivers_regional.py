"""Regional surveys, an ice mask for modelled headwaters and historical inflows."""
from collections import defaultdict
from contextlib import ExitStack
from functools import lru_cache
import gzip
import json
import math

import numpy as np
import rasterio
from rasterio.windows import Window
from scipy.spatial import cKDTree
import shapely as sh
from shapely.ops import substring
from rivers_fetch import ICE_TILES


def locate(folder,name):
    for home in (folder,folder/'polar',folder/'cover',folder/'dem'):
        f=home/name
        if f.exists():return f
    raise FileNotFoundError(name)


def metres(p):
    return np.array([111195*math.cos(math.radians(p[1])),111195.])


class Shores:
    def __init__(self,base,decode):
        self.base=base
        self.decode=decode
        rings=list(decode(base,'water',(0,0)))
        self.basin=sh.union_all([sh.Polygon(p) for t,p in rings if t==3])
        self.lakes=sh.STRtree([sh.Polygon(p) for t,p in rings if t==0])
        self.stats=defaultdict(int)

    @lru_cache(8)
    def tile(self,w,s):
        return sh.STRtree([sh.Polygon(p) for _,p in self.decode(self.base,'coast',(w,s))])

    def gap(self,pt):
        x,y=pt
        w,s=int(x//5)*5,int(y//5)*5
        land=self.tile(w,s)
        point=sh.Point(pt)
        if len(land.query(point,predicate='within'))%2==0:return 0,None
        # Only search for short cartographic discrepancies. Clip lines along
        # a tile edge have no physical meaning and cannot count as a coast.
        scale=metres(pt)
        window=sh.box(x-.04,y-.009,x+.04,y+.009)
        best=math.inf
        goal=None
        for i in land.query(window):
            ring=land.geometries[i].exterior
            if not ring.intersects(window):continue
            if min(x-w,y-s,w+5-x,s+5-y)<.04:
                ring=ring.intersection(window).difference(sh.box(w,s,w+5,s+5).boundary)
            if ring.is_empty:continue
            nearest=sh.get_coordinates(sh.shortest_line(point,ring))[-1]
            dist=np.linalg.norm((nearest-pt)*scale)
            if dist<best:goal=nearest;best=dist
        return best,goal

    def coast(self,p,limit=500):
        gap,target=self.gap(p[-1])
        if gap==0:
            self.stats['atSea']+=1
            return p
        if len(self.lakes.query(sh.Point(p[-1]),predicate='within'))%2:
            self.stats['atLake']+=1
            return p
        if gap>limit:
            self.stats['inlandOrUnresolved']+=1
            return p
        # A short overlap under the land clip prevents rounding to the dry
        # side. Never extend to a distant shore or infer a missing estuary.
        self.stats['adjusted']+=1
        return np.vstack((p,target+(target-p[-1])*min(.5,10/max(.1,gap))))

    def shield_islands(self,lines):
        # The viewer paints lakes after rivers. A centreline crossing an
        # island would reappear on land unless hidden in that interval.
        holes=[]
        for p in self.lakes.geometries:
            if len(self.lakes.query(p,predicate='within'))>1:holes.append(p)
        islands=sh.STRtree(holes)
        for tag,p in lines:
            line=sh.LineString(p)
            hits=islands.query(line,predicate='dwithin',distance=.00008)
            if not len(hits):
                yield tag,p
                continue
            mask=sh.union_all(islands.geometries[hits]).buffer(.00017)
            for part in sh.get_parts(line.difference(mask)):
                if part.geom_type=='LineString' and not part.is_empty:
                    yield tag,np.asarray(part.coords)


def snow(work,paths,down,zoom,parents,a):
    """Remove continuous snowfield prefixes, never an internal flow segment."""
    active=np.flatnonzero(zoom<99)
    x=a['x'][active];y=a['y'][active]
    check=(x>=-153)&(x<-135)&(y>=58.4)&(y<64.2)
    index=active[check]
    samples={}
    blocks=defaultdict(list)
    for i in index.tolist():
        path=sh.LineString(paths[i])
        # 1/900 degree is about 60–124 m at these latitudes.
        xy=np.asarray(sh.segmentize(path,1/900).coords)
        samples[i]=np.zeros(len(xy),bool)
        for j,(lon,lat) in enumerate(np.rint(xy*12000).astype('i4')):
            w=lon//36000*3
            s=lat//36000*3
            tile=f'N{s:02d}W{-w:03d}'
            if tile not in ICE_TILES:continue
            col,row=lon-w*12000,(s+3)*12000-lat
            blocks[tile,col//1024,row//1024].append((i,j,col,row))
    with ExitStack() as stack:
        handles={key:stack.enter_context(rasterio.open(locate(work,key+'.tif'))) for key in ICE_TILES}
        for (key,_,_),points in blocks.items():
            src=handles[key]
            _,_,xs,ys=np.array(points).T
            left=max(0,xs.min()-36);top=max(0,ys.min()-36)
            width=min(src.width,xs.max()+36)-left
            height=min(src.height,ys.max()+36)-top
            data=src.read(1,window=Window(left,top,width,height))
            for i,j,c,r in points:
                x0,y0=c-left,r-top
                cell=data[max(y0-12,0):y0+12,max(x0-12,0):x0+12]
                if np.count_nonzero(cell==80)>.04*cell.size:continue
                if np.count_nonzero(cell==70)>=.5*cell.size:
                    samples[i][j]=True
                elif np.count_nonzero((cell==70)|(cell==60))>=.90*cell.size:
                    nearby=data[max(y0-36,0):y0+36,max(x0-36,0):x0+36]
                    samples[i][j]=np.count_nonzero(nearby==70)>=.55*nearby.size
    # A tributary from outside a surveyed tile protects the entire trunk.
    queue=[i for i in samples if i not in parents]
    dropped=trimmed=0
    for i in queue:
        ice=samples[i]
        if not ice.all():
            j=np.flatnonzero(~ice)[0]-1
            if j>0:
                line=sh.LineString(paths[i])
                xy=np.asarray(sh.segmentize(line,1/900).coords)
                at=line.project(sh.Point(xy[j]))
                if 0<at<line.length:
                    paths[i]=np.asarray(substring(line,at,line.length).coords)
                    trimmed+=1
            continue
        zoom[i]=99
        dropped+=1
        j=int(down[i])
        if j in samples and all(zoom[p]==99 for p in parents[j]):queue.append(j)
    # This terminal cell enters Icy Bay through a calving front. It has only
    # snow/ice and sea pixels; no open river remains after the headwater cut.
    tide=2450954-1
    if zoom[tide]<99 and all(zoom[p]==99 for p in parents.get(tide,())):
        assert down[tide]<0
        zoom[tide]=99
        dropped+=1
    return {'removed':dropped,'trimmed':trimmed}


def branch_records(work,name):
    with gzip.open(work/(name+'.json.gz')) as src:return json.load(src)['features']


def fwa_data(work,name):
    groups=defaultdict(list)
    for feature in branch_records(work,name):
        props=feature['properties']
        groups[props['BLUE_LINE_KEY']].append((props['DOWNSTREAM_ROUTE_MEASURE'],
            props['GNIS_NAME'],np.asarray(feature['geometry']['coordinates'])[:,:2]))
    for key,rows in groups.items():
        rows.sort(key=lambda v:v[0])
        if rows[0][0]>.01:continue
        if not all(np.allclose(a[2][-1],b[2][0],rtol=0,atol=.000001) for a,b in zip(rows,rows[1:])):continue
        yield key,rows[0][1],rows


def measured(work,shore,paths,down,zoom,parents):
    """Replace only complete independent regional components with survey lines."""
    removed=set()
    added=[]
    def remove(i):
        queue=[i]
        for j in queue:
            queue.extend(parents.get(j,()))
        assert not removed.intersection(queue)
        removed.update(queue)

    # BC blue lines are digitised from the outlet inland. Match small drainage
    # systems to the surveyed mouth and retain every surveyed tributary junction.
    ends=[i for i in paths if down[i]<0 and zoom[i]<99 and
          -128.29<paths[i][-1,0]<-126.86 and 50.26<paths[i][-1,1]<50.96]
    scale=np.array([70500,111195])
    tree=cKDTree(np.vstack([paths[i][-1] for i in ends])*scale)
    channels=list(fwa_data(work,'north-vancouver-fwa'))
    junctions=set()
    blue=[]
    def emit(rows,z):
        for j,(_,_,line) in enumerate(rows):
            p=line[::-1]
            if j==0 and z<12:p=shore.coast(p)
            added.append((z+(400 if z==10 else 200),p))
            junctions.add(tuple(line[0]))
    for key,name,rows in channels:
        if not name or len(rows)<4 or name in ('Nimpkish River','Marble River'):continue
        mouth=rows[0][-1][0]
        gap,j=tree.query(mouth*scale)
        if gap>250 and name not in ('Wanokana Creek','Koprino River','Cluxewe River','Klootchlimmis Creek'):continue
        if gap>750 or shore.gap(mouth)[0]>350:continue
        i=ends[j]
        if i in removed:continue
        reach=np.vstack([v[-1] for v in rows])
        if sh.LineString(reach*scale).length<3000:continue
        # Do not replace a whole watershed with a partial surveyed segment.
        if reach[-1,0]<=-128.22 or reach[-1,1]>=50.96:continue
        remove(i)
        emit(rows,min(11,int(zoom[i])))
        blue.append(key)
    for key,name,rows in channels:
        if name and key not in blue and tuple(rows[0][2][0]) in junctions:
            emit(rows,12)
    # Replace the *outlet* through each inlet lake. Keep the upstream valleys.
    # Join at the closest point in the existing lake instead of drawing a second
    # modern channel over the island complex or across the tidal lagoon.
    taps=[]
    for key,name,rows in fwa_data(work,'inlet-discharge-fwa'):
        p=np.vstack([line[:-1] for _,_,line in rows]+[rows[-1][2][-1:]])[::-1]
        end={360885716:4535392,360877652:4536630}[key]-1
        part=[end]
        while len(parents.get(part[-1],[]))==1 and len(part)<10:
            part.append(parents[part[-1]][0])
        if key==360885716:part.extend([4535397-1,4535388-1])
        start=min(part,key=lambda i:np.linalg.norm((paths[i][0]-p[0])*scale))
        assert np.linalg.norm((paths[start][0]-p[0])*scale)<700
        z=int(zoom[end])
        # Distribute the survey over the original nodes. The original IDs,
        # downstream relation and the non-surveyed tributaries stay linked.
        chain=[start]
        while chain[-1]!=end:
            chain.append(int(down[chain[-1]]))
        line=sh.LineString(p)
        marks=[0.]+[line.project(sh.Point(paths[i][0])) for i in chain[1:]]+[line.length]
        assert np.all(np.diff(marks)>0),(key,marks)
        for k,i in enumerate(chain):
            piece=np.asarray(substring(line,marks[k],marks[k+1]).coords)
            paths[i]=piece
            for j in parents.get(i,()):
                if j in chain:continue
                gap=np.linalg.norm((paths[j][-1]-piece[0])*scale)
                assert gap<700,(key,gap)
                paths[j]=np.vstack([paths[j],piece[0]])
        taps.append((key,start+1,end+1))
    # Copper delta: trace named mapped channels along the original NHD network
    # to their actual ends. These five channels replace two ice-fed catchments.
    features=branch_records(work,'copper-nhd')
    lines=[];names=[]
    for row in features:
        if row['attributes']['flowdir']!=1:continue
        for p in row['geometry']['paths']:
            lines.append(np.array(p));names.append(row['attributes']['gnis_name'])
    starts=np.vstack([p[0] for p in lines])
    ends=np.vstack([p[-1] for p in lines])
    distance,nxt=cKDTree(starts).query(ends)
    selected={}
    for name in ('Power Creek','Beartrail Creek','Ibeck Creek','Sheridan River','Scott River'):
        ids=[i for i,v in enumerate(names) if v==name]
        assert ids
        for i in ids:
            while i not in selected:
                selected[i]=10
                if distance[i]>.000005:break
                i=int(nxt[i])
    for i,z in selected.items():
        p=lines[i]
        if distance[i]>.000005:
            assert shore.gap(p[-1])[0]<=500,(names[i],p[-1])
            p=shore.coast(p)
        added.append((400+z,p))
    for end in (2433930,2434069):
        assert down[end-1]<0
        remove(end-1)
    zoom[list(removed)]=99
    return added,{'fwaMain':blue,'inletTaps':taps,'nhdLines':len(selected),'replaced':len(removed)}


def historic_inlets(work,basin,paths,parents,a):
    """Follow uphill contributors to their first crossing of the mapped lake."""
    x,y,area=a['x'],a['y'],a['area']
    ids=np.flatnonzero((x>-99.7)&(x<-98.5)&(y>18.95)&(y<20.05))
    crossing=[]
    modern=set()
    for i in ids.tolist():
        if i not in paths:continue
        p=paths[i]
        line=sh.LineString(p)
        if line.intersects(basin):
            crossing.append(i)
            if i not in modern:
                queue=[i]
                for j in queue:
                    if j in modern:continue
                    modern.add(j)
                    queue.extend(parents.get(j,()))
    # Keep contemporary inter-lake links and the northern drainage canal off
    # the historical layer. Neither constitutes an ancient stream alignment.
    down=a['down']-1
    for i in crossing:
        j=down[i]
        while j>=0 and j not in modern and -99.32<x[j]<-98.78 and 19.13<y[j]<19.91:
            modern.add(int(j))
            j=down[j]
    with ExitStack() as stack:
        dem={k:stack.enter_context(rasterio.open(locate(work,f'N19W{k:03d}-30.tif')))
             for k in (99,100)}
        def height(p):
            if not -100<p[0]<-98 or not 19<p[1]<20:return None
            return int(round(float(next(dem[math.ceil(-p[0])].sample([p]))[0])))
        bands=[]
        for i in sorted(crossing):
            if basin.covers(sh.Point(paths[i][0])):continue
            chain=[i]
            while chain[-1] in parents:
                key=max(parents[chain[-1]],key=lambda k:area[k])
                chain.append(key)
            if not set(chain[1:]).isdisjoint(crossing):continue
            route=sh.LineString(np.vstack([paths[j][:-1] for j in chain[::-1]]+[paths[i][-1:]]))
            edge=sh.get_coordinates(route.intersection(basin.boundary))
            if not len(edge):continue
            d=min(route.project(sh.Point(p)) for p in edge)
            if not .032<d<1.:continue
            head=substring(route,0,d)
            high=height(head.coords[0]);low=height(head.coords[-1])
            if high is None or low is None or high-low<60 or not 2200<=low<=2280:continue
            # A simplified chord must not introduce an extra bank crossing.
            line=head.simplify(.00022)
            if line.intersection(basin).length>.000005:line=head
            p=np.round(np.asarray(line.coords),5)
            path=sh.LineString(p)
            assert path.is_simple and path.intersection(basin).length<.00002
            assert sh.Point(p[-1]).distance(basin.boundary)<.00001
            lon,lat=p[-1]
            area_name=('北部湖群' if lat>19.66 else '南部山地' if lat<19.26
                       else ('西部山地' if lon<-99.045 else '东部山地'))
            level=7.35 if d>.25 else 8.5 if d>.13 else 9.35 if d>.075 else 10.4
            bands.append(dict(area=area_name,level=level,source=i+1,rise=high-low,path=p.tolist()))
    return modern,bands
