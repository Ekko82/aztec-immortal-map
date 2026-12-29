// The ruler uses the same sphere as distance(). Sample the shortest arc
// once per edit, not once per frame. XY interpolation bends long voyages.
let measureLegs=[];
const searchLabel=input.placeholder;
const measureSite=co=>co?P.find(p=>p.co[0]===co[0]&&p.co[1]===co[1]):null;
function rulerArc(a,b){
 const lat=a[1]*rad,end=b[1]*rad,lon=wrap(b[0]-a[0])*rad;
 const km=distance(a,b),angle=km/6371.0088;
 const heading=Math.atan2(Math.sin(lon)*Math.cos(end),Math.cos(lat)*Math.sin(end)-Math.sin(lat)*Math.cos(end)*Math.cos(lon));
 const line=[a],n=Math.ceil(km/55);
 for(let i=1;i<n;i++){
  const d=angle*i/n,sd=Math.sin(d),cd=Math.cos(d);
  const y=Math.sin(lat)*cd+Math.cos(lat)*sd*Math.cos(heading);
  const x=Math.atan2(Math.sin(heading)*sd*Math.cos(lat),cd-Math.sin(lat)*y);
  line.push([wrap(a[0]+x/rad),Math.asin(clamp(y,-1,1))/rad]);
 }
 line.push(b);
 return {line,km,heading};
}
function rulerText(index){
 return measureSite(taps[index])?.t||'测点 '+(index+1);
}
function measureList(){
 const q=normalize(input.value),prev=taps.at(-1),here=measureSite(prev);
 const title=prev?'选择下一处':'选择起点';
 const lead=prev?'从'+rulerText(taps.length-1)+'出发':'可搜书中地名、别名或现代地名';
 const nearby=rid>=0?routes[rid].pts.slice(Math.max(0,leg),Math.max(0,leg)+4):[];
 const matched=q?placeMatches(q):[];
 const hints=q&&!matched.length?suggestPlaces(q):null;
 const items=(q?hints?hints.hits.filter(p=>p.co&&p.t):matched:Array.from(new Set([selected,...recent,...nearby,35,36,296,197,209,478])).map(i=>P[i]))
  .filter(p=>p&&p!==here);
 const rows=items.slice(0,searchLimit).map(p=>{
  const [,glyph,tone]=kindInfo[p.kind];
  const sub=(prev?'约 '+distText(distance(prev,p.co))+' · ':'')+subtitle(p);
  return row('data-endpoint="'+p.index+'"',glyph,p.t,sub,tone);
 }).join('');
 return head(title,lead,chip('退出测距','data-do="endMeasure"'))+
  (rows?rowGroup(q?(hints?.sound?'读音相近 · ':'地点 · ')+items.length+' 处':rid>=0?'沿途与常用地点':'常用地点',rows):
  '<div class="empty">'+(here&&matched.includes(here)?'这里已经是上一处测点。':'没有匹配的地图标记。')+'<br>换个地名，或关闭面板后在图上点选。</div>')+
  (items.length>searchLimit?'<div class="inside">'+action('moreResults','chevron','显示更多地点','soft wide')+'</div>':'')+
  '<div class="inset"><p class="muted">按标记中心估算球面距离。推测地点存在位置误差，实际行军和航行还需考虑山路、水道与停靠。</p></div>';
}
function measureKeys(){
 if(!measure||!taps.length||taps.length>64)return '';
 const keys=taps.map(co=>measureSite(co)?.index);
 return keys.every(Number.isInteger)?keys.map(i=>i+1).join(','):'';
}
function bearingName(leg){
 if(!leg||leg.km<=.001)return '';
 return ['北','东北','东','东南','南','西南','西','西北'][mod(Math.round(leg.heading/rad/45),8)];
}
function measuredTotal(){
 return distText(measureLegs.reduce((s,r)=>s+r.km,0));
}
function measureCaption(){
 if(!measureLegs.length)return '';
 const segment=taps.length===2?' → ':' → … → ';
 return rulerText(0)+segment+rulerText(taps.length-1)+' · '+
  (taps.length===2?'球面距离约 ':taps.length+' 点合计约 ')+measuredTotal();
}
function measureDetails(){
 if(!taps.length)return measureList();
 const rows=taps.map((co,i)=>{
  const r=measureLegs[i-1],dir=bearingName(r);
  const sub=r?'约 '+distText(r.km)+(dir?' · 起始向'+dir:''):coords(co);
  return row('data-pinpoint="'+i+'"','pin',(i+1)+'　'+rulerText(i),sub,'ocean');
 }).join('');
 return head('测距明细',taps.length===1?'已选起点':taps.length+' 个测点 · 合计约 '+measuredTotal(),chip('全览','data-do="measureAll"'))+
  '<div class="list measureBreakdown">'+rows+'</div>'+
  '<div class="inset stack"><p class="muted">点地名可回到测点。每段从上一处起算，按球面最短距离估算。推测地点的实际位置可能有出入，陆路和航线通常更长。</p>'+
  action('endMeasure','close','退出测距','soft wide')+'</div>';
}
function meterInfo(){
 measureLegs=taps.slice(1).map((b,i)=>rulerArc(taps[i],b));
 const n=taps.length;
 const dir=n===2?bearingName(measureLegs[0]):'';
 const line=n>1?(n>2?'共 ':'约 ')+measuredTotal():n?'已选起点':'测量距离';
 const ends=n>1?rulerText(0)+(n>2?' → … → ':' → ')+rulerText(n-1):n?rulerText(0):'点击地图或搜索地点';
 const kind=n>2?n+' 点':n===2?(dir?'向'+dir:'直线'):'';
 const caption=n>1?ends+' · '+(dir?'起始方向 '+dir:n+' 点')+' · 球面距离':ends;
 $('distance').innerHTML='<span><b>'+esc(line)+'</b>'+(kind?'<em>'+kind+'</em>':'')+'</span><small>'+esc(ends)+'</small>';
 $('distance').title=caption+' · 查看明细';
 $('distance').setAttribute('aria-label',line+'，'+caption+'，查看测距明细');
 $('undo').disabled=$('resetMeasure').disabled=$('fitMeasure').disabled=!n;
 input.placeholder=n?'搜下一个测点':'搜索测距起点';
 invalidate(2);
}
function fitMeasure(instant=false){
 if(!taps.length)return;
 if(taps.length===1){
  const [x,y]=taps[0];fly(aimed(x,merc(y),Math.max(8,cam.z)),instant);return;
 }
 const path=measureLegs.flatMap(r=>r.line);
 // For multi-leg measurements the map can span more than 180 degrees.
 // Unwrap relative to the preceding vertex, including at the date line.
 fitLine(path,instant,compact()?22:46,true);
}
function addEndpoint(id){
 if(!measure||!P[id])return;
 clearSearch();closePanel();
 taps.push(P[id].co);meterInfo();fitMeasure();
}
function startMeasure(co){
 endDepth(false);pause();clearSearch();taps=co?[co]:[];measure=true;closePanel();
 atlas.classList.add('measuring');$('ruler').setAttribute('aria-pressed','true');
 $('meter').hidden=false;$('tip').hidden=true;meterInfo();
}
function finishMeasure(repaint=true){
 if(!measure)return;
 measure=false;taps=[];measureLegs=[];input.placeholder=searchLabel;
 atlas.classList.remove('measuring');$('ruler').setAttribute('aria-pressed','false');$('meter').hidden=true;
 if(repaint){
  if(pane==='search'||pane==='measurement'){clearSearch();closePanel()}else renderCard();
  if(!pane&&selected>=0)revealSelection();
  invalidate(2);
 }
}
function drawMeasure(c,v,layout){
 if(!measure||!taps.length)return;
 const path=new Path2D();
 for(const r of measureLegs)for(const ps of projected(v,r.line)){
  ps.forEach(([x,y],i)=>i?path.lineTo(x,y):path.moveTo(x,y));
 }
 c.lineWidth=5;c.strokeStyle='white';c.stroke(path);
 c.lineWidth=2.6;c.strokeStyle='#183763';c.setLineDash([6,5]);c.stroke(path);c.setLineDash([]);
 const seen=new Set();
 for(const co of [taps[0],taps.at(-1)]){
  const p=measureSite(co);if(!p||seen.has(p)||layout.labels.some(t=>t.id===p.index))continue;
  seen.add(p);
  const [x,y]=xy(v,co);
  if(!inView(v,x,y))continue;
  const t=layout.label(p.label||p.t,14,'650','#153b65',{id:p.index,extra:true});
  layout.place(t,layout.around(x,y,13,'nsefabcd'));
 }
}
function drawMeasurePins(c,v){
 if(!measure)return;
 taps.forEach((co,i)=>{
  const [x,y]=xy(v,co);
  if(inView(v,x,y,10))circ(c,x,y,6,i===0?'#157665':i===taps.length-1?'#b94031':'#1e446d','white',2.5);
 });
}
