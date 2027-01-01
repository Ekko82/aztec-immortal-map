"""Check exact search, secondary captions and ancient/modern comparison offline."""
import os
from playwright.sync_api import sync_playwright
from reader_check import WEB, open_map, ready, tap, progress, copy_link, serve, check_view
from guides import enter, jump, visible, figures, by_id

def check_search(page):
    def query(text, *selectors):
        page.locator('#search').fill(text)
        for selector in selectors:
            assert page.locator('#drawer ' + selector).count(), (text, selector)

    for title, expected in [('Pátzcuaro', 39), ('王都', 35), ('Tzintzuntzan', 35),
                            ('Pyramid of the Sun', 377), ('Teotihuacán', 40),
                            ('Seattle', 33), ('Tripui', 477), ('Río Tonalá', 400), ('Tonalá', 302),
                            ('Coatzacoalcos', 49), ('Rio Coatzacoalcos', 454)]:
        assert enter(page, title)['states']['selected'] == expected, title
    for text in ('图集', '作者地图', '挥剑斩云梦'):
        assert enter(page, text)['pane'] == 'figures', text
    query('铜矿山', '[data-spot="456"]', '[data-spot="155"]', '[data-figure="trade"]',
          '[data-figure="crow"]', '[data-figure="cuba"][data-part="mines"]')
    query('蛛穴部', '[data-figure="cuba"][data-part="mines"]', '[data-start="7"][data-route="7"]')
    query('海地大金部', '[data-figure="cuba"][data-part="islands"]')
    query('哈尼大河', '[data-figure="cuba"][data-part="west"]')
    for term, stop in [('尤卡木部', 18), ('泰诺村庄', 18), ('古巴特立尼达', 19),
                       ('Trinidad de Cuba', 19), ('圣地亚哥德古巴', 20),
                       ('月母部', 22), ('月母大部落', 22)]:
        query(term, f'[data-route="27"][data-start="{stop-1}"]')
    query('Trinidad', '[data-spot="152"]', '[data-spot="276"]',
          '[data-route="27"][data-start="18"]', '[data-route="8"][data-start="2"]')
    query('奇米村', '[data-spot="477"]', '[data-figure="trade"]')
    query('679', '[data-spot="477"]', '[data-spot="7"]', '[data-spot="14"]')
    for i, caption in [(7, '约雷姆部'), (9, '托尔潘部'), (14, '约梅部')]:
        assert page.locator(f'#drawer .inset [data-spot="{i}"]').first.inner_text() == caption
    s = tap(page, '#drawer [data-figure="trade"][data-part="supplies"]')
    assert s['states']['compare'] == 'supplies'
    trade = figures[9]
    for v in trade['compareViews'][1:]:
        tap(page, '#drawer [data-viewtheme="' + v[0] + '"]')
        visible(page, {**trade, 'points': v[3]})
    query('约雷姆部', '[data-spot="7"]', '[data-figure="trade"]')
    query('约梅部', '[data-spot="14"]', '[data-figure="trade"]')
    query('荒谷城', '[data-spot="69"]', '[data-figure="crow"]')
    query('第 1201 章', '.inset h2', '[data-figure="cuba"]')
    hits = page.locator('#drawer [data-spot]').evaluate_all('els=>els.map(b=>+b.dataset.spot)')
    # The 11 trading contacts and the island named as 古巴热土 in the chapter.
    assert set(hits) == {59,153,154,158,271,297,424,429,434,438,440,443}
    assert '古巴热土' in page.locator('#drawer [data-spot="59"]').inner_text()
    assert not page.locator('#drawer [data-visit],#drawer [data-start]').count()
    assert progress(enter(page, '东海探索')) == (27, -1, -1)

def check_guide(page):
    jump(page, '#route=28&stop=35')
    tap(page, '#layers')
    tap(page, '#drawer [data-switch="names"]')
    tap(page, '#drawer [data-do="close"]')
    enter(page, '古巴')
    state = visible(page, by_id['cuba'])
    assert not state['states']['layers']['names']
    assert {t[0] for t in state['labels'] if t[0] >= 0} == set(by_id['cuba']['points'])
    assert progress(tap(page, '#drawer [data-spot="151"]')) == (27, 34, 151)
    tap(page, '#travel [data-do=previousPlace]')
    visible(page, by_id['cuba'])
    state = tap(page, '#drawer [data-do=resume]')
    assert progress(state) == (27, 34, 133) and not state['states']['layers']['names']
    tap(page, '#travel [data-landmark=laguna-marland]')
    state = tap(page, '#drawer [data-do=geoBack]')
    assert not state['modern'] and not page.locator('#toast:visible').count()

def check_compare(ctx, page):
    start = jump(page, '#route=13&stop=1')
    assert not start['modern']
    button = '#travel [data-do=valleyWater]'
    now = tap(page, button)
    assert now['modern'] and progress(start) == progress(now)
    check_view(now, start)
    link = copy_link(page)
    assert 'valley=modern' in link
    other = open_map(ctx, link)
    assert ready(other)['modern'] and progress(ready(other)) == progress(start)
    then = tap(other, button)
    check_view(now, then)
    assert not then['modern'] and then['states']['layers']['dikes']
    assert progress(then) == progress(start)
    other.close()
    now = enter(page, '天火一岛')
    assert now['modern'] and now['states']['selected'] == 100
    then = tap(page, button)
    assert not then['modern'] and progress(now) == progress(then)
    check_view(then, now)
    assert tap(page, button)['modern']
    valley = enter(page, '墨西哥谷地')
    assert not valley['modern'] and valley['states']['selected'] == -1
    assert valley['states']['layers']['streams'] and progress(valley)[:2] == (12, 0)

if __name__ == '__main__':
    with sync_playwright() as pw:
        for engine in [pw.webkit, pw.chromium]:
            args = {'channel': os.getenv('CHANNEL') or None} if engine == pw.chromium else {}
            browser = engine.launch(headless=True, **args)
            try:
                errors = []
                ctx = browser.new_context(is_mobile=True, has_touch=True, offline=True,
                                          reduced_motion='reduce', service_workers='block')
                ctx.route('**/*', serve)
                ctx.on('weberror', lambda e: errors.append(str(e.error)))
                ctx.add_init_script("""window.__atlasProbe=fn=>window.readAtlas=fn;
                    Object.defineProperty(navigator,'clipboard',{value:undefined})""")
                page = open_map(ctx, WEB)
                check_search(page)
                check_guide(page)
                check_compare(ctx, page)
                assert not errors, errors
                ctx.close()
                print(engine.name, 'passed search, guides, valley and shared progress')
            finally:
                browser.close()
