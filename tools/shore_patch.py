"""Stage four localized coast corrections from ESA WorldCover 2021 v200.
Run from tools/ or put it on PYTHONPATH. The destination is a staging
directory. Preserve all unrelated packets and all original inland water.
"""
from hashlib import sha256
from pathlib import Path
import argparse, math
import numpy as np
import shapely as sh
from shapely.ops import substring,nearest_points
from scipy.ndimage import binary_fill_holes,median_filter
from rasterio.features import shapes
from rasterio.transform import from_origin
from build import assets,jread,INDEX,MOBILE,compact
from vectors import encode,decode,SCALES

# Public ESA WorldCover v200 (2021), doi:10.5281/zenodo.7254221, CC BY 4.0.
# Reference pins select the coast segment. They are not control points
# for the new shape. The end hints select intersections of the two surveys.
PATCHES=[
 ('511','coast_-135_55',31,(-134.37667,58.26806),(-134.38991,58.27543),(-134.36945,58.26494)),
 ('515a','coast_-5_5',0,(-1.34813,5.08266),(-1.24117,5.10302),(-1.38479,5.07424)),
 ('521','coast_15_-35',0,(18.47193,-34.35811),(18.4608,-34.31026),(18.39405,-34.28601)),
 ('568a','coast_100_0',0,(102.2405,2.196),(102.39167,2.13407),(102.17192,2.22067)),
]
S=SCALES['coast']
def polygons(g):
 if g.geom_type=='Polygon':
  if not g.is_empty:yield g
 elif hasattr(g,'geoms'):
  for k in g.geoms:yield from polygons(k)
def land(folder,src):
 threshold=0.004
 with np.load(folder/(src+'.npz'))as z:cls=z['classes'];lon,lat=z['origin']
 w=1/12000;c=math.cos(math.radians(lat));scale=111.195**2*c
 # Fill only fully enclosed inland holes. Mask ocean, including connected estuaries.
 keep=(cls!=80)&(cls!=0)
 keep=median_filter(keep.astype(np.uint8),size=3,mode='nearest').astype(bool)
 keep=binary_fill_holes(keep)
 transform=from_origin(lon,lat,w,w)
 box=sh.box(lon,lat-w*len(cls),lon+w*cls.shape[1],lat)
 ps=[]
 for item,value in shapes(keep.astype('uint8'),mask=keep,transform=transform):
  g=sh.geometry.shape(item)
  if g.area*scale<threshold:continue
  for p in polygons(sh.make_valid(g)):
   if p.area*scale>=threshold:ps.append(p.simplify(.00015))
 return box,sh.union_all(ps),scale

def quantize(seq):
 out=[]
 for xy in seq:
  xy=tuple(round(v*S)for v in xy)
  if not out or xy!=out[-1]:out.append(xy)
 return out

def segment(shore,p1,p2,box):
 # Start the closed walk at its artificial frame so the extracted path
 # cannot contain any frame segment.
 coords=list(shore.coords)[:-1]
 ix=next(i for i,c in enumerate(coords)if sh.Point(c).distance(box.boundary)<1e-8)
 shoreline=sh.LineString(coords[ix:]+coords[:ix+1])
 part=substring(shoreline,shoreline.project(p1),shoreline.project(p2))
 assert part.distance(box.boundary)>.0002
 return list(part.coords)

def patch(folder,raw,src,idx,co,east,west):
 box,mask,scale=land(folder,src)
 main=min(polygons(mask),key=sh.Point(co).distance)
 shore=sh.LineString(main.exterior.coords)
 tag,coords=raw[idx]
 old=sh.LineString(np.array(coords)/S)
 cross=[p for p in sh.get_parts(shore.intersection(old))
        if p.geom_type=='Point'and p.distance(box.boundary)>.0002]
 first=min(cross,key=sh.Point(east).distance)
 assert first.distance(sh.Point(east))<.0001
 if src=='568a':
  # West of Melaka the surveys are disjoint. Tie the nearest actual
  # shoreline vertex to the next existing control, without a spur.
  window=sh.box(102.16,2.20,102.20,2.25)
  join,last=nearest_points(old.intersection(window),shore.intersection(window))
  assert join.distance(last)<.001
 else:
  join=last=min(cross,key=sh.Point(west).distance)
 assert last.distance(sh.Point(west))<.0001
 a,b=old.project(first),old.project(join)
 assert a<b
 left=list(substring(old,0,a).coords)[:-1]
 right=list(substring(old,b,old.length).coords)[1:]
 part=segment(shore,first,last,box)
 frag=sh.LineString(np.array(quantize([left[-1],*part,right[0]]))/S)
 assert frag.is_simple,(src,sh.is_valid_reason(sh.Polygon(frag.coords)))
 result=quantize(left+part+right)
 fixed=sh.Polygon(np.array(result)/S)
 assert result[0]==result[-1] and fixed.exterior.is_ccw==sh.Polygon(old.coords).exterior.is_ccw
 for j,(_,other) in enumerate(raw):
  if j!=idx:assert not frag.intersects(sh.LineString(np.array(other)/S))
 raw[idx]=(tag,result)
 # Do not replace or double-draw any islet already represented by this patch.
 islands=[]
 for p in sorted(polygons(mask),key=lambda p:p.bounds):
  if p.distance(box.boundary)<.0002 or p.area*scale<.004:continue
  x1,y1,x2,y2=p.bounds
  if not(min(east[0],west[0])<x1<x2<max(east[0],west[0]) and y2<max(east[1],west[1])):continue
  ring=quantize(p.exterior.coords)
  islet=sh.Polygon(np.array(ring)/S)
  assert islet.is_valid and not islet.is_empty
  assert all(islet.disjoint(sh.Polygon(np.array(r)/S))for t,r in raw)
  raw.append((0,ring[::-1] if islet.exterior.is_ccw else ring))
  islands.append(round(islet.area*scale,4))
 return dict(start=list(first.coords[0]),end=list(last.coords[0]),bounds=list(frag.bounds),
  verticesBefore=len(coords),verticesAfter=len(result),islets_km2=islands,
  westJoinMetres=round(join.distance(last)*math.sqrt(scale)*1000))

def stage(folder,dest):
 out=dest/'data';pack=out/'packs';meta=out/'mobile'/'coast'
 pack.mkdir(parents=True,exist_ok=True);meta.mkdir(parents=True,exist_ok=True)
 index=jread(INDEX);rows=jread(MOBILE/'coast'/'index.json')
 keys={k for _,k,*_ in PATCHES}
 blocks={k:list(decode(b)) for k,b in assets({a:v for a,v in index.items() if any(k in keys for k,n in v)})if k in keys}
 changes={k:patch(folder,blocks[k],src,idx,co,e,w) for src,k,idx,co,e,w in PATCHES}
 payload={k:encode(v)for k,v in blocks.items()}
 for row in rows:
  name='coast_'+'_'.join(map(str,row[:-2]))
  if name in blocks:row[-2:]=[len(payload[name]),sum(len(r)for _,r in blocks[name])]
 (meta/'index.json').write_bytes(compact(rows).encode())
 manifest={};replace={}
 for old,group in index.items():
  if not any(k in payload for k,n in group):
   manifest[old]=group
   continue
  edited=[(k,payload.get(k,b))for k,b in assets({old:group})]
  body=b''.join(b for k,b in edited)
  new='coast-'+sha256(body).hexdigest()[:16]
  (pack/(new+'.bin')).write_bytes(body)
  manifest[new]=[[k,len(v)]for k,v in edited]
  delta=len(body)-sum(size for k,size in group)
  replace[old]={'name':new,'delta':delta}
  print(old,'->',new,'delta',delta)
 (out/'pack-index.json').write_bytes((compact(manifest)+'\n').encode())
 (dest/'replacements.json').write_bytes((compact(dict(packs=replace,tiles=changes))+'\n').encode())

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('windows',type=Path);p.add_argument('dest',type=Path)
 args=p.parse_args()
 stage(args.windows,args.dest)
