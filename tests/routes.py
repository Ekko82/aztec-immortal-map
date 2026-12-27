"""Actual offline HTML: use its real buttons and selects; no synthetic map state."""
from common import *
import math,csv
def validate_labels(s):
    labels=[t for t in s['labels'] if not t[5]]
    for i,(k,n,x,y,(l,t,r,b),_) in enumerate(labels):
        for _,n2,_,_,(u,v,w,h),_ in labels[:i]:
            assert min(w,r)<=max(u,l) or min(h,b)<=max(t,v),[n,n2,s['view']]
    return [q[:4] for q in labels]
def routecheck(br,width,height,mobile=False):
    p=openmap(br,width,height,touch=mobile,dpr=1.5 if mobile else 1)
    mobile_id='mobile' if mobile else 'desktop'
    issues=[]
    def check(value,*data):
        if not value:
            issues.append(list(data))
            if len(issues)<7:log('!',*data)
    def safe(rec):
        f=rec['frame']
        return f['left'],f['top'],f['left']+f['w'],f['top']+f['h']
    def choose(i):
        js_press(p,'.top [data-open="routes"]',False)
        js_press(p,'#drawer [data-route="'+str(i)+'"]')
    s=state(p)
    assert not s['stations'] and s['states']['route']==-1
    records=[]
    metrics=[]
    # Switch directly between routes, then close and compare in precisely the same view.
    for index,r in enumerate(D['routes']):
        choose(index);s=state(p);a=validate_labels(s)
        check(s['states']['route']==index and s['leg']==-1,index,'initial route')
        check(sorted(v['i'] for v in s['stations'])==list(range(len(r['pts']))),index,'missing marker',len(s['stations']),len(r['pts']))
        left,top,right,bottom=safe(s)
        bad=[]
        for q in s['stations']:
            j=q['i']
            check(q['id']==r['pts'][j],index,j,'wrong ID')
            check(left<=q['x']<=right and top<=q['y']<=bottom,index,j,'point outside content',q['x'],q['y'],[left,top,right,bottom])
            if not (left-11<=q['ax']<=right+20 and top-4<=q['ay']<=bottom+12 and q['found']):bad.append(j)
        obstructed=p.evaluate("""() => readAtlas().stations.filter(({ax,ay})=>document.elementFromPoint(ax,ay)?.id!=='ink').map(t=>t.i)""")
        if obstructed:issues.append([index,'under UI',obstructed])
        if bad:issues.append([index,'badge near UI',bad])
        if index in (0,1,2,7,8,14,19,26):shot(p,mobile_id+'-overview-'+str(index))
        js_press(p,'#travel [data-do=endRoute]')
        after=state(p)
        check(after['view']==s['view'] and not after['stations'],index,'route close camera')
        check(validate_labels(after)==a,index,'changed labels')
        check(not s['failures'],index,'asset',s['failures'])
        choose(index);now=state(p)
        check(validate_labels(now)==a and s['view']==now['view'],index,'reselect labels')
        metrics.append([index,r['title'],len(r['pts']),len(a),s['view']['z'],len(bad),int(a==validate_labels(after)==validate_labels(now))])
        for j,id in enumerate(r['pts']):
            p.select_option('#steps',str(j),timeout=5000)
            try:ready(p)
            except Exception:
                log('Route readiness failure',index,j,id,D['P'][id]['t'])
                if not p.is_closed():
                    x=state(p)
                    log('Pending work',x['progress'],x['failures'][:3],x['view'],x['pixels'],x['points'],x['states']['leg'])
                raise
            t=state(p)
            names=validate_labels(t)
            q=D['P'][id]
            check(t['leg']==j and t['selection']==q['t'] and t['states']['route']==index,index,j,q['t'],'wrong place')
            check(any(i['i']==j for i in t['stations']),index,j,'active number')
            point=t['chosen']
            l,up,v,low=safe(t)
            if point:check(l<=point[0]<=v and up<=point[1]<=low,index,j,'card obstructs station',point)
            check(not t['failures'],index,j,'asset fail')
            ui=p.evaluate("""() => {
              const a=document.querySelector('#travel'), b=a.querySelector('.spot');
              return [a.scrollWidth-a.clientWidth,b?.dataset.place,b?.querySelector('p')?.textContent,
                 b?.querySelector('.chapters')?.textContent,document.querySelector('#steps')?.value]
            }""")
            check(ui[0]<=1 and ui[1]==str(id) and ui[2]==q['info'] and ui[3] and ui[4]==str(j),index,j,'travel UI',ui[0],ui[1])
            records.append([index,j,id,q['t'],round(t['view']['z'],3),len(names),len(t['stations']),max(t['lod'],default=0),t['pixels'],t['points']])
        if index%5==0 or index+1==len(D['routes']):log(mobile_id,index+1,'routes',len(records),'stops',len(issues),'notes')
    js_press(p,'#travel [data-do=endRoute]')
    p.context.close()
    report=dict(device=mobile_id,screen=[width,height],points=len(records),routes=len(metrics),issues=issues,events=events,
                labelChecks=sum(m[-1] for m in metrics),badgesNearUI=sum(m[-2] for m in metrics),maxDecoded=max(r[-2] for r in records))
    (OUTPUT/(mobile_id+'-routecheck.json')).write_text(json.dumps(report,ensure_ascii=False,indent=1),encoding='utf8')
    for name,rows,header in [('stops',records,'路线索引,站点索引,地点索引,地名,缩放,常规标签,可见编号,可见地形最高每度分段数,解码像素,解码矢量点数'),
     ('routes',metrics,'路线索引,名称,站次,常规标签,缩放,边缘站标,标签是否完全一致')]:
        with (OUTPUT/(mobile_id+'-'+name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f);writer.writerow(header.split(','));writer.writerows(rows)
    log(mobile_id,len(issues),'notes',len(events),'errors')
    return report
if __name__=='__main__':
    with browser() as br:
        results=[]
        if not sys.argv[1:] or 'desktop' in sys.argv:results.append(routecheck(br,1376,828))
        if not sys.argv[1:] or 'mobile' in sys.argv:results.append(routecheck(br,390,844,True))
    assert not events and not any(r['issues'] for r in results),'see *-routecheck.json for anomalies'
