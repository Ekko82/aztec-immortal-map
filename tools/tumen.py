"""Add the upper Tumen and Yalu to both scales of the existing reader map.

Run after tools/liao.py. Pass the offline cache from rivers_fetch.py as WORK.
python tools/tumen.py WORK STAGE
Merge STAGE/data as for tools/ming_rivers.py. No source files are downloaded.

Natural Earth 1:10m rivers (public domain), features 90 and 155, joined at
the first measured intersection with the map's SWORD v17c hb42 lines.
SWORD v17c, https://doi.org/10.5281/zenodo.23870877 (CC BY 4.0).
The two headwaters are generalized, not surveyed springs or borders.
"""
from pathlib import Path
import argparse

import numpy as np
import shapefile
import shapely as sh
from shapely.ops import substring

from build import DATA,jread
from ming_rivers import parts,publish,round_line,NE
from vectors import decode,SCALES

WORLD='rworld_0_0'
MAIN='river_125_40_3'
HIGH='river_128_40_8'
KEYS=(MAIN,'river_130_40_3','river_128_42_8',HIGH,'river_128_41_10',WORLD)
# Name, Natural Earth record, first two published SWORD reach nodes, first
# shared lower node with the overview, destination of the initial short reach.
SPECS=(
    ('Tumen',90,(1289477,420989),(1289499,420987),(1302493,427183),HIGH),
    ('Yalu',155,(1282821,415343),(1282804,415332),(1260623,409665),'river_128_41_10'),
)


def sources(work):
    with shapefile.Reader(str(work/NE),encodingErrors='replace') as src:
        for name,num,*_ in SPECS:
            assert src.record(num).name==name
            line=sh.geometry.shape(src.shape(num).__geo_interface__)
            yield line if name=='Tumen' else line.geoms[0].reverse()


def points(line):
    return [tuple(map(int,p)) for p in np.rint(np.asarray(line.coords)*SCALES['river'])]


def rebuild(index,work):
    raw=parts(index,set(KEYS))
    blocks={k:list(decode(raw[k])) for k in KEYS}
    heads={}
    ends={}
    for key in KEYS[:-1]:
        for i,(_,pts) in enumerate(blocks[key]):
            heads.setdefault(pts[0],[]).append((key,i))
            ends.setdefault(pts[-1],[]).append((key,i))
    world=blocks[WORLD]
    for (name,num,start,second,end,top),ne in zip(SPECS,sources(work)):
        # The original first reach is a ~200 m leaf. The measured splice is
        # in the next reach, still above the first confluence in both basins.
        (old,i),=heads[start]
        tag,stub=blocks[old][i]
        assert stub[-1]==second and tag in (409,410)
        assert start not in ends and ends[second]==[(old,i)]
        (key,j),=heads[second]
        t,q=blocks[key][j]
        detail=sh.LineString(np.asarray(q)/SCALES['river'])
        common=[v for v in sh.get_parts(ne.intersection(detail)) if v.geom_type=='Point']
        meet=min(common,key=detail.project)
        upper=points(substring(ne,0,ne.project(meet)))
        lower=points(substring(detail,detail.project(meet),detail.length))
        assert upper[-1]==lower[0] and lower[-1]==q[-1]
        # Keep the short initial line at the existing highest display level.
        # The rest of each trunk is visible as soon as its mouth is visible.
        blocks[old][i]=None
        blocks[top].append((tag,upper[:2]))
        blocks[MAIN].append((405,upper[1:]))
        blocks[key][j]=(t,lower)
        promoted=[(405,upper[1:])]
        cursor=lower[0]
        while cursor!=end:
            tag,q=blocks[key][j]
            assert q[0]==cursor and tag in (608,607,806)
            row=(tag-tag%100+5,q)
            if key==HIGH:
                blocks[key][j]=None
                blocks[MAIN].append(row)
            else:
                assert key.endswith('_3')
                blocks[key][j]=row
            promoted.append(row)
            cursor=q[-1]
            (key,j),=heads[cursor]
        assert blocks[key][j][0]==805
        assert len(promoted)==(31 if name=='Tumen' else 46)
        # Simplify each reach separately so that confluences stay exact.
        for tag,q in promoted:
            line=sh.LineString(np.asarray(q)/SCALES['river'])
            reduced=round_line(line,[],SCALES['rworld'])
            assert len(reduced)>1
            world.append((tag,reduced))
        assert any(p[0]==world[-1][1][-1] and t==805 for t,p in world[:-len(promoted)])
        print(name,'NE',num,'join',lower[0],'new overview reaches',len(promoted))
    return {k:[row for row in rows if row] for k,rows in blocks.items()}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('stage',type=Path)
    args=p.parse_args()
    index=jread(DATA/'pack-index.json')
    publish(args.stage,index,rebuild(index,args.work))
