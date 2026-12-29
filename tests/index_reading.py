"""Regression cases from the chapter audit, including overlapping names and port handoffs."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json,os
from common import FILE
from guides import jump,enter
from reader_check import WEB,serve,ready,open_map,progress

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'qa'/'index-reading'
G={t['name']:t for t in json.loads((ROOT/'data/gazetteer.json').read_bytes())}
P=json.loads((ROOT/'data/story.json').read_bytes())['P']
ID=lambda s:G[s]['id']
CASES={
 '三江口':['三江口·喜申卫','忽儿海卫'],
 '两卫':['建州两卫','塔山两卫','东海女真两卫'],
 '三卫':['兴安岭诸卫所','兀良哈三卫','建州三卫'],
 '四卫':['南下朝贡的四卫','海西女真','辽海、三万等四卫'],
 '五卫':['大江下游五卫','朝鲜五卫都总府'],
 '军器局':['工部军器局','辽阳军器局'],
 '神庙之城':['乔卢拉','湖中都城'],
 '工匠区':['湖中都城工匠区','钦聪灿工匠区'],
 '屯田大营':['水谷城屯田大营','金湾城屯田大营'],
 '亚卡塔':['风之屋','库拉莫城的亚卡塔金字塔'],
 '亚卡塔金字塔':['风之屋','库拉莫城的亚卡塔金字塔'],
 '八邦':['塔拉斯科八邦','墨西加八邦'],
 '石刻城':['石刻城','刻石城'],
 '大水河':['阿托亚克河','大水河（瓦哈卡）'],
 '大盐湖':['大盐海','大盐湖（犹他）'],
 '铜矿山':['铜矿山','科巴大铜矿','红铜山'],
 '巴利亚多利德':['巴利亚多利德','白鹰城'],
 '梅里达':['蒂霍城','梅里达（西班牙）'],
 '科尔多瓦':['科尔多瓦','土河城'],
 '白色火山':['白色神山','羊蹄山'],
 '大白山':['乌伊塔阿库','长白山'],
 '金河':['朱诺大金矿区','费尔班克斯大金矿区'],
 '长岛':['蛇岛','神高山港','千里长岛','下加利福尼亚半岛','费尔南迪纳岛'],
 '鸟部':['普雷佩查鸟部','长船海部'],
 '东海大陆':['北美洲','欧洲'],
 '西潘古岛':['西潘古日本','西潘古大岛'],
 '小金字塔神庙':['尾村混沌神庙','祭湖城小金字塔神庙'],
 '羽蛇神庙':['湖中都城羽蛇神庙','羽蛇古城的羽蛇神庙','隐蛇城羽蛇神庙','奇琴尹察羽蛇大神庙','廿水城羽蛇神庙','金湾城羽蛇神庙','刻石城羽蛇神庙','祭湖城羽蛇神庙'],
 '北湾部':['北湾部','北河湾部'],
 '女神殿':['树蛇城女神殿','春之女神殿'],
 '白石之城':['湖中都城','白石之城（高地玛雅）'],
 '羽蛇城':['羽蛇城','羽蛇古城'],
 '基亚维斯特兰':['羽蛇城','羽蛇古城'],
 'Quiahuiztlán':['羽蛇城','羽蛇古城'],
 '金湾之地':['金湾之地','旧金山湾区'],
 '伊莎贝拉女王堡':['伊莎贝拉女王堡','新女王堡'],
 '女王堡':['伊莎贝拉女王堡','新女王堡'],
 '工匠大营':['王都工匠大营','都城工匠大营','京师盔甲厂'],
 '南方大陆':['丛林大陆','非洲'],
 '新大陆':['美洲大陆','西方的新大陆'],
 '西潘古':['西潘古日本','西潘古大岛','西潘古印度群岛'],
 '修斯劳人':['修斯劳人','斯劳斯人'],
 'Siuslaw':['修斯劳人','斯劳斯人'],
 '谷口前营':['东南谷口','红猴部落'],
 '谷口的前营':['东南谷口','红猴部落'],
 '河内':['河内国','怀庆府','东京·升龙'],
 '朝阳门':['朝阳门','南京·朝阳门'],
 '正阳门':['正阳门','南京·正阳门'],
 '鼓楼':['京师钟鼓楼','南京·鼓楼'],
 '奉天':['沈阳中卫','奉天殿','奉天门'],
 '奧克蘭':['西山港','塔马基一带'],
 '鳟鱼镇':['鳟鱼镇','巴尔萨斯河口']
}
PORTS=[[12,11,10,9,6,5],[5,3,0,16,21,25,28],[28,197,199,200,201,202,203],[203,204,209,211]]
RECALL=[(187,'北方木堡',66),(191,'北方木堡',66),(193,'北方木堡',66),(189,'锡塔夸罗邦堡垒群',71),
 (305,'谷口的前营','东南谷口'),(345,'谷口的前营','红猴部落'),
 (498,'工匠大营','王都工匠大营'),(540,'工匠大营','都城工匠大营'),(559,'工匠大营','都城工匠大营'),(716,'工匠大营','都城工匠大营'),
 (1006,'青铜冶炼所','雷金镇青铜冶炼所'),(1189,'南都云山城',313),(1411,'河内','河内国'),(1524,'河内','河内国'),
 (1555,'海南岛','海南岛'),(1590,'拉曼恰高地','拉曼查'),(1644,'巴巴多斯港口',557),(1647,'萨波特克山城',319),
 (1665,'忽石门卫所',242),(1698,'开原大城',262),
 (11,'首都三城','三城同盟'),(283,'夷洲','夷洲'),(735,'西方的长岛',59),(996,'长岛',204),
 (1006,'长岛','下加利福尼亚半岛'),(1296,'尼夫赫人','尼夫赫狗部'),(1329,'吉列迷','吉列迷'),
 (1548,'牛满河畔的卫所','土鲁亭山卫'),(1551,'兴安岭余脉的卫所','土鲁亭山卫'),
 (1665,'四卫','南下朝贡的四卫'),(1667,'五个卫所','大江下游五卫'),
 (1670,'三江口',244),(1674,'三江口',248),(1675,'八道岭','八道岭'),
 (1677,'两卫','塔山两卫'),(1691,'朝鲜五卫都总府','朝鲜五卫都总府'),
 (1703,'四卫','辽海、三万等四卫'),(111,'将作少府','将作少府'),(111,'战争投矛神庙','战争投矛神庙'),(153,'长弓营地','长弓营地'),
 (308,'谷口前营','东南谷口'),(349,'谷口前营','红猴部落'),(390,'钦甘巴特矿场',74),(755,'军匠所','树蛇城军匠所'),(756,'女神的偏殿','树蛇城女神殿'),(853,'红鸦大寨',135),
 (870,'北湾部',31),(1015,'鳟鱼港',12),(1097,'工匠大营','都城工匠大营'),(1282,'工匠大营','王都工匠大营'),
 (1408,'三方五湖','三方五湖'),(1430,'浙江杭州',550),(1437,'黑石山矿区','黑石山矿区'),(1475,'大宁卫旧地','大宁卫旧地'),
 (1517,'波吉通河',564),(1546,'湖中河口县',60),(1551,'矮山卫所','土鲁亭山卫'),(1552,'大明山堡','土鲁亭山卫'),
 (1596,'北湾部','北河湾部'),(1694,'开原府库','开原武库'),(1705,'工匠大营','京师盔甲厂')]

def check(ctx,w,h,url):
    OUT.mkdir(parents=True,exist_ok=True)
    p=open_map(ctx,url+'#view=-100.6,19.56,8.5',w,h)
    search=p.locator('#search')
    def shot(name):
        p.screenshot(path=OUT/f'{name}-{w}.jpg',quality=94,scale='css')
    try:
        for q,names in CASES.items():
            s=enter(p,q)
            titles=p.locator('.homonyms .item').evaluate_all('bs=>bs.map(b=>b.innerText.split("\\n")[0])')
            assert titles==names,(q,titles,names,p.locator('#drawer').inner_text()[:130])
            assert s['pane']=='search' and s['states']['route']==-1,q
            assert p.locator('.homonyms .item:focus').count()==1
            if q=='工匠大营':shot('workshops')
            if q=='北湾部':shot('bays')
            if q=='三江口':shot('rivers')
            if q=='三卫':shot('guards')
            if q=='羽蛇神庙':shot('temples')
        for n,word,target in RECALL:
            search.fill(f'第{n}章 {word}')
            selector=f'[data-spot="{target}"]' if isinstance(target,int) else f'[data-figure="{ID(target)}"]'
            focus=p.locator('.chapterMatches')
            assert focus.locator(selector).count(),(n,word,target,p.locator('#drawer').inner_text()[:172])
            assert '读音相近' not in focus.inner_text(),(word,focus.inner_text()[:95])
            if (n,word)==(1596,'北湾部'):shot('chapter-bay')
            if n in (870,1596,308,349):
                assert focus.locator('.item').count()==1,(n,focus.inner_text()[:130])
        shortcuts=[('1411 河内','河内国'),('河内 第1524章','河内国'),('1551 图鲁庭山卫','土鲁亭山卫'),
                   ('第 1551 图鲁庭山卫','土鲁亭山卫'),('多尔必和卫 第一千五百五十一章','朵儿必河卫'),
                   ('朵兒必河衛 #1551','朵儿必河卫'),('#1551 朵儿必河卫','朵儿必河卫')]
        for query,name in shortcuts:
            search.fill(query)
            assert p.locator(f'.chapterMatches [data-figure="{ID(name)}"]').count(),(query,name)
        print('PASS',w,len(CASES),'choices,',len(RECALL)+len(shortcuts),'chapter queries',flush=True)
        for name,index in [('琉球',695),('新西兰',697),('白海',710),('克里米亚汗国',715),('金帐汗国',729)]:
            s=jump(p,'#figure='+ID(name))
            pin=p.locator(f'.lexicon button[data-spot="{index}"]')
            assert pin.count()==1,(w,name)
            pin.click()
            s=ready(p)
            assert progress(s)[2]==index and '区域对照' in p.locator('#travel .chapters').first.inner_text()
            assert s['view']['z']<=P[index]['target']+.01,(name,s['view'])
            assert index in {v[0] for v in s['labels']},name
            if index in (695,697):shot('shore-'+str(index))
        s=jump(p,'#route=29&stop=7&edition=3')
        voyage=progress(s)[:2]
        assert voyage==(28,6),voyage
        s=enter(p,'北太平洋航路总结')
        assert s['states']['figure']==ID('北太平洋航路') and progress(s)[:2]==voyage,s['states']
        assert p.locator('.lexicon .readingSteps button').count()==4
        shot('summary')
        print('PASS',w,'reference cities, continuous voyage overview',flush=True)
        for ix,key in enumerate(['gulf','coast','alaska','islands']):
            p.locator(f'.figureCompare [data-viewtheme="{key}"]').first.click()
            s=ready(p)
            assert s['states']['compare']==key and progress(s)[:2]==voyage,(key,s['states'])
            ids=p.locator('.portChain button').evaluate_all('bs=>bs.map(b=>+b.dataset.spot)')
            assert ids==PORTS[ix],(key,ids)
            assert p.locator('#drawer').evaluate('d=>d.scrollWidth<=d.clientWidth+1')
            assert p.locator('.portChain span').first.evaluate('el=>Math.abs(el.getBoundingClientRect().left+12-el.closest(".portChain").getBoundingClientRect().left-20)<1')
            b=p.locator('#drawer [data-bookmark]')
            assert b.get_attribute('data-bookmark')==ID('北太平洋航路')+':'+key
            if ix==2:
                if b.get_attribute('aria-pressed')!='true':b.click()
                assert b.get_attribute('aria-pressed')=='true'
            if ix in (2,3):shot(key)
        p.locator('[data-open=menu]').first.click()
        p.locator('#drawer [data-open=bookmarks]').click()
        saved=p.locator(f'#drawer [data-figure="{ID("北太平洋航路")}"][data-part=alaska]')
        assert '极北海岸航路' in saved.inner_text()
        saved.click()
        s=ready(p)
        assert s['states']['compare']=='alaska' and progress(s)[:2]==voyage
        assert p.locator('.portChain button').evaluate_all('bs=>bs.map(b=>+b.dataset.spot)')==PORTS[2]
        p.locator('.lexicon [data-do="resume"]').click()
        assert progress(ready(p))[:2]==voyage
        for q,key in [('西湾航路','gulf'),('西海岸航路','coast'),('阿拉斯加航路','alaska'),('神启岛链航路','islands')]:
            s=enter(p,q)
            assert s['states']['compare']==key and progress(s)[:2]==voyage,(q,s['states'])
        p.locator('.lexicon [data-visit]').first.click()
        assert progress(ready(p))==(1,7,203)
        s=enter(p,'西北海岸的部族汇总')
        assert s['states']['compare']=='names' and progress(s)[:2]==(1,7)
        shot('tribes')
        p.locator('.figureCompare [data-viewtheme="base"]').click()
        assert ready(p)['view']==s['view']
        for figure,part,preview in [(ID('北太平洋航路'),'base','passage'),(ID('北太平洋航路'),'alaska','ports'),(s['states']['figure'],'names','peoples')]:
            s=jump(p,'#figure='+figure+'&compare='+part)
            assert progress(s)[0]==-1 and s['states']['figure']==figure
            shot(preview)
        print('PASS',w,'21 ports, four legs, itinerary and 8 coastal groups',flush=True)
    except Exception:
        shot('failure')
        raise
    finally:
        p.close()

if __name__=='__main__':
    with sync_playwright() as pw:
        for mobile in [True,False]:
            browser=pw.webkit.launch() if mobile else pw.chromium.launch(channel=os.getenv('CHANNEL') or None)
            try:
                ctx=browser.new_context(offline=True,is_mobile=mobile,has_touch=True,device_scale_factor=2 if mobile else 1,reduced_motion='reduce')
                ctx.set_default_timeout(6500)
                ctx.add_init_script("window.__atlasProbe=f=>window.readAtlas=f;Object.defineProperty(navigator,'clipboard',{value:undefined})")
                if mobile:ctx.route('**/*',serve)
                errors=[]
                ctx.on('weberror',lambda e: errors.append(str(e.error)))
                for size in ([(390,844),(320,568)] if mobile else [(1380,810)]):
                    check(ctx,*size,WEB if mobile else FILE.as_uri())
                assert not errors,errors[:3]
                ctx.close()
            finally:
                browser.close()
            assert not browser.is_connected()
