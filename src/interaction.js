// Route and place navigation.
function switchLayer(k){
 if(!(k in layerDefaults)||k==='base')return;
 L[k]=!L[k];
 if(k==='steady'&&L.steady)toast('平移时保持地图中心的比例尺，接近地图边缘或缩放极限时会受限。',4000);
 if(k==='streams'&&!L.streams)L.runoff=false;
 if(k==='runoff'&&L.runoff){
  L.streams=true;
  toast(cam.z<7.84?'放大至 8 级以上可见尤卡坦部分洼地的推测汇流线。':'蓝绿虚线表示地势推算的汇流方向，未证实常年有水。',3500);
 }
 if(L[k]&&k==='county')L.grades=false;
 if(L[k]&&k==='grades')L.county=false;
 if(k==='contours'&&L[k]&&cam.z<8.65)toast('放大至 8.7 级以上，可查看有高程覆盖的地区。');
 if(k==='modern')toast(L[k]?'正在显示现代地名、行政界线与现代水面':'');
 if(themeList.includes(k)){
  if(L[k])districtTopic=k;
  else if(districtTopic===k)districtTopic=enabledThemes()[0]||k;
 }
 if(pane==='layers'||pane==='territories'||pane==='huang')panel(pane,true);else renderCard();
 invalidate();
}
function setBase(name){
 if(!['terrain','satellite','plain','online'].includes(name))return;
 if(['satellite','online'].includes(name)&&!navigator.onLine){
  toast('当前离线，继续使用本地底图。联网后可再次选择。',3500);return;
 }
 L.base=name;
 if(['satellite','online'].includes(name)){
  for(const k of [...failures])if(k.startsWith('net:'))failures.delete(k);
  onlineFailed=false;
 }
 panel('layers',true);invalidate();
}
function perform(key){
 switch(key){
  case 'close':input.blur();dismissPanel();break;
  case 'endRoute':endRoute();break;
  case 'next':advance(1);break;
  case 'prev':advance(-1);break;
  case 'resume':resume();break;
  case 'overview':routeOverview();break;
  case 'badges':numberMode=numberMode==='auto'?'all':'auto';renderCard();invalidate(2);break;
  case 'togglePlay':autoplay();break;
  case 'valleyWater':compareValley();break;
  case 'toggleCard':setCompact(!minimized);break;
  case 'min':setCompact(true);break;
  case 'expand':setCompact(false);break;
  case 'previousPlace':previousPlace();break;
  case 'unselect':unselect();break;
  case 'related':panel('related');break;
  case 'measure':startMeasure();break;
  case 'endMeasure':finishMeasure();break;
  case 'measureAll':closePanel();fitMeasure();break;
  case 'soundings':beginDepth();break;
  case 'probePlace':{
   const p=P[selected];
   // The story pin can be on dry land even when the reservoir is full.
   if(p)beginDepth(modern()&&L.waters&&p.modernSample||p.co);
   break;
  }
  case 'focusLandmark':focusLandmark();break;
  case 'geoBack':if(landmarkOrigin)previousPlace(landmarkOrigin);break;
  case 'traceRiver':traceRiver();break;
  case 'reachStart':focusLandmark();break;
  case 'reachEnd':if(reach){const [lon,lat]=reach.line.at(-1);fly(aimed(lon,merc(lat),11.8))}break;
  case 'reachFit':if(reach)fitLine(reach.line);break;
  case 'intoRiver':if(reach?.into)inspectLandmark(reach.into,false,false,true);break;
  case 'lakeShape':if(landmark?.basin)beginDepth([landmark.lon,landmark.lat],landmark);break;
  case 'endDepth':endDepth();break;
  case 'noThemes':for(const k of themeList)L[k]=false;closePanel();invalidate();break;
  case 'fromHere':startMeasure(P[selected].co);break;
  case 'spur':switchLayer('spur');break;
  case 'moreClues':clueLimit+=cluePage;panel('search',true);break;
  case 'moreResults':searchLimit+=65;panel('search',true);break;
  case 'pickEpub':localBook?.open();break;
  case 'forgetEpub':localBook?.forget();break;
  case 'importMarks':$('importMarks')?.click();break;
  case 'exportMarks':exportBookmarks();break;
  case 'save':try{localStorage.setItem(storageKey,JSON.stringify(cardState()));panel('share');toast('此浏览器已保存当前阅读进度')}catch{toast('当前浏览器不允许保存本地状态，可下载 HTML 副本。')}break;
  case 'restore':if(restore(readLocal()))toast('已恢复阅读进度');break;
  case 'copyLink':copyReaderLink();break;
  case 'copyChapter':copyReaderLink(readerURL+'#chapter='+chapterNumber(input.value));break;
  case 'html':downloadHTML();break;
  case 'worldCache':if(webEdition)toggleOverview();break; // @site
  case 'clearMaps':if(webEdition)clearMapCache();break; // @site
  case 'png':downloadPNG(D.mesh&&compact()?2048:4096);break;
  case 'bigpng':downloadPNG(D.mesh&&compact()?4096:6144);break;
 }
}
atlas.addEventListener('click',e=>{
 const b=e.target.closest('button');
 if(!b||b.disabled)return;
 const d=b.dataset;
 if(d.atlaszone){filterFigures(d.atlaszone);return}
 if(d.cite!=null){revealSource(b);return}
 if(d.msQuery!=null){mingOpenSearch(d.msQuery);return}
 if(d.msPan!=null){
  L.ming=true;pause();clearSearch();selected=-1;closePanel();
  fitLine([[99,24],[122,23],[126,42],[107,40]],false,24);
  toast('已开启明代地望。点棕色名称读史料，可在图层中关闭。',4000);return;
 }
 if(d.msList){mingOpenSearch('关联 '+(P[d.msList]?.t||gazetteer.get(d.msList)?.name||''));return}
 if(d.msFit!=null){inspectMing(mingActive);return}
 if(d.msBack!=null){mingBack();return}
 if(d.ming){inspectMing(d.ming);return}
 if(d.retryHistory!=null){retryHistory(d.retryHistory);return}
 if(d.chron!=null){
  const target=b.closest('article').querySelector('.hist');
  target.querySelector('button,[tabindex]')?.focus({preventScroll:true});
  target.scrollIntoView({block:'start',behavior:reduce.matches?'instant':'smooth'});return;
 }
 if(d.archive){historyZone=d.archive;panel('records');return}
 if(d.resultJump!=null){jumpResults(b);return}
 if(pane==='search'&&(d.route!=null||d.visit||d.spot!=null||d.district||d.chapter||d.figure||d.do==='close')){
  const n=chapterNumber(input.value);
  if(n>0&&n<=D.version)recentChapter=n;
 }
 if(d.open){
  if(d.open==='huang')huangTopic='';
  if(d.open==='routes')family=-1;
  if(d.open==='catalog')kindFilter='all';
  if(d.open==='terms')termScope='全部';
  if(d.open===pane)dismissPanel();else panel(d.open);
 }else if(d.do)perform(d.do);
 else if(d.endpoint!=null)addEndpoint(+d.endpoint);
 else if(d.pinpoint!=null){
  const [x,y]=taps[+d.pinpoint];closePanel();fly(aimed(x,merc(y),Math.max(9,cam.z)));
 }
 else if(d.bookmark)toggleBookmark(d.bookmark);
 else if(d.annual)changeAnnual(+d.annual);
 else if(d.year)switchWaterEra(d.year);
 else if(d.waters)basinJump(d.waters);
 else if(d.chapterMap)showFigure('chapter-'+d.chapterMap);
 else if(d.figure)showFigure(d.figure,false,false,d.part,roadIndex(d.focusroad));
 else if(d.fitfig)locateFigure();
 else if(d.road!=null)showRoad(+d.road);
 else if(d.viewtheme)figureTheme(d.viewtheme);
 else if(d.landmark)inspectLandmark(d.landmark,false,false,d.trace==='1');
 else if(d.switch)switchLayer(d.switch);
 else if(d.topic){districtTopic=d.topic;panel('territories',true)}
 else if(d.tour)fieldTour(d.tour);
 else if(d.district)inspectField(d.district);
 else if(d.focusfield){const f=districtById.get(d.focusfield);closePanel();if(f)focusField(f)}
 else if(d.wolf){
  if(d.wolf==='journey'){L.clans=true;districtTopic='clans';selectRoute(wolfVoyage)}
  else {L.clans=!L.clans;districtTopic='clans';renderCard()}
  invalidate();
 }
 else if(d.base)setBase(d.base);
 else if(d.area)jump(d.area);
 else if(d.chapter)openChapter(+d.chapter);
 else if(d.visit)selectRoute(...d.visit.split(',').map(Number));
 else if(d.query){search(d.query);input.focus({preventScroll:true})}
 else if(d.lex){termScope=d.lex;panel('terms')}
 else if(d.kind){kindFilter=d.kind;panel('catalog')}
 else if(d.family){family=+d.family;panel('routes')}
 else if(d.leg!=null)moveToStation(+d.leg);
 else if(d.spot!=null)showSpot(+d.spot,!!b.closest('.nearby,.fieldDetail,.bookmarks,.annals,.signal'));
 else if(d.route!=null)selectRoute(+d.route,d.start!=null?+d.start:pane==='related'?visitIndex(routes[+d.route],selected,-1):-1);
});
drawer.addEventListener('change',e=>{
 if(e.target.id==='archiveZone'){
  historyZone=e.target.value;panel('records');$('archiveZone').focus({preventScroll:true});
 }
 if(e.target.id==='routeYear')changeAnnual(+e.target.value,true);
 if(e.target.id==='importMarks')importBookmarks(e.target);
});
window.addEventListener('storage',e=>{
 if(!sessionOnly&&(e.key===bookmarkKey||e.key===null)){
  bookmarks=loadBookmarks();
  if(pane==='bookmarks')panel('bookmarks',true);
  else for(const b of all('[data-bookmark]',atlas))b.outerHTML=bookmarkButton(b.dataset.bookmark);
 }
});
travel.addEventListener('change',e=>{if(e.target.id==='steps')moveToStation(+e.target.value)});
$('edition').textContent='第 '+D.version+' 章'+(webEdition?' · 在线':D.coreOnly?' · 轻量离线':' · 离线');
input.addEventListener('focus',()=>{if(pane!=='search')search(input.value)});
input.addEventListener('input',()=>search(input.value));
function searchTarget(){
 const first=q=>drawer.querySelector(q);
 if(measure)return first('[data-endpoint]');
 if(first('#archiveZone'))return first('#archiveZone');
 // Enter on a chapter must not silently start the first listed journey,
 // or decide which story to read when the printed number is repeated.
 if(chapterNumber(input.value)>=0){
  const hints=drawer.querySelectorAll('.chapterMatches [data-spot],.chapterMatches [data-figure]');
  if(hints.length===1)return hints[0];
  return first('.chapterParts button')||first('[data-chapter-map]');
 }
 if(drawer.querySelectorAll('.suggestedNames .item').length>1)return first('.suggestedNames .item');
 return first('#routeYear,[data-spot],[data-route],[data-query],[data-landmark],[data-area],[data-waters],[data-district],[data-figure],[data-ming],[data-ms-pan],[data-open=figures]');
}
function submitSearch(){
 if(pane!=='search')search(input.value);
 if(!input.value.trim()){input.focus({preventScroll:true});return}
 const first=searchTarget();
 input.blur();
 if(first?.matches('#routeYear,#archiveZone,.chapterParts button')||drawer.querySelectorAll('.chronList .item').length>1||drawer.querySelectorAll('.suggestedNames .item').length>1)first?.focus();
 else first?.click();
}
input.addEventListener('keydown',e=>{
 if(e.isComposing)return;
 if(e.key==='Enter'){e.preventDefault();submitSearch()}
 if(e.key==='ArrowDown'){e.preventDefault();searchTarget()?.focus()}
});
$('find').onclick=submitSearch;
$('erase').onclick=()=>{search('');input.focus({preventScroll:true})};
$('ruler').onclick=()=>measure?finishMeasure():startMeasure();
$('searchMeasure').onclick=()=>{search('');input.focus({preventScroll:true})};
$('fitMeasure').onclick=()=>fitMeasure();
$('undo').onclick=()=>{taps.pop();meterInfo()};
$('resetMeasure').onclick=()=>{taps=[];meterInfo()};
$('endMeasure').onclick=()=>finishMeasure();
$('plus').onclick=()=>zoomTo(1,safeFrame().cx,safeFrame().cy);
$('minus').onclick=()=>zoomTo(-1,safeFrame().cx,safeFrame().cy);
$('locate').onclick=()=>{
 if(landmark&&pane==='landmark'){if(reach)fitLine(reach.line);else focusLandmark();return}
 endDepth();pause();closePanel();
 if(rid>=0)resume();else if(selected>=0)focus(selected);else region('mexico');
};
$('full').onclick=async()=>{
 try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}
 catch{toast('此浏览器暂不支持全屏，请使用浏览器全屏功能。')}
};
document.addEventListener('fullscreenchange',()=>{
 const f=!!document.fullscreenElement;
 $('full').innerHTML=icon(f?'shrink':'full');
 $('full').title=f?'退出全屏':'全屏';$('full').setAttribute('aria-label',$('full').title);resize();
});
$('coord').onclick=async()=>{
 if(!lastPos)return;
 const q=lastPos[1].toFixed(5)+', '+lastPos[0].toFixed(5);
 try{await navigator.clipboard.writeText(q);toast('已复制纬度、经度　'+q)}
 catch{toast('纬度、经度　'+q,5000)}
};
document.addEventListener('keydown',e=>{
 if(e.isComposing||e.metaKey||e.ctrlKey||e.altKey||saving)return;
 if(!e.target.closest('input,select')&&e.key.toLowerCase()==='m'){e.preventDefault();readingMode(!quiet);return}
 if(!e.target.closest('input,select')&&e.key.toLowerCase()==='d'&&!e.repeat){
  e.preventDefault();soundings?endDepth():beginDepth();return;
 }
 if(quiet&&(e.key==='Escape'||e.key==='/')){
  readingMode(false);if(e.key==='Escape')return;
 }
 if(e.key==='Escape'){
  if(pane){input.blur();dismissPanel()}else if(measure)finishMeasure();else if(soundings)endDepth();
  else if(playing){pause();renderCard()}else if(selected>=0&&!atVisit())unselect();
  else if(rid>=0)endRoute();
  return;
 }
 if(e.target.closest('input,select,summary,button,a'))return;
 if(e.key==='/'){e.preventDefault();input.focus();input.select();return}
 if(e.key==='+'||e.key==='='){e.preventDefault();zoomTo(1);return}
 if(e.key==='-'||e.key==='_'){e.preventDefault();zoomTo(-1);return}
 const dir={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,1],ArrowDown:[0,-1]}[e.key];
 if(dir){
  e.preventDefault();stopMotion();cam=panCamera(cam,{x:cam.x+dir[0]*W*.17/unit(cam.z),y:cam.y+dir[1]*H*.17/unit(cam.z),z:cam.z});invalidate();
 }
});
// Pointer capture allows continuous drags starting on a label, and two-finger scaling.
const pointers=new Map(),tapWindow=300;
let anchor=null,velocity=[0,0],lastMove=0,touchTime=0,touchXY=null,tapTimeout=0,hoverFrame=0,lastTouch=-1000;
// A reader can stop to look without lifting their finger. Finish once
// for the current camera but leave pointer capture and the anchor intact.
let holdTimer=0;
function settleDrag(){
 holdTimer=0;
 if(!panActive||!pointers.size||earth||document.hidden)return;
 const left=135-(performance.now()-lastMove);
 if(left>0){holdTimer=setTimeout(settleDrag,left);return}
 panActive=false;velocity[0]=velocity[1]=0;invalidate();
}
function centroid(){
 const p=[...pointers.values()],a=p[0],b=p[1]||a;
 return [(a.x+b.x)*.5,(a.y+b.y)*.5,Math.max(8,Math.hypot(a.x-b.x,a.y-b.y))];
}
function startGesture(used=false){
 const [x,y,d]=centroid(),v=screenCamera();
 anchor={x,y,d,moved:used,z:v.z,baseY:v.y,wx:v.l+x/v.k,wy:v.n-y/v.k,lx:x,ly:y};
 velocity=[0,0];lastMove=performance.now();
}
function cancelTap(){clearTimeout(tapTimeout);tapTimeout=0;touchXY=null}
// A button or a mode change supersedes a tap waiting for a second finger press.
atlas.addEventListener('pointerdown',e=>{if(e.target!==ink)cancelTap()},true);
document.addEventListener('keydown',cancelTap,true);
window.addEventListener('hashchange',cancelTap);
function hover(x,y){
 pointerXY=[x,y];if(hoverFrame)return;
 hoverFrame=nextPaint(()=>{
  hoverFrame=0;
  if(!pointerXY||pointers.size)return;
  const [px,py]=pointerXY;
  const v=screenCamera(), h=measure||soundings?null:hitAt(px,py);
  lastPos=inProjection(v,py)?geoAt(v,px,py):[wrap(v.x),latOf(v.y)];
  $('coord').textContent=coords(lastPos);
  ink.style.cursor=h?'pointer':'grab';
  $('tip').hidden=quiet||!h;
  if(h&&hoverKey!==(h.road!=null?'road'+h.road:h.territory||h.term||h.ming||h.landmark||h.hydro||h.id)){
   hoverKey=h.road!=null?'road'+h.road:h.territory||h.term||h.ming||h.landmark||h.hydro||h.id;
   if(h.range)$('tip').textContent='放大看第 '+(h.range[0]+1)+'–'+(h.range[1]+1)+' 站';
   else if(h.road!=null)$('tip').textContent=D.countyRoads[h.road].name+(D.countyRoads[h.road].surface?' · 查看路面与章节':' · 点击看规划');
   else if(h.hydro)$('tip').textContent=huangTopics[h.hydro][0]+' · 点击读图';
   else if(h.term)$('tip').textContent=gazetteer.get(h.term).name+' · 大致方位，点击看依据';
   else if(h.ming)$('tip').textContent=ming.lines[h.ming][0]+' · '+mingBook(h.ming);
   else if(h.landmark){
    const f=landmarks.get(h.landmark);
    $('tip').textContent=f.name+'　'+f.en+' · 地理参照';
   }else if(h.territory){
    const f=districtById.get(h.territory);
    $('tip').textContent=f.title+'　'+themes[f.layer][0]+' · 点击查看';
   }else{
    const p=P[h.id];
    $('tip').textContent=(h.leg>=0?'第 '+(h.leg+1)+' 站 · ':'')+p.t+'　'+p.basis;
   }
  }
  if(!h)hoverKey=null;
 });
}
function mapClick(x,y,touch=false){
 if(!inProjection(screenCamera(),y)){
  if(measure||soundings)toast('请点选地图内的位置');
  return;
 }
 if(soundings){depthPoint=geoAt(screenCamera(),x,y);depthVersion=-1;updateSounding();invalidate(2);return}
 if(measure){taps.push(geoAt(screenCamera(),x,y));meterInfo();return}
 const h=hitAt(x,y,touch);
 if(h?.range){inspectRange(h.range);return}
 if(h?.road!=null){if(quiet)readingMode(false);if(figure?.id!=='roads')showFigure('roads',false,false,D.countyRoads[h.road].surface?'network':'base',h.road);else showRoad(h.road);return}
 if(h?.hydro){if(quiet)readingMode(false);huangTopic=h.hydro;panel('huang');return}
 if(h?.term){if(quiet)readingMode(false);showFigure(h.term);return}
 if(h?.ming){if(quiet)readingMode(false);inspectMing(h.ming);return}
 if(h?.landmark){if(quiet)readingMode(false);inspectLandmark(h.landmark);return}
 if(h?.territory){if(quiet)readingMode(false);inspectField(h.territory,h.at,true);return}
 if(h){if(quiet)readingMode(false);if(h.leg>=0)moveToStation(h.leg);else showSpot(h.id,!!(figure||inspected||landmark));return}
 if(quiet)return;
 if(pane){input.blur();closePanel();return}
 if(selected>=0&&rid<0)unselect();
 else if(rid>=0&&!minimized){pause();minimized=true;renderCard()}
}
ink.addEventListener('pointerdown',e=>{
 if(e.button!==0)return;
 if(document.activeElement===input)input.blur();
 ink.focus({preventScroll:true});stopMotion();$('tip').hidden=true;
 ink.setPointerCapture(e.pointerId);pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
 const second=e.pointerType!=='mouse'&&touchXY&&performance.now()-touchTime<tapWindow&&
  Math.hypot(e.clientX-touchXY[0],e.clientY-touchXY[1])<26;
 if(pointers.size>1||second||e.pointerType==='mouse')cancelTap();
 else if(touchXY){
  // Two distant taps can be two successive measurements.
  const [x,y]=touchXY;cancelTap();if(measure)mapClick(x,y,true);
 }
 startGesture(pointers.size>1);
 anchor.second=second;
});
ink.addEventListener('pointermove',e=>{
 if(!pointers.has(e.pointerId)){
  if(e.pointerType==='mouse')hover(e.clientX,e.clientY);
  return;
 }
 pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
 const [x,y,d]=centroid();
 if(!anchor.moved&&Math.hypot(x-anchor.x,y-anchor.y)<4)return;
 if(!panActive&&playing){pause();renderCard()}
 anchor.moved=true;panActive=true;cancelTap();
 const z=limit({...cam,z:anchor.z+Math.log2(d/anchor.d)}).z;
 cam=panCamera({y:anchor.baseY},{x:anchor.wx-(x-W/2)/unit(z),y:anchor.wy+(y-H/2)/unit(z),z});
 const now=performance.now(),dt=clamp(now-lastMove,6,60);
 velocity[0]=.54*velocity[0]+.46*(x-anchor.lx)/dt;
 velocity[1]=.54*velocity[1]+.46*(y-anchor.ly)/dt;
 anchor.lx=x;anchor.ly=y;lastMove=now;
 if(!holdTimer&&regularRelief())holdTimer=setTimeout(settleDrag,135);
 pointerXY=e.pointerType==='mouse'?[x,y]:null;invalidate();
});
function coast(){
 const [dx,dy]=velocity.map(q=>clamp(q,-1.8,1.8));
 if(reduce.matches||performance.now()-lastMove>78||Math.hypot(dx,dy)<.15)return;
 const start=performance.now(),old=cam,k=unit(cam.z);
 quick=true;
 prepareArrival(panCamera(old,{x:old.x-dx*95/k,y:old.y+dy*95/k,z:old.z}));
 function step(t){
  const u=clamp((t-start)/310,0,1),move=(1-(1-u)**3)*95/k;
  cam=panCamera(old,{x:old.x-dx*move,y:old.y+dy*move,z:old.z});
  if(u<1)anim=nextPaint(step);else {quick=false;anim=0}
  invalidate();
 }
 anim=nextPaint(step);
}
function endGesture(e){
 if(!pointers.has(e.pointerId))return;
 pointers.delete(e.pointerId);
 if(pointers.size){startGesture(true);return}
 const {moved,second}=anchor;
 clearTimeout(holdTimer);holdTimer=0;
 anchor=null;panActive=false;invalidate();
 if(e.type==='pointercancel'){cancelTap();return}
 if(moved){coast();return}
 const x=e.clientX,y=e.clientY;
 if(e.pointerType!=='mouse'){
  const now=performance.now();lastTouch=now;
  if(second){
   zoomTo(1,x,y);
  }else{
   touchTime=now;touchXY=[x,y];tapTimeout=setTimeout(()=>{cancelTap();mapClick(x,y,true)},tapWindow);
  }
 }else if(measure)mapClick(x,y);
 else{cancelTap();tapTimeout=setTimeout(()=>mapClick(x,y),155)}
}
ink.addEventListener('pointerup',endGesture);
ink.addEventListener('pointercancel',endGesture);
ink.addEventListener('pointerleave',()=>{pointerXY=null;$('tip').hidden=true;hoverKey=null});
ink.addEventListener('dblclick',e=>{
 e.preventDefault();
 if(e.sourceCapabilities?.firesTouchEvents||performance.now()-lastTouch<560)return;
 cancelTap();
 if((e.pointerType||'mouse')==='mouse'&&!measure)zoomTo(e.shiftKey?-1:1,e.clientX,e.clientY);
});
ink.addEventListener('wheel',e=>{
 e.preventDefault();cancelTap();
 const mult=e.deltaMode===1?18:e.deltaMode===2?240:1;
 const delta=clamp(-e.deltaY*mult*(e.ctrlKey?.015:.0029),-1.3,1.3);
 if(delta)zoomTo(delta,e.clientX,e.clientY);
},{passive:false});
window.addEventListener('resize',()=>{cancelTap();stopMotion();resize();markHeight()});
const panelResize=new ResizeObserver(markHeight);
panelResize.observe(travel);panelResize.observe(drawer);
document.addEventListener('visibilitychange',()=>{
 if(document.hidden){
  cancelTap();if(playing){pause();renderCard()}
  hideBackdrop();
 }else resumeBackdrop();
});
window.addEventListener('pagehide',()=>{for(const [key,controller] of running)if(key.startsWith('net:'))controller.abort()});
bookmarks=loadBookmarks();
resize();
if(!openReaderLink()&&!restore(JSON.parse($('state').textContent)))region('mexico',true);
$('reader-start')?.handoff(openReaderLink); // @site
// A local link can open a scene without changing the progress saved in the file.
window.addEventListener('hashchange',()=>{
 if(earth)leaveEarth();
 if(quiet)readingMode(false);
 if(!location.hash&&restore(JSON.parse($('state').textContent)))return;
 openReaderLink(location.hash||'#area=mexico');
});
if(webEdition&&location.protocol==='file:'){
 panel('share');toast('下载完整离线版，或用浏览器打开在线地图。',6500);
}
markHeight();invalidate();
$('site-usage')?.observeMap?.(()=>(earth?earth.ready:lastData)&&readyMap()&&!failures.size,()=>({route:rid,step:leg,spot:selected,chapter:pane==='search'&&chapterNumber(input.value)>0&&chapterNumber(input.value)<=D.version})); // @site
// Playwright can register a read-only observer before page load. No viewer API is installed by default.
if(typeof window.__atlasProbe==='function'){
 function tileStorage(){
  let parked=0,bytes=0;
  for(const {img} of cache.values())if(img){
   if(img.packed){parked++;bytes+=img.packed.byteLength}
   else bytes+=img.width*img.height*4;
  }
  const archived=recentViews.filter(a=>a.packed);
  const canvasBytes=c=>c?c.width*c.height*4:0;
  const hot=recentViews.filter(a=>a.pan);
  return {parked,bytes,cooling:!!parkTimer,views:recentViews.length,archived:archived.length,
   hot:hot.length,hotBytes:hot.reduce((n,a)=>n+canvasBytes(a.pan.canvas),0),
   packing:!!(packing||squeezeTimer),limits:{...capacity},slowMotion,
   historyBytes:archived.reduce((n,a)=>n+a.packed.byteLength,0),
   worldBytes:canvasBytes(worldSheet?.image),earthBytes:canvasBytes(planetBase?.tex)};
 }
 window.__atlasProbe((samples=[],storage=false)=>({
  earth:earth&&{mode:earth.mode,lon:earth.lon,mag:earth.mag,point:earth.point,detail:earth.crop?.z,sites:earth.sites,offset:earth.offset,km:earth.circles?earth.km:null,ready:earth.ready,xy:samples.map(pt=>globeXY(earthScene(),pt))},
  readings:earth?[]:samples.map(point=>readingAt(point,screenCamera())),
  districts:labels.filter(t=>t.territory).map(t=>[t.territory,t.a,t.b]),inspected:inspected?.id,
  ming:mingActive,view:{...cam},width:W,height:H,frame:safeFrame(),ready:readyMap(),states:cardState(),modern:modern(),playing,measure,pane,soundings,depthPoint,
  labels:labels.map(t=>[t.id??-1,t.str,t.a,t.b,t.rect,!!t.extra]),stations:stations.map(t=>({...t})),
  pixels:totalPixels,storage:storage?tileStorage():undefined,points:totalPoints,decoded:cache.size,failures:[...failures],
  progress:{pending:running.size,queued:queue.length},
  terrainWorkers:surfacePool.length,workersOK,surfaceBuilds,
  lod:[...new Set(lastData?.terrain?.map(a=>a[0].d)||[])],net:lastData?.online?.length||0,
  centerSource:sourceAt(cam.x,latOf(cam.y)),tiles:lastData?.terrain.length||0,
  guidance:rid<0?[]:legsFor(routes[rid],false).map(s=>s.length),
  selection:P[selected]?.t,route:routes[rid]?.title,leg,chosen:selected>=0?xy(screenCamera(),P[selected].co):null
 }));
}
