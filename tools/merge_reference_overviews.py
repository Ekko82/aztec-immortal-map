"""Check a reference_overviews.py patch and append it without replacing terrain.

Default is a read-only check. Use --stage DIR to create a separate overlay
(new packets and both complete indices), or --apply to install it explicitly.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

MESH = Path('data/mobile/mesh/index.json')
INDEX = Path('data/pack-index.json')
PACKS = Path('data/packs')


def compact(value):
    return (json.dumps(value, separators=(',', ':'), ensure_ascii=False)+'\n').encode()


def key(row):
    return 'mesh_'+'_'.join(f'{v:g}' for v in row[:3])


def merge(root, directory, target=None):
    current = json.loads((root/MESH).read_bytes())
    packs = json.loads((root/INDEX).read_bytes())
    patch = json.loads((directory/'patch.json').read_bytes())
    rows = {key(row): row for row in patch['mesh']}
    if len(rows) != len(patch['mesh']):
        raise ValueError('Duplicate terrain cells')
    items = [(k, n) for values in patch['packs'].values() for k, n in values]
    if len(items) != len(rows) or dict(items) != {k: r[-1] for k, r in rows.items()}:
        raise ValueError('New pack entries do not match the new mesh index')
    existing = {key(row): row for row in current}
    registered = {k for group in packs.values() for k, n in group}
    bodies = {}
    for name, entries in patch['packs'].items():
        if (len(name) != 21 or not name.startswith('mesh-')
                or any(c not in '0123456789abcdef' for c in name[5:])):
            raise ValueError(f'Invalid packet name {name!r}')
        path = PACKS/(name+'.bin')
        body = (directory/path).read_bytes()
        if (sum(n for k, n in entries) != len(body)
                or 'mesh-'+sha256(body).hexdigest()[:16] != name):
            raise ValueError(f'Corrupt packet {name}')
        if name in packs:
            if (packs[name] != entries or any(existing.get(k) != rows[k] for k, _ in entries)
                    or (root/path).read_bytes() != body):
                raise ValueError(f'Existing packet differs: {name}')
            continue
        for k, _ in entries:
            if k in registered or k in existing:
                raise ValueError(f'Refusing to replace registered terrain {k}')
        for base in (root, target):
            if base is not None and (base/path).exists() and (base/path).read_bytes() != body:
                raise ValueError(f'Refusing to overwrite an unrelated file {base/path}')
        bodies[path] = body

    additions = [r for r in patch['mesh'] if key(r) not in existing]
    current.extend(additions)
    packs.update(patch['packs'])
    print(f'+{len(additions)} tiles, +{len(bodies)} packets, '
          f'+{sum(map(len, bodies.values()))} packet bytes. '
          f'Total {len(current)} tiles, {len(packs)} packs.')
    if target is None or (target.resolve() == root.resolve() and not additions):
        return
    (target/PACKS).mkdir(parents=True, exist_ok=True)
    (target/MESH).parent.mkdir(parents=True, exist_ok=True)
    for path, body in bodies.items():
        if not (target/path).exists():
            (target/path).write_bytes(body)
    # Publish the extended asset registry before the new mesh rows.
    for relative, index in ((INDEX, packs), (MESH, current)):
        destination = target/relative
        temporary = destination.with_suffix('.reference.tmp')
        with temporary.open('xb') as f:
            f.write(compact(index))
        temporary.replace(destination)


def main():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument('patch', type=Path, help='directory containing patch.json and data/packs')
    ap.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    group = ap.add_mutually_exclusive_group()
    group.add_argument('--apply', action='store_true')
    group.add_argument('--stage', type=Path)
    args = ap.parse_args()
    if args.stage and args.stage.resolve() == args.root.resolve():
        ap.error('Use --apply to update the atlas itself')
    merge(args.root, args.patch, args.root if args.apply else args.stage)


if __name__ == '__main__':
    main()
