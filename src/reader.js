// Only the current tab holds the trail. Following a link to a nearby place
// must not advance a route or switch a reader's layer preferences.
const trailViews=[],recent=[];
let quiet=false;
// Bookmark IDs refer only to records in this edition. Chapter results,
// a specific scene and individual visits to the same port stay distinct.
const bookmarkKey='aztec-reader-bookmarks-v1';
let bookmarks=[],sessionOnly=false;
function chapterMark(f){
 const scene=f.compare?.startsWith('scene')?+f.compare.slice(5):1;
 return 'm-'+f.readingChapter+'-'+(f.part+1)+'-'+scene;
}
function knownBookmark(key){
 if(typeof key!=='string'||key.length>128)return false;
 if(key.startsWith('term-')){
  const [term,part]=key.split(':');
  const t=gazetteer.get(term);
  return gazetteer.has(key)||key===term+':'+part&&!!(t?.legs?.some(s=>s.key===part)||t?.views?.some(s=>s[0]===part));
 }
 if(key.startsWith('l-'))return landmarks.has(key.slice(2));
 if(key.startsWith('w-'))return landmarks.has(key.slice(2))&&!!D.downstream[key.slice(2)];
 if(!/^(?:[pc]-\d+|[rm]-\d+-\d+-\d+)$/.test(key))return false;
 const [type,a,b,c]=key.split('-');
 if(type==='p')return !!P[a];
 if(type==='c')return +a>0&&+a<=D.version&&String(+a)===a;
 if(type==='r')return routes[a]?.pts[b]===+c&&!!P[c];
 if(+a<1||+a>D.version||String(+a)!==a||!['0','1','2'].includes(b)||String(+c)!==c||+c<1)return false;
 if(+b)return !!D.reading.parts[a]?.[+b-1]&&c==='1';
 return (chapterFrames.has(+a)||chapterSites.has(+a))&&+c<=(D.reading.scenes[a]?.length||1);
}
function loadBookmarks(){
 try{
  const list=JSON.parse(localStorage.getItem(bookmarkKey));
  if(Array.isArray(list))return [...new Set(list.map(k=>{
   if(knownBookmark(k)||typeof k!=='string'||!/^r-(?:3|[78]|1[78])-\d+-\d+$/.test(k))return k;
   const [,r,i,id]=k.split('-');
   return 'r-'+r+'-'+currentStop(+r,+i,2)+'-'+id;
  }).filter(knownBookmark))];
 }catch{}
 return [];
}
function storeBookmarks(list){
 bookmarks=list;
 try{localStorage.setItem(bookmarkKey,JSON.stringify(bookmarks));sessionOnly=false}
 catch{sessionOnly=true}
}
function bookmarkButton(key){
 const on=bookmarks.includes(key),what={p:'地点',c:'章节',r:'站次',t:'地名',m:'章节地图',l:'地貌',w:'河段'}[key[0]];
 return ico('bookmark',(on?'移除':'添加')+what+'书签','data-bookmark="'+key+'" aria-pressed="'+on+'"');
}
function bookmarksLink(){
 return row('data-open="bookmarks"','bookmark','我的书签',bookmarks.length?
  bookmarks.length+' 条 · 继续上次的章节、地点或站次':'收藏场景、地点或行程，导入已有书签','ocean');
}
function toggleBookmark(key){
 if(!knownBookmark(key))return;
 const on=bookmarks.includes(key);
 const list=(sessionOnly?bookmarks:loadBookmarks()).filter(k=>k!==key);
 if(!on)list.unshift(key);
 storeBookmarks(list);
 if(pane==='bookmarks')panel('bookmarks',true);
 else for(const b of all('[data-bookmark="'+key+'"]',atlas))b.outerHTML=bookmarkButton(key);
 toast((on?'已移除书签':'已加入「我的书签」')+(sessionOnly?' · 仅本次打开有效':''),2200,true);
}
function exportBookmarks(){
 if(!bookmarks.length)return;
 const content=JSON.stringify({format:'aztec-map-bookmarks',version:1,chapterLimit:D.version,bookmarks});
 sendFile(new Blob([content],{type:'application/json'}),'阿兹特克的永生者-书签-'+bookmarks.length+'条.json');
}
async function importBookmarks(el){
 const file=el.files?.[0];if(!file)return;
 el.value='';
 const report=el.parentNode.querySelector('output');
 const say=s=>{report.hidden=false;report.textContent=s};
 if(file.size>512*1024){say('请选用本地图导出的书签文件，最大 512 KB。');return}
 try{
  const data=JSON.parse((await file.text()).replace(/^\uFEFF/,''));
  if(!el.isConnected)return;
  if(data?.format!=='aztec-map-bookmarks'||data.version!==1||!Array.isArray(data.bookmarks)||
   data.bookmarks.length>10000)throw Error();
  // Only verified short keys enter storage. No URLs or user-supplied
  // captions are ever opened or inserted as markup from a backup.
  const valid=data.bookmarks.filter(knownBookmark);
  const skipped=data.bookmarks.length-valid.length;
  if(!valid.length){say('文件中没有本版可用的书签。原书签已保留。');return}
  const old=sessionOnly?bookmarks:loadBookmarks(),seen=new Set(old);
  const added=[...new Set(valid.filter(k=>!seen.has(k)))];
  const note='新增 '+added.length+' 条 · 重复 '+(valid.length-added.length)+' 条'+(skipped?' · 无法识别 '+skipped+' 条':'');
  if(!added.length){say(note);return}
  storeBookmarks([...added,...old]);
  panel('bookmarks');
  const status=drawer.querySelector('.bookmarkActions output');
  status.hidden=false;status.textContent=note+(sessionOnly?' · 仅本次打开有效':'');
 }catch{say('无法读取。请选择从「我的书签」导出的 JSON 文件。')}
}
function bookmarkRow(key){
 const [type,id,j,p]=key.split('-');
 if(type==='c')return row('data-chapter="'+id+'"','book','第 '+id+' 章','本章线索与行程','violet');
 if(type==='p')return spotRow(P[id]);
 if(type==='term'){
  const [name,part]=key.split(':'),term=gazetteer.get(name);
  const city=term.views?.find(s=>s[0]===part);
  if(city)return row(figureLink(term,part),'map',city[1],term.name+' · '+city[3].length+' 处','teal');
  const section=term.legs?.find(s=>s.key===part);
  return section?row(figureLink(term,part),'map',section.keys.split(' ')[0],term.name+' · '+section.points.length+' 处','teal'):termRow(term);
 }
 if(type==='l')return landmarkRow(landmarks.get(key.slice(2)));
 if(type==='w'){
  const f=landmarks.get(key.slice(2));
  return row('data-landmark="'+f.id+'" data-trace="1"','waves',f.name+'的下游',f.en,'ocean');
 }
 if(type==='m'){
  const name='chapter-'+id+(+j?'-'+j:''),scene=+p>1?'scene'+p:'base';
  const label=+j?D.reading.parts[id][j-1][0]:D.reading.scenes[id]?.[p-1]?.[0];
  return row(figureLink({id:name},scene),'map','第 '+id+' 章'+(label?' · '+label:''),
   +j?(j==='1'?'前篇':'后篇')+' · 章节地图':label?'第 '+p+' 个场景 · 章节地图':'章节地图','teal');
 }
 const r=routes[id],episode=r.episodes[j];
 return row('data-visit="'+id+','+j+'"','route',visitName(r,+j)+' · 第 '+(+j+1)+' 站',
   [r.title,visitTitle(r,+j),episode[0]?'第 '+episode[0]+' 章':visitSource(r,+j)].filter(Boolean).join(' · '),'ocean');
}
function bookmarkList(){
 if(!sessionOnly)bookmarks=loadBookmarks();
 const entries=bookmarks.map(key=>'<div>'+bookmarkRow(key)+bookmarkButton(key)+'</div>').join('');
 return head('我的书签',sessionOnly?'浏览器未允许保存，仅本次打开有效':bookmarks.length+' 条 · 仅保存在此浏览器')+
  '<div class="bookmarkActions"><div class="line">'+
  action('importMarks','upload','导入书签','soft grow')+action('exportMarks','download','导出书签','soft grow',entries?'':'disabled')+
  '</div><input type="file" id="importMarks" accept=".json,application/json" hidden>'+
  '<small>换设备时用 JSON 文件迁移。导入会合并去重，保留已有书签。</small><output role="status" hidden></output></div>'+
  (entries?'<div class="list bookmarks">'+entries+'</div>':
  '<div class="inset stack bookmarkIntro"><h2>给读到的地方加书签</h2><p>点名称旁的书签，记住这一幕或这次停靠。同一座港口的去程和返航可以分别收藏。</p>'+
  '<div class="wrap">'+chip('查找章节','data-open="chapters"')+chip('浏览路线','data-open="routes"')+'</div></div>');
}
function placeView(){
 const v=screenCamera(),pinned=selected>=0&&inView(v,...xy(v,P[selected].co));
 // Keep a short-lived card trail. Only the camera and public selection
 // are shared, never this history or the route to a bookmark.
 const source=figure||inspected||landmark;
 const chapter=pane==='search'?chapterNumber(input.value):-1;
 return {cam:{...cam},selected,rid,leg,placeOnly,minimized,overview,pinned,w:W,h:H,
  ...(mingActive?{ming:mingActive,title:ming.lines[mingActive][0],scroll:drawer.scrollTop}:source?{figure,inspected,inspectedAt,landmark,landmarkOrigin,trace:!!reach,
    title:source.title||source.name,scroll:drawer.scrollTop}:
    chapter>0&&chapter<=D.version?{chapter,title:'第 '+chapter+' 章',scroll:drawer.scrollTop}:
    pane==='search'?{list:pane,query:input.value,limit:searchLimit,title:'搜索结果',scroll:drawer.scrollTop}:
    pane==='records'||pane==='catalog'||(pane==='bookmarks'&&!atVisit())?{list:pane,kind:kindFilter,title:pane==='catalog'?'地点索引':pane==='records'?'历史地理':'我的书签',scroll:drawer.scrollTop}:{})};
}
function rememberPlace(id){
 if(selected!==id||atVisit()||mingActive||figure||inspected||landmark||['search','catalog','bookmarks','records'].includes(pane)){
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
 if(v.ming||v.figure||v.inspected||v.landmark||v.chapter||v.list){
  stopMotion();cam=limit(v.cam);
  if(v.ming)inspectMing(v.ming,!resized,true);
  else if(v.list){
   if(v.list==='search'){
    input.value=v.query;$('erase').hidden=!v.query;searchLimit=v.limit;
   }else if(v.list==='catalog')kindFilter=v.kind;
   panel(v.list);
  }else if(v.chapter)openChapter(v.chapter);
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
   list.map(([q,km])=>'<button data-spot="'+q.index+'" title="'+esc(storyTitle(q))+'"><b>'+esc(storyTitle(q))+'</b><small>'+unit(km)+'</small></button>').join('')+
   '</div></section>';
}
function placeHeader(p,withRoute){
 const prev=trailViews.at(-1);
 const back=!withRoute&&prev&&prev.rid===rid&&prev.leg===leg?
   ico('back',prev.title?'返回'+esc(prev.title):prev.selected<0?'返回上个视野':'返回'+esc(P[prev.selected].t),'data-do="previousPlace"'):'';
 const [kind,glyph,tone]=placeKind(p);
 const title=p.storySpelling&&p.periodLabel&&!modern()
  ?esc(p.periodLabel)+'<span class="storyName">（'+esc(p.t)+'）</span>':esc(storyTitle(p));
 const controls=withRoute?'':(rid<0?ico('up','收起地点','data-do="min"'):'')+ico('close','关闭地点卡片','data-do="unselect"');
 return '<div class="spotHead">'+back+'<span class="dotIcon '+tone+'" title="'+kind+'">'+icon(glyph)+'</span>'+
    '<h1>'+title+'</h1>'+bookmarkButton(withRoute?'r-'+rid+'-'+leg+'-'+p.index:'p-'+p.index)+controls+'</div>';
}
function briefPlace(p){
 return '<div class="routeMin">'+action('expand',placeKind(p)[1],esc(storyTitle(p)),'grow blue')+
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
