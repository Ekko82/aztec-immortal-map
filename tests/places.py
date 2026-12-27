"""Open all location cards in the shipped browser map using the search box."""
from common import *
import csv
from routes import validate_labels
from collections import Counter
def run(br):
    p=openmap(br,width=1280,height=800)
    records=[];problems=[];emission=[];memory=[]
    cd=p.context.new_cdp_session(p);cd.send('Performance.enable')
    for i,pt in enumerate(D['P']):
        # Use an input event so the standard live search UI controls the result.
        result=p.evaluate("""([name,id])=>{
          const q=document.getElementById("search");q.value=name;
          q.dispatchEvent(new Event("input",{bubbles:true}));
          const el=document.querySelector('#drawer [data-spot="'+id+'"]');
          if(el)el.click();return !!el;
        }""",[pt['t'],i])
        if not result:problems.append([i,pt['t'],'search']);continue
        ready(p)
        snap=state(p);names=validate_labels(snap)
        # Check the same curved canvas paths as bathymetry, including islands.
        if pt['kind']!='w' and not pt.get('sea'):
            reading=p.evaluate('(a)=>readAtlas([a]).readings[0][0]',pt['co'])
            if any(tag in reading for tag in ('海深','近岸','湖岸','浅水','较浅','中等','较深','载入')):
                problems.append([i,pt['t'],'drawn water',reading])
        x,y=snap['chosen']
        ui=p.evaluate("""([x,y])=>{
          let b=document.querySelector('#travel .spot');
          const hit=document.elementFromPoint(x,y)?.id;
          const map=document.getElementById("map"),c=new OffscreenCanvas(1,1).getContext('2d',{willReadFrequently:true});
          c.drawImage(map,Math.round(x*map.width/map.clientWidth),Math.round(y*map.height/map.clientHeight),1,1,0,0,1,1);
          let pixel=Array.from(c.getImageData(0,0,1,1).data);
          return [b?.dataset.place,b?.querySelector('.tag')?.textContent,b?.querySelector('.chapters')?.textContent,
              hit, pixel,b?.getBoundingClientRect().right,b?.scrollWidth-b?.clientWidth]
        }""",[x,y])
        if not (snap['selection']==pt['t'] and ui[0]==str(i) and ui[1]==pt['basis'] and ui[2] and ui[3]=='ink' and ui[6]<2 and ui[5]<x):
            problems.append([i,pt['t'],ui])
        if not snap['tiles'] or snap['failures']:problems.append([i,pt['t'],'tiles',snap['failures'][:3]])
        active=any(t[0]==i for t in snap['labels'])
        if not active:emission.append([i,pt['t'],'hidden name'])
        if (pt['kind']!='w' and not pt.get('sea') and tuple(ui[4][:3]) in [(165,214,247),(158,211,247),(156,212,245)]):
            problems.append([i,pt['t'],'water pixel',ui[4]])
        records.append([i,pt['t'],snap['states']['selected'],pt['basis'],round(snap['view']['z'],2),len(names),int(active),ui[3],'-'.join(map(str,ui[4][:3]))])
        if i in (0,24,28,35,36,61,100,178,180,209,252,262,267,290,357,369,390,395):shot(p,'pin-'+str(i))
        if (i+1)%50==0 or i==len(D['P'])-1:
            mem=cd.send('Runtime.getHeapUsage')
            memory.append({'pins':i+1,'jsMiB':round(mem['usedSize']/1048576,1),'residentImageMiB':round(snap['pixels']*4/1048576,1),'vectorPoints':snap['points']})
            log(i+1,len(problems),len(emission),memory[-1]['residentImageMiB'],'MiB')
    cd.detach();p.context.close()
    with (OUTPUT/'browser-places.csv').open('w',encoding='utf-8-sig',newline='') as fp:
        w=csv.writer(fp);w.writerow('索引,名称,选中,性质,缩放,常规地名数,选中名可见,屏幕命中元素,图钉下底图RGB'.split(','));w.writerows(records)
    res={'screen':[1280,800],'searched':len(records),'hidden':emission,'issues':problems,'memorySamples':memory,'events':events}
    (OUTPUT/'browser-places.json').write_text(json.dumps(res,ensure_ascii=False,indent=1),encoding='utf8')
    log(problems[:10],emission[:10])
    assert len(records)==len(D['P']) and not problems and not emission and not events
if __name__=='__main__':
    with browser() as br:run(br)
