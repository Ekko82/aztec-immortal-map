"""Normal map labels at the Amgun confluence, without search or a selected pin."""
import math
import os

from playwright.sync_api import sync_playwright
from common import D, FILE
from guides import jump
from reader_check import WEB, serve, ready, open_map, progress
from routes import validate_labels

MAN, NUR, HAM = 478, 219, 239
BASIN = '#view=139.85,52.38,7.35'

def names(p, s, *ids):
    # Exclude the extra label painted on top of a selected place.
    labels = {i: (x, y) for i, _, x, y in validate_labels(s)}
    for i in ids:
        assert i in labels, (D['P'][i]['t'], s['view'])
        assert p.evaluate('pt => document.elementFromPoint(...pt)?.id', labels[i]) == 'ink', (i, labels[i])
    return labels

def check(ctx, mobile, width, height):
    p = open_map(ctx, (WEB if mobile else FILE.as_uri()) + BASIN, width, height)
    activate = p.touchscreen.tap if mobile else p.mouse.click
    def pick(i, xy):
        activate(*xy)
        p.wait_for_function('i => readAtlas().states.selected === i', arg=i, timeout=5500)
        s = ready(p)
        assert p.locator('#travel .spot').get_attribute('data-place') == str(i)
        return s

    assert D['P'][MAN]['z'] == D['P'][HAM]['z'] == 5.4
    for z in (5.4, 6.45, 7.3, 7.9, 8.2, 9, 9.6, 10.2):
        s = jump(p, f'#view=139.73,52.94,{z}')
        assert s['states']['selected'] == -1
        names(p, s, MAN, NUR)
    if width == 320:
        # Keep both spellings, even between the top toolbar and the next garrison.
        edge='#view=143.027128,49.737649,5.4'
        for i in (MAN, NUR, HAM):
            s=jump(p,edge)
            xy=names(p,s,MAN,NUR,HAM)
            assert dict(t[:2] for t in s['labels'])[MAN]=='满径卫（满泾卫）'
            pick(i,xy[i])
            # A tap changes the camera but can leave the original hash intact.
            jump(p, BASIN)
        names(p, jump(p, '#view=139.848356,52.94,10.2'), MAN, NUR)
    for fragment, ids in [('#view=136.79,49.82,6.45', (240, 241, 242)),
                          ('#view=124.06,42.55,5.4', (260, 261, 262))]:
        names(p, jump(p, fragment), *ids)

    # Even when a single square suffices at low zoom, either name opens its own card.
    for i, z in [(MAN, 5.4), (NUR, 5.41), (HAM, 7.35)]:
        s = jump(p, f'#view=139.85,52.38,{z}')
        xy = names(p, s, MAN, NUR, HAM)
        assert xy[MAN][0] < xy[NUR][0]
        pick(i, xy[i])
    # At this scale, the squares separate before their touch padding separates.
    s = jump(p, '#view=139.73,52.94,7.4')
    names(p, s, MAN, NUR)
    scale = 256 * 2**7.4 / 360
    lon, lat = D['P'][MAN]['co']
    def merc(y):
        return math.degrees(math.asinh(math.tan(math.radians(y))))
    pick(MAN, (width / 2 + (lon - 139.73) * scale, height / 2 + (merc(52.94) - merc(lat)) * scale))

    s = jump(p, '#route=3&stop=1')
    start = progress(s)
    assert start == (2, 0, NUR)
    xy = names(p, s, MAN, NUR)
    assert progress(pick(MAN, xy[MAN])) == (2, 0, MAN)
    p.locator('#travel [data-do=resume]').first.click()
    assert progress(ready(p)) == start
    p.close()
    print('PASS adjacent garrisons, marker and label selection, route detour', width, height)

def run():
    with sync_playwright() as pw:
        for mobile in (False, True):
            browser = pw.webkit.launch(headless=True) if mobile else pw.chromium.launch(
                headless=True, channel=os.getenv('CHANNEL') or None)
            try:
                ctx = browser.new_context(offline=True, has_touch=mobile, is_mobile=mobile,
                                          reduced_motion='reduce', device_scale_factor=2 if mobile else 1)
                errors = []
                ctx.on('weberror', lambda e: errors.append(str(e.error)))
                ctx.set_default_timeout(7000)
                ctx.add_init_script('window.__atlasProbe=f=>window.readAtlas=f')
                if mobile:
                    ctx.route('**/*', serve)
                for w, h in ([(390, 844), (320, 568)] if mobile else [(1380, 816)]):
                    check(ctx, mobile, w, h)
                assert not errors, errors
                ctx.close()
            finally:
                browser.close()

if __name__ == '__main__':
    run()
