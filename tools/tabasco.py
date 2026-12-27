"""Distinguish an uncertain wetland bend from an observed modern channel.

The divergent reach is on HydroSHEDS v2 segments 11103047, 11103042 and
11103034. At this scale one full channel is unambiguous only on the modern
permanent-water layer. Midpoints below are rounded to the vector grid.
Recompute with: python tools/tabasco.py path/to/N18W093.tif
Source: ESA WorldCover 2021 v200 N18W093, classes 80 and 90, CC BY 4.0.
"""
# Source intersection limits in the final 1e-4 degree line, south to north.
START=(-929151,182479)
END=(-929149,182560)
MODERN=[START,(-929150,182493),(-929149,182508),(-929150,182528),(-929149,182543),END]
def distinguish(tag,points):
    if START in points and END in points:
        a=points.index(START)
        b=points.index(END)
        assert a<b and tag<1000 and tag%200<100
        if a:yield tag,points[:a+1]
        yield tag+2000,points[a:b+1]  # historical view, dashed and uncertain
        yield tag+100,MODERN          # modern comparison only
        if b<len(points)-1:yield tag,points[b:]
    else:yield tag,points
def verify(src):
    import numpy as np
    import rasterio
    with rasterio.open(src) as ds:
        w=ds.window(-92.920,18.247,-92.913,18.257).round_offsets().round_lengths()
        tl=ds.window_transform(w)
        cover=ds.read(1,window=w)
        y=np.arange(START[1],END[1]+1)
        x=np.interp(y,[p[1] for p in MODERN],[p[0] for p in MODERN])
        rows=np.floor((y/10000-tl.f)/tl.e).astype(int)
        cols=np.floor((x/10000-tl.c)/tl.a).astype(int)
        assert np.all(cover[rows,cols]==80)
        for j in range(len(y)):
            indices=np.where(cover[rows[j]]==80)[0]
            run=next(r for r in np.split(indices,np.where(np.diff(indices)>1)[0]+1) if cols[j] in r)
            centre=(tl.c+(run.mean()+.5)*tl.a)*10000
            assert abs(x[j]-centre)<2, (x[j],centre)
        print(len(y),'modern cross-sections inside permanent water')
if __name__=='__main__':
    import sys
    verify(sys.argv[1])
