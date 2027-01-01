// Modern reference names are not story sites. An anchor locates a label on
// an actual river, island or bay, not a reconstructed port or a new stop.
const landmarks=new Map(D.landmarks.map(f=>[f.id,f]));
let reach=null,landmarkOrigin=null;
const landmarkIcon=f=>({water:'waves',mountain:'mountain',ice:'snow',land:'island'})[f.type];
function landmarkRow(f){
 return row('data-landmark="'+f.id+'"',landmarkIcon(f),f.name,f.en+(f.modern?' · 打开现代对照':''),f.type==='water'?'ocean':'teal');
}
function landmarkIndex(){
 const group=title=>D.landmarks.filter(f=>f.group===title).map(landmarkRow).join('');
 return head('河流、岛屿与山峰',D.landmarks.length+' 处现代地理参照 · 中文译名供阅读定位')+
  [...new Set(D.landmarks.map(f=>f.group))].map(title=>rowGroup(title,group(title))).join('');
}
function localGeography(p){
 if(!p.landmarks)return '';
 const [title,...ids]=p.landmarks;
 return '<section class="localGeo"><h3>'+esc(title)+'</h3><div class="wrap">'+
  ids.map(id=>chip(landmarks.get(id).name,'data-landmark="'+id+'"')).join('')+'</div></section>';
}
function landmarkHTML(){
 const f=landmark,co=[f.lon,f.lat];
 const back=landmarkOrigin?action('geoBack','back','返回'+esc(landmarkOrigin.figure?'图集':P[landmarkOrigin.selected].t),'soft'):'';
 if(reach){
  const next=landmarks.get(reach.into);
  return head(f.name+'的下游',f.en,bookmarkButton('w-'+f.id))+
   '<article class="fieldDetail reachDetail"><div class="reachTitle"><span>'+icon('waves')+'</span><b>'+esc(reach.end).split(' · ').map(s=>'<span>'+s+'</span>').join(' · ')+'</b>'+
   '<small>图上约 '+(reach.km<1?Math.round(reach.km*100)*10+' 米':Math.round(reach.km)+' 公里')+'</small></div>'+
   '<div class="wrap fieldActions">'+action('reachStart','target','标注处')+action('reachFit','map','全段')+action('reachEnd','pin','终点')+'</div>'+
   '<p>'+esc(reach.note)+'</p><div class="wrap fieldActions">'+
   (next?action('intoRiver','right','看'+esc(next.name),'soft'):'')+
   action('traceRiver','back','结束追踪','soft')+back+(rid>=0?action('resume','route','继续行程','action'):'')+
   '</div><aside class="basisNote">'+(reach.intermittent?'箭头示意雨季可能的汇流方向。按已核对的河线量距，末点是本次追踪的界限。':'从图上标注处起算。箭头表示现代河网的下游方向，距离按河线估算。')+
   ext(reach.source,'水系依据')+' · '+ext(reach.geometry||'https://a.geoservice.dlr.de/web/datasets/hydrosheds_v2','河网资料')+'</aside></article>';
 }
 // The label is a layout anchor. Along a river the linked town can
 // be much further away than the three places nearest its label.
 const sites=P.filter(p=>(!p.modern||modern())&&(!p.ancient||ancient()));
 const linked=P.filter(p=>p.landmarks?.includes(f.id)&&(!p.ancient||ancient()));
 const nearby=(linked.length?linked:sites.filter(p=>distance(p.co,co)<=130))
  .sort((a,b)=>distance(a.co,co)-distance(b.co,co)).slice(0,linked.length||3)
  .map(p=>chip(p.t,'data-spot="'+p.index+'"')).join('');
 const related=D.landmarks.filter(o=>o!==f&&o.group===f.group)
  .sort((a,b)=>distance(co,[a.lon,a.lat])-distance(co,[b.lon,b.lat])).slice(0,3)
  .map(o=>chip(o.name+(o.modern?' · 今':''),'data-landmark="'+o.id+'"')).join('');
 return head(f.name,f.en,bookmarkButton('l-'+f.id))+
  '<article class="fieldDetail"><div class="fieldLine"><b>'+(f.modern?'仅现代对照':'现代地理参照')+'</b><small>'+esc(f.group)+'</small></div>'+
  '<p>'+esc(f.note)+'</p>'+(f.salt&&f.salt!==8?'<small class="saltInfo">浅青色是 1984—2024 年有过积水的区域，深色处更常见水，无法据此推算水深和古湖岸。</small>':'')+'<div class="wrap fieldActions">'+
  (f.story?chip('读原著地名 · '+f.story,'data-figure="'+byName.get(f.story).id+'"'):'')+
  (f.salt?chip('看高原湖群','data-area="salinas"'):'')+
  (D.downstream[f.id]?action('traceRiver','waves','沿河看下游','action'):'')+
  (rid>=0?action('resume','route','继续行程','action'):'')+
  back+action('focusLandmark','target','定位','soft')+
  (f.basin&&L.base!=='satellite'?action('lakeShape','waves',basinBlocks.get('basin_'+f.basin)?.kind==='occurrence'?'查水面涨落':'查湖盆','soft'):'')+
  '<button class="smallAction" data-open="landmarks">'+icon('globe')+'地貌索引</button></div>'+
  (nearby?'<section><h3>'+(linked.length?'相关地点':'附近地点')+'</h3><div class="wrap">'+nearby+'</div></section>':'')+
  (related?'<section><h3>同一区域</h3><div class="wrap">'+related+'</div></section>':'')+
  '<aside class="basisNote">名称和排字位置用于辨认地貌。岸线与河道可能已有变化。'+
  ext(f.source,'查看参考资料')+(f.salt&&f.salt!==8?' · '+ext('https://global-surface-water.appspot.com/download','卫星水面'):'')+(f.history?' · '+ext(f.history,'地理变迁'):'')+'</aside></article>';
}
function focusLandmark(instant=false){
 const f=landmark;
 if(!f)return;
 const z=f.focus!=null?Math.max(f.min,f.focus-(sheet()?.5:0)):Math.max(10.3,f.min+1,Math.min(cam.z,12.5));
 fly(aimed(f.lon,merc(f.lat),Math.min(f.max-.15,z)),instant);
}
const temporaryModern='临时显示现代对照，关闭卡片后恢复。';
function inspectLandmark(id,stay=false,instant=false,trace=false){
 const f=landmarks.get(id);
 if(!f)return;
 if(!landmark&&(figure||selected>=0&&!travel.hidden))landmarkOrigin=placeView();
 pause();stopMotion();clearSearch();finishMeasure(false);endDepth(false);
 L.landmarks=true;
 if(f.modern&&!modern())toast(temporaryModern);
 else if(!f.modern&&$('toast').textContent===temporaryModern)toast('');
 if(f.waterway==='river')L.streams=true;
 if(f.waterway==='lake')L.waters=true;
 if(f.valley&&!modern()){L.waters=true;L.ancient=true}
 landmark=f;selected=-1;minimized=rid>=0;
 reach=trace&&D.downstream[id]?downstreamPath(D.downstream[id]):null;
 panel('landmark');invalidate();
 if(!stay){
  if(reach)fitLine(reach.line,instant);else focusLandmark(instant);
 }
}
function traceRiver(){
 if(!landmark)return;
 if(!reach){inspectLandmark(landmark.id,false,false,true);return}
 stopMotion();reach=null;panel('landmark');invalidate(2);
}
function downstreamPath(record){
 const line=routeLine(record.coords,1e4),p=new Path2D();
 const pts=line.map(([x,y])=>[x,-merc(y),0]);
 let km=0,first=0;
 for(let i=1;i<line.length;i++){
  km+=distance(line[i-1],line[i]);
  const a=pts[i-1],b=pts[i];
  b[2]=a[2]+Math.hypot(b[0]-a[0],b[1]-a[1]);
 }
 // Use the base layer's bend radius, retaining every exact junction.
 for(const last of [...record.breaks,pts.length-1]){
  bankCurve({p},pts.slice(first,last+1),false,.0004);
  first=last;
 }
 return {...record,line,p,pts,km};
}
function drawReach(c,v,layout){
 const {p,pts,end}=reach,ink='#006e7c';
 const off=near(pts[0][0],v.x)-pts[0][0];
 c.save();worldTransform(c,v,off);
 c.strokeStyle='#ffffffed';c.lineWidth=5.8/v.k;c.stroke(p);
 if(reach.intermittent)c.setLineDash([7/v.k,3.5/v.k]);
 c.strokeStyle=ink;c.lineWidth=3.25/v.k;c.stroke(p);c.setLineDash([]);resetTransform(c,v);
 // A short bend can double back within the width of a chevron. Follow
 // the visible reach on either side, not a single subpixel segment.
 const length=pts.at(-1)[2]*v.k;
 function at(px){
  const d=clamp(px,0,length)/v.k;
  let lo=0,hi=pts.length-1;
  while(hi-lo>1){const i=(hi+lo)>>1;if(pts[i][2]<d)lo=i;else hi=i}
  const a=pts[lo],b=pts[hi],t=(d-a[2])/(b[2]-a[2]);
  return [(lerp(a[0],b[0],t)+off-v.l)*v.k,(lerp(a[1],b[1],t)+v.n)*v.k];
 }
 const gap=v.w<760?67:88,arrows=[];
 for(let pos=gap*.66;pos<length-22;pos+=gap*.68){
  const [x,y]=at(pos);
  if(!inView(v,x,y,6)||arrows.some(([a,b])=>Math.hypot(a-x,b-y)<gap*.67))continue;
  const [a,b]=at(pos-7),[d,e]=at(pos+7);
  if(Math.hypot(d-a,e-b)<8)continue;
  arrows.push([x,y]);
  c.save();c.translate(x,y);c.rotate(Math.atan2(e-b,d-a));
  c.beginPath();c.moveTo(-3,-4);c.lineTo(2,0);c.lineTo(-3,4);
  c.strokeStyle='white';c.lineWidth=5.5;c.stroke();
  c.strokeStyle=ink;c.lineWidth=2.5;c.stroke();c.restore();
 }
 const [x,y]=xy(v,reach.line.at(-1));
 if(inView(v,x,y,8)){
  circ(c,x,y,6,ink,'white',2.5);
  const incoming=[];
  const card=!v.footerHeight&&pane==='landmark'?drawer.getBoundingClientRect():null;
  for(let pos=length-6;pos>0&&pos>length-230;pos-=6)incoming.push(at(pos));
  layout.place(layout.label(end,13,'600',ink,{water:true}),(w,h)=>
   layout.around(x,y,12,'efnsabcd')(w,h).concat(layout.around(x,y,23,'abcd')(w,h)).filter(([a,b])=>
    (!card||!overlaps(box(a,b,w,h),[card.left,card.top,card.right,card.bottom],5))&&
    !incoming.some(([u,v])=>Math.abs(u-a)<w/2+5&&Math.abs(v-b)<h/2+5)),6,4);
 }
 c.restore();
}
function landmarkWords(v,place,label){
 if(!L.landmarks)return;
 for(const f of D.landmarks){
  if(f.modern&&!modern())continue;
  if(f.waterway==='river'&&!L.streams||f.waterway==='lake'&&!L.waters||f.valley&&!modern()&&!ancient())continue;
  // Use the extra space between the few story pins in the phone overview.
  // Never label a stream before its own scale is visible.
  const min=v.w<760&&f.overview!=null&&f!==landmark?f.overview:f.min;
  if(v.z<min||v.z>f.max)continue;
  const [x,y]=xy(v,[f.lon,f.lat]);if(!f.labelAnchors&&!inView(v,x,y))continue;
  const sea=f.type==='water';
  const color=f.salt||f.id==='yesqueno'?'#186f75':sea?'#236c99':f.type==='mountain'?'#765337':f.type==='ice'?'#456887':'#3e6251';
  const size=f.waterway==='river'?12.8:v.z<9?13.3:14;
  const t=label(f.name,size,'500',color,{landmark:f.id,water:sea});
  // Long rivers can outgrow a view or compete with a nearby town.
  // Try only other vertices of the same mapped channel.
  const spots=inView(v,x,y)?[[x,y]]:[];
  // A label can otherwise cover an entire salt pan and its river mouth.
  if(f.salt){
   const gap=clamp(9+v.k*(f.salt<=2?.018:.009),16,39);
   const points=[[x,y-gap],[x,y+gap],[x+gap+size*f.name.length/2,y],[x-gap-size*f.name.length/2,y]];
   if(f.salt===16)points.unshift(points[2]);
   spots.unshift(...points);
   if(v.z<10.5)t.anchor=[x,y];
  }
  // Leave a visible channel through the junction, even with a short label.
  if(f.captionOffsets)spots.unshift(...f.captionOffsets.map(([dx,dy])=>[x+dx,y+dy]));
  if(f.labelAnchors){
   for(const pos of f.labelAnchors){
    const pt=xy(v,pos);
    if(inView(v,...pt,-12))spots.push(pt);
   }
   if(!spots.length)continue;
   if(f!==landmark)for(const [a,b] of spots.slice())spots.push([a,b+13],[a,b-13]);
  }
  if(f===landmark){
   // The focused gulf can share its centre with an island name on a phone.
   const card=pane==='landmark'&&!v.footerHeight?drawer.getBoundingClientRect():null;
   for(const d of [22,39,57])for(const [u,w] of [[0,1],[0,-1],[1,0],[-1,0]]){
    const a=x+d*u,b=y+d*w;
    if(!card||b+15<card.top||a-65>card.right)spots.push([a,b]);
   }
  }
  place(t,()=>spots,12,8);
 }
}
