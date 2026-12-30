"""Calculate river legibility for the two shore scenarios.

python tools/river_visibility.py --out data/river-visibility.json
Use --check instead of --out to audit an existing file. No network or GIS
package is needed. No vertex or source drainage direction is changed.

Work on connected groups across all tiles. A tiny outlet can reach the drainage
area threshold before any other part of its basin does. Wait for a readable
span or a visible connection, whichever comes first. Never cull a short link
inside a longer chain. The renderer switches from rworld to river at z=5.98.
"""
from collections import defaultdict
from dataclasses import dataclass
import argparse
import math
from pathlib import Path

from build import DATA, INDEX, assets, jread, compact
from huanghuai import river_variants
from vectors import decode, SCALES

MIN_PX = 7
SWITCH = 5.98
CAP = 13.8
# Type keys and expected counts refer to entire reviewed components, not to
# every stream inside a rectangle. See docs/drainage.md for the water evidence.
SINKS = {
    1: (-1021654, 233185, 36),  # Santa Clara 多盐湖区
    2: (-1027371, 232388, 20),  # Calera
    4: (-1020710, 228665, 3),  # Laguna El Salitral
    5: (-1020563, 228315, 1),  # La Matanza 西北小洼地
    6: (-1020274, 230504, 4),  # Laguna Hernández
    7: (-1020432, 226465, 8),  # Laguna El Tule
    8: (-1026593, 246782, 51),  # Cañitas
    9: (-1019665, 233240, 18),  # Laguna El Saladillo
    11: (-1028757, 234443, 3),  # Laguna La Salada
    12: (-1017146, 226463, 5),  # Salinas de Hidalgo 盐湖洼地
    13: (-1028079, 235140, 1),  # Laguna La Quemada
    15: (-1017162, 233040, 20),  # Laguna El Perdido
}


@dataclass
class Reach:
    block: str
    ordinal: int
    tag: int
    head: tuple
    end: tuple
    box: tuple


def records(layer):
    scale = SCALES[layer]
    manifest = jread(INDEX)
    present = river_variants(manifest, assets, jread(DATA/'huanghuai.json'))
    selection = {k:v for k,v in manifest.items() if k.startswith(layer+'-')}
    def vertex(p):
        return (-180*scale if p[0]==180*scale else p[0],p[1])
    def north(y):
        return math.degrees(math.asinh(math.tan(math.radians(y/scale))))
    for key,body in assets(selection):
        for i,(tag,points) in enumerate(decode(body)):
            if i in present.get(key, ()):
                tag += 100
            xs,ys = zip(*points)
            yield Reach(key,i,tag,vertex(points[0]),vertex(points[-1]),
                        (min(xs)/scale,north(min(ys)),max(xs)/scale,north(max(ys))))


def gates(lines,detail,modern):
    # Merge components at their first visible level. Revisit only unassigned
    # rows at the next rank. A joined component has one threshold for all
    # still-pending rows, even when the next rank is a different packet.
    parent,extent = {},{}
    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k
    def add(r):
        a,b = r.head,r.end
        w,s,e,n = r.box
        for k in (a,b):
            if k not in parent:
                parent[k] = k
                extent[k] = r.box
                continue
            root = find(k)
            x,y,u,v = extent[root]
            w,s,e,n = min(w,x),min(s,y),max(e,u),max(n,v)
        a,b = find(a),find(b)
        parent[b] = a
        extent[a] = w,s,e,n

    by = defaultdict(list)
    for i,r in enumerate(lines):
        if (r.tag>=2000 if modern else r.tag%200>=100):
            continue
        level = r.tag%100
        z = max(SWITCH if detail else 0, round(level-.16,2) if level>3 else 0)
        by[z].append(i)
    levels = sorted(by)
    pending = []
    result = {}
    for z,until in zip(levels,levels[1:]+[16.0 if detail else SWITCH]):
        for i in by[z]:
            add(lines[i])
            pending.append((i,z))
        next_batch = []
        for i,start in pending:
            w,s,e,n = extent[find(lines[i].head)]
            diagonal = max(1e-8,math.hypot(e-w,n-s))
            first = min(CAP, math.ceil(100*math.log2(MIN_PX*360/(256*diagonal)))/100)
            if first >= until and until < (16 if detail else SWITCH):
                next_batch.append((i,start))
            elif max(z,first)>start:
                result[i] = round(100*min(until,max(z,first)))
        pending = next_batch
    assert not pending
    return result


def salt_basins(lines):
    # Only the detailed layer contains these 12 terminal networks.
    connected = defaultdict(list)
    for i,r in enumerate(lines):
        connected[r.head].append(i)
        connected[r.end].append(i)
    marked = {}
    for code,(x,y,count) in SINKS.items():
        end = x,y
        stack = connected[end][:]
        found = set()
        while stack:
            i = stack.pop()
            if i in found:
                continue
            found.add(i)
            r = lines[i]
            stack.extend(connected[r.head])
            stack.extend(connected[r.end])
        tips = {lines[i].end for i in found} - {lines[i].head for i in found}
        if len(found)!=count or tips!={end} or found.intersection(marked):
            raise ValueError(f'Review changed basin {code}: {len(found)} reaches, {tips}')
        marked.update(dict.fromkeys(found,code))
    return marked


def build():
    out = defaultdict(dict)
    for layer in ('river','rworld'):
        detail = layer=='river'
        lines = list(records(layer))
        old = gates(lines,detail,False)
        now = gates(lines,detail,True)
        basins = salt_basins(lines) if detail else {}
        for i in sorted(old.keys() | now.keys() | basins.keys()):
            r = lines[i]
            out[r.block][str(r.ordinal)] = [old.get(i,0),now.get(i,0),basins.get(i,0)]
        print(layer,len(lines),'reaches. Deferred in historical / current views:',
              len(old),len(now),'seasonal or modelled:',len(basins))
    return {k:out[k] for k in sorted(out)}


if __name__=='__main__':
    args = argparse.ArgumentParser(description=__doc__)
    flags = args.add_mutually_exclusive_group(required=True)
    flags.add_argument('--out',type=Path)
    flags.add_argument('--check',type=Path)
    command = args.parse_args()
    data = build()
    if command.check:
        if data!=jread(command.check):
            raise SystemExit('Stale river display rules')
    else:
        command.out.write_text(compact(data)+'\n',encoding='utf8',newline='\n')
