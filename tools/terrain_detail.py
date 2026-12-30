"""Rebuild the additional close-up TINs from real elevation and cover data.

Inputs are listed in data/terrain-detail.json. Copernicus DSM tiles are named
N20W090-30.tif or N21W090-90.tif, WorldCover v200 maps N18W102.tif etc.
Use the NW and NE tiles of GLCNMO 2013. See docs/development.md for usage.
This tool does not access the network. Requires NumPy, Rasterio and SciPy.
"""
from argparse import ArgumentParser
from functools import lru_cache
from math import floor
from pathlib import Path
import json
import zlib

import numpy as np
import rasterio
from rasterio.enums import Resampling
from scipy.ndimage import map_coordinates

ROOT = Path(__file__).resolve().parents[1]
N = 256
SPEC = json.loads((ROOT/'data/terrain-detail.json').read_bytes())
LAND = np.zeros(256,'uint8')
LAND[[10,20,30,60,70,90,95,100]] = [1,2,3,4,5,6,1,7]


def input_grid(span):
    # A finer quarter-degree source must not replace the original inputs
    # used to reconstruct the wider layers and their shared borders.
    if span == .25:
        return SPEC['inputs'] | SPEC.get('quarterInputs', {})
    # Supplemental one-degree DEMs have no role in the close-up halos.
    return SPEC['inputs'] | SPEC.get('midInputs', {}) if span == 1 else SPEC['inputs']


def name(x, y):
    return f"{'S' if y<0 else 'N'}{abs(y):02}{'W' if x<0 else 'E'}{abs(x):03}"


def encode(z, trees, cover, unit, tolerance):
    """Two binary triangle trees with common midpoint flags at shared edges."""
    stride = len(z)
    n = stride-1
    rank = n.bit_length()-1
    assert 1<<rank==n and z.shape==(stride,stride)
    last = stride*stride-1
    h = z.ravel()
    f = trees.ravel().clip(0, 1)
    c = cover.ravel() if cover is not None else None
    # Mark an edge if its residual is significant. Work upwards to keep
    # both triangles sharing a split edge, including refinement ancestors.
    a = np.array([0,last], dtype=np.int32)
    b = a[::-1]
    tip = np.array([n,last-n], dtype=np.int32)
    levels = []
    for depth in range(2*rank):
        mid = (a+b)//2
        levels.append((a,b,tip,mid))
        a,b,tip = np.r_[tip,b],np.r_[a,tip],np.r_[mid,mid]
    keep = np.zeros_like(h, dtype=bool)
    edge = keep.reshape(z.shape)
    edge[[0,-1],:] = edge[:,[0,-1]] = True
    for depth in reversed(range(len(levels))):
        a,b,tip,m = levels[depth]
        split = keep[m] | (np.abs(2*h[m]-h[a]-h[b]) > 2*tolerance)
        split |= np.abs(2*f[m]-f[a]-f[b]) > .62
        if c is not None:
            split |= (c[m]==5)!=(c[a]==5)
            split |= (c[m]==5)!=(c[b]==5)
            if depth<14:
                split |= (c[m]!=c[a]) & (c[m]!=c[b])
        if depth<4:
            split[:] = True
        for v in (m,a,b,tip):
            keep[v[split]] = True
    zq = np.rint(h/unit).astype('int32').tolist()
    fq = np.rint(f*3).astype('uint8').tolist()
    # The browser decodes the common boundary only once per local mesh.
    flags = keep.tobytes()
    seen = bytearray(len(h))
    stream = bytearray([rank,unit,1 if c is None else 3])
    extra = bytearray()
    count = 0

    def vertex(i, prediction=0):
        nonlocal count
        diff = zq[i]-prediction
        code = 1+(((diff<<1) ^ (diff>>31))<<2)+fq[i]
        while code>=128:
            stream.append((code&127)|128)
            code >>= 7
        stream.append(code)
        count += 1
        if c is not None:
            extra.append(int(c[i]))

    def walk(i,j,k,level=2*rank):
        if not level:
            return
        m = (i+j)//2
        if not seen[m]:
            seen[m] = 1
            if flags[m]:
                vertex(m,(zq[i]+zq[j])//2)
            else:
                stream.append(0)
        if flags[m]:
            walk(k,i,m,level-1)
            walk(j,k,m,level-1)

    for i in [0,n,last,last-n]:
        vertex(i)
    walk(0,last,n)
    walk(last,0,last-n)
    assert count == keep.sum()
    stream.extend(extra)
    enc = zlib.compressobj(9,wbits=-15)
    return len(stream).to_bytes(4,'little')+enc.compress(stream)+enc.flush(),count


def sample(a, u, v):
    grid = np.broadcast_arrays((v[:,None]*len(a)-.5),(u[None,:]*a.shape[1]-.5))
    return map_coordinates(a,grid,output=np.float32,order=1,mode='nearest',prefilter=False)


class Sources:
    def __init__(self,args):
        self.args = args

    @lru_cache(6)
    def dem(self,key,density):
        span = 1 if density == 256 else .25 if density == 1024 else 0
        res = input_grid(span)[key]
        # The existing 0.5-degree fjord tiles use GLO-90 on both sides
        # of 126° W. Keep the same halo at this scale only.
        if density==512:
            res = SPEC['coarseHalos'].get(key,res)
        path = self.args.dem/f'{key}-{res}.tif'
        if not path.exists() and self.args.extra:
            path = self.args.extra/path.name
        with rasterio.open(path) as src:
            h,w = src.shape
            if src.crs.to_epsg()!=4326:
                raise ValueError(f'{key}: unexpected coordinate system')
            arr = src.read(1,out_shape=(min(h,density),min(w,density)),resampling=Resampling.average)
            assert np.isfinite(arr).all() and arr.min()>-1000 and arr.max()<9000
            return arr,w,h

    @lru_cache(12)
    def cover(self,x,y):
        path = self.args.west if x<0 else self.args.east
        r,c = (89-y)*240,(x%180)*240
        with rasterio.open(path) as src:
            land = src.read(1,window=((r,r+240),(c,c+240)))
        background = np.isin(land,[1,2,3,4,5,6,14]).astype('f')*.82
        if -147<=x<-144 and 60<=y<63:
            bounds = (-147,60,-144,63)
        elif -93<=x<-90 and 12<=y<15:
            bounds = (-93,12,-90,15)
        elif -105<=x<-96 and 18<=y<21:
            bounds = (-105,18,-96,21)
        elif -129<=x<-123 and 48<=y<54:
            bounds = (-129,48,-123,54)
        else:
            return background,None,None,None
        # Retain the same vertex classes as the neighbouring coastal TINs.
        key = name(x,y)
        cache = self.args.cache
        forest = cache/f'forest-{key}.npy'
        snow = cache/f'snow-{key}.npy'
        if not forest.exists() or (y>=48 and not snow.exists()):
            f = self.args.cover/(name((x//3)*3,(y//3)*3)+'.tif')
            with rasterio.open(f) as src:
                left,top = (x%3)*12000,(2-y%3)*12000
                if not forest.exists():
                    pct = np.empty((1200,1200),'uint8')
                    for i in range(0,1200,100):
                        r = top+i*10
                        a = src.read(1,window=((r,r+1000),(left,left+12000)))
                        pct[i:i+100] = ((a==10)|(a==95)).reshape(100,10,1200,10).sum((1,3))
                    np.save(forest,pct)
                if y>=48 and not snow.exists():
                    a = src.read(1,window=((top,top+12000),(left,left+12000)),out_shape=(2400,2400))
                    v = np.sort(LAND[a].reshape(1200,2,1200,2).transpose(0,2,1,3).reshape(1200,1200,4))
                    np.save(snow,np.where(v[:,:,0]==v[:,:,1],v[:,:,1],v[:,:,2]))
        return background,np.load(forest),np.load(snow) if y>=48 else None,bounds

    @lru_cache(6)
    def coarse_classes(self, x, y):
        # The older coastal TINs choose land classes first at 240 samples
        # per degree, then override them with the finer land-only field.
        # Keep that fallback on mixed water/land pixels at shared vertices.
        path = self.args.cover/(name(x,y)+'.tif')
        with rasterio.open(path) as src:
            return LAND[src.read(1,out_shape=(720,720))]

    def patch(self,x,y,span):
        # GLO-90 narrows to 800 columns per degree at 50° N, and to 600
        # farther north. A quarter block there can support 128 intervals.
        inputs = input_grid(span)
        res = inputs[name(floor(x),floor(y))]
        # Older transition blocks may retain a lower density edge.
        coarse = res==90 or name(floor(x),floor(y)) in SPEC.get('quarterHalos',[])
        N = 128 if span==.25 and coarse and y>=50 else 256
        density = round(N/span)
        axis = (np.arange(N+2)-.5)/density
        # Four cell centres surround each knot. Use the same halo on
        # either side of a source tile seam, even at a change in DEM product.
        lon = x+axis
        lat = y+span-axis
        z = np.full((N+2,N+2),np.nan,'f')
        trees = z.copy()
        # Keep the source perimeter of an existing sheet when an adjoining
        # degree was surveyed later. Otherwise a rebuild shifts its old rim.
        omit = SPEC.get('haloExclusions', {}).get(f'{x:g}_{y:g}_{span:g}', ())
        for a in set(np.floor(lon).astype(int)):
            for b in set(np.floor(lat).astype(int)):
                key = name(a,b)
                if key not in inputs or key in omit:
                    continue
                i,j = np.flatnonzero(np.floor(lon)==a),np.flatnonzero(np.floor(lat)==b)
                u,v = lon[i]-a,b+1-lat[j]
                dem,w,h = self.dem(key,density)
                # A one-cell boundary halo can come from an adjacent GLO-90 tile.
                # The actual inset always uses a source at least as dense as its grid.
                if (span==.08 or a==floor(x) and b==floor(y)) and min(w,h)<density:
                    raise ValueError(f'{key}: use a finer elevation product')
                # COP-DEM uses PixelIsPoint, land cover uses PixelIsArea.
                z[np.ix_(j,i)] = sample(dem,u+.5/w,v+.5/h)
                if b<0:
                    # Both available GLCNMO quadrants end at the equator.
                    # Keep the south's existing neutral tint for missing cover.
                    trees[np.ix_(j,i)] = 0
                    continue
                background,pct,_,bounds = self.cover(a,b)
                forest = sample(background,u,v)
                if pct is not None:
                    l,s,r,n = bounds
                    margin = np.minimum(np.minimum(lon[i]-l,r-lon[i])[None,:],
                                        np.minimum(lat[j]-s,n-lat[j])[:,None])
                    alpha = (margin/.24).clip(0,1)
                    forest += (sample(pct,u,v)*.01-forest)*alpha*alpha*(3-2*alpha)
                trees[np.ix_(j,i)] = forest
        cover = None
        if y>=48:
            xx = x+np.arange(N+1)/density
            yy = y+span-np.arange(N+1)/density
            cover = np.zeros((N+1,N+1),'uint8')
            defaults = np.zeros(256,'uint8')
            defaults[1:7] = 1
            defaults[7:11] = [2,3,2,8]
            defaults[14:20] = [1,6,4,4,0,5]
            for a in set(np.floor(xx).astype(int)):
                for b in set(np.floor(yy).astype(int)):
                    i,j = np.flatnonzero(np.floor(xx)==a),np.flatnonzero(np.floor(yy)==b)
                    u,v = xx[i]-a,b+1-yy[j]
                    _,_,codes,_ = self.cover(a,b)
                    coarse = self.args.west if a < 0 else self.args.east
                    with rasterio.open(coarse) as src:
                        c,r = a%180*240,(89-b)*240
                        cells = defaults[src.read(1,window=((r,r+240),(c,c+240)))]
                    def nearest(arr):
                        n = len(arr)
                        return arr[np.ix_((v*n).astype(int).clip(0,n-1),(u*n).astype(int).clip(0,n-1))]
                    values = nearest(cells)
                    if codes is not None:
                        c,r = a%3*240,(2-b%3)*240
                        base = nearest(self.coarse_classes(a//3*3,b//3*3)[r:r+240,c:c+240])
                        values = np.where(base>0,base,values)
                        local = nearest(codes)
                        values = np.where(local>0,local,values)
                    cover[np.ix_(j,i)] = values
            # At 48 N the southern quarter tiles have no biome channel.
            if y==48 and span==.25:cover[-1]=0
        def knots(a):
            result = np.nanmean([a[:-1,:-1],a[1:,:-1],a[1:,1:],a[:-1,1:]],axis=0)
            assert np.isfinite(result).all()
            return result
        forest=knots(trees)
        # Older sheets used a different vegetation survey. Retain the
        # existing classes exactly on their shared vertices, never the DEM.
        rims=SPEC.get('edgeCover',{}).get(f'{x:g}_{y:g}_{span:g}',{})
        for side,(tree,land) in rims.items():
            edge={'south':(-1,slice(None)),'north':(0,slice(None)),'west':(slice(None),0)}[side]
            forest[edge]=np.asarray(tree,dtype='f')/3
            if land and any(land):
                if cover is None:cover=np.zeros_like(forest,dtype='uint8')
                cover[edge]=land
            elif cover is not None:
                cover[edge]=0
        return knots(z),forest,cover


def surface(alt,forest,classes,x,y,span):
    unit,tolerance = {1:(4,9),.5:(4,8),.25:(3,6),.125:(2,4.5),.08:(1,3)}[span]
    if 113<=x<121 and 32<=y<39 or -86<=x<-73 and 41<=y<47:
        # Preserve small hills without treating DSM noise as a landform.
        unit,tolerance = {1:(3,6),.5:(2,4),.25:(2,3)}[span]
    # Use one height step across both sides of the Huai and Hai plains.
    # A neighbour with a different step rounds identical boundary samples apart.
    if span==1 and (111<=x<123 and 28<=y<32 or 107<=x<113 and 32<=y<39
                    or 108<=x<119 and 39<=y<42):
        unit=3
    if span==.5 and 117<=x<118 and y==39:unit=2
    # Toniná straddles the old western edge of the Maya close-up. Both
    # quarter-degree sheets must round their common samples the same way.
    tonina = span == .25 and x == -92.25 and y in (16.75, 17)
    if tonina or span<.5 and (-92<=x<-86 and y>=16 or -83.5<=x<-82.5 and 21.25<=y<22):
        unit,tolerance = 2,3
    # Transition sheets may keep every second measured knot. Both sides
    # still sample a shared DEM and halo, including the coarser corners.
    ident = f'{x:g}_{y:g}_{span:g}'
    div = SPEC.get('transitionDiv', {}).get(ident)
    if div:
        assert div*2 == len(alt)-1
        alt,forest = alt[::2,::2],forest[::2,::2]
        if classes is not None:
            classes = classes[::2,::2]
    ties = SPEC.get('legacyRims', {}).get(ident, [])
    if ties:
        # Retain the older neighbour's rendered boundary only. Its
        # interior never substitutes for the observed DSM of this sheet.
        alt,forest = alt.copy(),forest.copy()
        if classes is not None:
            classes = classes.copy()
        elif any(c for j,i,h,t,c in ties):
            classes = np.zeros_like(alt,'uint8')
        n = len(alt)-1
        for edge in (alt[0],alt[-1],alt[:,0],alt[:,-1]):
            edge[:] = np.rint(edge/unit)*unit
        for j,i,h,t,c in ties:
            assert (j in (0,n) or i in (0,n)) and 0 <= i <= n and 0 <= j <= n
            alt[j,i],forest[j,i] = h,t/3
            if classes is not None:
                classes[j,i] = c
        # Keep exact encoded metres where the older edge used another step.
        if any(h%unit for j,i,h,t,c in ties):
            unit = 1 if unit%2 or any(h%2 for j,i,h,t,c in ties) else 2
    packet,count = encode(alt,forest,classes,unit,tolerance)
    return packet,[x,y,span,len(alt)-1,unit,tolerance,count,len(packet)]


def main():
    cli = ArgumentParser(description=__doc__)
    for arg in ('dem','cover','west','east','cache','output'):
        cli.add_argument('--'+arg,type=Path,required=True)
    cli.add_argument('--extra',type=Path,help='Additional COP-DEM input directory')
    cli.add_argument('--span',type=float,help='Build only the registered tiles at this span in degrees')
    args = cli.parse_args()
    args.cache.mkdir(parents=True,exist_ok=True)
    args.output.mkdir(parents=True,exist_ok=True)
    src = Sources(args)
    rows = []
    for x,y,span,res,name_ in SPEC['patches']:
        if args.span is not None and span!=args.span:continue
        if res!=input_grid(span)[name(floor(x),floor(y))]:
            raise ValueError(name_)
        alt,forest,classes = src.patch(x,y,span)
        packet,row = surface(alt,forest,classes,x,y,span)
        path = args.output/f'{x:g}_{y:g}_{span:g}.bin'
        path.write_bytes(packet)
        rows.append(row)
    (args.output/'index.json').write_text(json.dumps(rows,separators=(',',':'))+'\n',encoding='utf8',newline='\n')
    print(len(rows),'TINs,',sum(x[-2] for x in rows),'vertices,',sum(x[-1] for x in rows),'bytes')


if __name__=='__main__':
    main()
