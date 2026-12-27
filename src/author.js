// These are authored reading guides keyed to existing geography. The
// published illustrations are linked, never bundled or used as map tiles.
const referenceURL='https://www.bilibili.com/opus/740823477262483473';
const figures=new Map(D.figures.map((f,i)=>[f.id,{...f,i}]));
let figure=null;
const figureLink=(f,c='')=>'data-figure="'+f.id+'"'+c;
const figureRow=f=>row(figureLink(f),'map',f.title,f.when+' · '+P[f.points[0]].t+'等 '+f.points.length+' 处','gold');
const atlasShelf=()=>row('data-open="figures"','book','对照作者地图','从王都修路到初登古巴 · '+figures.size+' 幅导览','gold');
function figureMatches(q){
 if(!q)return '';
 if(['作者','作者图','作者地图','地图整理','挥剑斩云梦','对照作者地图','图集'].includes(q))return rowGroup('图集',atlasShelf());
 const matches=[...figures.values()].filter(f=>normalize(f.title+' '+f.keys).includes(q));
 return matches.length?rowGroup('作者地图对照',matches.map(figureRow).join('')):'';
}
function figureDirectory(){
 const list=[...figures.values()];
 return head('对照作者地图','挥剑斩云梦 · 2022 年 12 月 18 日图集')+
  '<p class="fieldIntro">按原帖的 17 幅图分区阅读。地图独立绘制，金色圆圈标示本页地点，图中约位已在地点卡说明。'+
  ext(referenceURL,'查看作者原帖')+'</p>'+
  [...new Set(list.map(f=>f.group))].map(g=>rowGroup(g,list.filter(f=>f.group===g).map(figureRow).join(''))).join('');
}
function pointFigures(id){
 const refs=[...figures.values()].filter(f=>f.points.includes(id));
 if(!refs.length)return '';
 return '<section class="localGeo"><h3>对照作者地图</h3><div class="wrap">'+
  refs.map(f=>chip(f.title,figureLink(f))).join('')+'</div></section>';
}
function figureAffiliation(f,id){
 return f.affiliations[id][f.compareViews.findIndex(v=>v[0]===f.compare)];
}
function figureSubtitle(f){
 const current=f.compare&&f.compare!=='base'?f.compareViews.find(t=>t[0]===f.compare)[1]:f.when;
 return current+' · 作者地图对照';
}
function figureArticle(){
 const f=figure,count=D.figures.length;
 const step=(n,icon,title)=>ico(icon,title,figureLink(D.figures[(f.i+count+n)%count]));
 const item=id=>f.affiliations?
  '<button data-spot="'+id+'"><b>'+esc(figureAffiliation(f,id))+'</b> '+esc(P[id].t)+'</button>':
  chip(P[id].t,'data-spot="'+id+'"');
 const compare=f.compareViews?'<div class="figureCompare" role="group" aria-label="同一视野对照">'+
  f.compareViews.map(([key,text])=>'<button data-viewtheme="'+key+'" aria-pressed="'+(key===f.compare)+'">'+text+'</button>').join('')+
  '</div><div class="compareNote" aria-live="polite">'+esc(f.compareViews.find(t=>t[0]===f.compare)[2])+'</div>':'';
 const route=f.route&&routes[f.route-1];
 const road=f.id==='roads',colors=road?'<i class="figLegend road"></i>规划县道':f.id==='gold-bay'?'<i class="figLegend war"></i>黑狼　<i class="figLegend help"></i>援军':f.id==='portage'?'<i class="figLegend road"></i>越岭转运':'';
 return '<div class="guideHeader">'+head(f.title,figureSubtitle(f))+
  '<div class="figDetail"><div class="figNav"><button data-open="figures">'+icon('grid')+'图集　'+pad2(f.i+1)+' / '+count+'</button>'+
  '<button data-fitfig="1">'+icon('target')+'全览</button>'+step(-1,'left','上一幅')+step(1,'right','下一幅')+'</div></div></div>'+
  '<article class="fieldDetail figDetail"><p>'+esc(f.note)+'</p>'+compare+'<div class="figKey"><i></i>'+(f.affiliations?'地名与对应势力或地区':'本图地点　')+colors+'</div>'+
  (road?'<div class="roadList">'+D.countyRoads.map((r,j)=>'<button data-road="'+j+'"><span><b>'+esc(r.name)+'</b><small>'+r.stops.map(i=>esc(P[i].t)).join(' → ')+'</small></span><span>'+r.li+' 里</span>'+icon('right')+'</button>').join('')+'</div>':'')+
  '<div class="'+(f.affiliations?'figurePairs':'wrap figPlaces')+'">'+f.points.map(item).join('')+'</div>'+
  '<div class="wrap fieldActions">'+
  (route?'<button class="smallAction action" data-route="'+(f.route-1)+'"'+(f.stop?' data-start="'+(f.stop-1)+'"':'')+'>'+icon('route')+(f.stop?esc(route.title.split(' · ').at(-1))+' · 第 '+f.stop+' 站':'查看'+esc(route.title))+'</button>':'')+
  (f.chapter?'<button class="smallAction soft" data-chapter="'+f.chapter+'">'+icon('book')+'第 '+f.chapter+' 章</button>':'')+
  (rid>=0?action('resume','route','继续行程','soft'):'')+'</div>'+
  '<aside class="basisNote">'+ext(referenceURL,'对照作者原帖')+' · '+ext('https://github.com/Ekko82/aztec-immortal-map/blob/main/docs/author.md','定位说明')+
  (road?'　关闭导览后，可在图层中单独打开规划县道。':'　金圈表示关联地点，未推定精确边界。')+'</aside></article>';
}
function locateFigure(instant=false){
 const f=figure;
 if(!f)return;
 const bounds=f.frame||f.points.map(i=>P[i].co);
 delete f.road;
 if(f.id==='roads'){
  for(const el of drawer.querySelectorAll('[data-road]'))el.setAttribute('aria-pressed','false');
  drawer.querySelector('.roadNote')?.remove();
  drawer.scrollTop=0;
 }
 fitLine(bounds,instant);
}
function showFigure(id,instant=false,stay=false,compare='base',road=-1){
 const f=figures.get(id);if(!f)return;
 pause();stopMotion();finishMeasure(false);endDepth(false);clearSearch();
 if(!stay)trailViews.length=0;
 selected=-1;minimized=rid>=0;
 figure={...f};
 if(f.compareViews)figure.compare=f.compareViews.some(t=>t[0]===compare)?compare:'base';
 if(id==='roads'&&Number.isInteger(road)&&D.countyRoads[road])figure.road=road;
 panel('figure');
 if(!stay){
  if(figure.road!=null)fitLine(D.countyRoads[road].path,instant);
  else locateFigure(instant);
 }
 invalidate();
}
function showRoad(index){
 const r=D.countyRoads[index];if(!r||figure?.id!=='roads')return;
 if(pane!=='figure')panel('figure');
 figure.road=index;
 roadNote(index);
 fitLine(r.path);
}
function roadNote(index){
 const list=drawer.querySelector('.roadList');
 if(!list)return;
 for(const b of list.querySelectorAll('button'))b.setAttribute('aria-pressed',String(+b.dataset.road===index));
 let note=list.parentElement.querySelector('.roadNote');
 if(!note){note=document.createElement('p');note.className='roadNote'}
 list.querySelector('[aria-pressed=true]').after(note);
 note.textContent=D.countyRoads[index].note;
 note.scrollIntoView({block:'nearest',behavior:reduce.matches?'instant':'smooth'});
}
function figureTheme(key){
 const view=figure?.compareViews?.find(t=>t[0]===key);
 if(!view)return;
 figure.compare=key;
 drawer.querySelector('.guideHeader .panelTop small').textContent=figureSubtitle(figure);
 for(const el of drawer.querySelectorAll('[data-viewtheme]'))el.setAttribute('aria-pressed',String(el.dataset.viewtheme===key));
 drawer.querySelector('.compareNote').textContent=view[2];
 for(const b of drawer.querySelectorAll('.figurePairs button'))
  b.querySelector('b').textContent=figureAffiliation(figure,b.dataset.spot);
 invalidate();
}
function countyLabels(v,place,label,around){
 if((!L.county&&figure?.id!=='roads')||v.z<7.45)return;
 for(const [i,r] of D.countyRoads.entries()){
  const t=label(r.li+' 里',11.8,'650','#874919',{road:i});
  const path=r.path.map(p=>xy(v,p));
  // Work outwards from the middle. Dense bends must not concentrate
  // all the mileage labels over the same town.
  const dist=[0];
  for(let j=1;j<path.length;j++)dist.push(dist[j-1]+Math.hypot(path[j][0]-path[j-1][0],path[j][1]-path[j-1][1]));
  const mid=dist.at(-1)/2;
  const slots=path.map(([x,y],j)=>[x,y,Math.abs(dist[j]-mid)]).filter(([x,y])=>inView(v,x,y,-4)).sort((a,b)=>a[2]-b[2]);
  const p=place(t,function*(w,h){
   for(const [x,y] of slots)yield [x,y];
   for(const gap of [4,14,24]){
    for(const [x,y] of slots)yield* around(x,y,gap,'nsfeabcd')(w,h);
   }
  },12,9);
  if(p&&figure?.id==='roads'){
   const nearest=slots.reduce((a,b)=>Math.hypot(b[0]-p.a,b[1]-p.b)<Math.hypot(a[0]-p.a,a[1]-p.b)?b:a);
   if(Math.hypot(nearest[0]-p.a,nearest[1]-p.b)>11)p.leader=[...nearest.slice(0,2),p.a,p.b];
  }
 }
}
function roadAt(x,y,touch){
 if((figure?.id!=='roads'&&!L.county)||cam.z<=5.9)return;
 const v=screenCamera();
 let best=touch?10:6,index;
 for(const [i,r] of D.countyRoads.entries()){
  let [a,b]=xy(v,r.path[0]);
  for(let j=1;j<r.path.length;j++){
   const [u,w]=xy(v,r.path[j]),dx=u-a,dy=w-b;
   const t=clamp(((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy||1),0,1);
   const d=Math.hypot(a+t*dx-x,b+t*dy-y);
   if(d<best){best=d;index=i}
   a=u;b=w;
  }
 }
 if(index!=null)return {road:index};
}
// Fan out the three very close groups around Tihó, Calkiní and Maní.
// These are preferred text offsets only. Geography and hit targets stay fixed.
// Fall back to the usual collision solver when the viewport changes.
const clanOffsets={
 413:[-47,-17],53:[-45,-5],419:[-48,2],143:[42,16],52:[49,2],
 147:[-43,-34],148:[-63,-21],149:[-64,-10],306:[-8,-68],420:[31,62],
 414:[21,-45],57:[42,-16],150:[8,-30],308:[34,3],55:[38,2],
 58:[26,30],415:[48,18],296:[16,-32],56:[31,1],54:[15,80],
 144:[3,36],145:[43,74]
};
const tightClans=v=>figure?.id==='clans'&&v.k<101;
let spareOffsets;
function staggeredNames(x,y){
 if(!spareOffsets){
  spareOffsets=[];
  for(let dy=-90;dy<=90;dy+=5)for(let dx=-108;dx<=108;dx+=6)
   spareOffsets.push([dx,dy,dx*dx+dy*dy]);
  spareOffsets.sort((a,b)=>a[2]-b[2]);
 }
 return function*(){for(const [dx,dy] of spareOffsets)yield [x+dx,y+dy]};
}
function clanOffset(v,i){
 if(v.w<355){
  if(i===415)return [-13,-21];
  if(i===148)return [-63,-25];
  if(i===149)return [-64,-15];
  if(i===413)return [-42,-19];
  if(i===144)return [3,32];
 }
 return clanOffsets[i];
}
function drawReferenceInk(c,v,layout){
 if(!figure&&!L.county)return;
 c.save();
 if((L.county||figure?.id==='roads')&&v.z>5.9&&v.n>merc(18)&&v.s<merc(21)&&copies(v,-104,-100).length){
  for(const [i,r] of D.countyRoads.entries()){
   const active=figure?.road===i;
   const p=polyPath(v,r.path),wide=clamp((v.z-6)*.48+1,1.55,3.35)+(active?1.6:0);
   c.strokeStyle='#fff7eae3';c.lineWidth=wide+2.6;c.stroke(p);
   c.strokeStyle=active?'#a6480e':'#bd6a23';c.lineWidth=wide;c.setLineDash([7.2,3.8]);c.stroke(p);c.setLineDash([]);
  }
 }
 if(!figure){c.restore();return}
 // Directional strokes express relative positions in the diagrams. They
 // are deliberately inset so they cannot be read as surveyed roads.
 const direction=(from,to,tone,curvature)=>{
  const [x,y]=xy(v,P[from].co),[u,w]=xy(v,P[to].co),dx=u-x,dy=w-y,d=Math.hypot(dx,dy);
  if(d<28||d>1800)return;
  c.save();c.translate(x,y);c.rotate(Math.atan2(dy,dx));
  const pivot=curvature*d;
  c.beginPath();c.moveTo(12,0);c.quadraticCurveTo(d*.5,pivot,d-15,0);
  c.strokeStyle='#fff';c.lineWidth=4.8;c.stroke();
  c.strokeStyle=tone;c.lineWidth=2.6;c.setLineDash([6,4]);c.stroke();c.setLineDash([]);
  c.translate(d-13,0);c.rotate(Math.atan2(-pivot,d*.5-15));c.beginPath();
  c.moveTo(-6,-4);c.lineTo(0,0);c.lineTo(-6,4);
  c.strokeStyle='#fff';c.lineWidth=5;c.stroke();c.strokeStyle=tone;c.lineWidth=2.8;c.stroke();c.restore();
 };
 if(figure.id==='gold-bay'){
  direction(47,422,'#b94a3e',.13);direction(422,344,'#b94a3e',-.14);
  direction(347,345,'#7e56a4',.08);direction(348,346,'#7e56a4',-.12);
 }
 if(figure.id==='portage')direction(111,398,'#b96b28',.14);
 for(const t of layout.labels)if(t.leader){
  const [x,y,u,w]=t.leader;
  c.beginPath();c.moveTo(x,y);c.lineTo(u,w);
  c.strokeStyle='#fff';c.lineWidth=3.4;c.stroke();c.strokeStyle='#9c6a26';c.lineWidth=1.22;c.stroke();
 }
 const marked=[],radius=tightClans(v)?6.65:9.1;
 for(const i of figure.points){
  const [x,y]=xy(v,P[i].co);
  if(marked.some(([u,w])=>Math.hypot(x-u,y-w)<radius*1.4))continue;
  marked.push([x,y]);if(!inView(v,x,y,13))continue;
  circ(c,x,y,radius,'#f3b34b3d','#fff',3.5);circ(c,x,y,radius,null,'#b77917',2);
 }
 c.restore();
}
