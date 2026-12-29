"""Show three mapped Amur tributaries from zoom 5 at both river scales.

Run on the reader's existing river blocks after river_levels.py.
python tools/amur_tributaries.py STAGE
Merge STAGE/data as for ming_rivers.py. No raw download is required.

The detailed vertices come from SWORD v17c hb42, CC BY 4.0,
https://doi.org/10.5281/zenodo.23870877, including the existing
WorldCover join at reach 42264700081. No new headwaters are drawn.
The line through the modern Bureya reservoir is a reference centreline.
"""
from pathlib import Path
import argparse

import numpy as np
import shapely as sh

from build import DATA,jread
from ming_rivers import parts,publish,round_line
from vectors import decode,SCALES

WORLD='rworld_0_0'
FORK='river_125_50_3'
KEYS=(FORK,'river_130_50_3','river_135_50_3','river_134_52_8',WORLD)
# First detailed reach, start of the already visible lower reach, count.
# Bureya starts at the two Bureyas' confluence, upstream of the Niman.
# Use the local name Бурея. The Niman (42256700011) is a tributary.
SPECS=(
    ('Bureya',42256600151,(1342829,516628),(1324904,511053),18),
    ('Amgun',42212900126,(1346468,511095),(1365925,524327),22),
    ('Selemdzha',42264800136,(1343075,527459),(1299693,524297),39),
)


def rebuild(index):
    blocks={k:list(decode(v)) for k,v in parts(index,set(KEYS)).items()}
    heads={}
    for key in KEYS[:-1]:
        for i,(t,p) in enumerate(blocks[key]):
            heads.setdefault(p[0],[]).append((key,i))
    # The survey's western arm 42264100181 starts one source vertex
    # before the southern arm 42264100011. A generic short-gap join
    # returned 78 m upstream along 42264100021. Keep that branch once.
    a,b=(1289352,517456),(1289352,517449)
    (k,i),=heads[(1290269,517845)]
    (j,l),=heads[b]
    tag,p=blocks[k][i]
    side,q=blocks[j][l]
    assert k==j==FORK and (tag,side)==(805,806) and p[-3:]==[a,b,a]
    assert q[-1]==(1289400,517386) and len(heads[a])==1
    blocks[k][i]=(tag,p[:-2])
    blocks[j][l]=(side,[a]+q)
    world=blocks[WORLD]
    existing={p[0] for t,p in world if t%100<=5}
    # Keep the Amgun reference point. The other two pins are reach endpoints.
    fixed=[sh.Point(136.5186,52.4045)]
    for name,rid,cursor,end,count in SPECS:
        prev=None
        for _ in range(count):
            (key,i),=heads[cursor]
            tag,q=blocks[key][i]
            assert tag in (409,608,607,806)
            new=tag-tag%100+5
            if key.endswith('_8'):
                # Level-8 blocks are not requested at zoom 6.
                assert key=='river_134_52_8' and name=='Selemdzha'
                blocks[key][i]=None
                blocks['river_130_50_3'].append((new,q))
            else:
                blocks[key][i]=(new,q)
            line=sh.LineString(np.asarray(q)/SCALES['river'])
            p=round_line(line,fixed,SCALES['rworld'])
            assert len(p)>1 and p[0] not in existing
            assert prev is None or p[0]==prev
            world.append((new,p))
            cursor,prev=q[-1],p[-1]
        assert cursor==end and prev in existing
        print(name,'from SWORD',rid,'to',end,'promoted',count)
    return {k:[row for row in blocks[k] if row] for k in KEYS}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',type=Path)
    args=p.parse_args()
    index=jread(DATA/'pack-index.json')
    publish(args.stage,index,rebuild(index))
