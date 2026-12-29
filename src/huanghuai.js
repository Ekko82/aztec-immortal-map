// Hongzhi-period diversions. These are interpreted directions between
// named places, not surveyed channels, depth data or numbered story stops.
const huang=D.huang;
const hPoint=p=>typeof p==='string'?huang.junctions[p]:p;
const waterEra=()=>modern()?'modern':L.breach?'1492':'1495';
const eraTitles={'1492':'1492–94 · 张秋决口','1495':'1495 · 黄河夺淮',modern:'现代 · 山东入海'};
function nearHuang(v){
 if(v.z<4.65||v.y<=merc(29.95)||v.y>=merc(40.3))return false;
 // A left-hand sheet can shift the basin by half a column. Use only
 // camera dimensions here so showing a route never changes label layout.
 const dx=near(117,v.x)-v.x;
 return Math.abs(dx)<4.85||((v.w>=760||v.h<=440)&&dx>0&&dx*v.k<Math.min(190,v.w*.30));
}
function showWaterYears(v){
 const node=$('waterYears'),show=nearHuang(v)&&!pane&&!soundings&&!measure&&!quiet&&(travel.hidden||minimized);
 node.hidden=!show;
 if(show)for(const b of node.querySelectorAll('[data-year]')){
  const active=String(b.dataset.year===waterEra());
  if(b.getAttribute('aria-pressed')!==active)b.setAttribute('aria-pressed',active);
 }
}
function setWaterEra(value){
 if(L.base==='satellite'&&value!=='modern')L.base='terrain';
 L.modern=value==='modern';
 if(!L.modern)L.breach=value==='1492';
 L.streams=true;
}
function switchWaterEra(value){
 setWaterEra(value);
 if(pane==='huang'){huangTopic='';panel('huang')}
 invalidate();
}
function waterLink(params,area){
 L.runoff=params.get('runoff')==='1'&&params.get('rivers')!=='0';
 if(L.runoff)L.streams=true;
 const year=params.get('era');
 if(!year&&area!=='huanghuai'&&nearHuang(screenCamera())){
  L.modern=L.breach=false;L.canal=L.streams=true;
 }
 if(area==='huanghuai'||['1492','1495','modern'].includes(year)){
  setWaterEra(year||'1495');
  L.canal=params.get('canal')!=='0';
  if(params.get('rivers')==='0')L.streams=false;
 }
}
function eraLink(q){
 if(L.runoff&&L.streams)q.set('runoff','1');
 if(!nearHuang(screenCamera()))return;
 q.set('era',waterEra());
 if(!L.canal)q.set('canal','0');
 if(!L.streams)q.set('rivers','0');
}
// Constrain smoothing to the immediate neighbourhood of each control point.
// Every branch starts and ends on the same junction as its neighbour.
function huangLine([type,name,min,raw]){
 const pts=raw.map(hPoint).map(([x,y])=>[x,-merc(y)]);
 const samples=[],p=new Path2D();
 function add(x,y){
  const prev=samples.at(-1);
  if(prev)p.lineTo(x,y);else p.moveTo(x,y);
  samples.push([x,y,prev?prev[2]+Math.hypot(x-prev[0],y-prev[1]):0]);
 }
 add(...pts[0]);
 for(let i=1;i<pts.length;i++){
  const a=pts[i-2]||pts[0],b=pts[i-1],d=pts[i],e=pts[i+1]||d;
  const smooth=type!=='trace'&&type!=='low';
  const steps=smooth?10:1;
  for(let j=1;j<=steps;j++){
   const t=j/steps,u=1-t;
   const mix=k=>b[k]*u*u*(1+2*t)+d[k]*t*t*(1+2*u)+.38*t*u*(u*(d[k]-a[k])-t*(e[k]-b[k]));
   add(mix(0),mix(1));
  }
 }
 const trunk=['main','shared','bay','huai','breach','trace','low'].includes(type);
 return {type,name,min:trunk?0:min,p,samples};
}
const hPaths=[...huang.lines,
 ['low','淮河上游',3.2,huang.upper],
 ['trace','淮河至盱眙',3.2,huang.turn]
].flatMap(([type,name,min,raw])=>{
 const line=huangLine([type,name,min,raw]);
 if(!raw.includes('guazhou'))return [line];
 // The two Yangtze polylines have different rounding. Meet each centreline
 // at the same longitude. Neither intersection locates the old bank.
 const coarse=huangLine([type,name,min,raw.map(k=>k==='guazhou'?'guazhouWorld':k)]);
 return [{...line,world:false},{...coarse,world:true}];
});
const todayHuai=huangLine(['trace','淮河 · 入江方向',0,[...huang.upper,...huang.today.slice(1)]]);
function visibleHuang(line,v){
 if(!L.streams||modern()||v.z<line.min&&!(isCanalGuide(figure)&&['haul','canal'].includes(line.type)))return false;
 switch(line.type){
  case 'low':return v.z<5.98;
  case 'branch':return !L.breach;
  case 'haul':case 'canal':return L.canal&&(line.world===undefined||line.world===(v.z<5.98));
  case 'breach':return L.breach;
 }
 return true;
}
function historicalDeltas(c,v,off){
 // A soft footprint over today's land identifies two changed coasts.
 // Leave the modern shoreline legible. Never derive a hard 1495 shoreline.
 for(const [,x,y,rx,ry,angle] of huang.zones){
  const cx=(x+off-v.l)*v.k,cy=(v.n-merc(y))*v.k;
  if(!inView(v,cx,cy,rx*v.k*1.4))continue;
  c.save();c.translate(cx,cy);c.rotate(angle*rad);c.scale(Math.max(rx*v.k,1.35),Math.max(ry*v.k/Math.cos(y*rad),.9));
  const fill=c.createRadialGradient(0,0,0,0,0,1);
  fill.addColorStop(0,'#9bdcf1');fill.addColorStop(.58,'#a5e0f2');
  fill.addColorStop(.77,'#abe2f2f5');fill.addColorStop(1,'#b5e4e000');
  c.fillStyle=fill;c.fillRect(-1,-1,2,2);c.restore();
 }
}
function flowArrows(c,v,line,off,freight=false){
 if(v.z<5.12&&!(freight&&isCanalGuide(figure)))return;
 const {samples,type}=line,space=freight?112:clamp(136-(v.z-5)*9,75,136);
 const length=samples.at(-1)[2]*v.k;
 if(length<35)return;
 const count=Math.max(1,Math.round(length/space));
 const step=length/count,gate=freight?.72:.32;
 const color=freight?(type==='haul'?'#81499b':'#9a5c13'):type==='breach'?'#a2491e':'#14739c';
 c.save();resetTransform(c,v);
 for(let i=1;i<samples.length;i++){
  const a=samples[i-1],b=samples[i],span=(b[2]-a[2])*v.k;
  if(!span)continue;
  const x=(a[0]+off-v.l)*v.k,y=(a[1]+v.n)*v.k;
  if(!inView(v,x,y,span+7))continue;
  const dx=b[0]-a[0],dy=b[1]-a[1],rot=Math.atan2(dy,dx)+(freight?Math.PI:0);
  for(let n=Math.max(0,Math.ceil(a[2]*v.k/step-gate));n<count;n++){
   const pos=(n+gate)*step;
   if(pos>=b[2]*v.k)break;
   const f=(pos-a[2]*v.k)/span;
   const px=x+f*dx*v.k,py=y+f*dy*v.k;
   if(!inView(v,px,py,7))continue;
   c.save();c.translate(px,py);c.rotate(rot);
   c.beginPath();c.moveTo(-2.9,-3.2);c.lineTo(1.5,0);c.lineTo(-2.9,3.2);
   c.strokeStyle='#fff';c.lineWidth=freight?2.85:3.5;c.stroke();
   c.strokeStyle=color;c.lineWidth=1.95;c.stroke();c.restore();
  }
 }
 c.restore();
}
function drawHuang(c,v){
 if(!L.streams||v.n<merc(29.92)||v.s>merc(40.15))return;
 for(const off of copies(v,113,121)){
  if(modern()){
   if(v.z<5.98){
    worldTransform(c,v,off);c.strokeStyle=riverTint;
    c.lineWidth=(riverWidth(v.z,806)||Math.min(1.2,.46+v.z*.2))/v.k;c.stroke(todayHuai.p);
    resetTransform(c,v);
   }
   continue;
  }
  historicalDeltas(c,v,off);
  c.save();worldTransform(c,v,off);c.lineCap='round';c.lineJoin='round';
  const draw=(p,tint,w,dash=[])=>{
   c.lineWidth=w/v.k;c.strokeStyle=tint;c.setLineDash(dash.map(n=>n/v.k));c.stroke(p);
  };
  const active=hPaths.filter(r=>visibleHuang(r,v));
  const width=clamp(1.8+(v.z-5)*.56,Math.min(1.1,.54+v.z*.215),5.2);
  const guide=isCanalGuide(figure),freight=L.canal&&(guide||v.z>=3.65);
  const ship=clamp(1.5+(v.z-5)*.29+(guide?.65:0),1.15,4.2);
  for(const {p,type} of active){
   const flood=type==='breach',ref=type==='low'||type==='trace';
   if(type==='haul'||type==='traceOld'){
    const road=type==='haul';
    draw(p,'#ffffffda',ship+1.4);
    draw(p,road?'#81499b':'#417b96',road?ship:Math.max(1.2,ship*.68),road?[5,4]:[2,4]);continue;
   }
   if(type==='canal'){
    draw(p,'#fff7daf0',ship+2.35);draw(p,'#aa6b22',ship);
    if(ship>2.65)draw(p,'#efbf67',ship*.47);
    continue;
   }
   if(L.breach&&type==='main'){draw(p,'#76baca',Math.max(1.3,width*.68),[4,4]);continue}
   const shared=type==='shared'&&freight;
   const major=['main','bay','shared','huai','tributary'].includes(type);
   const w=ref?riverWidth(v.z,806)||Math.min(1.2,.46+v.z*.2):shared?Math.max(width,ship+2.4):major||flood?width:width*.7;
   if(ref){draw(p,riverTint,w);continue}
   if(v.z>=5.1)draw(p,'#ffffffbf',w+1.85);
   draw(p,flood?'#f4c2a5':shared?'#4ba1c8':major?'#8ed3ed':'#a6d5e5',w);
   if(shared){draw(p,'#fff4d5',ship+1.1);draw(p,'#aa6b22',ship)}
   else if(v.z>=4.15)draw(p,flood?'#ad4b20':major?'#378db4':'#438baa',
     Math.max(.95,w*.42),major?[]:[6.5,4.5]);
  }
  c.setLineDash([]);
  for(const line of active){
   const t=line.type;
   if(!['low','trace','traceOld','haul','canal'].includes(t)&&!(L.breach&&t==='main'))flowArrows(c,v,line,off);
   if(freight&&['shared','canal','haul'].includes(t))flowArrows(c,v,line,off,true);
  }
  c.restore();resetTransform(c,v);
 }
}
function huangReading(x,y,v){
 if(!L.streams||x<113||x>121||y<merc(29.92)||y>merc(40.15))return;
 if(modern()){
  if(v.z>=todayHuai.min&&v.z<5.98){
   checkWater.lineWidth=6/v.k;
   if(checkWater.isPointInStroke(todayHuai.p,x,-y))return [todayHuai.name,'现代河网概览 · 仅标出入江水道方向，未测河深'];
  }
  return;
 }
 // The flood covers part of the canal. Inspect its topmost stroke first.
 const readings=L.breach?hPaths.filter(t=>t.type==='breach').concat(hPaths.filter(t=>t.type!=='breach')):hPaths;
 for(const line of readings)if(visibleHuang(line,v)){
  checkWater.lineWidth=9/v.k;
  if(checkWater.isPointInStroke(line.p,x,-y)){
   if(L.breach&&line.type==='main')return ['南路方位参照','此时黄河北决，南路实际流量不详'];
   if(line.type==='haul')return [line.name,'紫色虚线示意转车入京，当时通惠河常淤塞'];
   if(line.type==='traceOld')return [line.name,'旧河道示意，嘉靖七年（1528）重浚'];
   const ships=line.type==='canal'||line.type==='shared'&&L.canal&&(isCanalGuide(figure)||v.z>=3.65);
   return [line.name,ships?'赭色箭头示意漕船北上，蓝色箭头示意河流方向':'弘治年间水系示意 · 无历史河深或精确河槽资料'];
  }
 }
 for(const [name,a,b,rx,ry,angle] of huang.zones){
  const dx=x-a,dy=merc(b)-y,c=Math.cos(angle*rad),s=Math.sin(angle*rad);
  if(Math.hypot((c*dx+s*dy)/rx,(-s*dx+c*dy)*Math.cos(b*rad)/ry)<.88)
   return [name,'海陆有变迁 · 底图保留现代岸线，明代水深不详'];
 }
}

const huangTopics={
 history:['弘治八年，河水怎样入海？','刘大夏等人疏浚南路、堵筑黄陵冈等处。黄河分流南下，经淮河下游入黄海。图中只取几支可辨的流向，河槽、宽度和水量均有不确定性。'],
 flood:['洪水到了山东，就从东营入海吗？','1492 年黄河决口，洪水冲入山东张秋的漕河，与汶水合而北行。1494 年再决。淡蓝虚线仅作南路方位参照。橙线止于临清一带，只追踪这一段险情，不能据此认定当时的海口在今天东营。'],
 modern:['今天为什么在山东入海？','1855 年，黄河在今河南兰考铜瓦厢决口，转向东北，夺山东大清河入渤海。蓝线采用现代河网，今天的口门也经历过多次摆动。'],
 coast:['古河口为什么落在今天的陆地上？','云梯关在今江苏响水。泥沙淤积使苏北海岸向外伸展。北面的黄河口三角洲也在 1855 年以后向海生长。浅青色示意古河口附近的滩涂和近海。细线保留概化的现代岸线，不能据此确定古代潮滩边界或今天黄河口门的精确位置。'],
 canal:['为什么沂水入河后漕船还能北上？','杭州漕船经苏州、镇江渡江到瓜洲，从扬州经清江浦入黄河。船过下邳的沂水汇口，仍沿泗水故道逆行至徐州，经南旺、临清、直沽转入白河。弘治时通惠河常淤，粮食可在张家湾卸船，改由车运入京。'],
 huai:['清口与清江浦口在哪里？','淮河流经泗州、盱眙一带，北折至清口与黄河会合。南岸另有清江浦口，通往淮安与扬州。合流后的山阳湾在 1589 年才裁弯。图上暂留弯道，未沿用今天的洪泽湖水面。'],
 split:['黄河为什么分成几条？','治河时疏导了多条旧水道。黄陵冈以南的一支经曹地至徐州。另一路经陈留到归德，分别通向宿迁和亳州涡河。蓝色实线连起主要河段，虚线表示分流方向。线条示意史料中的走向，不能沿线推断古村落的准确位置。'],
 north:['当年的山东也有一条大河','来自东平一带的大清河经济南、利津一带入渤海。铁门关是当时河口附近的盐运关津。黄河改道后借用了部分旧河道。']
};
const huangViews={
 all:['黄淮全览',116.9,35.27,6.7,'大明 黄河 淮河 黄淮 明朝 山东 江苏 苏北 弘治 黄河夺淮 东营 黄河入海口 黄河口 大明黄河与淮河 黄河故道 黄河下游 Yellow River Huang He'],
 north:['山东大清河',117.8,37.18,7.5,'铁门关 利津 东平 济南 渤海 三角洲'],
 zhang:['张秋决口',116.02,36.04,8.12,'山东张秋 阳谷 安平镇 北决 汶水 洪水 临清 弘治五年'],
 south:['开封与归德',115.7,34.41,7.79,'黄陵冈 古黄河 陈留 亳州 涡河 曹县 分流 商丘'],
 canal:['京杭漕运 · 杭州到北京',117.6,34.6,7.23,'大运河 京杭大运河 曹运 北上漕运 会通河 里运河 南旺 沛县 济宁 徐州 宿迁 扬州 高邮 宝应 漕船 沂水 沂河 通惠河 白河 卫河 张家湾'],
 guazhou:['瓜洲口与扬州',119.43,32.34,9.35,'瓜洲 瓜洲坝 瓜州坝'],
 huai:['清口与淮安',119.06,33.6,9.66,'淮河口 淮河下游 淮安府 清江浦口 山阳湾 安东 涟水 泗州 盱眙 洪泽湖'],
 mouth:['云梯关古河口',119.81,34.13,8.37,'古黄河口 黄海 盐城 响水 黄河古河口 苏北海岸 明朝黄河入海口 明代黄河入海口 大明黄河入海口 弘治黄河口 黄淮入海口 淮河入海口 黄河与淮河入海口'],
 today:['今日黄河口',118.98,37.74,8.38,'现代黄河口 东营 利津 山东黄河口 山东黄河入海口 今天的黄河入海口 当今黄河入海口 铜瓦厢']
};
let huangTopic='';
function huangResults(q){
 if(!q)return '';
 const choices=Object.entries(huangViews).filter(([k,a])=>(k!=='canal'||!exactName(gazetteer.get(canalID),q))&&normalize(a[0]+' '+a[4]).includes(q));
 if(!choices.length)return '';
 return rowGroup('大明黄淮 · 水系变迁',choices.map(([k,a])=>
  row('data-waters="'+k+'"','waves',a[0],k==='zhang'?'1492–94 · 洪水北决':k==='today'?'现代对照':'1495 · 史料流向示意','ocean')).join(''));
}
function basinJump(k,instant=false){
 const item=huangViews[k];if(!item)return;
 if(k==='canal')return showFigure(canalID,instant);
 const [,lon,lat,z]=item;
 setWaterEra(k==='zhang'?'1492':k==='today'?'modern':'1495');
 L.canal=true;L.region=true;
 trailViews.length=0;pause();stopMotion();finishMeasure(false);endDepth(false);clearSearch();
 selected=-1;minimized=rid>=0;closePanel();
 if(k==='all')region('huanghuai',instant);
 else fly(aimed(lon,merc(lat),z-(sheet()?.54:0)),instant);
 invalidate();
}
function basinArticle(){
 const era=waterEra(),now=era==='modern',flood=era==='1492';
 const [title,text]=huangTopics[huangTopic]||huangTopics[now?'modern':flood?'flood':'history'];
 const choices=Object.keys(eraTitles).map(k=>'<button data-year="'+k+'" aria-pressed="'+(k===era)+'">'+(k==='modern'?'现代':k==='1495'?k:'1492–94')+'</button>').join('');
 const key=now?'<span>现代河道与岸线</span>':(flood?'<span><i class="flood"></i>北决洪水</span>':'')+
  '<span><i></i>河流方向</span>'+(L.canal?'<span><i class="freight"></i>北上漕船</span><span><i class="haul"></i>陆路转运</span>':'');
 return head('黄河、淮河与漕运',eraTitles[era])+
  '<article class="fieldDetail"><div class="eraChoices">'+choices+'</div>'+
  '<h3>'+title+'</h3><p>'+text+'</p><div class="huangKey">'+key+'</div>'+
  (!now?sw('canal','北上漕运示意','route',null,!L.streams,L.streams&&L.canal):'')+
  '<div class="wrap">'+Object.entries(huangViews).map(([k,v])=>chip(v[0],'data-waters="'+k+'"')).join('')+'</div>'+
  '<aside class="basisNote">古河线和城址只示大致方位。浅青色标出岸线变迁地带，海岸线与高程取现代资料。'+
  ext('https://zh.wikisource.org/zh-hans/明史/卷83','《明史·河渠一》')+' · '+
  ext('https://zh.wikisource.org/zh-hans/明史/卷87','《明史·河渠五》')+' · '+
  ext('https://www.geog.com.cn/CN/article/downloadArticleFile.do?attachType=PDF&id=20438#page=8','河口研究')+' · '+
  ext('https://github.com/Ekko82/aztec-immortal-map/blob/main/docs/huanghuai.md','资料与画法')+'</aside></article>';
}
function topicFor(text,kind){
 if(modern())return 'modern';
 if(kind==='breach'||/张秋|临清/.test(text))return 'flood';
 if(kind==='coast'||kind==='mouth'||text==='黄海')return 'coast';
 if(kind==='canal'||/运河|漕运|白河|卫河|沂水|旧道|陆运|扬州|南旺|济宁|高邮|宝应|沛县|徐州|宿迁/.test(text))return 'canal';
 if(/铁门|大清河|渤海|济南|东平/.test(text))return 'north';
 if(/淮|清口|清江浦|山阳湾|安东|泗州|盱眙/.test(text))return 'huai';
 return 'split';
}
function huangLabels(v,place,label,around,points,storyCities){
 if(!L.region||!L.streams||v.z<4.24||v.n<merc(29.92)||v.s>merc(40.15)||!copies(v,113,122).length)return;
 const era=waterEra(),allowed=['both',era==='modern'?'modern':'old',era==='1492'?'flood':era==='1495'?'south':''];
 const named=new Set();
 for(const [text,loc,level,kind,when,order] of huang.labels){
  if(named.has(text)||!allowed.includes(when)||level>v.z+.01||kind==='canal'&&(!L.canal||v.z<3.65))continue;
  if(kind==='canal'&&L.breach&&text==='北上漕运'||kind==='city'&&storyCities.has(text))continue;
  const [x,y]=xy(v,hPoint(loc));
  if(!inView(v,x,y,1))continue;
  const city=kind==='city',featured=kind==='mouth'||kind==='breach';
  const color=city?'#3e5356':kind==='canal'?(text.includes('陆运')?'#763892':'#88531b'):kind==='breach'?'#9e4020':kind==='coast'?'#397878':'#0d6691';
  const size=kind==='sea'?15.3:featured?14:city?13:12.8;
  const t=label(text,size,featured?'650':city?'550':'500',color,{hydro:topicFor(text,kind),water:!city});
  const result=place(t,around(x,y,city?7:6,order),9,5);
  if(result)named.add(text);
  if(result&&city)points.push([x,y]);
 }
}
