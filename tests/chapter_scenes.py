"""Check chapter scenes without interpreting a comparison as a visit."""
import json
import os
from playwright.sync_api import sync_playwright
from reader_check import ROOT, WEB, serve, open_map, tap, progress, copy_link, check_view
from guides import jump, visible

reading = json.loads((ROOT / 'data/reading.json').read_bytes())
frames = {n:ids for a,b,ids,_ in reading['frames'] for n in range(a,b+1)}
scenes = reading['scenes']


def check(p):
    count = 0
    for key, rows in scenes.items():
        n = int(key)
        fig = 'chapter-'+key
        jump(p, '#figure='+fig)
        assert p.locator('.chapterHead [data-viewtheme]').count() == len(rows), key
        assert 2 <= len(rows) <= 4 and len(rows[0]) == 2
        for i, row in enumerate(rows):
            tab = 'scene'+str(i+1) if i else 'base'
            if i:
                tap(p, f'#drawer [data-viewtheme="{tab}"]')
            ids = row[2] if i else frames[n]
            assert len(ids) == len(set(ids)) and ids
            assert p.locator('.chapterHead [aria-pressed=true]').inner_text() == row[0]
            assert p.locator('.compareNote').inner_text() == row[1]
            assert ids == p.locator('.chapterPoints [data-spot]').evaluate_all('a=>a.map(el=>+el.dataset.spot)')
            s = visible(p, {'id':fig, 'points':ids})
            assert s['states']['compare'] == tab and progress(s) == (-1,-1,-1), (n,tab)
            count += 1
    assert frames[142] == [36,171] and frames[363] == [61]
    assert frames[1222] == [77] and 658 not in frames[1535]
    return count


def investigate(ctx, w, h):
    p = open_map(ctx, WEB+'#figure=chapter-27', w, h)
    try:
        count = check(p)
        # Check a comparison entered in the middle of a continuous voyage.
        jump(p, '#route=28&stop=25&figure=chapter-835')
        s = tap(p, '#drawer [data-viewtheme=scene2]')
        assert progress(s) == (27,24,-1)
        assert s['states']['compare'] == 'scene2'
        tap(p, '#drawer .chapterPoints [data-spot="296"]')
        back = tap(p, '#travel [data-do=previousPlace]')
        assert back['states']['compare'] == 'scene2' and progress(back) == (27,24,-1)
        check_view(s, back)
        url = copy_link(p)
        assert 'compare=scene2' in url and 'figure=chapter-835' in url and 'stop=25' in url
        q = open_map(ctx, url, 390 if w>700 else 1260, 844 if w>700 else 780)
        try:
            restored = visible(q, {'id':'chapter-835','points':scenes['835'][1][2]})
            assert restored['states']['compare'] == 'scene2' and progress(restored) == (27,24,-1)
            resumed = tap(q, '#drawer [data-do=resume]')
            assert progress(resumed) == (27,24,297)
        finally:
            q.close()
        print(w, h, len(scenes), 'chapters,', count, 'views. Place, back, share, resize, resume OK.')
    finally:
        p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        for mode, sizes in [('desktop',[(1336,798),(320,568)]),('webkit',[(390,844),(667,375)])]:
            br = pw.webkit.launch(headless=True) if mode=='webkit' else pw.chromium.launch(
                headless=True,channel=os.getenv('CHANNEL') or None)
            try:
                for w,h in sizes:
                    ctx = br.new_context(offline=True,has_touch=True,is_mobile=w<750,reduced_motion='reduce')
                    ctx.route('**/*', serve)
                    ctx.set_default_timeout(9000)
                    ctx.add_init_script("""window.__atlasProbe=f=>window.readAtlas=f;
                        Object.defineProperty(navigator,'clipboard',{value:undefined})""")
                    errors = []
                    ctx.on('weberror',lambda e:errors.append(str(e.error)))
                    try:
                        investigate(ctx,w,h)
                        assert not errors,errors
                    finally:
                        ctx.close()
            finally:
                br.close()
