"""After building both editions, run python tests/chapter_check.py. No network."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
import reader_check as reader
from reader_check import WEB, open_map, progress, ready, tap

ROOT = reader.ROOT
STORY = json.loads((ROOT / 'data/story.json').read_bytes())
FILE = (ROOT / 'dist/aztec-immortal-map.html').as_uri()

def chapter(p, n, web=False):
    if web:
        url = WEB + '#chapter=' + str(n)
        if p.url != url:
            p.goto(url)
    else:
        p.locator('#search').fill(f'第 {n} 章')
    p.locator(f'#drawer[data-pane=search] h1:text-is("第 {n} 章")').wait_for()
    ready(p)
    drawer = p.locator('#drawer')
    assert drawer.evaluate('el=>el.scrollWidth<=el.clientWidth+1'), n
    for a, b, title, *_ in STORY['clues']:
        if a <= n <= b:
            assert title in drawer.inner_text(), (n, title)

def check_chapters(p, web):
    # These anchor visits must survive additional places or clues in a chapter.
    for n, route, stops in [(835, 27, range(22,30)), (1439, 28, [1,9,10,11]),
                            (1132, 28, [0,1,3]), (1791, None, []), (1792, None, []), (1793, None, []), (1794, None, []), (1795, None, []), (1796, None, []),
                            (1797, None, []), (1798, None, []), (1799, None, []), (1800, None, []), (1801, 3, [])]:
        chapter(p, n, web)
        found = p.locator('.chapterStops [data-visit]').evaluate_all('xs=>xs.map(x=>x.dataset.visit)')
        assert all(f'{route},{i}' in found for i in stops), (n, found)
        tap(p, '.chapterNav [data-do=copyChapter]')
        expected = WEB + '#chapter=' + str(n)
        value = p.locator('#manualLink:visible').input_value() if web else p.evaluate('window.copied')
        assert value == expected, value
        if n == 835:
            # 728–742、835 names this chapter explicitly. 833–839 only spans it.
            assert not p.locator('.chapterStops [data-visit="27,22"] small').count()
            assert p.locator('.chapterStops [data-visit="27,29"] small').inner_text() == '跨章'
            s = tap(p, '#drawer [data-route="27"][data-start="23"]')
            assert progress(s) == (27,23,271)
        elif n == 1439:
            assert progress(tap(p, '.chapterStops [data-visit="28,11"]')) == (28,11,307)
        elif n == 1132:
            assert p.locator('#drawer .inset h2').count() >= 2
        elif n in (1795,1796,1797,1799,1800):
            if n in (1795,1796):
                assert '暂不落点' in p.locator('#drawer').inner_text()
            assert not p.locator('#drawer [data-spot], #drawer [data-chapter-map]').count()
        elif n == 1798:
            assert '铁岭' in p.locator('#drawer').inner_text()
            assert p.locator('#drawer [data-spot="260"]').count()
        elif n == 1801:
            assert '公开开篇' in p.locator('#drawer').inner_text()
            # A single visit links directly to the route's starting stop.
            assert p.locator(f'#drawer [data-route="{route}"][data-start="0"]').count()==1
            for site in (261,262):
                assert p.locator(f'#drawer [data-spot="{site}"]').count()
        if n == STORY['version']:
            assert p.locator('.chapterNav button').last.is_disabled()
    prev = int(p.locator('.chapterNav button').first.get_attribute('data-chapter'))
    tap(p, '.chapterNav button')
    latest = STORY['version']
    assert prev == latest - 1
    tap(p, f'.chapterNav [data-chapter="{latest}"]')
    assert p.locator('#search').input_value() == f'第 {latest} 章'


def index_check(p):
    """Compare all search panels to the source, including gaps and repeated stops."""
    from collections import defaultdict
    import re

    def numbers(text):
        for a, b in re.findall(r'(\d+)(?:[-–](\d+))?', text or ''):
            yield from range(int(a), int(b or a)+1)

    routes, places = STORY['routes'], STORY['P']
    covered, sites, visits = set(), defaultdict(set), defaultdict(set)
    for a, b, _, _, ids, *_ in STORY['clues']:
        for n in range(a, b+1):
            covered.add(n)
            sites[n].update(ids)
    for place in places:
        for n in numbers(place['n']):
            covered.add(n)
            sites[n].add(place['index'])
    for i, trip in enumerate(routes):
        covered.update(numbers(trip['chapters']))
        for j, (at, episode) in enumerate(zip(trip['pts'], trip['episodes'], strict=True)):
            for n in numbers(episode[0]):
                covered.add(n)
                visits[n].add(f'{i},{j}')
                sites[n].add(at)
    regions = json.loads((ROOT/'data/territories.json').read_bytes())
    for row in regions['features']:
        covered.update(numbers(row.get('chapters')))
    hints = defaultdict(set)
    for key, text in json.loads((ROOT/'data/mentions.json').read_bytes()).items():
        for n in numbers(text):
            covered.add(n)
            if key.isdecimal():hints[n].add(int(key))
    for n, ids in hints.items():
        if not sites[n]:sites[n].update(ids)
    for row in json.loads((ROOT/'data/gazetteer.json').read_bytes()):
        covered.update(numbers(row['chapters']))
    frames = {}
    for a, b, primary, mode in json.loads((ROOT/'data/reading.json').read_bytes())['frames']:
        assert len(set(primary)) == len(primary) > 0 and mode in (0,1,2)
        assert all(0 <= i < len(places) for i in primary)
        for n in range(a,b+1):
            assert n in covered and n not in frames
            frames[n] = set(primary)
    for n,pin in [(98,36),(235,35),(368,60),(634,49),(927,48),(1035,211),
                  (1042,211),(1047,211),(1059,211),(1442,284),(1495,228),(1660,13),
                  (652,143),(653,54),(1114,202),(1254,212),(1288,160),
                  (1475,479),(1476,480),(1696,262),(1798,260)]:
        assert pin in frames[n]
    for n,pin in [(1042,31),(1047,88),(1059,663)]:
        assert pin in hints[n] and pin not in frames[n]
    last = STORY['version']
    assert all(0 < n <= last for n in covered)
    ordered = sorted(covered)
    # Click each map in the live UI. A synchronous batch tests the generated
    # links without fetching tiles for intermediate views between two frames.
    script = """([lo,hi])=>{
      const input=document.querySelector('#search'), drawer=document.querySelector('#drawer');
      const one=q=>drawer.querySelector(q), all=q=>[...drawer.querySelectorAll(q)];
      const checked=[];
      for(let n=lo;n<=hi;n++){
        input.value='第 '+n+' 章';input.dispatchEvent(new Event('input',{bubbles:true}));
        if(one('h1').textContent!==input.value)throw Error('chapter '+n);
        const nav=all('.chapterNav button').filter(e=>!e.dataset.do);
        const refs=all('[data-visit]').map(e=>e.dataset.visit);
        for(const b of all('[data-route][data-start]'))refs.push(b.dataset.route+','+b.dataset.start);
        const data=[!one('.empty'),nav.map(e=>+e.dataset.chapter||0),refs,[],[]];
        const link=one('[data-chapter-map]');
        const near={552:551,790:787,791:788,1133:1132}[n];
        if(near){
          const choices=all('.chapterParts [data-figure]').map(b=>b.dataset.figure);
          if(!one('.empty')||link||choices.join()!==[1,2].map(j=>'chapter-'+near+'-'+j).join())
            throw Error('skipped chapter '+n+' '+choices.join());
        }
        if(link){
          if(+link.dataset.chapterMap!==n)throw Error('wrong map '+n);
          link.click();
          if(drawer.dataset.pane!=='figure')throw Error('no map '+n);
          data[3]=all('.chapterPoints [data-spot]').map(e=>+e.dataset.spot);
          data[4]=all('.chapterAside [data-spot]').map(e=>+e.dataset.spot);
        }
        checked.push(data);
      }
      return checked;
    }"""
    mapped = 0
    for start in range(1, last+1, 100):
        result = p.evaluate(script, [start, min(last, start+99)])
        for n, (record, nav, stops, ids, related) in enumerate(result, start):
            assert record == (n in covered), (n, record)
            assert nav == [next((i for i in reversed(ordered) if i<n), 0),
                           next((i for i in ordered if i>n), 0)], (n,nav)
            assert set(stops) == visits[n], (n,stops,visits[n])
            visible = {i for i in frames.get(n,sites[n]) if not places[i].get('modern')}
            assert set(ids) == visible and len(ids) == len(visible), (n,ids,visible)
            if ids:assert set(related)==(hints[n]|sites[n])-visible and len(set(related))==len(related),(n,related)
            mapped += bool(ids)
    ready(p)
    print(last, 'chapters checked,', len(covered), 'indexed,', mapped, 'maps,',
          sum(map(len,visits.values())), 'chapter/stop matches')


def check_visits(p):
    chapter(p, 1184)
    fifth, seventh = (28,4,147), (28,6,147)
    assert progress(tap(p, '#drawer [data-route="28"][data-start="4"]')) == fifth
    # Both the clue buttons and ordinary place rows must honor the chosen chapter.
    for selector in ['.inset [data-spot="147"]','button.item[data-spot="147"]']:
        for n, visit in [(1202,seventh), (1184,fifth)]:
            tap(p, f'#travel .chapters .chapterRef[data-chapter="{n}"]')
            s = tap(p, '#drawer ' + selector)
            assert progress(s) == visit, (selector,n,progress(s))
    tap(p, '#travel .chapters [data-chapter="1202"].chapterRef')
    assert progress(tap(p, '.chapterStops [data-visit="28,6"]')) == seventh
    tap(p, '#search')
    tap(p, '#drawer [data-chapter="1202"]')
    assert p.locator('#search').input_value() == '第 1202 章'
    for visit in [fifth,seventh]:
        p.locator('#search').fill('尾村')
        s = tap(p, f'.chapterStops [data-visit="28,{visit[1]}"]')
        assert progress(s) == visit, progress(s)

def check_legacy(p, version):
    # Import the newest available save and leave older keys untouched.
    key = f'aztec-reader-{version}'
    current = 'aztec-reader-' + str(STORY['version'])
    p.evaluate('k=>localStorage.removeItem(k)', current)
    old = json.dumps(dict(ready(p)['states'], version=version))
    p.evaluate('([k,v])=>localStorage.setItem(k,v)', [key,old])
    assert progress(tap(p, '#travel [data-do=next]'))[:2] == (28,7)
    tap(p, '#share')
    assert progress(tap(p, '#drawer [data-do=restore]')) == (28,6,147)
    tap(p, '#share')
    tap(p, '#drawer [data-do=save]')
    assert p.evaluate('k=>localStorage.getItem(k)', key) == old
    assert p.evaluate('k=>!!localStorage.getItem(k)', current)
    tap(p, '#drawer [data-do=close]')

def run():
    routes = STORY['routes']
    assert len(STORY['P']) >= 656 and len(routes)==29 and sum(len(r['pts']) for r in routes)==306
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv('CHANNEL') or None, headless=True,
                                     args=['--disable-background-networking','--no-first-run'])
        try:
            for web in [True,False]:
                ctx = browser.new_context(offline=True, has_touch=True, is_mobile=True,
                                          reduced_motion='reduce', service_workers='block')
                ctx.set_default_timeout(6000)
                if web:
                    ctx.route('**/*', reader.serve)
                # Exercise fallback and successful copy without touching the system clipboard.
                clip = 'undefined' if web else '{writeText:async v=>window.copied=v}'
                ctx.add_init_script("window.__atlasProbe=f=>window.readAtlas=f;"
                                    "Object.defineProperty(navigator,'clipboard',{value:" + clip + "})")
                p = open_map(ctx, WEB if web else FILE, 360 if web else 320, 720)
                assert ready(p)['states']['version'] == STORY['version']
                index_check(p)
                check_chapters(p, web)
                check_visits(p)
                check_legacy(p, 1790)
                check_legacy(p, 1798)  # Last published reader with the same station numbering.
                ctx.close()
                print('PASS', STORY['version'], 'web' if web else 'offline', 'chapters, visits and legacy save')
        finally:
            for ctx in browser.contexts:
                ctx.close()
            browser.close()
        assert not browser.is_connected()

if __name__ == '__main__':
    run()
