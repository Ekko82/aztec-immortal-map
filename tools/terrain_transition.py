"""Generate intermediate relief packs for selected northern mountain corridors.

Reads a local NOAA ETOPO 2022 60 arc-second elevation GeoTIFF, plus the
atlas's existing vegetation classes. At 51.2 samples per degree these
triangles never claim more detail than the source. No network access.
The output is a separate manifest fragment and four content-addressed
groups. Running this tool does not rewrite existing atlas files.
"""

from pathlib import Path
from functools import lru_cache
import sys, json, hashlib, argparse, math
from mesh_stream import unpack

sys.dont_write_bytecode = True
import rasterio, numpy as np
from scipy.ndimage import distance_transform_edt, map_coordinates

B = 1.25
N = 64
Z = 10
TOL = 30
# Candidate strips on the outer edge of the high resolution area.
# Coordinates are west, south, east, north, aligned to 1.25 degrees.
REGIONS = {
    'brooks': [(-155, 66.25, -142.5, 70)],
    'chuk': [(173.75, 65, 180, 68.75)],
    'amur': [(136.25, 46.25, 138.75, 50)],
    'liao': [(127.5, 41.25, 130, 45)],
}


def tilekey(x, y, s, *_):
    return f'mesh_{x:g}_{y:g}_{s:g}'


def setup(root):
    rows = json.loads((root / 'data/mobile/mesh/index.json').read_bytes())
    data = {tilekey(*r): r for r in rows}
    sizes = json.loads((root / 'data/pack-index.json').read_bytes())
    loc = {}
    for name, pairs in sizes.items():
        offset = 0
        for k, n in pairs:
            if k.startswith('mesh_'):
                loc[k] = (name, offset, n)
            offset += n
    return data, loc


@lru_cache(None)
def coarse(k):
    # Decode the tree and attached observed vegetation/ground only.
    x, y, s, n, unit, tol, count, size = data[k]
    name, offset, size = loc[k]
    buff = (ROOT / 'data/packs' / (name + '.bin')).read_bytes()[offset : offset + size]
    raw = unpack(buff)
    stride = n + 1
    end = stride * stride - 1
    rank, step, flags = raw[:3]
    assert n == 1 << rank and flags & 2
    p = 3
    g = len(raw) - count
    forest = np.zeros(end + 1, 'float32')
    biome = np.full(end + 1, -1, 'int16')
    state = np.zeros(end + 1, 'int8')

    def take(i):
        nonlocal p, g
        t = raw[p]
        p += 1
        q = t & 127
        shift = 7
        while t & 128:
            t = raw[p]
            p += 1
            q |= (t & 127) << shift
            shift += 7
        if q:
            state[i] = 2
            if flags & 1:
                forest[i] = ((q - 1) & 3) / 3
            biome[i] = raw[g]
            g += 1
        else:
            state[i] = 1

    def visit(a, b, c, d):
        if not d:
            return
        m = (a + b) // 2
        if not state[m]:
            take(m)
        if state[m] == 2:
            visit(c, a, m, d - 1)
            visit(b, c, m, d - 1)

    for i in (0, n, end, end - n):
        take(i)
    visit(0, end, n, 2 * rank)
    visit(end, 0, end - n, 2 * rank)
    assert p == len(raw) - count and g == len(raw)

    # Interpolating fractions is appropriate for the coarse tree layer.
    # Terrain class IDs always use an observed category, never a numeric average.
    def mix(i, delta):
        if state[i] != 2:
            forest[i] = (forest[i - delta] + forest[i + delta]) * 0.5

    if flags & 1:
        h = n // 2
        while h:
            step = 2 * h
            for a in range(h, n, step):
                for b in range(h, n, step):
                    mix(a * stride + b, ((stride - 1) if (a ^ b) & step else stride + 1) * h)
            for a in range(0, n + 1, step):
                for b in range(h, n, step):
                    mix(a * stride + b, h)
            for a in range(h, n, step):
                for b in range(0, n + 1, step):
                    mix(a * stride + b, h * stride)
            h //= 2
    g = biome.reshape(stride, stride)
    ix = distance_transform_edt(g < 0, return_distances=False, return_indices=True)
    return forest.reshape(stride, stride), g[tuple(ix)].astype('uint8')


def cover(x, y):
    c = x + B * 0.5
    d = y + B * 0.5
    choices = [tilekey(math.floor(c / s) * s, math.floor(d / s) * s, s) for s in [5, 2.5]]
    k = next(k for k in choices if k in loc)
    xx, yy, s, n, *_ = data[k]
    assert x >= xx and x + B <= xx + s and y >= yy and y + B <= yy + s
    forest, biome = coarse(k)
    j, i = np.mgrid[0 : N + 1, 0 : N + 1]
    j = (yy + s - y - B + j * B / N) * n / s
    i = (x - xx + i * B / N) * n / s
    return map_coordinates(forest, [j, i], order=1), map_coordinates(biome, [j, i], order=0)


def build(t, x, y):
    # ETOPO 2022 60 arc-seconds offers 60 samples per degree.
    # Target step is 1.25/64 degrees, i.e. 51.2 samples/degree.
    assert t.width == 21600 and t.height == 10800 and N / B <= 60
    assert np.allclose(t.bounds, (-180, -90, 180, 90))
    field = t.read(
        1,
        window=(
            (round((90 - y - B) * 60) - 1, round((90 - y) * 60) + 1),
            (round((x + 180) * 60) - 1, round((x + 180 + B) * 60) + 1),
        ),
    )
    if x + B == 180:
        # One authentic adjacent pixel across the date line, never edge padding.
        east = t.read(
            1, window=((round((90 - y - B) * 60) - 1, round((90 - y) * 60) + 1), (0, 1))
        )
        field = np.hstack([field, east])
    assert field.shape == (77, 77)
    axis = np.arange(N + 1) * B * 60 / N + 0.5
    rows, cols = np.meshgrid(axis, axis, indexing='ij')
    z = map_coordinates(field.astype('float32'), [rows, cols], order=1)
    assert z.min() > -11000 and z.max() < 9000
    trees, types = cover(x, y)
    return encode(z.clip(min=0), trees, types, Z, TOL)


def main():
    global ROOT, data, loc, encode
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('dem', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    opt = p.parse_args()
    ROOT = opt.root.resolve()
    sys.path.insert(0, str(ROOT / 'tools'))
    from terrain_detail import encode

    data, loc = setup(ROOT)
    folder = opt.output
    packs = folder / 'data/packs'
    packs.mkdir(exist_ok=True, parents=True)
    patch = {'mesh': [], 'packs': {}}
    with rasterio.open(opt.dem) as t:
        for key, boxes in REGIONS.items():
            buf = bytearray()
            items = []
            for w, s, e, n in boxes:
                for y in np.arange(s, n, B):
                    for x in np.arange(w, e, B):
                        k = tilekey(x, y, B)
                        chunk, count = build(t, x, y)
                        items.append([k, len(chunk)])
                        patch['mesh'].append([x, y, B, N, Z, TOL, count, len(chunk)])
                        buf.extend(chunk)
            name = 'mesh-' + hashlib.sha256(buf).hexdigest()[:16]
            patch['packs'][name] = items
            (packs / (name + '.bin')).write_bytes(buf)
            print(key, len(items), len(buf), name)
    (folder / 'patch.json').write_text(json.dumps(patch), encoding='utf8')
    print('Total:', len(patch['mesh']), sum(z[-1] for z in patch['mesh']), 'bytes')


if __name__ == '__main__':
    main()
