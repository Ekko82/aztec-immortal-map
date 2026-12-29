"""Derive two present-day Khanka lake references without editing source data.

Run with the atlas tools directory on PYTHONPATH (or from inside tools).
  python tools/khanka_lakes.py fetch work/cover [--tiles local-geotiff-dir]
  python tools/khanka_lakes.py build work/cover work/khanka
The output is a staging overlay. No network is used by build.
© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data
(2021) processed by ESA WorldCover consortium. CC BY 4.0.
https://doi.org/10.5281/zenodo.7254221
"""
import argparse
from hashlib import sha256
from pathlib import Path

import numpy as np
from rasterio.features import shapes
from rasterio.warp import transform_geom
from scipy import ndimage as ndi
import shapely as sh
from shapely.geometry.polygon import orient

from build import DATA, MOBILE, assets, jread, compact
from lake_shapes import make_shape
from ming_lakes import rings
from vectors import decode, encode, SCALES

PPD = 12000
W, S, E, N = 131.94, 44.48, 132.90, 45.46
WINDOWS = {
    "nw": (W, 45., 132., N), "ne": (132., 45., E, N),
    "sw": (W, S, 132., 45.), "se": (132., S, E, 45.),
}
LAKES = [(215, "大兴凯湖", (132.43, 44.94)), (933, "小兴凯湖", (132.52, 45.35))]
OLD_BOUNDS = (131.98302, 44.52799, 132.83815, 45.33719)


def fetch(work, tiles):
    import coast_windows as cw
    cw.OUT, cw.TILES = work, tiles
    for name, box in WINDOWS.items():
        cw.window(name, box)


def pixel(x, y):
    return round((N-y)*PPD), round((x-W)*PPD)


def water_mask(work):
    wet = np.empty(pixel(E, S), bool)
    for name, (w, s, e, n) in WINDOWS.items():
        with np.load(work/(name+".npz")) as f:
            r, c = pixel(w, n)
            b, d = pixel(e, s)
            assert np.allclose(f["origin"], (w, n), rtol=0, atol=1e-8)
            classes = f["classes"]
            assert classes.shape == (b-r, d-c)
            wet[r:b, c:d] = classes == 80
    return wet


def lake_masks(wet):
    # An opening removes narrow river and pond connections without adding
    # any water. Seven samples separate the fishponds at the NE corner.
    mask = ndi.maximum_filter(ndi.minimum_filter(wet, size=7), size=7)
    # A one-cell seam at the observed mid-ridge throat separates the lake
    # fills. It does not imply that the sluice is impassable. The eastern
    # channel is already divided in the raster. Keep its river line.
    r, c = pixel(132.578, 45.31442)
    _, d = pixel(132.584, 45.31442)
    cut = int(mask[r, c:d].sum())
    assert 0 < cut < d-c
    mask[r, c:d] = False
    labels, _ = ndi.label(mask)
    ids = [int(labels[pixel(*site)]) for _, _, site in LAKES]
    assert all(ids) and ids[0] != ids[1]
    return labels, ids, cut


def outline(labels, code, window):
    row, col = window
    assert row.start and row.stop < labels.shape[0] and col.start and col.stop < labels.shape[1]
    a = labels[window] == code
    g, = [sh.geometry.shape(p) for p, v in shapes(a.astype("uint8"), mask=a, connectivity=4) if v]
    assert g.is_valid and g.area == int(a.sum())
    # Retain land holes >= 250 source cells (about 0.015 km² at 45° N).
    holes = [h for h in g.interiors if sh.Polygon(h).area >= 250]
    small = sh.Polygon(g.exterior, holes).simplify(1.25, preserve_topology=True)
    def geo(p):
        return (p + [col.start, row.start])*[1/PPD, -1/PPD] + [W, N]
    poly = orient(sh.set_precision(sh.transform(small, geo), 1/SCALES["water"]), sign=-1)
    raw = sh.transform(g, geo)
    assert poly.is_valid and len(poly.interiors) == len(holes)
    assert abs(poly.area/raw.area-1) < .001
    return raw, poly


def project(g, crs=6933):
    return sh.geometry.shape(transform_geom("EPSG:4326", "EPSG:"+str(crs), g))


def separation(lakes):
    # North-south surface separations, including any intervening wetlands.
    rows = []
    for x in (132.37, 132.40, 132.43, 132.46, 132.49, 132.52,
              132.55, 132.61, 132.64, 132.67, 132.70):
        cross = sh.LineString([(x, 45.20), (x, N)])
        a, b = [max(sh.get_parts(cross.intersection(g)), key=lambda p:p.length) for g in lakes]
        s, n = a.bounds[3], b.bounds[1]
        assert s < n
        gap = project(sh.LineString([(x, s), (x, n)]), 32653)
        rows.append([x, round(s, 5), round(n, 5), round(gap.length)])
    return rows


def publish(stage, index, updates):
    out = stage/"data/packs"
    out.mkdir(parents=True, exist_ok=True)
    manifest = dict(index)
    for old, parts in index.items():
        if not any(k in updates for k, _ in parts):
            continue
        records = {k:updates.pop(k, b) for k, b in assets({old:parts})}
        if "basin_215" in records and "basin_933" in updates and not any(
                k == "basin_933" for rows in index.values() for k, _ in rows):
            records["basin_933"] = updates.pop("basin_933")
        blob = b"".join(records.values())
        name = old.split("-")[0]+"-"+sha256(blob).hexdigest()[:16]
        if name == old:
            continue
        del manifest[old]
        manifest[name] = [[key, len(body)] for key, body in records.items()]
        (out/(name+".bin")).write_bytes(blob)
    assert not updates
    (out.parent/"pack-index.json").write_text(compact(manifest)+"\n", encoding="utf8", newline="\n")
    return dict(add=sorted(manifest.keys()-index.keys()), retire=sorted(index.keys()-manifest.keys()))


def build(work, stage):
    index = jread(DATA/"pack-index.json")
    source, = [b for k, b in assets({p:r for p, r in index.items()
               if any(k == "water_0_0" for k, _ in r)}) if k == "water_0_0"]
    rows = list(decode(source))
    basins = {row[0]:row for row in jread(MOBILE/"basin/index.json")}
    old = 933 not in basins
    if old:
        assert basins[215][1] == "Lake Khanka"
        assert not any(k == "basin_933" for parts in index.values() for k, _ in parts)
    else:
        assert all(basins[i][1:3] == [name, 0] for i, name, _ in LAKES)
    labels, ids, cut = lake_masks(water_mask(work))
    windows = ndi.find_objects(labels)
    raw, polys = zip(*(outline(labels, key, windows[key-1]) for key in ids))
    del labels
    assert polys[0].disjoint(polys[1])
    samples, check = separation(raw), separation(polys)
    assert max(abs(a[3]-b[3]) for a,b in zip(samples, check)) <= 30
    info = dict(cut_cells=cut, meridians_raw=samples, meridians_final=check, lakes=[])
    wdir, bdir = [stage/"data/mobile"/f for f in ("water", "basin")]
    for folder in (wdir, bdir):
        folder.mkdir(parents=True, exist_ok=True)
    updates = {}
    if old:
        first, = [i for i,(mode,p) in enumerate(rows) if mode == 0 and
                  np.allclose(sh.Polygon(np.asarray(p)/SCALES["water"]).bounds, OLD_BOUNDS, rtol=0, atol=1e-6)]
        zone = sh.box(W, S, E, N)
        for i, (_, p) in enumerate(rows):
            if i != first:
                assert sh.Polygon(np.asarray(p)/SCALES["water"]).disjoint(zone)
    for (i, name, site), source_poly, poly in zip(LAKES, raw, polys):
        assert poly.contains(sh.Point(site))
        records = rings(poly, 0)
        if old:
            if i == 215:
                rows[first] = records[0]
                rows.extend(records[1:])
            else:
                rows.extend(records)
        else:
            assert all(r in rows for r in records)
        meta = {"basin":i, "name":name, "modern":False}
        basins[i] = make_shape(records, meta, bdir, n=256)
        updates["basin_"+str(i)] = (bdir/(str(i)+".bin")).read_bytes()
        info["lakes"].append(dict(id=i, name=name, seed=site, row=rows.index(records[0]),
            holes=len(records)-1, vertices=sum(len(p) for t,p in records),
            bounds=list(poly.bounds), mask_km2=round(project(source_poly).area/1e6, 3),
            km2=round(project(poly).area/1e6, 3)))
    body = encode(rows)
    assert list(decode(body)) == rows
    updates["water_0_0"] = body
    for folder, value in ((wdir, [[0,0,len(body),sum(len(p) for t,p in rows)]]), (bdir, list(basins.values()))):
        (folder/"index.json").write_bytes((compact(value)+"\n").encode())
    info["water_delta"] = len(body)-len(source)
    info.update(publish(stage, index, updates))
    (stage/"khanka.json").write_bytes((compact(info)+"\n").encode())
    print("Water change (bytes):", info["water_delta"], "packages:", info["add"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("fetch")
    p.add_argument("work", type=Path)
    p.add_argument("--tiles", nargs="*", type=Path, default=[])
    p = sub.add_parser("build")
    p.add_argument("work", type=Path)
    p.add_argument("stage", type=Path)
    args = parser.parse_args()
    if args.command == "fetch":
        fetch(args.work, args.tiles)
    else:
        build(args.work, args.stage)
