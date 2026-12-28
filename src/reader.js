// Only the current tab holds the trail. Following a link to a nearby place
// must not advance a route or switch a reader's layer preferences.
const trailViews=[],recent=[];
let quiet=false;
// A saved station identifies a visit as well as a place. These keys are
// local to this browser and are never included in a shared map or link.
const bookmarkKey='aztec-reader-bookmarks-v1';
function knownBookmark(key){
 if(typeof key==='string'&&key.startsWith('term-'))return D.gazetteer.some(t=>t.id===key);
 if(typeof key!=='string'||!/^([pc]-\d+|r-\d+-\d+-\d+)$/.test(key))return false;
 const [type,a,b,c]=key.split('-');
 return type==='p'?!!P[a]:type==='c'?+a>0&&+a<=D.version:routes[a]?.pts[b]===+c&&!!P[c];
}
function loadBookmarks(){
 try{
  const list=JSON.parse(localStorage.getItem(bookmarkKey));
  if(Array.isArray(list))return [...new Set(list.map(k=>{
   if(knownBookmark(k)||typeof k!=='string'||!/^r-(?:[78]|1[78])-\d+-\d+$/.test(k))return k;
   const [,r,i,id]=k.split('-');
   return 'r-'+r+'-'+currentStop(+r,+i,2)+'-'+id;
  }).filter(knownBookmark))];
 }catch{}
 return [];
}
let bookmarks=loadBookmarks(),sessionOnly=false;
function bookmarkButton(key){
 const on=bookmarks.includes(key),what={p:'地点',c:'章节',r:'站次',t:'地名'}[key[0]];
 return ico('bookmark',(on?'移除':'添加')+what+'书签','data-bookmark="'+key+'" aria-pressed="'+on+'"');
}
function bookmarksLink(){
 return row('data-open="bookmarks"','bookmark','我的书签',bookmarks.length?
  bookmarks.length+' 条 · 继续上次的章节、地点或站次':'收藏章节、地点或某一次到访','ocean');
}
function toggleBookmark(key){
 if(!knownBookmark(key))return;
 const on=bookmarks.includes(key);
 if(!sessionOnly)bookmarks=loadBookmarks();
 bookmarks=bookmarks.filter(k=>k!==key);
 if(!on)bookmarks.unshift(key);
 try{localStorage.setItem(bookmarkKey,JSON.stringify(bookmarks));sessionOnly=false}
 catch{sessionOnly=true}
 if(pane==='bookmarks')panel('bookmarks',true);
 else for(const b of all('[data-bookmark="'+key+'"]',atlas))b.outerHTML=bookmarkButton(key);
 toast((on?'已移除书签':'已加入「我的书签」')+(sessionOnly?' · 仅本次打开有效':''));
}
function bookmarkList(){
 const entries=bookmarks.map(key=>{
  const [type,id,j,p]=key.split('-');
  let item;
  if(type==='c')item=row('data-chapter="'+id+'"','book','第 '+id+' 章','查看本章的地点与行程','violet');
  else if(type==='p')item=spotRow(P[id]);
  else if(type==='term')item=termRow(gazetteer.get(key));
  else{
   const r=routes[id],episode=r.episodes[j];
   item=row('data-visit="'+id+','+j+'"','route',P[p].t+' · 第 '+(+j+1)+' 站',
    r.title+' · '+visitTitle(r,+j)+' · 第 '+episode[0]+' 章','ocean');
  }
  return '<div>'+item+bookmarkButton(key)+'</div>';
 }).join('');
 return head('我的书签',sessionOnly?'浏览器未允许保存，仅本次打开有效':'保存在此浏览器，不随地图分享')+
  (entries?'<div class="list bookmarks">'+entries+'</div>':
  '<div class="inset stack"><h2>给读到的地方加书签</h2><p>点章节、地点或站点名称旁的书签图标。来回两次造访同一座港口，也可以分别收藏。</p>'+
  '<div class="wrap">'+chip('查找章节','data-open="chapters"')+chip('浏览路线','data-open="routes"')+'</div></div>');
}
function placeView(){
 const v=screenCamera(),pinned=selected>=0&&inView(v,...xy(v,P[selected].co));
 // Keep a short-lived card trail. Only the camera and public selection
 // are shared, never this history or the route to a bookmark.
 const source=figure||inspected||landmark;
 const chapter=pane==='search'?chapterNumber(input.value):-1;
 return {cam:{...cam},selected,rid,leg,placeOnly,minimized,overview,pinned,w:W,h:H,
  ...(source?{figure,inspected,inspectedAt,landmark,landmarkOrigin,trace:!!reach,
    title:source.title||source.name,scroll:drawer.scrollTop}:
    chapter>0&&chapter<=D.version?{chapter,title:'第 '+chapter+' 章',scroll:drawer.scrollTop}:{})};
}
function rememberPlace(id){
 if(selected!==id||atVisit()||figure||inspected||landmark||pane==='search'&&chapterNumber(input.value)>0){
  trailViews.push(placeView());
  if(trailViews.length>32)trailViews.shift();
 }
 const i=recent.indexOf(id);if(i>=0)recent.splice(i,1);
 recent.unshift(id);recent.length=Math.min(6,recent.length);
}
function previousPlace(v=trailViews.pop()){
 if(!v||v.rid!==rid||v.leg!==leg)return;
 pause();clearSearch();finishMeasure(false);
 selected=v.selected;placeOnly=v.placeOnly;minimized=v.minimized;overview=v.overview;
 const resized=W!==v.w||H!==v.h;
 if(v.figure||v.inspected||v.landmark||v.chapter){
  stopMotion();cam=limit(v.cam);
  if(v.chapter)openChapter(v.chapter);
  else if(v.figure){
   const f=v.figure;
   showFigure(f.id,true,true,f.compare,f.road);
   if(resized){
    if(f.road!=null)fitLine(D.countyRoads[f.road].path,true);
    else locateFigure(true);
   }
  }else if(v.inspected)inspectField(v.inspected.id,v.inspectedAt,!resized,true);
  else{
   landmarkOrigin=v.landmarkOrigin;
   inspectLandmark(v.landmark.id,!resized,true,v.trace);
  }
  drawer.scrollTop=v.scroll;invalidate();return;
 }
 closePanel();
 if(v.pinned&&resized){
  stopMotion();cam=limit(v.cam);revealSelection();invalidate();
 }else{fly(v.cam);invalidate(2)}
}
function nearbyPlaces(id){
 const p=P[id], list=P.filter(other=>other.index!==id&&(!other.modern||modern())&&
  (!(other.ancient||other.index>=171&&other.index<=175)||ancient()))
  .map(q=>[q,distance(p.co,q.co)]).filter(([,km])=>km>.025&&km<=260)
  .sort((a,b)=>a[1]-b[1]).slice(0,3);
 if(!list.length)return '';
 const unit=km=>km<1?'不足 1 公里':'约 '+Math.round(km)+' 公里';
 return '<section class="nearby"><h3>'+icon('nearby')+'周边地点 <small>图钉间直线距离</small></h3><div>'+
   list.map(([q,km])=>'<button data-spot="'+q.index+'" title="'+esc(q.t)+'"><b>'+esc(q.t)+'</b><small>'+unit(km)+'</small></button>').join('')+
   '</div></section>';
}
function placeHeader(p,withRoute){
 const prev=trailViews.at(-1);
 const back=!withRoute&&prev&&prev.rid===rid&&prev.leg===leg?
   ico('back',prev.title?'返回'+esc(prev.title):prev.selected<0?'返回上个视野':'返回'+esc(P[prev.selected].t),'data-do="previousPlace"'):'';
 const [kind,glyph,tone]=kindInfo[p.kind];
 const controls=withRoute?'':(rid<0?ico('up','收起地点','data-do="min"'):'')+ico('close','关闭地点卡片','data-do="unselect"');
 return '<div class="spotHead">'+back+'<span class="dotIcon '+tone+'" title="'+kind+'">'+icon(glyph)+'</span>'+
    '<h1>'+esc(p.t)+'</h1>'+bookmarkButton(withRoute?'r-'+rid+'-'+leg+'-'+p.index:'p-'+p.index)+controls+'</div>';
}
function briefPlace(p){
 return '<div class="routeMin">'+action('expand',kindInfo[p.kind][1],esc(p.t),'grow blue')+
  ico('down','展开地点','data-do="expand"')+ico('close','关闭地点卡片','data-do="unselect"')+'</div>';
}
function setCompact(value){
 if(value)pause();
 minimized=value;renderCard();invalidate(2);
 if(!value&&selected>=0){
  const [x,y]=xy(screenCamera(),P[selected].co),f=safeFrame();
  if(x<f.left||x>f.left+f.w||y<f.top||y>f.top+f.h)focus(selected);
 }
}
function grip(){
 return '<button class="grip" title="'+(minimized?'展开':'收起')+'" aria-label="'+(minimized?'展开':'收起')+
  '信息卡" data-do="toggleCard"></button>';
}
let gripY=null;
travel.addEventListener('pointerdown',e=>{
 if(!e.target.closest('.grip'))return;
 gripY=e.clientY;e.target.setPointerCapture(e.pointerId);
});
// Keep the sheet gesture local: a browser fling can otherwise consume the
// next tap on an unrelated button immediately after releasing the grip.
travel.addEventListener('touchmove',e=>{
 if(gripY!==null&&e.cancelable)e.preventDefault();
},{passive:false});
travel.addEventListener('pointerup',e=>{
 if(gripY===null)return;
 const dy=e.clientY-gripY;gripY=null;
 if(Math.abs(dy)>=14)setCompact(dy>0);
});
travel.addEventListener('pointercancel',()=>gripY=null);
function readingMode(on){
 if(on===quiet)return;
 quiet=on;
 if(on){
  pause();input.blur();endDepth(false);finishMeasure(false);
  // The sheet can be hidden without dropping its roads, temporary modern
  // mask or selected political comparison. The CSS handles visibility.
  if(!['figure','landmark','district'].includes(pane))closePanel();
  $('tip').hidden=true;toast('');
 }
 atlas.classList.toggle('quiet',on);
 $('quiet').setAttribute('aria-pressed',String(on));$('leaveQuiet').hidden=!on;
 markHeight();invalidate(2);ink.focus({preventScroll:true});
}
$('quiet').onclick=()=>readingMode(true);
$('leaveQuiet').onclick=()=>readingMode(false);
