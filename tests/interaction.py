"""Black-box browser interactions and export round trips in a temporary Edge context."""
from common import *
from PIL import Image, ImageStat
import math
tests=[]
def ok(msg):
    log('PASS',msg);tests.append(msg)
def mousepick(p,x,y):
    p.mouse.click(x,y)
    p.wait_for_timeout(205)
    ready(p)
def find(p,term):
    p.locator('#search').fill(term)
    p.wait_for_selector('#drawer[data-pane="search"]')
    return p.locator('#drawer').inner_text()
def toggle(p,key):
    press(p,'[data-switch="'+key+'"]')
def route(p,r):
    press(p,'.top [data-open=routes]',False);press(p,'[data-route="'+str(r)+'"]')
def do(p,what,wait=True):press(p,'[data-do="'+what+'"]',wait)
def run(p,br):
    assert state(p)['states']['route']==-1
    assert not p.evaluate('navigator.onLine')
    assert not any([state(p)['states']['layers'][k] for k in ['modern','kingdom','alliance','maya']])
    ok('离线启动、无预选路线、无现代或势力叠色')
    for a,found in [('Tzintzuntzan','钦聪灿'),('墨西哥城','湖中都城'),('神威湖','帕茨夸罗湖'),('第244章','河口要塞'),('第245章','广东广州'),('第一千七百八十九章','开原卫'),('Patzcuaro','帕茨夸罗湖'),('海西','吉林乌拉')]:
        content=find(p,a)
        assert found in content,(a,found,content[:120])
    for name in ['第87章','115','咸水湖']:
        assert '特斯科科湖' in find(p,name)
    content=find(p,'第1789章')
    assert '章名线索' in content and '建州' in content
    content=find(p,'第1790章')
    assert '章名线索' in content and '建州' in content and '赫图阿拉' in content
    shot(p,'latest')
    ok('中英文名称、无重音拼写、别名、中文和数字章号')
    p.keyboard.press('Escape')
    route(p,14)
    q=state(p)['stations'][4]
    mousepick(p,q['ax'],q['ay'])
    assert state(p)['leg']==4
    do(p,'next');assert state(p)['leg']==5
    do(p,'prev');assert state(p)['leg']==4
    do(p,'min');do(p,'expand')
    press(p,'.stopsLink')
    assert p.locator('.journeyList [data-leg]').count()==12
    shot(p,'timeline');press(p,'[data-leg="6"]');assert state(p)['leg']==6
    p.select_option('#steps','7');ready(p)
    do(p,'overview')
    assert state(p)['leg']==7 and state(p)['states']['overview']
    do(p,'resume');assert state(p)['leg']==7
    ok('点击站号、上下站、章节站点表、指定站点、全览保留进度')
    find(p,'赫图阿拉');press(p,'#drawer [data-spot="252"]')
    assert state(p)['states']['route']==14 and state(p)['leg']==7 and state(p)['selection']=='赫图阿拉'
    shot(p,'side-trip')
    do(p,'resume');assert state(p)['states']['selected']==D['routes'][14]['pts'][7]
    ok('跨区查看路线外地点后继续原行程')
    do(p,'togglePlay',False)
    p.wait_for_function("readAtlas().leg===9",timeout=10000)
    do(p,'togglePlay');assert not state(p)['playing']
    ok('自动播放真实计时并暂停')
    route(p,1)
    assert len(state(p)['stations'])==24
    p.select_option('#steps','10');ready(p)
    old=state(p)
    press(p,'#share');do(p,'save')
    press(p,'#drawer [data-do=close]')
    do(p,'endRoute')
    assert state(p)['view']==old['view']
    press(p,'#share');do(p,'restore')
    assert state(p)['states']==old['states'],(state(p)['states'],old['states'])
    ok('保存和恢复本机视角、路线、当前站')
    press(p,'#share')
    with p.expect_download(timeout=60000) as ev:do(p,'html',False)
    file=ev.value
    reopen=file.path()
    assert abs(reopen.stat().st_size-FILE.stat().st_size)<32000
    copy=p.context.new_page()
    copy.add_init_script('window.__atlasProbe=get=>window.readAtlas=get')
    copy.on('pageerror',lambda e:events.append(str(e)))
    copy.on('request',lambda r:events.append(r.url[:70]) if r.url.startswith('http') else None)
    # Give the downloaded artifact a real html suffix, outside the browser's temporary profile.
    temp=OUTPUT/'_offline-copy-test.html'
    try:
        file.save_as(temp)
        copy.goto(temp.as_uri(),timeout=40000);ready(copy)
        assert state(copy)['states']==old['states'],(state(copy)['states'],old['states'])
        do(copy,'next');assert state(copy)['leg']==11
    finally:
        copy.close()
        temp.unlink(missing_ok=True)
    ok('下载带进度的独立 HTML，离线重开并前进一站')
    press(p,'#drawer [data-do=close]')
    do(p,'endRoute')
    visit(p,'capital')
    v=state(p)['view']
    if VECTOR:
        assert max(state(p)['lod'])>=256 and '三角网' in state(p)['centerSource']
    else:assert state(p)['lod'][-1]==3600 and 'GLO-30' in state(p)['centerSource']
    press(p,'#layers')
    toggle(p,'modern')
    assert state(p)['states']['layers']['modern']
    press(p,'#drawer [data-do=close]')
    shot(p,'modern')
    assert not any(t[0] in (100,355,171) for t in state(p)['labels'])
    press(p,'#layers');toggle(p,'modern')
    toggle(p,'alliance');toggle(p,'contours')
    press(p,'#drawer [data-do=close]')
    assert state(p)['view']==v
    shot(p,'contours')
    press(p,'#layers');toggle(p,'alliance');toggle(p,'contours')
    press(p,'[data-base=plain]');press(p,'#drawer [data-do=close]')
    assert not state(p)['tiles'];shot(p,'plain')
    press(p,'#layers');press(p,'[data-base=terrain]');press(p,'#drawer [data-do=close]')
    ok(('三角网近景' if VECTOR else '30 米级近景')+'、古今水体切换、等高线、势力和简洁模式')
    press(p,'#ruler')
    mousepick(p,500,380);mousepick(p,775,345);mousepick(p,723,528)
    assert len(state(p)['states']['taps'])==3
    text=p.locator('#distance').inner_text()
    assert '公里' in text and '3 点' in text
    shot(p,'distance')
    press(p,'#undo');assert len(state(p)['states']['taps'])==2
    press(p,'#resetMeasure');assert not state(p)['states']['taps']
    press(p,'#endMeasure');assert not state(p)['measure']
    ok('多点大圆测距、撤销与清空')
    press(p,'#full');p.wait_for_function('!!document.fullscreenElement')
    press(p,'#full');p.wait_for_function('!document.fullscreenElement')
    ok('全屏进入与退出')
    route(p,14)
    if 'skip-png' not in sys.argv:
        press(p,'#share')
        for key,target in [('png',4096),('bigpng',6144)]:
            with p.expect_download(timeout=65000) as ev:do(p,key,False)
            download=ev.value
            with Image.open(download.path()) as im:
                assert im.format=='PNG' and max(im.size)==target
                im.load()
                assert min(ImageStat.Stat(im.resize((240,144))).stddev[:3])>15
                log('PNG',im.size,download.path().stat().st_size)
                im.thumbnail((1376,828));im.save(OUTPUT/('png-'+str(target)+'-preview.png'))
            ready(p)
        ok('4096 和 6144 像素 PNG 实际下载、解码和画面检查')
    assert not state(p)['failures'] and not events,events
    ok('无外部请求、无控制台错误和瓦片解码失败')
if __name__=='__main__':
    with browser() as br:
        page=openmap(br)
        try:
            run(page,br)
        except BaseException:
            page.screenshot(path=OUTPUT/'interaction-failure.png')
            raise
        finally:page.context.close()
    (OUTPUT/'interaction.json').write_text(json.dumps(tests,ensure_ascii=False,indent=1),encoding='utf8')
