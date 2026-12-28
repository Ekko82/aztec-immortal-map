"""Resolve the modern-only reaches by both endpoints, not record order.
The vector packets remain unmodified. Apply the atlas's modern flag (+100)
only when decoding the lower reaches that have a historical substitute.
"""
from vectors import decode, SCALES

# Two cartographic levels carry the post-1855 Lower Yellow River.
# The last four reaches represent the present southward Huai connection.
PRESENT = {
    'river_110_35_3': [(1003,(114.8308,35.0198),(119.0121,37.7935))],
    'rworld_0_0': [(1003,(114.831,35.02),(119.019,37.7915))],
    'river_110_30_3': [], # Common upper Huai, also needed by the world view.
    'river_115_30_3': [
        (806,(118.7405,33.0949),(117.7636,33.0541)),
        (806,(118.8413,33.0932),(119.2842,32.7183)),
        (806,(118.8413,33.0932),(118.7405,33.0949)),
        (806,(119.2842,32.7183),(119.7188,32.2966)),
    ]
}

def river_variants(index, assets, basin):
    groups = {k:v for k,v in index.items() if any(name in PRESENT for name,_ in v)}
    result = {}
    huai, downstream = {}, {}
    for name, body in assets(groups):
        if name not in PRESENT:
            continue
        scale = SCALES[name.split('_')[0]]
        def coordinate(point):
            return tuple(n/scale for n in point)
        matches = []
        for i,(tag,pts) in enumerate(decode(body)):
            ends = tag,coordinate(pts[0]),coordinate(pts[-1])
            if name=='river_110_30_3' and ends==(806,(113.7205,32.416),(115.5852,32.4243)):
                huai[-1] = [coordinate(p) for p in pts]
            if name=='river_115_30_3' and tag==806:
                if ends in PRESENT[name]:
                    sequence = PRESENT[name].index(ends)
                    path = [coordinate(p) for p in pts]
                    downstream[sequence] = path[::-1] if sequence in (0,2) else path
                # Carry the existing meanders only up to Xuyi. The historic
                # turn toward Qingkou must precede today's southbound outlet.
                if ends == PRESENT[name][0]:
                    channel = [coordinate(p) for p in reversed(pts)]
                    huai[2] = channel[:channel.index((118.4678,33.023))+1]
                elif ends[1] == (117.7636,33.0541):
                    huai[1] = [coordinate(p) for p in reversed(pts)]
                elif ends[1] == (115.5852,32.4243):
                    huai[0] = [coordinate(p) for p in pts]
            if ends in PRESENT[name]:
                matches.append(i)
        if len(matches) != len(PRESENT[name]):
            raise ValueError('Recheck historical water connections in '+name)
        result[name] = matches
    if result.keys() != PRESENT.keys():
        raise ValueError('Missing Yellow River or Huai River packet')
    if set(huai) != {-1,0,1,2}:
        raise ValueError('Recheck Western Huai to Xuyi')
    def linked(*lines):
        result=lines[0][:]
        for line in lines[1:]:
            if result[-1]!=line[0]:raise ValueError('Broken Huai confluence')
            result.extend(line[1:])
        return result
    basin['upper'] = linked(huai[-1],huai[0],huai[1])
    basin['turn'] = linked([huai[1][-1]],huai[2])
    # The coarse world packet carries the Yangtze and the Yellow River,
    # but omits the Huai. Attach the same measured geometry used after zoom.
    basin['today'] = linked([huai[1][-1]],*(downstream[i] for i in (0,2,1,3)))
    return {k:v for k,v in result.items() if v}
