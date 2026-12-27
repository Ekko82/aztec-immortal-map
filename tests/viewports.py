"""Physical browser layouts. Use hit tests so that unseen obstructions cannot pass."""
from common import *
checks=[]
issues=[]
def evaluate(p,w,h):
    p.set_viewport_size({'width':w,'height':h})
    p.wait_for_function("([x,y])=>readAtlas().width===x&&readAtlas().height===y",arg=[w,h]);ready(p)
    def inspect(key):
        problems=p.evaluate("""()=>{
          const out=[];
          for(const e of document.querySelectorAll('.search,#share,#tools,#layers,#travel,#drawer,#meter,.top .chips')){
            if(e.hidden||!e.offsetWidth)continue;
            const b=e.getBoundingClientRect();
            if(b.left<-.9||b.right>innerWidth+.9||b.top<-.9||b.bottom>innerHeight+.9)out.push((e.id||e.className)+' outside');
            if(e.id&&e.scrollWidth>e.clientWidth+1)out.push((e.id||e.className)+' overflow '+(e.scrollWidth-e.clientWidth));
          }
          const t=document.querySelector('.top .chips');
          const share=document.querySelector('#share');
          if(t.offsetWidth&&innerWidth>=760&&t.getBoundingClientRect().right>share.getBoundingClientRect().left)out.push('chipoverlap');
          const a=readAtlas();
          if(a.states.route>=0&&!a.pane){
            if(a.states.overview){
              for(const v of a.stations)if(document.elementFromPoint(v.ax,v.ay)?.id!=='ink')out.push('badge-'+v.i);
            }
            if(a.chosen&&document.elementFromPoint(...a.chosen)?.id!=='ink')out.push('station');
          }
          return out;
        }""")
        checks.append([w,h,key,len(problems)])
        if problems:
            issues.append([w,h,key,problems])
            if len(issues)<6:shot(p,'problem-'+str(w)+'-'+key)
    visit(p,'mexico');inspect('base')
    js_press(p,'.top [data-open=routes]',False);inspect('routes')
    js_press(p,'[data-route="2"]');inspect('overview')
    p.select_option('#steps','16');ready(p);inspect('station')
    if w in (320,768,900,1024) or h<420:shot(p,'size-'+str(w)+'x'+str(h))
    js_press(p,'#travel [data-do=endRoute]')
    for name in ['layers','share']:
        js_press(p,'#'+name);inspect(name)
        js_press(p,'#drawer [data-do=close]')
    js_press(p,'#ruler');inspect('measure');js_press(p,'#endMeasure')
with browser() as br:
    page=openmap(br)
    for w,h in [(320,568),(360,640),(390,844),(430,932),(660,375),(740,360),(768,1024),(800,600),(840,375),(900,720),(1024,738),(1136,760),(1301,768),(1366,768),(1920,1080)]:
        evaluate(page,w,h)
    page.context.close()
    log('Layout cases',len(checks),'issues',len(issues),issues[:8])
    (OUTPUT/'layout.json').write_text(json.dumps({'checks':checks,'issues':issues,'events':events},indent=1),encoding='utf8')
    assert not events and not issues
