"""Performance and touch tests. CDP targets only this task's headless browser."""
from common import *
import math,psutil,statistics
def compare(p0,p1,xlim=1e-5):
    return abs(p0['x']-p1['x'])>xlim or abs(p0['y']-p1['y'])>xlim
def measure_motion(p,br,mode):
    js=p.context.new_cdp_session(p)
    js.send("Performance.enable")
    procs=br.new_browser_cdp_session()
    def sample():
        us=js.send('Runtime.getHeapUsage')
        mem=procs.send('SystemInfo.getProcessInfo')['processInfo']
        totals={}
        for q in mem:
            try:
                rss=psutil.Process(q['id']).memory_info().rss/1048576
                totals[q['type']]=round(totals.get(q['type'],0)+rss,1)
            except psutil.Error:pass
        return dict(rssMiB=totals,jsUsedMiB=round(us['usedSize']/1048576,1),jsTotalMiB=round(us['totalSize']/1048576,1),
                    embedderMiB=round(us.get('embedderHeapUsedSize',0)/1048576,1),decodedMiB=round(state(p)['pixels']*4/1048576,1))
    before=sample()
    s=state(p)
    p.evaluate("""()=>{
      const obs=new PerformanceObserver(list=>{for(const e of list.getEntries())window.long.push(e.duration)});
      window.framesMs=[];window.long=[];window.stopTest=0;
      obs.observe({type:'longtask',buffered:false});
      function next(now){framesMs.push(now);if(!window.stopTest)requestAnimationFrame(next);else obs.disconnect()}
      requestAnimationFrame(next)
    }""")
    if 'drag' in mode:
        p.mouse.move(850,345);p.mouse.down()
        for i in range(110):
            p.mouse.move(850-i*3+35*math.sin(.052*i),345+83*math.sin(.062*i))
        p.mouse.up()
    if 'wheel' in mode:
        p.mouse.move(815,390)
        for i in range(42):
            p.mouse.wheel(0, -65 if i<22 else 50)
    if 'trip' in mode:
        p.locator('.top [data-open=routes]').click()
        p.locator('[data-route="14"]').click();ready(p)
        p.select_option('#steps','7');ready(p)
        p.select_option('#steps','11');ready(p)
    p.wait_for_timeout(100)
    ready(p)
    a=p.evaluate("()=>{stopTest=1;return [framesMs,long]}")
    t=state(p)
    ax=a[0]
    dt=[b-a for a,b in zip(ax,ax[1:]) if b>a]
    assert dt and t['view']!=s['view']
    report={'mode':mode,'seconds':round((ax[-1]-ax[0])/1000,2),'frames':len(dt),
      'averageFPS':round(1000/statistics.mean(dt),2),'medianMs':round(statistics.median(dt),2),
      'p95Ms':round(sorted(dt)[int(.95*len(dt))],2),'maxMs':round(max(dt),2),
      'over50ms':sum(q>50.5 for q in dt),'longTasksMs':[int(n) for n in a[1]],
      'memoryBefore':before,'memoryAfter':sample(),'from':s['view'],'to':t['view']}
    log(mode,report['averageFPS'],report['p95Ms'],report['maxMs'],len(a[1]),report['memoryAfter']['jsUsedMiB'])
    js.detach();procs.detach()
    return report
def touch(br):
    p=openmap(br,390,844,True,dpr=2,reduce=False)
    cd=p.context.new_cdp_session(p)
    def dispatch(event,pts):
        cd.send('Input.dispatchTouchEvent',{'type':event,'touchPoints':[{'x':x,'y':y,'id':i,'force':.5} for i,(x,y) in enumerate(pts)]})
    a=state(p)['view']
    dispatch('touchStart',[(185,300)])
    for j in range(20):dispatch('touchMove',[(185+j*4,300+j*3)])
    dispatch('touchEnd',[]);ready(p)
    b=state(p)['view']
    assert compare(a,b)
    dispatch('touchStart',[(148,395),(236,395)])
    for j in range(15):dispatch('touchMove',[(148-5*j,395),(236+5*j,395)])
    dispatch('touchEnd',[]);ready(p)
    c=state(p)['view']
    assert c['z']-b['z']>1.1,(a,b,c)
    p.touchscreen.tap(213,366);p.wait_for_timeout(78);p.touchscreen.tap(212,366);p.wait_for_timeout(400);ready(p)
    d=state(p)['view']
    assert .97<d['z']-c['z']<1.04,('double tap',c,d)
    p.locator('.top [data-open="routes"]').tap();p.locator('[data-route="14"]').tap();ready(p)
    s=state(p)['stations'][3]
    p.touchscreen.tap(s['ax'],s['ay']);p.wait_for_timeout(350);ready(p)
    assert state(p)['leg']==3
    shot(p,'touch-station')
    log('PASS touch')
    cd.detach();p.context.close()
    return {'drag':b,'before':a,'pinch':c,'doubleTap':d,'tappedStop':4}
if __name__=='__main__':
    with browser() as br:
        report=dict(version=br.version,offline=True,viewport=[1376,828],samples=[])
        p=openmap(br,reduce=False)
        begin=state(p)['view']
        p.mouse.dblclick(690,318);p.wait_for_timeout(280);ready(p)
        assert abs(state(p)['view']['z']-begin['z']-1)<.01
        log('PASS double click')
        visit(p,'mexico')
        report['samples'].append(measure_motion(p,br,'drag-default'))
        report['samples'].append(measure_motion(p,br,'wheel-default'))
        visit(p,'capital')
        report['samples'].append(measure_motion(p,br,'drag-deep'))
        report['samples'].append(measure_motion(p,br,'trip'))
        report['failures']=state(p)['failures']
        p.context.close()
        (OUTPUT/'performance.json').write_text(json.dumps(report,ensure_ascii=False,indent=1),encoding='utf8')
        report['touch']=touch(br)
        report['errors']=events
        (OUTPUT/'performance.json').write_text(json.dumps(report,ensure_ascii=False,indent=1),encoding='utf8')
        assert not events and not report['failures']
