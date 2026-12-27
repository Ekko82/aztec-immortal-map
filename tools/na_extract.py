"""Extract the North American HydroSHEDS v2 network to a local work directory.

Download north-america_RIV_1s_v2r0.gdb.zip and unpack the .gdb directory.
https://download.geoservice.dlr.de/HYDROSHEDS_v2/files/North_America/
DLR EOC et al. (2026), based on TanDEM-X. CC BY 4.0. See SOURCES.md.
Dependency versions tested: pyogrio 0.13, pyarrow, shapely 2 and numpy 2.

This one-time step retains the complete directed graph for processing, before
map scale selection. Neither the downloads nor these work files are shipped.
"""
import argparse
from pathlib import Path
import sqlite3
import time
import numpy as np
import shapely as sh
import pyogrio

def extract(src,out):
    out.mkdir(exist_ok=True,parents=True)
    if (out/'na.sqlite').exists():
        raise FileExistsError("Choose an empty processing directory")
    layer=next(n for n,k in pyogrio.list_layers(src) if 'RIV_STREAMS' in n.upper() and 'Line' in str(k))
    info=pyogrio.read_info(src,layer=layer)
    n=info['features']
    assert info['crs']=='EPSG:4326' and n>0
    fields=dict(id='STRM_ID',down='STRM_DN',area='UPLAND_SKM',rank='ORD_STRAH',length='LENGTH_KM')
    dtype={'id':'i4','down':'i4','area':'f8','rank':'i2','length':'f4','x':'f8','y':'f8'}
    a={key:np.empty(n,fmt) for key,fmt in dtype.items()}
    pos=0
    began=time.perf_counter()
    db=sqlite3.connect(out/'na.sqlite.part')
    db.execute('PRAGMA journal_mode=OFF')
    db.execute('PRAGMA synchronous=OFF')
    db.execute('PRAGMA cache_size=-64000')
    db.execute('CREATE TABLE streams(id INTEGER PRIMARY KEY,wkb BLOB NOT NULL)')
    with pyogrio.open_arrow(src,layer=layer,columns=list(fields.values()),batch_size=32768,use_pyarrow=True) as (meta,stream):
        for batch in stream:
            end=pos+batch.num_rows
            for dest,attr in fields.items():
                a[dest][pos:end]=batch.column(attr).to_numpy(zero_copy_only=False)
            b=batch.column(meta['geometry_name'] or 'wkb_geometry').to_pylist()
            # Only the first vertex is needed for regional display rules.
            # Store original WKB for topology checks and generalisation later.
            geo=sh.from_wkb(b)
            start=sh.get_point(sh.get_geometry(geo,0),0)
            a['x'][pos:end]=sh.get_x(start)
            a['y'][pos:end]=sh.get_y(start)
            db.executemany('INSERT INTO streams VALUES (?,?)',zip(a['id'][pos:end].tolist(),b))
            if end//500000>pos//500000 or end==n:
                db.commit()
                print(end,'of',n,'records,',round(time.perf_counter()-began,2),'s',flush=True)
            pos=end
    db.commit()
    db.close()
    assert pos==n and np.isfinite(a['x']).all() and np.isfinite(a['y']).all()
    print('sequential IDs',bool((a['id']==np.arange(1,n+1)).all()),'range',a['id'].min(),a['id'].max())
    np.savez(out/'na.npz',**a)
    (out/'na.sqlite.part').rename(out/'na.sqlite')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source',type=Path)
    ap.add_argument('workdir',type=Path)
    args=ap.parse_args()
    extract(args.source,args.workdir)
