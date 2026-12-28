"""Illustrate modern seasonal water and connect two middle Yangtze lakes.

Run after ming_rivers.py and the other water edits. Python 3.10+, NumPy,
SciPy, scikit-image, Shapely 2, pyshp, rasterio, tifffile and requests.
python tools/seasonal_lakes.py fetch WORK
python tools/seasonal_lakes.py build WORK STAGE --sword-dir MING_RIVER_WORK

Source: EC JRC/Google. Global Surface Water v1.5, occurrence, 1984-2024.
https://global-surface-water.appspot.com/download
Pekel, Cottam, Gorelick & Belward (2016), doi:10.1038/nature20584.
SWORD v17c, Gearon et al., CC BY 4.0, doi:10.5281/zenodo.23870877.
The vector depicts frequently inundated ground. It is neither an estimate
of historic extent nor a measurement of water depth.
"""
import argparse
from hashlib import sha256
import math
from pathlib import Path
import zlib

import numpy as np
from scipy import ndimage as ndi
from skimage.graph import route_through_array
import shapely as sh
from shapely.geometry import Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import substring
import shapefile
from rasterio.features import shapes
from rasterio.warp import transform_geom

from build import DATA, MOBILE, jread, assets, compact
from vectors import encode, decode, SCALES
from ming_rivers import parts, publish, combine, MEMBERS, PREFIX
from ming_lakes import rings
from terrain_detail import encode as encode_field

BOXES = {
    'dongting': (111.84, 28.65, 113.205, 29.575),
    'poyang': (115.77, 28.48, 116.795, 29.825),
}
PPD = 4000


def fetch(work, boxes=BOXES, origin=(110, 20), stem="occurrence_110E_30N_v1_5_2024"):
    """Read only the specified windows of the GSW occurrence layer."""
    import requests
    import tifffile
    import io

    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    work.mkdir(exist_ok=True, parents=True)
    for name, (w, s, e, n) in boxes.items():
        dst = work / (name+'-jrc.npz')
        if dst.exists():
            continue
        tx, ty = origin
        tile = 'jrc' if origin == (110, 20) else stem
        url = 'https://s3.waw4-1.cloudferro.com/swift/v1/global-surface-water/download2024/Aggregated/VER1-5/occurrence/'+stem+'.tif'
        def read(start, stop):
            with session.get(url, headers={'Range': f'bytes={start}-{stop}', 'Accept-Encoding': 'identity'},
                             stream=True, timeout=90) as r:
                if r.status_code != 206 or not r.headers.get('Content-Range','').startswith(f'bytes {start}-{stop}/'):
                    raise RuntimeError(f'Expected byte range from {url}')
                data = r.content
                assert len(data) == stop-start+1
                return data
        with requests.Session() as session:
            session.mount('https://', HTTPAdapter(max_retries=Retry(total=2, backoff_factor=.7,
                                                                   status_forcelist=[429,500,502,503,504])))
            local = work / (tile+'.tif')
            header = work / (tile+'.header')
            src = local if local.exists() else io.BytesIO(header.read_bytes() if header.exists() else read(0,262143))
            with tifffile.TiffFile(src) as tif:
                page = tif.pages[0]
                assert np.allclose(tif.pages[0].tags['ModelTiepointTag'].value[3:5], (tx,ty+10))
                assert page.shape == (PPD*10,PPD*10) and page.tilewidth == page.tilelength
                z = page.tilewidth
                a, b = round((w-tx)*PPD), round((ty+10-n)*PPD)
                c, d = round((e-tx)*PPD), round((ty+10-s)*PPD)
                cols = math.ceil(page.shape[1]/z)
                out = np.zeros((d-b,c-a), np.uint8)
                size = 0
                for j in range(b//z, (d-1)//z+1):
                    start, stop = j*cols+a//z, j*cols+(c-1)//z
                    l = page.dataoffsets[start]
                    r = page.dataoffsets[stop] + page.databytecounts[stop]-1
                    if local.exists():
                        tif.filehandle.seek(l)
                        block = tif.filehandle.read(r-l+1)
                    else:
                        block = read(l,r)
                    size += len(block)
                    for idx in range(start,stop+1):
                        offset = page.dataoffsets[idx]-l
                        pix = page.decode(block[offset:offset+page.databytecounts[idx]], idx)[0][0,:,:,0]
                        x, y = idx%cols*z, j*z
                        x0, x1, y0, y1 = max(x,a), min(x+z,c), max(y,b), min(y+z,d)
                        out[y0-b:y1-b,x0-a:x1-a] = pix[y0-y:y1-y,x0-x:x1-x]
                np.savez_compressed(dst,classes=out,origin=[tx+a/PPD,ty+10-b/PPD],source=url)
                print(name, out.shape, size, 'bytes', (out.min(), out.max()), flush=True)


# Cut river-to-lake transitions only across necks of the observed mask.
# The first transect on each lake separates it from the Yangtze.
GATES = {
'dongting':[
 ((113.069,29.418),(113.122,29.379)),
 ((112.177,29.122),(112.321,29.122)),
 ((111.992,28.882),(111.992,29.019)),
 ((112.548,28.756),(112.678,28.756)),
 ((112.392,28.749),(112.55,28.749)),
 ((112.676,28.727),(112.876,28.727)),
 ((112.786,28.765),(112.935,28.765)),
 ((113.004,29.101),(113.09,29.1)),
],
'poyang':[
 ((116.143,29.738),(116.245,29.738)),
 ((115.884,29.097),(115.884,29.185)),
 ((115.874,29.129),(116.029,29.129)),
 ((116.026,28.977),(116.275,28.977)),
 ((116.128,28.79),(116.517,28.79)),
 ((116.456,28.805),(116.651,28.805)),
 ((116.539,29.036),(116.677,29.036)),
 ((116.622,28.844),(116.622,29.05)),
]}

LAKES = {'poyang': (931, '鄱阳湖'), 'dongting': (932, '洞庭湖')}


def lake(name, work):
    with np.load(work / (name+'-jrc.npz')) as f:
        occ, o = f['classes'], f['origin']
    assert occ.max() <= 100 and np.allclose(o, np.array(BOXES[name])[[0,3]])
    # Remove one- and two-pixel tendrils without growing shore onto land.
    wet = ndi.binary_opening(occ>=25, np.ones((3,3),bool))
    for a, b in GATES[name]:
        pts = np.linspace(a,b,math.ceil(np.linalg.norm(np.subtract(a,b))*14000))
        x, y = np.floor((pts-o)*[PPD,-PPD]).astype(int).T
        wet[y,x] = False
    labels, _ = ndi.label(wet)
    main = labels == np.argmax(np.bincount(labels.ravel())[1:])+1
    assert not (main[0].any() or main[-1].any() or main[:,0].any() or main[:,-1].any())
    g, = [sh.geometry.shape(v) for v, code in shapes(main.astype('u1'),mask=main,connectivity=4) if code==1]
    assert g.area == int(main.sum()) and g.is_valid
    # Keep every enclosed island or bar >= roughly 0.015 km², including
    # land between connected branches. Preserve topology across simplification.
    holes = [h for h in g.interiors if Polygon(h).area>=22]
    small = Polygon(g.exterior,holes).simplify(1.65, preserve_topology=True)
    geo = sh.transform(small,lambda p:p*[1/PPD,-1/PPD]+o)
    poly = orient(sh.set_precision(geo,1/SCALES['water']),sign=-1)
    assert poly.is_valid and len(poly.interiors)==len(holes)
    assert abs(poly.area*PPD**2/g.area-1)<.003
    return poly, occ, o, main


def frequency(poly, occ, o, main, info, folder, n=256):
    # Mean appearance in each Mercator cell, computed only from its lake
    # pixels. Extend nearest samples at the edge to avoid artificial decline.
    # Vector clipping handles all island holes in the client.
    idx, name = info
    w, s, e, t = poly.bounds
    s, t = np.degrees(np.arcsinh(np.tan(np.radians([s,t]))))
    dx, dy = (e-w)/(n-2), (t-s)/(n-2)
    bounds = [round(float(k),8) for k in (w-dx,s-dy,e+dx,t+dy)]
    totals = np.zeros((n+1)**2, float)
    count = totals.copy()
    for row in range(0,len(main),256):
        i, j = np.nonzero(main[row:row+256])
        i += row
        x = o[0]+(j+.5)/PPD
        y = np.degrees(np.arcsinh(np.tan(np.radians(o[1]-(i+.5)/PPD))))
        k = np.rint((bounds[3]-y)/dy).astype(int)*(n+1)+np.rint((x-bounds[0])/dx).astype(int)
        count += np.bincount(k,minlength=len(count))
        totals += np.bincount(k,weights=occ[i,j],minlength=len(totals))
    amplitude = (2*totals/np.maximum(count,1)).reshape(n+1,n+1)
    dist, src = ndi.distance_transform_edt(amplitude==0,return_indices=True)
    amplitude = np.where(dist<1.5, amplitude[tuple(src)], 0.)
    assert 50<=amplitude[amplitude>0].min()<=amplitude.max()<=200
    body, c = encode_field(amplitude,np.zeros_like(amplitude),None,1,3.5)
    (folder/f'{idx}.bin').write_bytes(body)
    return [idx,name,0,*bounds,n,c,'occurrence',[],len(body)]


def find_cross(old, surveyed, previous=None):
    # On a second build the already-replaced reach overlaps SWORD at many
    # new points. Retain the original observed crossing along that source.
    if previous is not None:
        joint = surveyed.interpolate(previous)
        if old.distance(joint) <= .00008:
            return joint
    hits = [p for p in sh.get_parts(old.intersection(surveyed)) if p.geom_type=='Point']
    assert hits, (old.bounds, surveyed.bounds)
    p = min(hits, key=surveyed.project)
    return p


def route(occ, o, start, end, pad=.035, domain=None):
    # Minimum-cost path constrained to the observed channel. Weight the
    # wettest, most central part so a dry spit cannot become a through route.
    rc = np.floor((np.asarray([start, end])-o)*[4000, -4000]).astype(int)[:, ::-1]
    l, b = np.maximum(rc.min(axis=0)-round(pad*4000), 0)
    r, t = np.minimum(rc.max(axis=0)+round(pad*4000)+1, occ.shape)
    field = occ[l:r,b:t]
    wet = field>=25
    if domain is not None:
        wet &= domain[l:r,b:t]
    clearance = ndi.distance_transform_edt(wet,sampling=(1,.874))
    weights = np.where(wet, 1+6/(clearance+.25)+((100.-field)/23)**2, np.inf)
    p = rc-[l,b]
    assert wet[tuple(p[0])] and wet[tuple(p[1])],(start,end)
    cells, _ = route_through_array(weights, tuple(p[0]), tuple(p[1]), geometric=True, fully_connected=True)
    a = (np.asarray(cells)[:, ::-1]+[b+.5,l+.5])*[1/4000,-1/4000]+o
    smooth = ndi.gaussian_filter1d(a, 3.2, axis=0, mode='nearest')
    smooth[0], smooth[-1] = start, end
    return sh.LineString(smooth)


def route_network(name, field, o, domain, sw, old):
    def run(*numbers):
        return combine(*(sw[i].reverse() for i in numbers))
    def path(a, b, within=True, pad=.035):
        return route(field, o, a, b, pad, domain if within else None)
    if name=='dongting':
        # Yuan, Xiang, two channel branches, and outlet on the Yangtze.
        ystart = old['yuan'].coords[-1]
        confluence = sw[7219].coords[0]
        section = run(7689,7444,7442,7441,7440,7439,7438,7231,7230,7229,7228,7227,7226)
        yuan = combine(path(ystart,section.coords[0],True,.058),section)
        xiang = run(6162,6015,6014,6013)
        x = find_cross(old['xiang'], xiang, .028764573616023477)
        upper = substring(xiang,xiang.project(x),xiang.length)
        east = combine(run(5971,5970),path(sw[5970].coords[0],sw[5959].coords[0]))
        outlet = run(5958)
        # Downstream from Chenglingji, the source crosses the old line only
        # after the long bend. Continue on the same measured river to it.
        lower = run(*range(5881,5874,-1))
        q = find_cross(old['yang_down'],lower, .7969062277622848)
        lower = substring(lower,0,lower.project(q))
        # Resolve an upstream source deviation on the Yangtze bend.
        west = run(8282)
        a = find_cross(old['yang_up'],west, .04718986795031849)
        head = substring(west,west.project(a),west.length)
        u = combine(head,path(head.coords[-1],sw[8280].coords[-1],False),run(8280))
        assert upper.coords[-1]==confluence==east.coords[0]
        return {'y_south':yuan,'xiang':upper,'short':run(7219).reverse(),'east':east,
                'd_out':outlet.reverse(),'yang_up':u.reverse(),'yang_down':lower.reverse()}
    # Follow the modern Gan Jiang through the narrow northern channel. Keep
    # the last junction on the same continuous Yangtze watercourse.
    west = run(4535,4534)
    a = find_cross(old['gan'],west, .025869110992798126)
    upper = substring(west,west.project(a),west.length)
    j = sw[4422].coords[0]
    gan = combine(upper,path(upper.coords[-1],j,False,.053))
    neck = run(3989,4421,4420,*range(3988,3979,-1))
    # Let the tributary end at its first crossing of the corrected main stem.
    first,last = (116.0128,29.7482),(116.2652,29.7889)
    trunk=path(first,last,False,.05)
    pt = find_cross(neck,trunk)
    along=trunk.project(pt)
    cut = neck.project(pt)
    mid = neck.project(Point(sw[3981].coords[0]))
    return {'gan':gan,'poyang':substring(neck,0,mid).reverse(),'p_out': substring(neck,mid,cut).reverse(),
            'chang':(substring(trunk,0,along),substring(trunk,along,trunk.length))}


# Existing, zero-based packet rows. Replace a prefix, suffix or entire
# geometry, retaining the original tag and every non-target coordinate.
LINES = {
    'yuan':      ('105_25', 2, 5864, 'reference', 805),
    'xiang':     ('110_25', 0, None, 'suffix', 806),
    'east':      ('110_25', 2, 5860, 'all', 805),
    'y_south':   ('110_25', 3, 5861, 'all', 805),
    'd_out':     ('110_25', 4, 5862, 'all', 805),
    'short':     ('110_25', 5, 5863, 'all', 805),
    'yang_up':   ('110_25', 6, 6194, 'prefix', 1003),
    'yang_down': ('110_30', 6, 6167, 'suffix', 1003),
    'chang':     ('110_30', 7, 6168, 'middle', 1003),
    'gan':       ('110_20', 3, 5889, 'suffix', 805),
    'poyang':    ('115_25', 8, 5888, 'all', 1003),
    'p_out':     ('115_25', 9, 6166, 'all', 1003),
}


def key(n):
    return 'river_'+LINES[n][0]+'_3'


def new_points(old, segments, layer, how):
    precision = SCALES[layer]
    base = sh.LineString(np.asarray(old)/precision)
    pieces = segments if isinstance(segments,tuple) else (segments,)
    # Split at each measured shared point before simplifying.
    edits = []
    for line in pieces:
        for x, y in line.simplify(.00014 if layer=='river' else .00078).coords:
            p = (round(x*precision),round(y*precision))
            if not edits or p!=edits[-1]:
                edits.append(p)
    keep = np.r_[0.,np.cumsum(np.linalg.norm(np.diff(np.asarray(old)/precision,axis=0),axis=1))]
    left, right = [], []
    if how in ('suffix','middle'):
        left = list(old[:np.searchsorted(keep,base.project(Point(pieces[0].coords[0]))-1e-8)])
    if how in ('prefix','middle'):
        right = list(old[np.searchsorted(keep,base.project(Point(pieces[-1].coords[-1]))+1e-8):])
    result = []
    for p in [*left,*edits,*right]:
        if not result or p!=result[-1]:
            result.append(p)
    assert sh.LineString(result).is_simple
    return result


def rivers(blocks, edits):
    for layer in ('river','rworld'):
        f = SCALES[layer]
        def row(name):
            return (blocks[key(name)],LINES[name][1]) if layer=='river' else (blocks['rworld_0_0'],LINES[name][2])
        def reach(name):
            rows,i = row(name)
            return rows[i][1]
        for name, segments in edits.items():
            rows, i = row(name)
            if i is None:
                continue
            tag, old = rows[i]
            assert tag==LINES[name][4], (name,tag)
            g = segments if not isinstance(segments,tuple) else combine(*segments)
            # Guard against a different packet order.
            assert Point(np.array(old[0])/f).distance(Point(g.coords[0]))<.17 or LINES[name][3] in ('suffix','middle')
            assert Point(np.array(old[-1])/f).distance(Point(g.coords[-1]))<.17 or LINES[name][3] in ('prefix','middle')
            rows[i] = tag,new_points(old,segments,layer,LINES[name][3])
        assert reach('y_south')[0] == reach('yuan')[-1]
        assert reach('y_south')[-1] == reach('short')[-1]
        assert reach('short')[0] == reach('east')[0]
        if layer=='river':
            assert reach('xiang')[-1] == reach('east')[0]
        assert reach('east')[-1] == reach('d_out')[-1]
        assert reach('d_out')[0] == reach('yang_up')[0] == reach('yang_down')[-1]
        assert reach('gan')[-1] == reach('poyang')[-1]
        assert reach('poyang')[0] == reach('p_out')[-1] and reach('p_out')[0] in reach('chang')
        for name in ('d_out','p_out'):
            print(layer,name,'Yangtze joint',(np.array(reach(name)[0])/f).tolist())


def build(work, stage, sword_dir):
    index = jread(DATA/'pack-index.json')
    keys = {key(n) for n in LINES}|{'rworld_0_0','water_0_0'}
    raw = parts(index,keys)
    blocks = {k:list(decode(body)) for k,body in raw.items()}
    orig = {name:sh.LineString(np.asarray(blocks[key(name)][spec[1]][1])/SCALES['river'])
            for name,spec in LINES.items()}
    water = blocks.pop('water_0_0')
    basins = {i[0]:i for i in jread(MOBILE/'basin/index.json')}
    summary = {}
    out = stage/'data'
    bdir, wdir = out/'mobile/basin', out/'mobile/water'
    for folder in [wdir,bdir]:
        folder.mkdir(exist_ok=True,parents=True)
    edits = {}
    for ext in ('shp','shx'):
        if zlib.crc32((sword_dir/(PREFIX+ext)).read_bytes())!=MEMBERS[ext][-1]:
            raise ValueError('Expected SWORD v17c region 43')
    with shapefile.Reader(shp=str(sword_dir/(PREFIX+'shp')),shx=str(sword_dir/(PREFIX+'shx'))) as reader:
        class Reaches(dict):
            def __missing__(self,i):
                geom = reader.shape(i)
                assert len(geom.parts)==1
                self[i] = sh.LineString(geom.points)
                return self[i]
        sw = Reaches()
        for name, info in LAKES.items():
            i, title = info
            poly,field,o,domain = lake(name,work)
            rows = rings(poly,0)
            if i in basins:
                first = water.index(rows[0])
                assert water[first:first+len(rows)]==rows
            else:
                assert not any(poly.intersects(Polygon(np.asarray(xy)/SCALES['water'])) for t,xy in water)
                first = len(water)
                water.extend(rows)
            basins[i] = frequency(poly,field,o,domain,info,bdir)
            km2 = sh.geometry.shape(transform_geom('EPSG:4326','EPSG:6933',poly)).area/1e6
            summary[name] = dict(id=i, km2=round(km2,2),first=first,holes=len(rows)-1,
                                 vertices=sum(len(p) for t,p in rows), basin_bytes=basins[i][-1],
                                 bounds=[round(x,5)for x in poly.bounds])
            print(name,summary[name])
            edits.update(route_network(name,field,o,domain,sw,orig))
    rivers(blocks,edits)
    del blocks[key('yuan')]
    publish(stage,index,blocks)
    body=encode(water)
    assert list(decode(body))==water
    (wdir/'0_0.bin').write_bytes(body)
    annotations = [[0,0,len(body),sum(len(xy)for _,xy in water)]]
    for folder, rows in [(wdir,annotations),(bdir,list(basins.values()))]:
        (folder/'index.json').write_bytes((compact(rows)+'\n').encode())
    manifest = jread(out/'pack-index.json')
    replace = {'water_0_0':body}
    for i, title in LAKES.values():
        replace[f'basin_{i}']=(bdir/f'{i}.bin').read_bytes()
    for old, group in list(index.items()):
        if not any(k in replace for k,n in group):
            continue
        updated = [(k,replace.pop(k,b)) for k,b in assets({old:group})]
        new = store_pack(out,manifest,old.split('-')[0],updated)
        if old != new:
            del manifest[old]
    if replace:
        assert set(replace)=={'basin_931','basin_932'}
        store_pack(out,manifest,'basin',list(replace.items()))
    (out/'pack-index.json').write_bytes((compact(manifest)+'\n').encode())
    summary['add']=sorted(manifest.keys()-index.keys())
    summary['retire']=sorted(index.keys()-manifest.keys())
    summary['delta']=sum(size for n in summary['add']for k,size in manifest[n])-sum(size for n in summary['retire']for k,size in index[n])
    (stage/'lakes.json').write_bytes((compact(summary)+'\n').encode())
    print('water delta',len(body)-len(raw['water_0_0']),'total delta',summary['delta'])


def new_name(layer,body):
    return layer+'-'+sha256(body).hexdigest()[:16]


def store_pack(out, manifest, layer, records):
    body = b''.join(b for k,b in records)
    name = new_name(layer,body)
    (out/'packs'/(name+'.bin')).write_bytes(body)
    manifest[name] = [[k,len(b)] for k,b in records]
    return name


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='cmd', required=True)
    sub.add_parser('fetch').add_argument('work',type=Path)
    p = sub.add_parser('build')
    p.add_argument('work',type=Path)
    p.add_argument('stage',type=Path)
    p.add_argument('--sword-dir',type=Path,required=True)
    args=parser.parse_args()
    if args.cmd=='fetch':
        fetch(args.work)
    else:
        build(args.work,args.stage,args.sword_dir)
