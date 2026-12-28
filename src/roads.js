// The first four road IDs belong to the early planning map. Later segments
// represent reports from different chapters, not a survey on a single date.
const paving=[
 {name:'续修',tone:'#76569e',dash:[7,5],width:2.6},
 {name:'一级土路',tone:'#795037',dash:[3,3.3],width:2.45},
 {name:'二级三合土',tone:'#c97b09',dash:[],width:3.25},
 {name:'三级石道',tone:'#bc3e2a',dash:[],width:4.6}
];
const roadIndex=id=>id?D.countyRoads.findIndex(r=>r.id===id):-1;
const roadFocus=id=>id?' data-focusroad="'+esc(id)+'"':'';
const roadLink=(id,part='network')=>'data-figure="roads" data-part="'+part+'"'+roadFocus(id);
const roadEntry=()=>row(roadLink(),'route','王国分级道路','土路、三合土与石道 · 对照早期规划','gold');
const roadGuiding=()=>figure?.id==='roads';
const gradedView=()=>roadGuiding()?figure.compare!=='base':L.grades;
const apaView=()=>roadGuiding()&&figure.compare==='apa';
const onRoads=()=>roadGuiding()||L.grades||L.county;
const isApa=r=>r.id.startsWith('apa-');
const roadVisible=r=>gradedView()?!!r.surface&&(!r.historical||!modern()):!r.surface;
const roadCuts=new Map();
// Each entry in surface gives a grade and the optional distance where it
// changes. Only the three approaches to Apatzingán have a stated ten-li limit.
// The remaining transitions simply show the order of surfaces in the text.
function roadParts(r){
 if(roadCuts.has(r))return roadCuts.get(r);
 const points=r.path,out=[];let km=0,part=0,line=[points[0]];
 const finish=()=>{out.push({grade:r.surface[part++][0],points:line});line=[line.at(-1)]};
 for(let i=1;i<points.length;i++){
  const a=points[i-1],b=points[i],len=distance(a,b);
  while(r.surface[part][1]!=null&&km+len>=r.surface[part][1]){
   const t=(r.surface[part][1]-km)/len;
   if(t>0)line.push([lerp(a[0],b[0],t),lerp(a[1],b[1],t)]);
   finish();
  }
  if(line.at(-1)[0]!==b[0]||line.at(-1)[1]!==b[1])line.push(b);
  km+=len;
 }
 finish();roadCuts.set(r,out);return out;
}
function roadFrame(f){
 if(f.compare==='apa'){
  const core=P[38].co;
  f.frame=D.countyRoads.filter(isApa).map(r=>roadParts(r)[0].points.at(-1).map((c,i)=>lerp(core[i],c,1.95)));
 }else if(f.compare==='network'){
  f.frame=f.points.map(id=>P[id].co).concat(D.countyRoads.filter(r=>r.surface).flatMap(r=>r.path));
 }
}
function roadResults(q){
 const overview=['王国道路','湖中王国道路','道路','道路网','路网','分级路网','王国路网','分级道路','多级道路','后期多级道路','一级道路','二级道路','王国分级道路','后期分级道路','后期道路','驿站','驿路','县道','王国公路','修路','道路等级','三级道路','一级土路','一级村道','二级县道','二级三合土路','二级三合土','三合土路','石道','三级石道','三级石路','王国石道','土路','三合土','修路计划'];
 const apa=['阿帕城郊','阿帕城石道','阿帕石道','三条石道','城郊石道','十里石道','三级道路','王国三级石道'];
 const terms={'一级土路':'post','一级村道':'post','一级道路':'post','运灰路':'colima','运灰队':'colima','科利马山路':'colima','王都石道':'capital','矿路':'mine','紫草港道路':'port','河口县道':'north','县道驿站':'north','驿站':'north','信使南下':'post','查帕拉续修':'chapala','大湖县道路':'chapala'};
 const hit=D.countyRoads.find(r=>r.surface&&normalize(r.name)===q);
 const id=hit?.id||(Object.hasOwn(terms,q)?terms[q]:'');
 const local=apa.includes(q)||q==='三级石道'||q==='三级石路'||q==='石道';
 if(!local&&!id&&!overview.includes(q))return '';
 const intro=local?row(roadLink('','apa'),'city','近看阿帕城郊','三条石道与出城十里后的路面 · 第 1225 章','gold'):'';
 const r=D.countyRoads[roadIndex(id)];
 const item=r?row(roadLink(id),'route',r.name,r.toward+' · 第 '+r.chapter+' 章','gold'):'';
 return rowGroup('道路与驿站',intro+item+roadEntry());
}
function placeRoads(id){
 const refs=D.countyRoads.filter(r=>r.surface&&r.stops.includes(id));
 if(!refs.length)return '';
 return '<section class="localGeo"><h3>王国分级道路</h3><div class="wrap">'+
  (id===38?chip('近看三条石道',roadLink('','apa')):'')+
  refs.map(r=>chip(r.name,roadLink(r.id))).join('')+'</div></section>';
}
function roadKey(g){
 const t=paving[g];
 return '<span style="--road:'+t.tone+'"><i'+(t.dash.length?' class="broken"':'')+'></i>'+t.name+'</span>';
}
function roadList(){
 const later=gradedView(),apa=apaView();
 const legend=later?'<div class="pavingKey">'+(apa?[3,2]:[1,2,3,0]).map(roadKey).join('')+'</div>':'';
 const oldPort=later&&!apa&&modern()?'<div class="roadEra">现代水库覆盖了部分旧路。'+chip('看紫草港旧路',roadLink('port'))+'</div>':'';
 return legend+oldPort+'<div class="roadList">'+D.countyRoads.map((r,j)=>{
  if(!roadVisible(r)||apa&&!isApa(r))return '';
  const desc=later?P[r.stops[0]].t+(r.historical?' ↔ ':' → ')+r.toward:r.stops.map(i=>P[i].t).join(' → ');
  const grades=later?'<span class="surfaceRun">'+r.surface.map(([g])=>'<em style="--road:'+paving[g].tone+'">'+(g?['','一','二','三'][g]+'级':'续修')+'</em>').join('')+'</span>':'<span>'+r.li+' 里</span>';
  return '<button data-road="'+j+'" aria-pressed="false"><span><b>'+esc(r.name)+'</b><small>'+esc(desc)+'</small></span>'+grades+icon('right')+'</button>';
 }).join('')+'</div>';
}
function roadDetail(r){
 return '<strong>'+esc(r.name)+'</strong><div class="pavingKey">'+r.surface.map(([g])=>roadKey(g)).join('<b>→</b>')+'</div>'+
  '<p>'+esc(r.note)+'</p><div class="chapters">'+icon('book')+' <span>第 '+chapterLinks(r.chapter)+' 章</span></div>';
}
const nearRoads=v=>v.s<=merc(20.5)&&v.n>=merc(18.6)&&copies(v,-104,-100).length;
function drawGradedRoads(c,v){
 if(!gradedView()||v.z<5.9||!nearRoads(v))return;
 const groups=[];
 for(const [i,r] of D.countyRoads.entries())if(roadVisible(r)){
  const active=figure?.road===i;
  for(const part of roadParts(r)){
   const style=paving[part.grade],path=polyPath(v,part.points);
   const width=style.width*clamp(.81+.075*(v.z-7),.77,1.28)+(active?1.65:0);
   groups.push({active,style,path,width});
  }
 }
 groups.sort((a,b)=>a.active-b.active);
 c.save();
 for(const active of [false,true]){
  for(const pass of [0,1])for(const r of groups){
   if(r.active!==active)continue;
   c.strokeStyle=pass?r.style.tone:active?'#fff':'#fffdf2f7';
   c.lineWidth=r.width+(pass?0:active?4.6:2.5);
   c.setLineDash(pass?r.style.dash:[]);c.stroke(r.path);
  }
 }
 c.restore();
}
function gradeLabels(v,place,label,around){
 if(!gradedView()||v.z<6.45||!nearRoads(v))return;
 for(const [i,r] of D.countyRoads.entries()){
  if(!roadVisible(r)||apaView()&&!isApa(r)||figure?.road!=null&&figure.road!==i)continue;
  const focus=figure?.road===i,nearby=apaView();
  for(const {grade,points} of roadParts(r)){
   const style=paving[grade],change=points.at(-1);
   const outgoing=nearby&&grade===2;
   const title=outgoing?'往'+r.toward:grade===0?'续修中':grade===2?'二级':grade===3?'三级石道':'一级土路';
   const track=points.map(p=>xy(v,p));
   let span=0;
   for(let j=1;j<track.length;j++)span+=Math.hypot(track[j][0]-track[j-1][0],track[j][1]-track[j-1][1]);
   if(nearby&&grade===3&&v.w<760)continue;
    if(!outgoing&&span<(focus||nearby?34:grade===2?113:74))continue;
   const [x,y]=xy(v,outgoing?points[0]:change);
   const candidates=track.filter(([a,b])=>inView(v,a,b,-5));
   if(!candidates.length)continue;
   const [u,w]=candidates[Math.floor(candidates.length/2)];
   const t=label(title,11.4,'650',grade===2?'#96520b':style.tone,{road:i,grade});
   const tag=place(t,function*(tw,th){
    if(nearby&&!outgoing)yield* around(u,w,12, 'nsfeabcd')(tw,th);
     if(!outgoing)yield [u,w];
    if(outgoing)yield* around(x,y,18,x<v.w/2?'fnsbdace':'ensacbdf')(tw,th);
    for(const [a,b] of candidates)yield [a,b];
    if(focus||nearby)yield* around(u,w,9,'nsfeabcd')(tw,th);
   },10,7);
   if(tag&&nearby)tag.leader=[...(outgoing?[x,y]:[u,w]),tag.a,tag.b];
  }
 }
}
