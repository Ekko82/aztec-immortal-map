"""Split river paths by display level without cutting a line at a tile edge.

Run after generating the base river layer. Supply an input and output directory
with index.json and {x}_{y}.bin files. The output uses distinct three-part filenames. A path is
filed by the first vertex but queried by the full extent. Floating coordinates
are never re-quantised in this step.
"""
from collections import defaultdict,Counter
from pathlib import Path
import argparse,json
from vectors import decode,encode,SCALES
from tabasco import distinguish
def divide(src,dest,window):
    dest.mkdir(parents=True,exist_ok=True)
    index=json.loads((src/'index.json').read_bytes())
    if any(len(row)!=4 for row in index):raise ValueError('Expected raw 5-degree blocks from rivers.py')
    scale=SCALES['river']
    groups=defaultdict(list)
    counts=Counter()
    tabasco=0
    for row in index:
        k='_'.join(map(str,row[:-2]))
        records=decode((src/(k+'.bin')).read_bytes())
        if k=='-95_15':
            records=(p for t,l in records for p in distinguish(t,l))
        for tag,points in records:
            # At Tampico the detailed coast already draws the open inlet.
            # Stop at its first bank crossing, before the low-resolution RIV
            # outlet crosses the banks again. The world map has no such inlet.
            if tag==1004 and points[0]==(-978457,222068) and points[-1]==(-977877,222606):
                stop=points.index((-978063,222549))
                points=points[:stop+1]+[(-978062,222550)]
            # Soto la Marina: the open inlet already carries the end of the
            # river. Keep the last plotted vertex on route 28, before the
            # downstream model line becomes two isolated strokes on the spit.
            if tag==805 and points[0]==(-977751,237821) and points[-1]==(-977367,237743):
                points=points[:points.index((-977485,237763))+1]
            if tag>=2000:tabasco+=1
            zoom=tag%100
            start,step=(3,5) if zoom<8 else (8,2) if zoom<10 else (10,1)
            x,y=points[0]
            bucket=(x//(scale*step)*step,y//(scale*step)*step,start)
            groups[bucket].append((tag,points))
            counts[start]+=1
    if tabasco!=1:raise ValueError('Check the Tabasco wetland intersection before rebuilding')
    layers=[]
    extents={}
    for cell,values in sorted(groups.items()):
        key='_'.join(map(str,cell))
        b=encode(values)
        assert list(decode(b))==values
        (dest/(key+'.bin')).write_bytes(b)
        layers.append([*cell,len(b),sum(len(line) for _,line in values)])
        low_x=180*scale;high_x=-low_x
        low_y=90*scale;high_y=-low_y
        for _,line in values:
            xx,yy=zip(*line)
            low_x=min(low_x,min(xx));high_x=max(high_x,max(xx))
            low_y=min(low_y,min(yy));high_y=max(high_y,max(yy))
        extents[key]=[low_x/scale,low_y/scale,high_x/scale,high_y/scale]
    for data,path in [(layers,dest/'index.json'),(extents,window)]:
        path.write_text(json.dumps(data,separators=(',',':'))+'\n',encoding='utf8',newline='\n')
    print(len(layers),'groups, paths by first level',sorted(counts.items()),sum(r[-2] for r in layers),'bytes. All integer vertices and tags round-tripped.')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['input','output','windows']:parser.add_argument(name,type=Path)
    args=parser.parse_args()
    divide(args.input,args.output,args.windows)
