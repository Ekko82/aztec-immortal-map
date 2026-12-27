"""Resolve the modern-only reaches by both endpoints, not record order.
The vector packets remain unmodified. Apply the atlas's modern flag (+100)
only when decoding the lower reaches that have a historical substitute.
"""
from vectors import decode, SCALES

# Two cartographic levels carry the post-1855 Lower Yellow River.
# The last four reaches represent the present southward Huai connection.
PRESENT = {
    'river_110_35_3': [(1003,(114.8376,35.0198),(119.2348,37.7771))],
    'rworld_0_0': [(1003,(114.8375,35.02),(119.235,37.777))],
    'river_115_30_3': [
        (806,(118.7418,33.0948),(117.7626,33.0533)),
        (806,(118.8459,33.095),(119.2842,32.7183)),
        (806,(118.8459,33.095),(118.7437,33.095)),
        (806,(119.2842,32.7183),(119.6162,32.3539)),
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
            if name=='river_115_30_3' and tag==806:
                if ends in PRESENT[name]:
                    sequence = PRESENT[name].index(ends)
                    path = [coordinate(p) for p in pts]
                    downstream[sequence] = path[::-1] if sequence in (0,2) else path
                # Carry the existing meanders only up to Xuyi. The historic
                # turn toward Qingkou must precede today's southbound outlet.
                if ends[1] == (118.7418,33.0948):
                    channel = [coordinate(p) for p in reversed(pts)]
                    huai[2] = channel[:channel.index((118.4678,33.023))+1]
                elif ends[1] == (117.7636,33.0541):
                    huai[1] = [coordinate(p) for p in reversed(pts)]
                elif ends[1] == (115.5645,32.4024):
                    huai[0] = [coordinate(p) for p in pts]
            if ends in PRESENT[name]:
                matches.append(i)
        if len(matches) != len(PRESENT[name]):
            raise ValueError('Recheck historical water connections in '+name)
        result[name] = matches
    if result.keys() != PRESENT.keys():
        raise ValueError('Missing Yellow River or Huai River packet')
    if set(huai) != {0,1,2}:
        raise ValueError('Recheck Western Huai to Xuyi')
    basin['upper'] = huai[0]+huai[1]
    basin['turn'] = [huai[1][-1]]+huai[2]
    # The coarse world packet carries the Yangtze and the Yellow River,
    # but omits the Huai. Attach the same measured geometry used after zoom.
    basin['today'] = ([huai[1][-1]] + downstream[0] + downstream[2]
                      + downstream[1][1:] + downstream[3][1:])
    return result
