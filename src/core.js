// Common geometry. World X is longitude in degrees. World Y is north-positive Mercator.
const $=id=>document.getElementById(id), all=(selector,root=document)=>Array.from(root.querySelectorAll(selector));
const D=JSON.parse(new TextDecoder().decode(expand('data'))), P=D.P, routes=D.routes;
restoreDirectory(D); // @site
{
 const journeys=JSON.parse($('shell').content.querySelector('#journeys').textContent);
 routes.forEach((r,i)=>{r.episodes=journeys[i][1].map(([,...e])=>e)});
}
// The build stores the two largest numeric indexes by column. Restore
// the original units once so all renderers use the same geographic bounds.
function indexRows(columns,scales){
 const sums=columns.map(()=>0);
 return columns[0].map((_,i)=>columns.map((col,j)=>
  scales[j]?(sums[j]+=col[i])/scales[j]:col[i]));
}
D.mentions=Object.fromEntries(D.mentions.map((ns,i)=>[i<P.length?i:D.gazetteer[i-P.length].id,ns]).filter(pair=>pair[1]));
D.mesh=indexRows(D.mesh,[200,200,200]);
D.riverExtents=Object.fromEntries(indexRows(D.riverExtents,[1,1,1,1e4,1e4,1e4,1e4])
 .map(([x,y,zoom,...bounds])=>[x+'_'+y+'_'+zoom,bounds]));
function routeLine(delta,scale=1e5){
 const line=[];let x=0,y=0;
 for(let i=0;i<delta.length;i+=2)line.push([(x+=delta[i])/scale,(y+=delta[i+1])/scale]);
 return line;
}
for(const aux of D.guides.aux)aux.p=aux.p.map(p=>routeLine(p));
D.guides.roads=D.guides.roads.map(p=>routeLine(p));
for(const r of D.countyRoads)r.path=routeLine(r.path);
const openingGuide=$('start-page')?.outerHTML||'';
document.body.append($('shell').content.cloneNode(true));
const atlas=$('atlas'), map=$('map'), ink=$('ink'), drawer=$('drawer'), travel=$('travel'), input=$('search');
const bg=map.getContext('2d',{alpha:false}), fg=ink.getContext('2d');
function projectionMath(){
 const clamp=(t,lo,hi)=>Math.max(lo,Math.min(hi,t)), lerp=(a,b,t)=>a+(b-a)*t;
 const mod=(n,d)=>((n%d)+d)%d, rad=Math.PI/180;
 const merc=lat=>Math.asinh(Math.tan(clamp(lat,-85.05112878,85.05112878)*rad))/rad;
 const latOf=y=>Math.atan(Math.sinh(y*rad))/rad;
 return {clamp,lerp,mod,rad,merc,latOf};
}
const {clamp,lerp,mod,rad,merc,latOf}=projectionMath();
const wrap=x=>mod(x+180,360)-180, near=(x,ref)=>x+360*Math.round((ref-x)/360);
const unit=z=>256*2**z/360;
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
// During a streamed HTML response WebKit can defer animation frames.
// A negative handle identifies the temporary timer for cancellation.
const nextPaint=fn=>incoming.size?-setTimeout(()=>fn(performance.now()),16):requestAnimationFrame(fn);
const fix=(n,d=2)=>Number(n.toFixed(d)), tick=()=>new Promise(ok=>nextPaint(ok));
const compact=()=>W<760, sheet=()=>compact()&&H>440;
let W=0,H=0,ratio=1,frameID=0,dirty=0,anim=0,panActive=false,quick=false,toastTimer=0;
// Layout can change at a different width than the tile cache. In particular,
// turning a phone sideways must not suddenly give it desktop-sized queues.
const MiB=1048576;
const limitedMemory=navigator.deviceMemory>0&&navigator.deviceMemory<=2;
let smallScreen=true,capacity,slowMotion=false,frameLoad=0;
function sizeCache(){
 const touch=matchMedia('(pointer:coarse)').matches;
 const short=Math.min(W,H),memory=navigator.deviceMemory;
 smallScreen=limitedMemory||(touch?short<600:compact());
 capacity=limitedMemory?
  {tiles:34,hot:16,frames:12,count:2,stops:10,disk:48}:
  smallScreen?
  {tiles:48,hot:28,frames:24,count:3,stops:16,disk:96}:
  touch&&short<=1024||memory<=4?
  {tiles:72,hot:48,frames:36,count:4,stops:20,disk:96}:
  {tiles:112,hot:80,frames:64,count:5,stops:32,disk:128};
}
// Observe only work we actually do during gestures. Keep retained views
// intact on a busy device, but defer speculative work until it recovers.
function motionCost(ms){
 frameLoad=clamp(frameLoad+(ms>24?3:ms<14?-1:0),0,18);
 if(frameLoad>=15)slowMotion=true;
 else if(frameLoad<=3)slowMotion=false;
}
let cam={x:-100.41,y:merc(19.75),z:8};
const linkZoom=cam.z;
let placeOnly=false;
const atVisit=()=>!placeOnly&&rid>=0&&leg>=0&&routes[rid].pts[leg]===selected;
let pane='', selected=-1, rid=-1, leg=-1, minimized=false, playing=false, overview=false, measure=false, taps=[];
let hits=[], labels=[], stations=[], lastPos=null, pointerXY=null, hoverKey=null;
const layerDefaults={base:'terrain',modern:false,ancient:true,contours:false,roads:false,county:false,grades:false,
 dikes:true,steady:false,streams:true,runoff:false,waters:true,bathymetry:true,more:false,names:true,region:true,spur:false,kingdom:false,alliance:false,maya:false,tlax:false,liao:false,
 clans:false,polities:false,peoples:false,landmarks:true,breach:false,canal:true,ming:false};
const L={...layerDefaults};
let landmark=null,probeLandmark=null;
const modern=()=>L.modern||L.base==='satellite'||!!landmark?.modern||!!probeLandmark?.modern;
const ancient=()=>L.ancient&&!modern()&&L.waters;
const reduce=matchMedia('(prefers-reduced-motion: reduce)');
const areas={
 kingdom:['湖中王国',-101.44,19.56,9.07,'钦聪灿、河口县与西征战场'],
 capital:['湖中都城',-99.105,19.427,11.38,'1519 年谷地、岛城与堤道'],
 delta:['河口县',-101.111,20.005,10.22,'奎采奥湖、河口要塞与船坞'],
 patzcuaro:['钦聪灿',-101.647,19.614,11.42,'帕茨夸罗湖与普雷佩查王都'],
 valley:['墨西哥谷地',-99.05,19.49,10.09,'南北五湖与入湖水系 · 箭头表示来水方向'],
 dike:[D.dikes[3][0],-99.111,19.417,12.1,'显示 1519 年古湖与南北接岸的防洪堤示意'],
 chapala:['查帕拉湖',-103.117,20.213,10,'湖区与西部高地'],
 mexico:['中部全览',-100.32,19.64,7.91,'两座都城、勒曼河与高原'],
 maya:['玛雅地区',-89.804,18.76,6.9,'尤卡坦半岛、佩滕与高地'],
 peten:['佩滕低地',-89.747,17.573,9.02,'卡拉克穆尔、蒂卡尔与伊察湖'],
 east:['东征诸邦',-97.464,19.753,8.12,'特拉斯卡拉与墨西哥湾沿岸'],
 south:['南征战区',-96.921,17.09,8.42,'米斯特克与瓦哈卡'],
 pacific:['跨太平洋',-173.4,46.104,3.58,'从美洲西岸经阿留申群岛到东北亚'],
 seattle:['西雅图大海湾',-123.112,48.19,8.06,'鲸港、胡安·德富卡海峡与普吉特湾'],
 aleut:['阿留申群岛',-178.36,52.122,6.73,'跨越 180° 经线的群岛'],
 west:['美洲西岸',-115.5,34.86,4.67,'从巴尔萨斯河口到鲸港'],
 liao:['辽东与开原',123.782,42.19,7.55,'开原、建州、辽东诸卫'],
 amur:['奴儿干与黑龙江',134.029,49.62,5.58,'朝贡路线与松花江'],
 japan:['和国与虾夷地',139.25,40.43,5.64,'京都至北海道的商路'],
 gulf:['墨西哥湾',-88.6,21.8,6.18,'尤卡坦陆架、深海平原与古巴海峡'],
 caribbean:['加勒比海',-73.97,19.922,5.93,'古巴、海地岛与小安的列斯群岛'],
 atlantic:['大西洋',-35.76,16.1,3.36,'伊比利亚、西非与南美'],
 world:['世界全图 · 墨卡托',-70,22,1.65,'与局部地图相同的投影，高纬地区放大'],
 hardy:['温哥华岛北部',-127.37,51.19,8.63,'神贝鱼港、奥威基诺湖与峡湾'],
 glaciers:['阿拉斯加冰川',-145.45,60.711,9.19,'铜河三角洲、神血湾港与冰原'],
 tundra:['北极苔原',-151,69.12,6.32,'阿拉斯加北坡与布鲁克斯山脉'],
 bering:['白令海峡',-172.5,65.87,5.98,'楚科奇半岛与阿拉斯加西部'],
 greenland:['格陵兰冰盖',-47.8,70.26,5.4,'西部海湾、裸岩与内陆冰盖'],
 threePeaks:['天神三峰',-145.706,61.72,6.82,'天神祖峰、天神渔峰与天神猎峰'],
 gulfPeaks:['阿拉斯加湾双峰',-140.67,60.43,9.56,'天神渔峰与天神猎峰'],
 whitePeaks:['半岛三白山',-161.66,55.52,7.87,'沿阿拉斯加半岛西行到乌尼马克岛'],
 yucatan:['尤卡坦诸邦',-88.92,20.55,8.03,'黑狼军团沿西岸、北岸到东岸 · 可开启政区与族群'],
 heartlands:['中美洲族群',-96.74,18.53,6.1,'从米却肯、墨西哥谷地到尤卡坦和危地马拉'],
 greatlakes:['北美五大湖',-84.47,45.39,6.2,'苏必利尔、密歇根、休伦、伊利与安大略湖'],
 mississippi:['密西西比河',-90.37,29.65,6.7,'下游、三角洲与墨西哥湾深海盆'],
 mackinac:['麦基诺海峡',-84.721,45.831,10.54,'密歇根湖与休伦湖之间的水道 · 可点选查询湖深'],
 stMarys:['圣玛丽斯河',-84.202,46.349,10.44,'苏必利尔湖流向休伦湖的水道 · 可查看河中岛群'],
 detroit:['底特律河',-83.086,42.286,10.54,'从圣克莱尔湖流向伊利湖的水道'],
 lawrence:['圣劳伦斯河',-75.085,44.929,9.23,'安大略湖下游 · 此段河线参考现代工程后的水道'],
 earth:['等积世界全图',-15,0,1,'按面积比较格陵兰岛与赤道 · 可切换墨卡托'],
 salinas:['高原内流湖群',-102.34,23.05,9,'瓜基利余部、间歇河沟与季节性水面'],
 huanghuai:['大明黄河与淮河',116.9,35.27,6.72,'张秋决口、会淮入海与南北漕运']
};
// Indicative regions follow the story's principal locations, with no surveyed borders implied.
const zones={
 kingdom:['湖中王国 · 核心区','#bb7831',[[-102.61,19.94],[-101.86,20.28],[-100.75,20.19],[-100.44,19.87],[-100.58,19.25],[-101.45,18.61],[-102.21,18.85],[-102.43,19.36]]],
 alliance:['墨西加联盟 · 谷地','#9060b0',[[-99.64,19.35],[-99.39,19.95],[-98.79,19.998],[-98.51,19.41],[-98.68,18.89],[-99.39,18.85]]],
 tlax:['特拉斯卡拉四邦','#cc5948',[[-98.47,19.33],[-98.34,19.56],[-98.036,19.59],[-97.89,19.33],[-98.13,19.151],[-98.35,19.183]]],
 maya:['玛雅文化区','#21936e',D.maya],
 liao:['辽东诸卫 · 核心区','#3d78c3',[[120.27,41.0],[121.14,41.83],[122.77,42.65],[124.20,42.91],[124.66,41.53],[124.29,40.34],[122.04,38.61],[121.19,39.08],[121.79,40.79]]]
};
function screenCamera(c=cam,w=W,h=H,r=ratio){
 const k=unit(c.z), l=c.x-w/(2*k), n=c.y+h/(2*k);
 return {...c,w,h,r,k,l,n,e:l+w/k,s:n-h/k};
}
function xy(v,co){return [(near(co[0],v.x)-v.l)*v.k,(v.n-merc(co[1]))*v.k]}
const inProjection=(v,y)=>Math.abs(v.n-y/v.k)<=180;
function geoAt(v,x,y){return [wrap(v.l+x/v.k),latOf(v.n-y/v.k)]}
function inView(v,x,y,pad=0){return x>=-pad&&x<v.w+pad&&y>=-pad&&y<v.h+pad}
function distance(a,b){
 const h=Math.sin((b[1]-a[1])*rad/2)**2+Math.cos(a[1]*rad)*Math.cos(b[1]*rad)*Math.sin((b[0]-a[0])*rad/2)**2;
 return 12742.0176*Math.asin(Math.sqrt(Math.min(1,h)));
}
function distText(km){return km<1?Math.round(km*1000)+' 米':fix(km,km>100?1:2).toLocaleString('zh-CN')+' 公里'}
function coords(q,d=4){return Math.abs(q[1]).toFixed(d)+'°'+(q[1]>=0?'N':'S')+'  '+Math.abs(q[0]).toFixed(d)+'°'+(q[0]>=0?'E':'W')}
function getScale(v,width){
 const metres=111195.08*Math.cos(latOf(v.y)*rad)/v.k, target=width*metres;
 const ten=10**Math.floor(Math.log10(target));
 const m=ten*(target/ten>=5?5:target/ten>=2?2:1);
 return [m/metres,distText(m/1000)];
}
let dismissOnNavigation=false;
function toast(text,ms=2700,local=false){
 dismissOnNavigation=local;
 $('toast').textContent=text;$('toast').hidden=!text;clearTimeout(toastTimer);
 if(text)toastTimer=setTimeout(()=>$('toast').hidden=true,ms);
}
function sizeCanvas(c,w,h,r){
 const x=Math.round(w*r),y=Math.round(h*r);
 if(c.width!==x)c.width=x;if(c.height!==y)c.height=y;
}
const minimumZoom=()=>Math.max(0,Math.log2(W/256));
function limit(c){
 const z=clamp(c.z,minimumZoom(),15.5);
 const cap=Math.max(0,180-H/(2*unit(z)));
 return {x:wrap(c.x),y:clamp(c.y,-cap,cap),z};
}
// A local option: keep the ground length represented by each centre
// pixel while panning. Dragging at the minimum zoom or into the outer
// edge of the available tile square is subject to the normal view limits.
function panCamera(start,desired){
 const v=limit(desired);
 if(!L.steady)return v;
 const z=v.z+Math.log2(Math.cosh(start.y*rad));
 let y=v.y;
 for(let n=0;n<12;n++){
  const target=z-Math.log2(Math.cosh(y*rad));
  const next=limit({...v,y,z:target});
  if(Math.abs(y-next.y)<1e-6||next.z===minimumZoom())return next;
  // Do not let the viewport run outside the polar coverage as zoom drops.
  y=(y+next.y)*.5;
 }
 return limit({...v,y,z:z-Math.log2(Math.cosh(y*rad))});
}
function resize(){
 // On rotation the reading card moves between the side and bottom. Keep
 // a visible pin clear of the card, without undoing a deliberate pan away.
 const pinned=W&&H&&selected>=0&&!quiet&&!travel.hidden&&inView(screenCamera(),...xy(screenCamera(),P[selected].co));
 W=atlas.clientWidth;H=atlas.clientHeight;sizeCache();
 ratio=clamp(Math.min(window.devicePixelRatio||1,Math.sqrt(8500000/(W*H))),1,D.mesh&&compact()?2:2.5);
 for(const canvas of [map,ink])sizeCanvas(canvas,W,H,ratio);
 if(earth)sizeCanvas(planet,W,H,ratio);
 cam=limit(cam);
 if(pinned)revealSelection();
 if(figure&&pane==='figure'){
  if(figure.road!=null)fitLine(D.countyRoads[figure.road].path,true);
  else locateFigure(true);
 }
 invalidate(3);
}
function revealSelection(co=P[selected].co){
 const [x,y]=xy(screenCamera(),co),f=safeFrame();
 if(x<f.left+12||x>f.left+f.w-12||y<f.top+28||y>f.top+f.h)
  cam=aimed(co[0],merc(co[1]),cam.z,f);
}
function markHeight(){
 const bottomSheet=sheet()&&!drawer.hidden&&['landmark','district','territories','layers','share','huang','pans','figure','ming'].includes(pane);
 atlas.classList.toggle('detail',!travel.hidden);
 atlas.classList.toggle('bottomSheet',bottomSheet);
 atlas.style.setProperty('--cardH',(bottomSheet?drawer:travel).offsetHeight+'px');
}
const shortGuide=()=>pane==='figure'&&sheet()&&H<=710;
function safeFrame(){
 if(quiet)return {left:16,top:16,right:16,bottom:44,w:W-32,h:H-60,cx:W/2,cy:H/2-14};
 const panel=(!travel.hidden?travel:!drawer.hidden?drawer:null);
 const left=panel&&!sheet()?panel.offsetWidth+panel.offsetLeft+18:16;
 const top=H<=440||shortGuide()?70:compact()?116:84;
 const bottom=panel&&sheet()?panel.offsetHeight+(panel===travel?77:40):measure&&!panel?H-$('meter').offsetTop+20:42;
 const right=shortGuide()||pane==='figure'&&sheet()?16:compact()?45:68;
 // The chapter search drawer is anchored at the top on a phone.
 if(panel===drawer&&sheet()&&pane==='search'){
  const edge=drawer.offsetTop+drawer.offsetHeight+8;
  // A full-height results drawer leaves no usable map. Frame its chapter
  // for the viewport revealed on dismissal, not a tiny slit below it.
  const y=H-edge-40<115?top:edge;
  const w=Math.max(75,W-left-right),h=Math.max(65,H-y-40);
  return {left,top:y,right,bottom:40,w,h,cx:left+w/2,cy:y+h/2};
 }
 const w=Math.max(75,W-left-right),h=Math.max(65,H-top-bottom);
 return {left,top,right,bottom,w,h,cx:left+w/2,cy:top+h/2};
}
function aimed(x,y,z,f=safeFrame()){
 const k=unit(z);
 return limit({x:x-(f.cx-W/2)/k,y:y+(f.cy-H/2)/k,z});
}
function stopMotion(){
 if(anim<0)clearTimeout(-anim);else if(anim)cancelAnimationFrame(anim);
 anim=0;quick=false;zoomGoal=null;zoomSaved=false;
}
// A camera flight and a fling both have a known endpoint. Request the
// same small margin as the settled view, not the whole swept rectangle.
function cachedDestination(v){
 const key=backdropKey();
 return atWorld(v)?hasWorld(v,key):!!stopView(v,key);
}
function prepareArrival(goal){
 if(!earth&&!exportLock&&regularRelief()){
  const v=screenCamera(goal);
  if(cachedDestination(v))return;
  wantMap(atWorld(v)?worldRequest(v):screenCamera(goal,W+24,H+24),false,v);
 }
}
function fly(goal,instant=false){
 $('tip').hidden=true;stopMotion();goal=limit(goal);
 if(instant||reduce.matches){cam=goal;invalidate();return}
 const first=cam, x=near(goal.x,first.x), dx=x-first.x,dy=goal.y-first.y;
 const span=Math.hypot(dx,dy), visible=Math.max(W,H)*.86;
 const mid=clamp(Math.log2(360*visible/(256*Math.max(.01,span))),Math.min(first.z,goal.z)-3,Math.min(first.z,goal.z));
 const depth=(first.z+goal.z)/2-mid;
 const ms=clamp(400+Math.abs(goal.z-first.z)*62+depth*68,420,1060), start=performance.now();
 quick=true;
 prepareArrival(goal);
 const step=t=>{
  const u=clamp((t-start)/ms,0,1), e=u*u*(3-2*u);
  const zoom=lerp(first.z,goal.z,e)-Math.max(0,depth-Math.abs(goal.z-first.z)/2)*Math.sin(Math.PI*e);
  // When one endpoint is much closer, do most of the pan at the wider extent.
  const bias=clamp((first.z-goal.z)*.37,-2.5,2.5);
  const pos=e/(e+(1-e)*Math.exp(bias));
  cam=limit({x:first.x+pos*dx,y:first.y+pos*dy,z:zoom});
  if(u<1)anim=nextPaint(step);
  else {cam=goal;anim=0;quick=false}
  invalidate();
 };
 anim=nextPaint(step);
}
let zoomGoal=null,zoomSaved=false,lastZoomFrame=-Infinity;
function zoomTo(delta,x=W/2,y=H/2){
 $('tip').hidden=true;
 const old=cam, v=screenCamera();
 const goal=limit({...cam,z:(zoomGoal??cam.z)+delta}).z;
 if(goal===old.z&&!anim)return;
 if(!inProjection(v,y))y=H/2;
 const ax=v.l+x/v.k, ay=v.n-y/v.k;
 const at=z=>limit({x:ax-(x-W/2)/unit(z),y:ay+(y-H/2)/unit(z),z});
 stopMotion();
 zoomSaved=regularRelief()&&cachedDestination(screenCamera(at(goal)));
 if(reduce.matches){
  // Update the camera instantly but batch the final full-resolution paint
  // of a wheel burst. stopMotion cancels the same timer as for a flight.
  cam=at(goal);zoomGoal=goal;quick=true;invalidate();
  // Start counting after the first padded frame, even on a slow GPU.
  anim=nextPaint(()=>{anim=-setTimeout(()=>{quick=zoomSaved=false;zoomGoal=null;anim=0;invalidate()},105)});
  return;
 }
 zoomGoal=goal;quick=true;
 // Small trackpad steps should not leave a whole-step tail. Keep buttons,
 // double taps and large wheel moves at 190 ms.
 const start=performance.now(), duration=Math.min(190,110+80*Math.abs(delta));
 // A missed frame during a wheel burst can outlast the entire easing.
 // Give queued input one chance to replace that intermediate camera before
 // requesting its tiles. Never defer an already retained destination.
 let heldOnce=false;
 function step(t){
  const u=clamp((t-start)/duration,0,1);
  if(u===1&&!heldOnce&&!zoomSaved&&Math.abs(delta)<1&&t-Math.max(start,lastZoomFrame)>duration*.6){
   heldOnce=true;anim=nextPaint(step);return;
  }
  const z=lerp(old.z,goal,1-(1-u)**3);
  // Long easing tails can schedule many label layouts for a fraction
  // of one pixel. Leave both canvases at the previous camera together.
  // On very high-refresh screens coalesce adjacent ticks, keeping the
  // anchor, label hit targets and final full-resolution frame together.
  if(u<1&&(t-lastZoomFrame<6||Math.abs(z-cam.z)*Math.max(W,H)*ratio<.7)){
   anim=nextPaint(step);return;
  }
  lastZoomFrame=t;cam=at(z);
  // Before the first idle pass in a new region, start the next
  // level during the animation. Don't chase intermediate wheel steps.
  if(u<1&&!zoomSaved&&resting?.fresh&&goal>old.z&&goal-resting.z>.4&&!earth&&regularRelief()){
   resting.fresh=false;
   const end=at(Math.max(goal,resting.z+1.2));
   wantMap(screenCamera(end,W+24,H+24),false,screenCamera(end));
  }
  if(u===1){anim=0;zoomGoal=null;quick=zoomSaved=false}
  else anim=nextPaint(step);
  // We are already in an animation frame. Keep any other queued work,
  // but don't add a second display interval just to show this zoom.
  if(frameID)invalidate();else{dirty|=3;frame()}
 }
 anim=nextPaint(step);
}
function region(key,instant=false){
 if(key==='salinas'){
  L.waters=L.streams=L.landmarks=true;
  fitLine([[-102.99,23.61],[-101.59,22.5]],instant,sheet()?20:52);return;
 }
 const [,lon,lat,z]=areas[key];
 const f=safeFrame();
 let offset=clamp(Math.log2(Math.min(f.w/1090,f.h/630)),-1.52,.55);
 // Keep the two capitals prominent and avoid fetching the entire Pacific
 // coast in the first desktop view. The narrow phone frame still fits both.
 if(key==='mexico'&&W>=920&&H>=580)offset+=clamp((W-920)/500,0,.42);
 if(D.mesh&&key==='mexico'&&sheet())offset=clamp(Math.log2(W/390)-.93,-1.3,-.27);
 if(key==='maya'&&sheet())offset=clamp(Math.log2(W/390)-.46,-.72,.14);
 // Leave room for the Petén rivers east of Tikal and Calakmul in portrait.
 if(key==='peten'&&sheet()){
  const scale=clamp(Math.min(f.w/2.42,f.h/2.2),116,236);
  fly(aimed(lon-.055,merc(lat),Math.log2(scale*360/256),f),instant);return;
 }
 if(key==='threePeaks'){
  // The two coastal peaks are only 42 km apart. Keep their markers
  // distinguishable even when framing Denali in a portrait viewport.
  const portrait=W<760&&H>440, margin=portrait?37:102;
  const k=Math.min((f.w-margin)/10.61,(f.h-110)/5.84,108);
  const frame=portrait?{...f,cx:f.cx-15}:f;
  fly(aimed(lon,merc(lat),Math.log2(Math.max(20.8,k)*360/256),frame),instant);return;
 }
 if(key==='whitePeaks'||key==='gulfPeaks'){
  const extent=key==='whitePeaks'?[5.85,3.75]:[1.18,1.12];
  const k=Math.min(Math.max(140,f.w-64)/extent[0],Math.max(90,f.h-52)/extent[1]);
  fly(aimed(lon,merc(lat),Math.log2(k*360/256),f),instant);return;
 }
 if(key==='huanghuai'){
  const k=Math.min((f.w-10)/7.35,(f.h-34)/7.94);
  fly(aimed(lon,merc(lat),Math.log2(Math.max(22,k)*360/256),{...f,cy:f.cy+12}),instant);return;
 }
 if(key==='valley'){
  const scale=Math.min(f.w/.84,f.h/.845);
  fly(aimed(lon,merc(lat),Math.log2(scale*360/256),f),instant);return;
 }
 if(key==='dike'){
  const path=D.dikes[3][1],n=merc(path[0][1]),s=merc(path.at(-1)[1]);
  const scale=Math.min(f.h*.8/(n-s),f.w*.84/.096);
  fly(aimed(lon,(n+s)/2,Math.log2(scale*360/256),f),instant);return;
 }
 if(key==='world'){fly({x:H>W?-15:lon,y:merc(lat),z:minimumZoom()},instant);return}
 const extent=({yucatan:[4.55,3.22],heartlands:[18.9,10.7],greatlakes:[16.98,11.83],mississippi:[8.2,11.65]})[key];
 if(extent){
  const k=Math.min((f.w-14)/extent[0],(f.h-22)/extent[1]);
  fly(aimed(lon,merc(lat),Math.log2(k*360/256),f),instant);return;
 }
 fly(aimed(lon,merc(lat),z+offset,f),instant);
}
function focus(k,instant=false){
 const p=P[k];
 // On a direct visit use the same frame for both shorelines. A shared
 // close-up carries its own view and bypasses focus().
 if(p.contextSites)return fitLine(p.contextSites.map(i=>P[i].co),instant,compact()?39:52,false,10.4);
 if(p.shoreFrame)return fitLine(p.shoreFrame,instant,compact()?15:38);
 // The same bare #place link has the same frame after another hash.
 // Normal searches can retain a close zoom. An explicit view is handled above.
 // A modern reference for a large region opens wide enough to see the region.
 const z=p.referenceChapter?p.target:Math.max(p.target,Math.min(instant?linkZoom:cam.z,p.target+1.45));
 fly(aimed(p.co[0],merc(p.co[1]),z-(compact()?.32:0)),instant);
}
const resolvePoint=t=>typeof t==='number'?P[t].co:t;
function legsFor(r,extra){
 const segs=D.guides.routes[routes.indexOf(r)].path?.slice()||[];
 if(extra)for(const b of D.guides.aux)if(routes[b.g]===r)segs.push(...b.p);
 return segs;
}
function fitRoute(r,instant=false){
 const guide=D.guides.routes[routes.indexOf(r)];
 const coords=[...(guide.extent||[]),...r.pts.map(resolvePoint)];
 if(L.spur)for(const b of D.guides.aux)if(routes[b.g]===r)coords.push(...b.p.flat());
 fitLine(coords,instant);
}
function fitLine(coords,instant=false,padding,continuous=false,maxZoom=12){
 let ax=coords[0][0],l=ax,e=ax,s=Infinity,n=-Infinity;
 for(const [lon,lat] of coords){
  const x=near(lon,ax),y=merc(lat);
  if(continuous)ax=x;
  l=Math.min(l,x);e=Math.max(e,x);s=Math.min(s,y);n=Math.max(n,y);
 }
 const f=safeFrame(), pad=padding??(compact()?25:50);
 const k=Math.min(Math.max(50,f.w-2*pad)/Math.max(.003,e-l),Math.max(42,f.h-2*pad)/Math.max(.003,n-s));
 fly(aimed((l+e)/2,(s+n)/2,Math.min(maxZoom,Math.log2(k*360/256)),f),instant);
}
function invalidate(bits=3){
 dirty|=bits;
 if(!frameID)frameID=nextPaint(frame);
}
let footTime=0;
function frame(){
 const flags=dirty,v=screenCamera();frameID=dirty=0;
 if(earth){paintEarth(flags);return}
 const started=(panActive||quick)&&performance.now();
 if(flags&1)paintBackground(v,flags);
 // Updating the footer forces layout before route badges are placed.
 // Keep labels at the camera rate. Finish the last frame with exact text.
 const moving=panActive||quick;
 if(!moving||pane==='layers'||pane==='about')updateSources(v);
 if(flags&2){
  if(!moving||performance.now()-footTime>=80){
   footTime=performance.now();updateFoot(v);
  }
  const layout=drawInk(fg,v);
  labels=layout.labels;hits=layout.hits;stations=layout.stations;
  $('start-page')?.remove();
 }
 if(soundings)updateSounding(v);
 if(started)motionCost(performance.now()-started);
}
