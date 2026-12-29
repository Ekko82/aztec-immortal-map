"""Compare a reviewed interior drainage path with a retained channel."""
import os
from playwright.sync_api import sync_playwright
from reader_check import WEB, serve, open_map, tap, copy_link
from guides import jump

VIEW = '#view=-89.412,19.451,10.07'
SAMPLES = [[-89.3690, 19.4793], [-89.4590, 19.4138]]
SWITCH = '#drawer [data-switch=runoff]'


def read(p):
    return [r[0] for r in p.evaluate('coords=>readAtlas(coords).readings', SAMPLES)]


def verify(br, mobile):
    ctx = br.new_context(offline=True, has_touch=True, is_mobile=mobile, reduced_motion='reduce')
    ctx.set_default_timeout(7000)
    ctx.route('**/*', serve)
    errors = []
    ctx.on('weberror', lambda e: errors.append(str(e.error)))
    ctx.add_init_script("""window.__atlasProbe=f=>window.readAtlas=f;
                          Object.defineProperty(navigator,'clipboard',{value:undefined})""")
    try:
        p = open_map(ctx, WEB + VIEW, *((390, 844) if mobile else (1280, 768)))
        before = read(p)
        assert '汇流线' not in before[0] and '河道' not in before[0] and '河道' in before[1], before
        tap(p, '#layers')
        assert p.locator(SWITCH).get_attribute('aria-checked') == 'false'
        tap(p, SWITCH)
        tap(p, '#drawer [data-do=close]')
        after = read(p)
        assert '推测汇流线' in after[0] and after[1] == before[1], (before,after)
        link = copy_link(p)
        assert 'runoff=1' in link
        q = open_map(ctx, link)
        assert read(q) == after
        q.close()
        jump(p, VIEW+'&runoff=1')
        tap(p, '#layers')
        tap(p, '#drawer [data-switch=streams]')
        assert p.locator(SWITCH).get_attribute('aria-checked') == 'false'
        tap(p, SWITCH)
        assert p.locator('[data-switch=streams]').get_attribute('aria-checked') == 'true'
        tap(p, SWITCH)
        tap(p, '#drawer [data-do=close]')
        assert read(p) == before
        jump(p, '#area=huanghuai&era=1495')
        tap(p, '#layers')
        assert not p.locator(SWITCH).count()
        assert not errors, errors
        print('phone' if mobile else 'desktop', before, '->', after, '->', 'restored')
    finally:
        ctx.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        for mobile in [False, True]:
            br = pw.webkit.launch(headless=True) if mobile else pw.chromium.launch(
                headless=True, channel=os.environ.get('CHANNEL') or None)
            try:
                verify(br, mobile)
            finally:
                br.close()
