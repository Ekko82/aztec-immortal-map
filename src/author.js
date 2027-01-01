// These are authored reading guides keyed to existing geography. The
// published illustrations are linked, never bundled or used as map tiles.
const referenceURL='https://www.bilibili.com/opus/740823477262483473';
const figures=new Map(D.figures.map((f,i)=>[f.id,{...f,i,regional:!!f.compareViews?.some(t=>t[3])}]));
const guideFor=id=>figures.get(id)||chapterGuide(id)||termGuide(id)||horseGuide(id);
let figure=null;
const figureLink=(f,part='base')=>'data-figure="'+f.id+'"'+(part==='base'?'':' data-part="'+part+'"');
const figureNames=(f,i)=>f.names?.[i]||P[i].t;
const figurePart=(f,id)=>f.points.includes(id)||f.related?.includes(id)?'base':f.compareViews?.find(t=>t[3]?.includes(id))?.[0];
function figureRow(f,part='base'){
 const section=part!=='base'&&f.compareViews?.find(t=>t[0]===part);
 const info=section?section[1]+' · '+(section[3]||f.points).length+' 处':f.sections?'本岛 26 部与周边诸岛':P[f.points[0]].t+'等 '+f.points.length+' 处';
 return row(figureLink(f,part),'map',f.title,f.when+' · '+info,'gold');
}
const atlasShelf=()=>row('data-open="figures"','book','剧情图集','从王都到辽东 · '+figures.size+' 篇导览','gold');
const atlasQueries=new Set(['作者','作者图','作者地图','地图整理','挥剑斩云梦','对照作者地图','图集','地图集','剧情图集','地图导览','地图对照','作者图集']);
const islandQueries=new Set(['古巴','古巴三十部','古巴地图','古巴部落','古巴诸部','古巴全岛','蛇岛地图','古巴三十部与蛇岛','部落分布','环岛']);
const atlasTerms=termWords.filter(({t})=>t.mapGuide);
function chapterFigures(n){
 const dated=D.figures.filter(f=>f.source&&(f.chapter===n||f.chapters?.includes(n)));
 return dated.length?'<div class="wrap atlasChapter">'+dated.map(f=>chip(f.title,figureLink(f))).join('')+'</div>':'';
}
function figureMatches(q){
 if(!q)return '';
 if(atlasQueries.has(q))return rowGroup('图集',atlasShelf());
 // One caption can identify distinct places, including the two 铜矿山.
 const sites=pSearch.flatMap((p,i)=>p.name===q||p.direct.includes(q)||p.keys.has(q)?[i]:[]);
 const linked=new Map();
 for(const {t,name,aliases} of atlasTerms){
  if(name===q||(!linked.has(t.mapGuide)&&aliases.includes(q)))linked.set(t.mapGuide,t.mapPart||'base');
 }
 const matches=[];
 for(const f of figures.values()){
  const caption=Object.entries(f.names||{}).find(([,name])=>normalize(name)===q);
  const edition=f.viewNames&&Object.keys(f.viewNames).find(k=>Object.values(f.viewNames[k]).some(name=>normalize(name)===q));
  const part=linked.get(f.id)||edition||(caption&&figurePart(f,+caption[0]))||sites.map(i=>figurePart(f,i)).find(Boolean)||
    (f.regional&&f.compareViews.find(t=>t[3]&&normalize(t[2]).includes(q)&&q.length>=3)?.[0])||undefined;
  if(part||f.findAs?.includes(q)||normalize([f.title,f.keys,f.source].join(' ')).includes(q))matches.push([f,islandQueries.has(q)&&f.id==='cuba'?'base':part]);
 }
 const first=f=>linked.has(f.id)||f.findAs?.includes(q)||normalize(f.title)===q||islandQueries.has(q)&&f.id==='cuba';
 matches.sort(([a],[b])=>Number(first(b))-Number(first(a)));
 return rowGroup('地图与章节对照',matches.map(([f,part])=>figureRow(f,part)).join(''));
}
function figureZone(f){
 return f.zone||(['cuba','landfall'].includes(f.id)?'加勒比海':'中美洲');
}
function figureDirectory(){
 const list=[...figures.values()],areas=['全部','中美洲','加勒比海','北太平洋','东北亚'];
 return head('剧情图集',list.length+' 篇导览 · 可按地区筛选')+
  '<p class="fieldIntro">金圈标出本页参照地。各页注明图期和依据，未收录原图。'+ext(referenceURL,'早期图集原帖')+'</p>'+
  '<div class="filters atlasFilters" role="group" aria-label="按地区筛选导览">'+areas.map((z,i)=>chip(z,'data-atlaszone="'+z+'"',!i)).join('')+'</div>'+
  [...new Set(list.map(f=>f.group))].map(g=>'<section class="atlasSection">'+rowGroup(g,list.filter(f=>f.group===g).map(f=>figureRow(f)).join(''))+'</section>').join('');
}
function filterFigures(zone){
 for(const b of drawer.querySelectorAll('[data-atlaszone]'))b.setAttribute('aria-pressed',String(b.dataset.atlaszone===zone));
 for(const section of drawer.querySelectorAll('.atlasSection')){
  let count=0;
  for(const b of section.querySelectorAll('[data-figure]')){
   b.hidden=zone!=='全部'&&figureZone(figures.get(b.dataset.figure))!==zone;
   if(!b.hidden)count++;
  }
  section.hidden=!count;
 }
}
function figureTerms(f){
 const terms=D.gazetteer.filter(t=>t.mapGuide===f.id&&(!t.mapPart||t.mapPart===f.compare||!f.compare||f.compare==='base'));
 if(!terms.length)return '';
 return '<section class="guideRelated"><h3>图上地名 · 查方位</h3><div class="wrap figPlaces">'+terms.map(t=>termChip(t)).join('')+'</div></section>';
}
function portTable(f){
 const {years,rows}=f.portCounts;
 const head=years.map(y=>'<th scope="col">'+esc(y)+'</th>').join('');
 const body=rows.map(([id,...values])=>'<tr><th scope="row"><button data-spot="'+id+'">'+esc(figureNames(f,id))+'</button></th>'+
  values.map(v=>'<td>'+(v==null?'—':v)+'</td>').join('')+'</tr>').join('');
 return '<table class="portTable"><caption>单位为人 · 点港名查看地点</caption><thead><tr><th scope="col">港口</th>'+head+'</tr></thead><tbody>'+body+'</tbody></table>';
}
function pointFigures(id){
 const refs=[...figures.values()].filter(f=>figurePart(f,id));
 if(!refs.length)return '';
 return '<section class="localGeo"><h3>相关图集</h3><div class="wrap">'+
  refs.map(f=>chip(f.title,figureLink(f,figurePart(f,id)))).join('')+'</div></section>';
}
function figureAffiliation(f,id){
 return f.affiliations[id][f.compareViews.findIndex(v=>v[0]===f.compare)];
}
function figureSubtitle(f){
 if(f.id==='roads'&&f.compare!=='base')return f.compare==='apa'?'第 1225 章 · 出城十里内外':'章节对读 · 第 691–1285 章';
 const current=f.compare&&f.compare!=='base'?(f.regional?f.when+' · ':'')+f.compareViews.find(t=>t[0]===f.compare)[1]:f.when;
 return current+' · '+(f.kind||(f.source?'分区图对照':'作者地图对照'));
}
function figureTabs(f){
 return f.compareViews?'<div class="figureCompare" role="group" aria-label="'+(f.regional?'分区查看':'同一视野对照')+'">'+
  f.compareViews.map(([key,text])=>'<button data-viewtheme="'+key+'" aria-pressed="'+(key===f.compare)+'">'+esc(text)+'</button>').join('')+'</div>':'';
}
function figureArticle(){
 const f=figure,count=D.figures.length;
 if(f.readingChapter)return chapterArticle(f);
 if(f.term)return termArticle(f);
 if(f.horse)return horseArticle(f);
 const step=(n,icon,title)=>ico(icon,title,figureLink(D.figures[(f.i+count+n)%count]));
 const item=id=>f.affiliations?
  '<button data-spot="'+id+'"><b>'+esc(figureAffiliation(f,id))+'</b> '+esc(P[id].t)+'</button>':
  chip(figureNames(f,id),'data-spot="'+id+'"');
 const tabs=figureTabs(f);
 const compare=f.compareViews?'<div class="compareNote" aria-live="polite">'+esc(f.compareViews.find(t=>t[0]===f.compare)[2])+'</div>':'';
 const list=ids=>'<div class="'+(f.affiliations?'figurePairs':'wrap figPlaces')+'">'+ids.map(item).join('')+'</div>';
 const groups=f.portCounts?portTable(f):f.sections&&f.compare==='base'?f.sections.map(([name,ids])=>'<section class="figureBand"><h3>'+esc(name)+'</h3>'+list(ids)+'</section>').join(''):list(f.points);
 const route=f.route&&routes[f.route-1];
 const mapRoute=f.mapRoute?'<button class="guideTrip" data-route="'+(f.route-1)+'">'+icon('route')+'查看路线</button>':'';
 const road=f.id==='roads',later=road&&gradedView(),colors=road?'<i class="figLegend road"></i>规划县道':f.id==='gold-bay'?'<span class="armyKey">黑狼</span><span class="aidKey">托托纳克联军</span>':f.id==='portage'?'<i class="figLegend road"></i>越岭转运':'';
 return '<div class="guideHeader">'+head(f.title,figureSubtitle(f))+
  '<div class="figDetail"><div class="figNav"><button data-open="figures">'+icon('grid')+'图集　'+pad2(f.i+1)+' / '+count+'</button>'+
  '<button data-fitfig="1">'+icon('target')+'全览</button>'+step(-1,'left','上一幅')+step(1,'right','下一幅')+'</div>'+(f.regional?tabs:'')+'</div></div>'+
  '<article class="fieldDetail figDetail">'+(f.regional?compare:'<p>'+esc(f.note)+'</p>'+tabs+compare)+
  (later?'':'<div class="figKey"><i></i>'+(f.portCounts?'图上标注人数':f.callouts?.length?'金圈为参照地 · 虚线框仅示方位':f.regional&&!road?'金圈标出大致方位 · '+f.points.length+' 处':f.affiliations?'地名与对应势力或地区':'本图地点　')+colors+mapRoute+'</div>')+
  (road?roadList():'')+
  groups+figureTerms(f)+
  (f.channels?.[f.compare]?localGeography({landmarks:['沿江辨向',...f.channels[f.compare]]}):'')+
  (f.related?'<div class="guideRelated"><h3>周边参照</h3>'+list(f.related.filter(id=>!f.points.includes(id)))+'</div>':'')+
  '<div class="wrap fieldActions">'+
  (route&&!mapRoute?'<button class="smallAction action" data-route="'+(f.route-1)+'"'+(f.stop?' data-start="'+(f.stop-1)+'"':'')+'>'+icon('route')+(f.stop?esc(route.title.split(' · ').at(-1))+' · 第 '+f.stop+' 站':esc(f.routeLabel||'查看'+route.title))+'</button>':'')+
  (f.crossLink?chip(f.crossLink[2],figureLink(figures.get(f.crossLink[0]),f.crossLink[1])):'')+
  (f.chapter?'<button class="smallAction soft" data-chapter="'+f.chapter+'">'+icon('book')+'第 '+f.chapter+' 章</button>':'')+
  (rid>=0?action('resume','route','继续行程','soft'):'')+'</div>'+
  '<aside class="basisNote">'+(later?
   ext('https://www.webnovel.com/book/17872379708599604/catalog','核对章节')+' · '+ext('https://github.com/Ekko82/aztec-immortal-map/blob/main/docs/roads.md','绘制说明')+'　按各章行文推绘，路面分界和驿站均无精确定位。':
   f.source?'依据　'+esc(f.source)+'。金圈标示参照地，范围与行程方向按图文比对。':
   ext(referenceURL,'对照作者原帖')+' · '+ext('https://github.com/Ekko82/aztec-immortal-map/blob/main/docs/author.md','定位说明')+
   (road?'　关闭导览后，可在图层中单独打开规划县道。':'　金圈表示关联地点，未推定精确边界。'))+'</aside></article>';
}
function locateFigure(instant=false){
 const f=figure;
 if(!f)return;
 if(f.term?.views)return fitLine(f.points.map(i=>P[i].co),instant,compact()?38:63,false,15.2);
 if(f.term?.site!=null)return focus(f.term.site,instant);
 if(f.mingArea)return showMingLocation(f.mingArea,instant);
 if(f.term?.canal){
  const ids=f.compare==='base'?[550,768,...f.term.legs.flatMap(t=>t.points)]:f.points;
  return fitLine(ids.map(i=>P[i].co),instant,compact()?24:47);
 }
 if(f.callouts?.length)return fitLine(f.frame,instant,compact()?32:61);
 if(f.readingChapter||f.term||f.horse)return fitChapter(f,instant);
 const bounds=f.frame||f.points.map(i=>P[i].co);
 delete f.road;
 if(f.id==='roads'){
  for(const el of drawer.querySelectorAll('[data-road]'))el.setAttribute('aria-pressed','false');
  drawer.querySelector('.roadNote')?.remove();
  drawer.scrollTop=0;
 }
 fitLine(bounds,instant,f.sections&&f.compare==='base'&&sheet()?18:undefined);
}
function showFigure(id,instant=false,stay=false,compare='base',road=-1){
 const f=guideFor(id);if(!f)return;
 if(f.readingChapter)recentChapter=f.readingChapter;
 pause();stopMotion();finishMeasure(false);endDepth(false);clearSearch();
 if(!stay)trailViews.length=0;
 selected=-1;minimized=rid>=0;
 figure={...f};
 if(f.compareViews){
  const view=f.compareViews.find(t=>t[0]===compare)||f.compareViews[0];
  figure.compare=view[0];
  if(f.term&&figure.compare==='names')figure.names=f.term.labels;
  // A geographical subsection has its own sites and fits those coordinates.
  // Other comparisons (Yucatán) intentionally keep the same camera.
  if(view[3]){figure.points=view[3];delete figure.frame}
  if(f.viewNames?.[figure.compare])figure.names={...f.names,...f.viewNames[figure.compare]};
 }
 // A caption's box sets the extent for typesetting. It is neither a
 // settlement pin nor a surveyed extent and is never used for measuring.
 const captions=f.term?.guideBox?[[f.id,f.term.name.split('（')[0]]]:f.areaNames?.[figure.compare];
 if(captions?.length){
  const corners=figure.points.map(i=>P[i].co);
  figure.callouts=captions.map(([key,name])=>{
   const [w,s,e,n]=gazetteer.get(key).guideBox;
   corners.push([w,s],[e,n]);
   return {term:key,name,center:[(w+e)/2,(n+s)/2]};
  });
  if(f.pair?.includes(figure.compare))for(const part of f.pair){
   for(const [key] of f.areaNames[part]){
    const [w,s,e,n]=gazetteer.get(key).guideBox;corners.push([w,s],[e,n]);
   }
  }
  figure.frame=corners;
 }
 if(f.historicValley&&(!ancient()||!L.dikes))setValleyWater(false);
 if(isCanalGuide(figure)){setWaterEra('1495');L.canal=L.streams=L.region=true}
 if(f.term?.views){
  if(modern())setWaterEra('1495');
  if(figure.compare==='water')L.streams=L.waters=L.region=true;
 }
 if(id==='roads'){
  const r=Number.isInteger(road)&&D.countyRoads[road];
  if(gradedView()){
   figure.title=apaView()?'阿帕城郊的三条石道':'王国分级道路';
   figure.chapter=apaView()?1225:null;
   delete figure.names;
   if(r?.historical&&modern()){
    setLakeWater(false);
    toast('紫草港旧路有一段已被水库淹没，切回历史水面。');
   }
   if(modern())figure.points=figure.points.filter(i=>i!==13);
   roadFrame(figure);
  }
  if(r&&roadVisible(r)&&!apaView())figure.road=road;
 }
 panel('figure');
 if(!stay){
  if(figure.road!=null)fitLine(D.countyRoads[road].path,instant);
  else locateFigure(instant);
 }
 invalidate();
}
function showRoad(index){
 const r=D.countyRoads[index];if(!r||!roadGuiding()||!roadVisible(r))return;
 if(apaView())return showFigure('roads',false,false,'network',index);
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
 const r=D.countyRoads[index];
 if(!note){note=document.createElement(r.surface?'div':'p');note.className='roadNote'}
 if(r.surface){
  note.innerHTML=roadDetail(r);list.parentElement.prepend(note);
  drawer.scrollTop=0;return;
 }
 list.querySelector('[aria-pressed=true]').after(note);
 note.textContent=D.countyRoads[index].note;
 note.scrollIntoView({block:'nearest',behavior:reduce.matches?'instant':'smooth'});
}
function figureTheme(key){
 const view=figure?.compareViews?.find(t=>t[0]===key);
 if(!view)return;
 if(figure.regional){
  const locked=figure.pair?.includes(figure.compare)&&figure.pair.includes(key);
  showFigure(figure.id,false,!!locked,key);
  drawer.querySelector('[data-viewtheme][aria-pressed=true]')?.focus({preventScroll:true});
  return;
 }
 figure.compare=key;
 for(const el of drawer.querySelectorAll('[data-viewtheme]'))el.setAttribute('aria-pressed',String(el.dataset.viewtheme===key));
 if(figure.term){
  if(figure.term.encounters){
   drawer.querySelector('.encounterText').innerHTML=encounterText(figure);
   return;
  }
  figure.names=key==='names'?figure.term.labels:null;
  invalidate();return;
 }
 drawer.querySelector('.guideHeader .panelTop small').textContent=figureSubtitle(figure);
 drawer.querySelector('.compareNote').textContent=view[2];
 for(const b of drawer.querySelectorAll('.figurePairs button'))
  b.querySelector('b').textContent=figureAffiliation(figure,b.dataset.spot);
 invalidate();
}
function countyLabels(v,place,label,around){
 if(gradedView())return gradeLabels(v,place,label,around);
 // The author view also shows the outlying lake district. Keep the
 // four mileages visible when the complete page fits on a phone.
 if(figure?.id==='roads'?v.z<6.5:!L.county||v.z<7.45)return;
 for(const [i,r] of D.countyRoads.entries()){
  if(!roadVisible(r))continue;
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
   for(const gap of (figure?.id==='roads'?[4,14,24,38,54,72]:[4,14,24])){
    for(const [x,y] of slots)yield* around(x,y,gap,'nsfeabcd')(w,h);
   }
   if(figure?.id==='roads'&&slots.length)yield* staggeredNames(...slots[0])();
  },12,9);
  if(p&&figure?.id==='roads'){
   const nearest=slots.reduce((a,b)=>Math.hypot(b[0]-p.a,b[1]-p.b)<Math.hypot(a[0]-p.a,a[1]-p.b)?b:a);
   if(Math.hypot(nearest[0]-p.a,nearest[1]-p.b)>11)p.leader=[...nearest.slice(0,2),p.a,p.b];
  }
 }
}
function roadAt(x,y,touch){
 if(!onRoads()||cam.z<=5.9)return;
 const v=screenCamera();
 if(!nearRoads(v))return;
 let best=touch?10:6,index;
 for(const [i,r] of D.countyRoads.entries()){
  if(!roadVisible(r))continue;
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
// Put the two coasts on separate sides of the island. Entries are preferred
// screen offsets for three densities, in CSS pixels. Only the words move.
// On rotation or a partial view the collision grid can still veto a slot.
const cubaOffsets={
 441:[-30,-3,-30,-3,0,21], 440:[-17,-15,-24,-14,-33,0], 423:[-25,19,-18,19,0,43],
 424:[-12,42,-6,42,33,0], 425:[-18,-32,-18,-15,-33,0], 297:[-7,-45,0,-37,-41,-2],
 426:[-5,44,4,18,11,20], 439:[8,-22,2,-19,0,-21], 438:[2,-51,15,-23,0,-21],
 427:[-24,61,-33,17,0,42], 428:[-7,22,-7,33,-8,25], 152:[-9,42,0,40,-5,22],
 429:[6,26,7,24,11,25], 430:[11,-33,7,-17,0,-21], 437:[-6,-37,0,-18,0,-21],
 153:[13,-67,3,-55,-4,-21], 431:[-28,36,-17,15,-33,0], 271:[12,-18,4,-18,0,-32],
 432:[-29,48,-24,14,0,21], 435:[-5,35,-2,31,1,21], 436:[32,-45,-3,-18,-33,0],
 154:[8,49,0,40,0,22], 433:[13,28,3,19,12,19], 434:[22,14,30,0,33,0],
 156:[35,-9,0,-18,3,-21], 157:[41,-29,13,-47,-1,-33], 151:[-12,47,0,46,39,0]
};
// On very small displays spread the captions outwards from the same
// geographical centre. Keep space between the two tiers of short names.
const pocketCuba={
 441:[-137,-20],440:[-128,-51],423:[-132,5],424:[-115,28],
 425:[-84,-75],297:[-50,-98],426:[-66,14],439:[-36,-63],438:[4,-91],
 427:[-55,43],428:[-23,19],152:[-18,64],429:[9,39],430:[46,-88],
 437:[23,-59],153:[72,-65],431:[9,93],271:[76,-43],
 432:[41,65],435:[72,95],436:[99,-52],154:[93,64],
 433:[131,48],434:[141,28],156:[137,6],157:[108,-18],151:[-92,70]
};
function islandCaption(v,i,x,y){
 const pair=cubaOffsets[i],j=v.k<33?0:v.k<47?2:4;
 if(!pair)return ()=>[];
 let a=x+pair[j],b=y+pair[j+1];
 if(v.k<31&&pocketCuba[i]){
  const [cx,cy]=xy(v,[-79.44,21.612]),[dx,dy]=pocketCuba[i];
  const scale=Math.max(1,v.k/22.83);
  a=cx+dx*scale;b=cy+dy*Math.min(1.16,scale);
 }
 return function*(w,h){
  const l=w/2+5,u=v.w-l;
  a=clamp(a,l,u);
  yield [a,b];
  // If the fallback font is wider, keep the search near the preferred
  // caption before trying positions on the other side of the island.
  for(let d=2;d<=18;d+=2){
   for(let s=-d;s<=d;s+=2){
    yield [a+s,b-d];yield [a+s,b+d];
    if(Math.abs(s)<d){yield [a-d,b+s];yield [a+d,b+s]}
   }
  }
 };
}
// Separate the Jamapa mouth and the three forts into two short columns
// when all four anchors fit in a few pixels on a portrait phone.
const bayOffsets={48:[38,-9],344:[-39,0],345:[-38,8],346:[38,10],453:[53,-10]};
const compactGuide=v=>figure&&((figure.points.length>=13||figure.readingChapter&&figure.points.length>=5)&&(v.k<105||v.w<960)||figure.sections&&v.k<96);
let spareOffsets;
function staggeredNames(x,y,limit=Infinity){
 if(!spareOffsets){
  spareOffsets=[];
  for(let dy=-128;dy<=128;dy+=4)for(let dx=-144;dx<=144;dx+=6)
   spareOffsets.push([dx,dy,dx*dx+dy*dy]);
  spareOffsets.sort((a,b)=>a[2]-b[2]);
 }
 return function*(){
  for(const [dx,dy,d2] of spareOffsets){
   if(d2>limit*limit)break;
   yield [x+dx,y+dy];
  }
 };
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
 if(onRoads()&&!gradedView()&&v.z>5.9&&v.n>merc(18)&&v.s<merc(21)&&copies(v,-104,-100).length){
  for(const [i,r] of D.countyRoads.entries()){
   if(!roadVisible(r))continue;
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
  if(d<28||d>1800||d>v.k*.3)return;
  c.save();c.translate(x,y);c.rotate(Math.atan2(dy,dx));
  const pivot=curvature*d;
  c.beginPath();c.moveTo(12,0);c.quadraticCurveTo(d*.5,pivot,d-15,0);
  c.strokeStyle='#fff';c.lineWidth=4.8;c.stroke();
  c.strokeStyle=tone;c.lineWidth=2.6;c.setLineDash([6,4]);c.stroke();c.setLineDash([]);
  c.translate(d-13,0);c.rotate(Math.atan2(-pivot,d*.5-15));c.beginPath();
  c.moveTo(-6,-4);c.lineTo(0,0);c.lineTo(-6,4);
  c.strokeStyle='#fff';c.lineWidth=5;c.stroke();c.strokeStyle=tone;c.lineWidth=2.8;c.stroke();c.restore();
 };
 // Bearings in screen coordinates. A negative offset puts the arrow
 // before the destination instead of beyond the departure point.
 if(figure.headings&&v.k>=90){
  const len=clamp(v.k*.045,11,23);
  const heading=(tone,[id,dx,dy,offset=1])=>{
   const [x,y]=xy(v,P[id].co);
   if(!inView(v,x,y,-4))return;
   const a=Math.atan2(dy,dx),u=Math.cos(a),w=Math.sin(a);
   // Let labels and rings take priority. Keep every arrow near its origin.
   for(const gap of [16,23,31,40,50]){
    if(gap>Math.max(19,v.k*.20))break;
    for(const side of [0,9,-9,16,-16]){
     const along=offset*(gap+len/2),cx=x+u*along-w*side,cy=y+w*along+u*side;
     const r=box(cx,cy,Math.abs(len*u)+13,Math.abs(len*w)+13);
     if(!layout.grid.free(r))continue;
     layout.grid.add(r);
     c.save();c.translate(cx,cy);c.rotate(a);c.beginPath();
     c.moveTo(-len/2,0);c.lineTo(len/2,0);
     c.moveTo(len/2-6,-4);c.lineTo(len/2,0);c.lineTo(len/2-6,4);
     c.strokeStyle='#fff';c.lineWidth=5;c.stroke();
     c.strokeStyle=tone;c.lineWidth=2.8;c.stroke();c.restore();
     return;
    }
   }
  };
  for(const a of figure.headings.army)heading('#b94a3e',a);
  for(const a of figure.headings.aid)heading('#7e56a4',a);
 }
 const advance=figure.advance?.[figure.compare];
 if(advance)direction(advance[0],advance[1],'#b13c29',-.07);
 if(figure.id==='portage')direction(figure.portageFrom,398,'#b96b28',.14);
 for(const t of layout.labels)if(t.leader){
  const [x,y,u,w]=t.leader;
  if(t.term)c.setLineDash([3,3]);
  c.beginPath();c.moveTo(x,y);c.lineTo(u,w);
  c.strokeStyle='#fff';c.lineWidth=3.4;c.stroke();c.strokeStyle=t.water?'#2775a2':'#9c6a26';c.lineWidth=1.22;c.stroke();
  if(t.term)c.setLineDash([]);
 }
 const marked=[],axis=figure.term?.views&&figure.compare==='axis',radius=axis?clamp(v.k*.0007,3.8,8):compactGuide(v)?(figure.sections&&v.k<50?4.45:6.65):9.1;
 for(const i of figure.points){
  const [x,y]=xy(v,P[i].co);
  const close=marked.find(([u,w])=>Math.hypot(x-u,y-w)<radius*(axis?2:1.4));
  if(close){
   // A second guide position can have its own label and touch target
   // even when two full circles would be illegible on a small screen.
   if(figure.regional&&!axis&&Math.hypot(x-close[0],y-close[1])>=6.5)
    circ(c,x,y,2.85,'#b77917','#fff',1.7);
   continue;
  }
  marked.push([x,y]);if(!inView(v,x,y,13))continue;
  circ(c,x,y,radius,'#f3b34b3d','#fff',3.5);circ(c,x,y,radius,null,'#b77917',2);
 }
 c.restore();
}
