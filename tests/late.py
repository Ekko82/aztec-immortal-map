"""Regression checks for late chapters, chapter maps and two water periods."""
import os
from playwright.sync_api import sync_playwright
from guides import jump, visible
from reader_check import WEB, ROOT, serve, open_map, ready, tap, copy_link, progress

FILE = (ROOT/'dist/aztec-immortal-map.html').as_uri()


def chapter_map(p, chapter, points):
    return visible(p, dict(id='chapter-'+str(chapter), points=points))


def reading(p, point):
    s = p.evaluate('x=>readAtlas([x]).readings[0]', point)
    return s[0]


def places(ctx, p, online):
    # A pasted title, a modern alias and a chapter URL should lead to the same area.
    search = p.locator('#search')
    for title in ['第１７５９章 吉林乌拉', '一千七百五十九章　吉林乌拉', '第1,759章：吉林乌拉']:
        search.fill(title)
        assert p.locator('#drawer h1').inner_text() == '第 1759 章', title
        # A matching name from a pasted heading is promoted above the clues.
        target=p.locator('#drawer [data-spot="263"]')
        assert target.count()==1 and target.is_visible(), title
    assert '本章对应的输入地名' in p.locator('#drawer').inner_text()
    tap(p, '#drawer [data-spot="263"]')
    assert ready(p)['selection']=='海西乌拉部'
    s = tap(p, '#travel [data-do=previousPlace]')
    assert s['pane']=='search' and p.locator('#drawer [data-chapter-map="1759"]').count()
    tap(p, '#drawer [data-chapter-map="1759"]')
    s = chapter_map(p, 1759, [262,263])
    assert not s['stations'] and s['states']['route']==-1 and not s['modern']
    tap(p, '#drawer [data-spot="263"]')
    s = tap(p, '#travel [data-landmark="songhua-lake"]')
    assert s['modern'] and not s['states']['layers']['modern']
    assert '松花湖' in reading(p, [126.794,43.628])
    s = tap(p, '#drawer [data-do=geoBack]')
    assert not s['modern'] and s['selection']=='海西乌拉部'
    tap(p, '#travel [data-do=previousPlace]')
    chapter_map(p, 1759, [262,263])
    for n in [1760, 1759]:
        tap(p, f'#drawer [data-chapter-map="{n}"]')
        chapter_map(p, n, [262,263])
    tap(p, '#drawer [data-chapter="1759"]')
    assert p.locator('#drawer h1').inner_text()=='第 1759 章'
    search.fill('多级道路')
    assert not p.locator('#drawer .empty').count()
    assert p.locator('#drawer [data-figure="roads"]').count()
    search.fill('朝贡')
    more=p.locator('#drawer [data-do=moreClues]')
    assert more.count()
    shown=p.locator('#drawer .divider .chapterRef[data-chapter]')
    before=shown.count()
    tap(p, '#drawer [data-do=moreClues]')
    assert shown.count()>before>0
    search.fill('朝贡归途')
    assert p.locator('#drawer [data-chapter="1796"]').count()
    tap(p, '#drawer [data-chapter="1796"]')
    assert not p.locator('#drawer [data-chapter-map]').count()
    jump(p,'#chapter=1797')
    assert not p.locator('#drawer [data-chapter-map]').count()
    jump(p,'#chapter=1798')
    tap(p, '#drawer .chapterMap')
    chapter_map(p, 1798, [260])
    for n in (1799,1800):
        jump(p,'#chapter='+str(n))
        assert '章名线索' in p.locator('#drawer').inner_text()
        assert not p.locator('#drawer [data-chapter-map]').count()
    jump(p,'#chapter=1801')
    assert '镇南关' in p.locator('#drawer').inner_text()
    tap(p, '#drawer .chapterMap')
    chapter_map(p, 1801, [261,262])
    s=jump(p,'#route=28&stop=25&chapter=1800')
    assert (s['states']['route'],s['leg'])==(27,24)
    assert '朝廷' in p.locator('#drawer').inner_text()
    jump(p,'#chapter=9999')
    assert '索引为第 1 至' in p.locator('#drawer').inner_text()

    for n, ids in [(1378,[283,299]), (1492,[228,235]), (1513,[158]), (1514,[292]),
                   (1530,[211]), (1546,[211,212]), (1598,[434,156,158]), (1599,[158,300]),
                   (1600,[158,300]), (1653,[319]), (1655,[319]), (1693,[260]),
                   (1702,[260,262]), (1783,[262,393])]:
        jump(p, '#chapter='+str(n))
        if n in (1599,1600):
            assert not p.locator('#drawer [data-route="10"]').count()
        tap(p, '#drawer .chapterMap')
        chapter_map(p, n, ids)
    # 1655 stays in the tomb by 蛙水城. 鹿山城 comes up in the discussion.
    jump(p,'#chapter=1655')
    assert '鹿山城' in p.locator('#drawer').inner_text()
    for n, trip, stop in [(1514,9,0),(1606,10,2),(1653,5,8)]:
        jump(p, '#chapter='+str(n))
        assert p.locator(f'#drawer [data-route="{trip}"][data-start="{stop}"]').count(), n

    # A map is an overlay over an existing journey, even for a second call at the same port.
    s = jump(p, '#route=29&stop=7')
    start = progress(s)
    assert start == (28,6,147)
    search.fill('1759')
    tap(p, '#drawer .chapterMap')
    s = chapter_map(p, 1759, [262,263])
    assert progress(s)[:2] == start[:2]
    link = copy_link(p)
    assert 'figure=chapter-1759' in link and 'route=29&stop=7' in link
    tap(p, '#drawer [data-do=save]')
    tap(p, '#drawer [data-do=close]')
    tap(p, '#drawer [data-spot="262"]')
    tap(p, '#share')
    tap(p, '#drawer [data-do=restore]')
    chapter_map(p, 1759, [262,263])
    assert progress(tap(p, '#drawer [data-do=resume]')) == start
    if online:
        target=open_map(ctx, link, 1280, 800)
        chapter_map(target, 1759, [262,263])
        assert progress(tap(target, '#drawer [data-do=resume]')) == start
        target.close()


def water(p):
    for era in ['1495','modern','1495']:
        modern=era=='modern'
        points=[(126.794,43.628), (127.233361,43.565787), (126.996192,43.197754)]
        for x,y in points:
            s=jump(p, f'#view={x},{y},12&era={era}')
            assert s['modern']==modern
            label=reading(p,[x,y])
            assert ('松花湖' in label)==modern, (x,y,era,label)
        for x,y in [(126.78329,43.649546), (126.82582,43.64846),
                    (-98.140804,22.440137),(-98.37544,22.118032),
                    (-97.742448,23.774042),(-97.738712,23.774088)]:
            jump(p,f'#view={x},{y},15.4&era={era}')
            label=reading(p,[x,y])
            if modern or x in (-98.140804,-97.742448,-97.738712):
                assert label=='这里是陆地', (x,y,era,label)
        if modern:
            s=jump(p,'#view=126.794,43.628,12&era=modern')
            assert 'GLO-30' in s['centerSource'] and '54 米' in s['centerSource'],s['centerSource']


def check(browser, online):
    errors, overlays, outbound = [], [], []
    ctx=browser.new_context(offline=True, has_touch=True, is_mobile=online, device_scale_factor=2 if online else 1,
                            reduced_motion='reduce', service_workers='block')
    ctx.set_default_timeout(6000)
    ctx.on('weberror',lambda e:errors.append(str(e.error)))
    ctx.add_init_script("window.__atlasProbe=f=>window.readAtlas=f;Object.defineProperty(navigator,'clipboard',{value:undefined})")
    if online:
        def record(route):
            if 'data/overlays/' in route.request.url:
                overlays.append(route.request.url)
            serve(route)
        ctx.route('**/*',record)
    else:
        ctx.on('request',lambda req:outbound.append(req.url) if req.url.startswith(('https:','http:')) else None)
    try:
        p=open_map(ctx,(WEB if online else FILE)+'#chapter=1759',390 if online else 1280,844 if online else 800)
        initial=ready(p)
        assert 119<initial['view']['x']<131,initial['view']
        # Starting at Jilin loads the eastern shore but no modern-only overlay.
        if online:
            assert len(overlays)==1 and '/water-' in overlays[0],overlays
            east=overlays[0]
        places(ctx,p,online)
        water(p)
        if online:
            # The second page used for the shared trip has its own in-memory cache.
            assert overlays.count(east)==2,overlays
            assert sum('/water-' in u and u!=east for u in overlays)==1,overlays
            assert sum('/tracks-' in u for u in overlays)==2,overlays
            assert sum('/cities-' in u for u in overlays)==1,overlays
            assert sum('/history-' in u for u in overlays)==2,overlays
            assert len(overlays)==8 and len(set(overlays))==5,overlays
        assert not errors and not outbound,(errors,outbound)
        print('Local web' if online else 'Offline','chapter maps, visits, save/share/resume, water checks passed')
    finally:
        ctx.close()


if __name__=='__main__':
    with sync_playwright() as pw:
        for web in (True,False):
            browser=pw.webkit.launch(headless=True) if web else pw.chromium.launch(channel=os.getenv('CHANNEL') or None,headless=True)
            try:
                check(browser,web)
            finally:
                browser.close()
