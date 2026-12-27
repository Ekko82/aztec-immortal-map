// Only the current tab holds the trail. Following a link to a nearby place
// must not advance a route or switch a reader's layer preferences.
const trailViews=[],recent=[];
let quiet=false;
function rememberPlace(id){
 if(selected!==id){
  trailViews.push({cam:{...cam},selected,rid,leg,minimized,overview});
  if(trailViews.length>32)trailViews.shift();
 }
 const i=recent.indexOf(id);if(i>=0)recent.splice(i,1);
 recent.unshift(id);recent.length=Math.min(6,recent.length);
}
function previousPlace(){
 const v=trailViews.pop();if(!v||v.rid!==rid||v.leg!==leg)return;
 pause();clearSearch();finishMeasure(false);
 selected=v.selected;minimized=v.minimized;overview=v.overview;
 closePanel();fly(v.cam);invalidate(2);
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
   ico('back',prev.selected<0?'返回上个视野':'返回'+esc(P[prev.selected].t),'data-do="previousPlace"'):'';
 const [kind,glyph,tone]=kindInfo[p.kind];
 const controls=withRoute?'':(rid<0?ico('up','收起地点','data-do="min"'):'')+ico('close','关闭地点卡片','data-do="unselect"');
 return '<div class="spotHead">'+back+'<span class="dotIcon '+tone+'" title="'+kind+'">'+icon(glyph)+'</span>'+
    '<h1>'+esc(p.t)+'</h1>'+controls+'</div>';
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
  pause();input.blur();endDepth(false);finishMeasure(false);closePanel();$('tip').hidden=true;toast('');
 }
 atlas.classList.toggle('quiet',on);
 $('quiet').setAttribute('aria-pressed',String(on));$('leaveQuiet').hidden=!on;
 markHeight();invalidate(2);ink.focus({preventScroll:true});
}
$('quiet').onclick=()=>readingMode(true);
$('leaveQuiet').onclick=()=>readingMode(false);
