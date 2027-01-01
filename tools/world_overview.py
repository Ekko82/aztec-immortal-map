"""Bake the website's default, label-free world sheets from the full offline edition.

Regenerate after changing the global terrain, water or map palette. Run build.py
before and after this script. A normal build uses the checked-in files as-is.
"""
import base64
import hashlib
import json
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def render(browser, width, ratio):
    ctx = browser.new_context(offline=True, viewport=dict(width=width, height=width),
                              device_scale_factor=ratio)
    try:
        ctx.add_init_script('window.__atlasProbe=f=>window.readAtlas=f')
        p = ctx.new_page()
        p.goto((ROOT / 'dist/aztec-immortal-map.html').as_uri() + '#view=0,0,0')
        p.wait_for_function('window.readAtlas && readAtlas().ready', timeout=60000)
        state = p.evaluate('readAtlas()')
        assert not state['failures'] and state['tiles'] and sorted(state['lod']) == ([3.2, 25.6] if width == 2560 else [3.2]), state['failures']
        assert abs(state['view']['x']) + abs(state['view']['y']) < 1e-6
        side = width * ratio
        raw = p.evaluate("""side => {
            const c=document.getElementById('map');
            if(c.width!==side || c.height!==side) throw Error('Unexpected world dimensions');
            return c.toDataURL('image/webp',side===1024 ? .96 : side===2048 ? .92 : .86);
        }""", side)
        assert raw.startswith('data:image/webp;base64,')
        data = base64.b64decode(raw.split(',', 1)[1])
        stem = f'overview{side}-' + hashlib.sha256(data).hexdigest()[:16]
        return stem, data
    finally:
        ctx.close()


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv('CHANNEL') or None)
        try:
            sheets = [render(browser, 512, 2), render(browser, 2048, 1), render(browser, 2560, 1)]
        finally:
            browser.close()
    directory = ROOT / 'data/overlays'
    for stem, data in sheets:
        (directory / (stem + '.bin')).write_bytes(data)
        print(stem, len(data))
    (ROOT / 'data/world-overview.json').write_text(
        json.dumps([stem for stem, _ in sheets], indent=2) + '\n', encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()
