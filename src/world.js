// World overview uses the atlas's own ocean, relief, river and shore data.
// Keep the detailed view and all route / reader state behind the dialog.
const globe=$('earth'),planet=$('planet'),earthCtx=planet.getContext('2d',{alpha:false});
const earthModels={equal:earthProjection(true),mercator:earthProjection(false)};
const earthCentres={america:-90,pacific:-175,asia:75};
let earth=null,planetBase=null;
function earthScene(w=W,h=H,r=ratio){
 const proj=earthModels[earth.mode];
 const portrait=w<760&&h>440,tiny=h<=440;
 const head=tiny?52:portrait?Math.min(185,h*.18+48):h<=620?101:139;
 const foot=tiny?68:portrait?Math.min(h*.32,240):earth.circles&&h>550?181:88;
 const mapH=Math.max(80,h-head-foot);
 const scale=earth.mag*Math.min((w-(portrait?14:tiny?70:46))/(2*proj.half),mapH/(2*proj.top));
 const margin=Math.max(0,proj.top*scale-mapH*.5);
 const cx=w/2,cy=(h+head-foot)/2+clamp(earth.offset*scale,-margin,margin);
 return {w,h,r,cx,cy,scale,proj,lon:earth.lon,margin,top:head,foot};
}
// At close scales request just the visible rectangle in the original
// projected tiles. The two outer parallels bound the longitude span of
// every scanline between them. Include a little extra room for dragging.
function earthDetail(v){
 const p=v.proj;
 const rowAt=y=>p.inverse(clamp((v.cy-y)/v.scale,-p.top,p.top));
 const a=rowAt(-v.h*.15),b=rowAt(v.h*1.15);
 const span=Math.min(360,(v.w*1.32)/(v.scale*rad*Math.min(a.k,b.k)));
 const n=merc(a.lat),s=merc(b.lat),height=n-s;
 const logical=v.scale*rad*(p.equal?1.07:1);
 const pixels=Math.min(logical*v.r,4080/Math.max(span,height),
  Math.sqrt((compact()?3400000:6000000)/(span*height)));
 if(earth.mag<=1.02||pixels<=earth.texture.width/360*1.18)return null;
 const k=Math.min(logical,pixels);
 return screenCamera({x:v.lon,y:(n+s)/2,z:Math.log2(k*360/256)},span*k,height*k,pixels/k);
}
function sameEarthCrop(a,b){
 return a&&b&&Math.abs(wrap(a.x-b.x))<1e-7&&Math.abs(a.y-b.y)<1e-7&&
  a.w===b.w&&a.h===b.h&&a.z===b.z&&a.r===b.r;
}
function freeEarthCrop(){
 if(earth.crop)earth.crop.image.width=earth.crop.image.height=1;
 earth.crop=null;
}
function earthSurface(detail){
 const size=earth.texture.width;
 const base=detail||screenCamera({x:0,y:0,z:3},2048,2048,size/2048);
 const saved={...L},temp=probeLandmark,modernNames=D.modern;
 try{
  Object.assign(L,layerDefaults,{base:saved.base==='plain'?'plain':'terrain',
   streams:saved.streams,waters:saved.waters,modern:saved.modern,bathymetry:saved.bathymetry});
  probeLandmark=null;
  const job=wantMap(base);
  const settled=!queue.length&&!incoming.size&&![...running.keys()].some(k=>needed.has(k));
  if(!detail){
   if(!earth.image||settled||(!job.coastPending&&!earth.coast)){
    renderMap(earth.texture.getContext('2d',{alpha:false}),base,job);
    earth.coast=!job.coastPending;earth.image=true;
   }
   earth.baseReady=settled;
  }else if(settled){
   freeEarthCrop();
   const image=document.createElement('canvas');
   sizeCanvas(image,base.w,base.h,base.r);
   renderMap(image.getContext('2d',{alpha:false}),base,job);
   earth.crop={...base,image};
  }
  return settled;
 }finally{
  Object.assign(L,saved);probeLandmark=temp;D.modern=modernNames;
 }
}
function rowLat(v,y){
 return v.proj.inverse(clamp((v.cy-y)/v.scale,-v.proj.top,v.proj.top)).lat;
}
function earthRows(c,v){
 const tex=earth.texture,N=tex.width,p=v.proj,r=v.r;
 const seam=N*mod(v.lon/360,1),crop=earth.crop;
 const view=v.crop||earthDetail(v);
 const delta=crop?wrap(crop.x-v.lon):0;
 // Reuse the padded sharp render while a nearby replacement is loading.
 const detail=sameEarthCrop(crop,view)||view&&crop&&
  Math.abs(delta)*2+(view.e-view.l)/1.32<crop.e-crop.l&&
  merc(rowLat(v,0))<=crop.n+1e-8&&merc(rowLat(v,v.h))>=crop.s-1e-8&&
  (!delta||Math.abs(delta)*2+crop.e-crop.l<=360);
 const span=detail?(crop.e-crop.l)/360:1;
 c.setTransform(1,0,0,1,0,0);
 c.fillStyle='#f3f7fb';c.fillRect(0,0,v.w*r,v.h*r);
 c.imageSmoothingEnabled=true;c.imageSmoothingQuality='low';
 // Both endpoints of a one-pixel strip use the inverse projection. Reuse
 // the previous southern edge so the input has neither gaps nor overlaps.
 const start=Math.max(0,Math.floor((v.cy-p.top*v.scale)*r));
 const last=Math.min(Math.round(v.h*r),Math.ceil((v.cy+p.top*v.scale)*r));
 const rowAt=y=>p.inverse(clamp((v.cy-y/r)/v.scale,-p.top,p.top));
 const src=detail?row=>crop.image.height*clamp((crop.n-merc(row.lat))/(crop.n-crop.s),0,1):
                  row=>N*clamp(.5-merc(row.lat)/360,0,1);
 let prev=rowAt(start),sy=src(prev);
 for(let y=start;y<last;y++){
  const row=rowAt(y+1),bottom=src(row);
  const radius=Math.PI*v.scale*r*(prev.k+row.k)*.5*span;
  const centre=v.cx*r+(detail?delta*rad*v.scale*r*(prev.k+row.k)*.5:0);
  const left=Math.round(centre-radius),right=Math.round(centre+radius);
  const split=right-Math.round(seam/N*(right-left)),sh=bottom-sy;
  if(detail&&sh>0)c.drawImage(crop.image,0,sy,crop.image.width,sh,left,y,right-left,1);
  else if(sh>0){
   if(split>left)c.drawImage(tex,seam,sy,N-seam,sh,left,y,split-left,1);
   if(right>split)c.drawImage(tex,0,sy,seam,sh,split,y,right-split,1);
  }
  prev=row;sy=bottom;
 }
 resetTransform(c,v);
}
function globeGrid(c,v){
 const p=v.proj;
 c.beginPath();c.lineJoin=c.lineCap='round';
 for(const sign of [1,-1]){
  for(let j=0;j<=172;j++){
   const {y,k}=p.forward(sign*p.maxLat*(1-j/86));
   c.lineTo(v.cx+sign*Math.PI*k*v.scale,v.cy-y*v.scale);
  }
 }
 c.closePath();c.clip();
 c.strokeStyle='#4a789c6e';c.lineWidth=1.45;c.stroke();
 const step=earth.mag<2?30:earth.mag<4?15:10;
 c.beginPath();
 for(let lon=-180;lon<180;lon+=step){
  for(let j=0;j<=100;j++){
   const pt=globeXY(v,[lon,p.maxLat*(1-j/50)]);
   if(j)c.lineTo(...pt);else c.moveTo(...pt);
  }
 }
 for(let lat=-90+step;lat<90;lat+=step){
  if(!lat)continue;
  const {y,k}=p.forward(lat),span=Math.PI*k*v.scale;
  c.moveTo(v.cx-span,v.cy-y*v.scale);c.lineTo(v.cx+span,v.cy-y*v.scale);
 }
 c.lineWidth=.75;c.strokeStyle='#25588c32';c.stroke();
 c.beginPath();c.moveTo(0,v.cy);c.lineTo(v.w,v.cy);
 c.strokeStyle='#2c5c8b6c';c.lineWidth=1;c.setLineDash([4,4]);c.stroke();c.setLineDash([]);
}
// Split at the moving antimeridian, never draw a chord across the map.
function projectedTrack(c,v,coords){
 let prev;
 for(const co of coords){
  const x=wrap(co[0]-v.lon),[a,b]=globeXY(v,co);
  if(prev==null)c.moveTo(a,b);
  else if(Math.abs(x-prev.x)>180){
   const sign=prev.x>0?1:-1;
   const t=(sign*180-prev.x)/(x+sign*360-prev.x);
   const f=v.proj.forward(lerp(prev.lat,co[1],t));
   const dx=sign*Math.PI*f.k*v.scale,cy=v.cy-f.y*v.scale;
   c.lineTo(v.cx+dx,cy);c.moveTo(v.cx-dx,cy);c.lineTo(a,b);
  }else c.lineTo(a,b);
  prev={x,lat:co[1]};
 }
}
function earthItinerary(c,v){
 if(rid<0||!ensureTracks())return;
 c.beginPath();
 for(const path of legsFor(routes[rid],L.spur))projectedTrack(c,v,path);
 c.strokeStyle='#ffffffde';c.lineWidth=5.5;c.stroke();
 c.strokeStyle='#1662e2';c.lineWidth=3;c.stroke();
 for(const n of new Set(routes[rid].pts))circ(c,...globeXY(v,P[n].co),2.4,'#1a60d9','#fff',1.15);
}
const earthPlaces=P.filter(p=>p.seat||['k','d','p','c','f'].includes(p.kind)&&p.z<=7.2)
 .sort((a,b)=>(!!b.seat-!!a.seat)||((b.kind==='k')-(a.kind==='k'))||a.z-b.z);
const earthText=[
 ['格陵兰岛',-42,72],['北美洲',-104,47],['南美洲',-59,-16],['非洲',19,6],['亚洲',89,46],['欧洲',21,52],['大洋洲',134,-25],['南极洲',27,-77],
 ['太平洋',-151,-8,1],['印度洋',78,-27,1],['大西洋',-23,26,1],['北冰洋',61,80,1],
 ['亚马孙河',-62,-3,2],['安第斯山脉',-70,-28,2],['撒哈拉沙漠',7,21,2],['喜马拉雅山脉',87,29,2],['西伯利亚',119,62,2],
 ['日本列岛',140,36,2],['马达加斯加',47,-20,2],['北太平洋',169,28,2],['加勒比海',-74,15,2],
 ['阿留申群岛',-176,51.7,2],['墨西哥高原',-102,22,2],['青藏高原',88,34,2],
 ['白令海峡',-168,66,2],['南太平洋',-148,-40,2],['南大西洋',-15,-32,2]
];
function earthSymbols(c,v){
 const used=[],width=v.scale*v.proj.half*2;
 if(c===earthCtx&&earth.mag>1){
  for(const node of globe.querySelectorAll('.earthBar,#earthControl,#earthBarBelow,#earthUrl,footer')){
   const b=node.getBoundingClientRect();
   if(b.width&&b.height)used.push([b.left-2,b.top-2,b.right+2,b.bottom+2]);
  }
 }
 // A caption for one capital must leave room for the next capital's dot.
 const z=Math.log2(width/256)+1.06;
 const places=earth.mag>=1.45&&L.names?earthPlaces.filter(p=>
  p.index!==selected&&(p.z<=z||(p.seat||p.kind==='k')&&z>=4.15)&&
  (!p.modern||modern())&&(!p.ancient||ancient())):[];
 const anchors=places.filter(p=>p.seat||p.kind==='k').map(p=>box(...globeXY(v,p.co),9,9));
 const label=(title,x,y,size,color,weight='600')=>{
  c.font=weight+' '+size+'px '+fontFamily;
  const edge=v.proj.top*v.scale-size*.65-1;
  y=clamp(y,v.cy-edge,v.cy+edge);
  const len=c.measureText(title).width,rect=box(x,y,len+8,size+6);
  if(!inside([0,0,v.w,v.h],x,y)||rect[0]<2||rect[2]>v.w-2||rect[1]<2||rect[3]>v.h-3||
     !globePoint(v,rect[0],y)||!globePoint(v,rect[2],y)||
     used.some(b=>overlaps(rect,b))||anchors.some(b=>overlaps(rect,b)))return;
  used.push(rect);c.textAlign='center';c.textBaseline='middle';
  c.lineWidth=3;c.strokeStyle='#ffffffea';c.strokeText(title,x,y);
  c.fillStyle=color;c.fillText(title,x,y);return rect;
 };
 if(earth.circles){
  for(const shape of earth.rings){
   // Shift the ring as a whole for the clipped copies on either edge.
   for(const turn of [-360,0,360]){
    const origin=wrap(-42-v.lon)+turn;
    if(Math.abs(origin)>218)continue;
    c.beginPath();
    for(const [lon,lat] of shape){
     const f=v.proj.forward(lat);
     c.lineTo(v.cx+(origin+lon+42)*rad*v.scale*f.k,v.cy-v.scale*f.y);
    }
    c.closePath();c.fillStyle='#f7954796';c.fill();
    c.strokeStyle='#ffffffec';c.lineWidth=4;c.stroke();
    c.strokeStyle='#b2471e';c.lineWidth=2;c.stroke();
   }
  }
  for(const [lat,name,dx] of [[72,'格陵兰岛',-1],[0,'赤道',1]]){
   const [x,y]=globeXY(v,[-42,lat]),ring=earth.rings[lat?0:1];
   const radius=Math.max(...ring.map(pt=>Math.abs(globeXY(v,pt)[0]-x)));
   label(name,x+dx*(radius+name.length*6+8),y,12,'#983a14');
  }
 }
 if(earth.point)used.push(box(...globeXY(v,earth.point),20,20));
 for(const [text,lon,lat,t] of earthText){
  if((text==='北冰洋'&&v.proj.equal)||(t===2&&width<1270)||(earth.circles&&text==='格陵兰岛'))continue;
  const [x,y]=globeXY(v,[lon,lat]);
  const size=t===2||text==='格陵兰岛'||text==='南极洲'?clamp(width/85,11,14):clamp(width/75,11,19);
  label(text,x,y,size,t===1?'#145a86':t===2?'#395b64':'#244a59',t?'500':'600');
 }
 if(c===earthCtx)earth.sites=[];
 if(places.length){
  for(const p of places){
   const [x,y]=globeXY(v,p.co);
   if(!inView(v,x,y,-9)||used.some(b=>inside(b,x,y,4)))continue;
   const capital=!!p.seat||p.kind==='k';
   const name=mapPlaceTitle(p),size=capital?14:12.5;
   const color=capital?'#922f25':'#233d59';
   const offset=name.length*size/2+10;
   const rect=label(name,x,y-15,size,color)||label(name,x,y+15,size,color)||
    (capital&&(label(name,x+offset,y,size,color)||label(name,x-offset,y,size,color)));
   if(!rect)continue;
   circ(c,x,y,capital?4.4:2.9,capital?'#c33728':'#426586','#fff',1.5);
   used.push(box(x,y,10,10));
   if(c===earthCtx)earth.sites.push({index:p.index,x,y,rect});
  }
 }
 const focus=earth.point||(selected>=0&&P[selected].co);
 if(focus){
  const [x,y]=globeXY(v,focus);
  circ(c,x,y,6.2,earth.point?'#d34727':'#1967d7','white',2.5);
  if(!earth.point&&selected>=0)label(P[selected].t,x,y-18,13,'#164490');
 }
}
function paintPlanet(c,v){
 earthRows(c,v);c.save();globeGrid(c,v);earthItinerary(c,v);earthSymbols(c,v);c.restore();
}
function paintEarth(flags){
 const v=earthScene(),detail=earthDetail(v);
 const coast=earth.coast,image=earth.image,previous=earth.ready;
 if(!earth.baseReady)earthSurface(null);
 let ready=earth.baseReady;
 if(ready&&detail&&!sameEarthCrop(earth.crop,detail)){
  ready=!earth.wait&&!touchesEarth.size&&earthSurface(detail);
 }else if(!detail)freeEarthCrop();
 earth.ready=!!ready;
 if(!(flags&2)&&image&&coast===earth.coast&&!ready&&!previous)return;
 $('earthStatus').textContent=ready?(failures.size?'部分数据暂不可用':'拖动旋转 · 点选查看详图'):
   (earth.baseReady?'正在细化当前区域…':'正在加载全图…');
 globe.querySelector('[data-earth=png]').disabled=!ready;
 paintPlanet(earthCtx,v);$('start-page')?.remove();
}
function earthAfterMove(){
 clearTimeout(earth.wait);
 earth.wait=setTimeout(()=>{earth.wait=0;invalidate(3)},115);
}

function earthStatus(){
 const mode=earth.mode==='equal',compare=earth.circles;
 globe.classList.toggle('showEqual',mode);
 for(const el of globe.querySelectorAll('[aria-pressed]')){
  const key=el.dataset.earth;
  el.setAttribute('aria-pressed',key==='circles'?compare:key===earth.mode);
 }
 $('earthTitle').textContent=(mode?'等积世界地图':'墨卡托世界地图');
 $('earthHint').textContent=mode?'各地面积可直接比较，形状和距离会变化。':'纬度越高，图上的面积放大越多。';
 $('earthPoint').hidden=!earth.point;
 if(earth.point)$('earthPoint').firstElementChild.textContent=coords(earth.point,2);
 $('sameRadius').hidden=!compare||!!earth.point;
 $('radiusNote').textContent=mode?'两圈的实际半径相同。等积图上面积相同，形状会有差异。':'两个圆的实际半径相同。北纬 72° 处，图上长度约放大到赤道的 3.2 倍。';
 $('earthKm').value=earth.km;
 $('earthUrl').hidden=true;
 earthZoomState();
}
function earthZoomState(){
 globe.classList.toggle('magnified',earth.mag>1.02);
 globe.classList.toggle('targeting',!!earth.point||earth.circles);
 globe.querySelector('[data-earth=minus]').disabled=earth.mag<=1;
 globe.querySelector('[data-earth=plus]').disabled=earth.mag>=8;
 invalidate(2);
}
function earthCircles(){
 earth.rings=[groundCircle(-42,72,earth.km),groundCircle(-42,0,earth.km)];
}
function showEarth(q=new URLSearchParams()){
 if(earth||saving)return;
 stopMotion();cancelTap();
 if(playing){pause();renderCard()}
 if(['regions','layers','search'].includes(pane)){clearSearch();closePanel()}
 const resume=readyMap()&&buffer?.complete&&!buffer.active&&regularRelief()?{buffer,needed}:null;
 if(resume){clearTimeout(warmTimer);clearTimeout(parkTimer);parkTimer=0;clearTimeout(previewTimer)}
 else dropBackdrop();
 const size=compact()?1536:2048;
 const key=[size,L.base==='plain',L.streams,L.waters,L.modern,L.bathymetry,modern(),overlayComparison()].join('/');
 const saved=planetBase&&planetBase.key===key&&usableCanvas(planetBase.tex);
 if(planetBase&&!saved)planetBase.tex.width=1;
 const tex=saved?planetBase.tex:document.createElement('canvas');
 planetBase=null;
 if(!saved)tex.width=tex.height=size;
 const pt=q.get('point')?.split(',').map(Number);
 const km=+q.get('radius');
 const mark=Number.isFinite(+q.get('meridian'))&&q.has('meridian')?wrap(+q.get('meridian')):8;
 earth={mode:q.get('earth')==='mercator'?'mercator':'equal',
  lon:mark,mag:clamp(+q.get('magnify')||1,1,8),offset:clamp(+q.get('north')||0,-Math.PI,Math.PI),
  point:pt?.length===2&&Math.abs(pt[0])<=180&&Math.abs(pt[1])<=latOf(180)?pt:null,
  circles:[100,200,500,1000].includes(km),km:[100,200,500,1000].includes(km)?km:500,
  texture:tex,key,resume,baseReady:!!saved,coast:!!saved,image:!!saved,ready:false,returnTo:document.activeElement};
 if(earth.circles)earthCircles();
 globe.showModal();planet.focus({preventScroll:true});
 sizeCanvas(planet,W,H,ratio);
 earthStatus();invalidate();
}
function leaveEarth(){
 if(!earth)return;
 const previous=earth.returnTo;
 touchesEarth.clear();earthMove=null;
 clearTimeout(earth.wait);freeEarthCrop();
 globe.close();planet.width=planet.height=1;
 if(earth.baseReady&&!failures.size)planetBase={tex:earth.texture,key:earth.key};
 else earth.texture.width=1;
 const resume=earth.resume;
 earth=null;
 if(resume&&buffer===resume.buffer&&buffer.width===W&&buffer.height===H&&buffer.r===ratio&&
    buffer.key===backdropKey()&&sameView(buffer,cam)){
  needed=resume.needed;
  queue=[];atlas.classList.remove('loading');
  buffer.version=version;trimViews();
 }
 invalidate();
 if(previous?.isConnected&&previous.offsetWidth)previous.focus({preventScroll:true});
 else ink.focus({preventScroll:true});
}
function earthJump(){
 if(!earth.point)return;
 const [x,lat]=earth.point;
 // A point picked from either mode opens at 1 km per CSS pixel at the
 // centre. Close to the coverage limit zoom in enough to keep it visible.
 const y=merc(lat),span=180-Math.abs(y);
 const k=Math.max(111.19508*Math.cos(lat*rad),H/Math.max(.01,2*span));
 leaveEarth();clearSearch();closePanel();finishMeasure(false);endDepth(false);
 trailViews.length=0;selected=-1;minimized=rid>=0;renderCard();
 fly({x,y,z:Math.log2(k*360/256)});
}
function earthURL(){
 const q=new URLSearchParams(readerLink().split('#')[1]);
 q.set('earth',earth.mode);q.set('meridian',fix(earth.lon,4));
 if(earth.mag>1)q.set('magnify',fix(earth.mag,4));
 if(earth.offset)q.set('north',fix(earth.offset,6));
 if(earth.circles)q.set('radius',earth.km);
 if(earth.point)q.set('point',earth.point.map(x=>fix(x,5)).join(','));
 return readerURL+'#'+q.toString().replaceAll('%2C',',');
}
async function shareEarth(){
 const url=earthURL();
 try{
  await navigator.clipboard.writeText(url);
  if(earth)$('earthStatus').textContent='已复制全图链接';
 }catch{
  if(!earth)return;
  const field=$('earthUrl');
  field.value=url;field.hidden=false;field.focus();field.select();
  $('earthStatus').textContent='请复制上方链接';
 }
}
function earthPNG(){
 if(!earth.ready)return;
 const photo=document.createElement('canvas');
 const zoomed=earth.mag>1;
 const scale=zoomed?Math.min(3200/W,3200/H):2;
 const w=zoomed?Math.round(W*scale):3200,h=zoomed?Math.round(H*scale):earth.mode==='equal'?1750:2920;
 const footer=pngCredits(w,h);
 photo.width=w;photo.height=h+footer.height;
 const ctx=photo.getContext('2d',{alpha:false});
 const v=zoomed?{...earthScene(),r:scale,crop:earth.crop}:earthScene(w/2,h/2,2);
 // The exported scene contains no floating controls.
 if(earth.circles&&!zoomed)v.cy+=19;
 paintPlanet(ctx,v);
 if(zoomed){ctx.fillStyle='#ffffffeb';ctx.fillRect(0,0,W,59)}
 ctx.fillStyle='#1f4560';ctx.font='600 '+(zoomed?17:23)+'px '+fontFamily;ctx.textAlign='center';
 ctx.fillText($('earthTitle').textContent,v.w/2,zoomed?24:48);
 ctx.font='16px '+fontFamily;
 ctx.fillText(earth.circles?'格陵兰岛与赤道 · 半径均为 '+earth.km+' 公里':$('earthHint').textContent,v.w/2,zoomed?45:80,v.w*.95);
 printCredits(ctx,v,footer);
 const title=$('earthTitle').textContent;
 photo.toBlob(b=>{
  if(b)sendFile(b,title+'.png');
  if(earth)$('earthStatus').textContent=b?'全图 PNG 已导出':'无法生成图片';
  photo.width=photo.height=1;
 });
}
function resetEarth(lon=8){
 earth.lon=lon;earth.mag=1;earth.offset=0;earth.point=null;earthStatus();
}
function earthZoom(factor,x,y){
 const v=earthScene(),pt=globePoint(v,x??v.cx,y??v.cy);
 earth.mag=clamp(earth.mag*factor,1,8);
 if(pt)earthAnchor(pt,x??v.cx,y??v.cy);
 if(earth.mag===1)earth.offset=0;
 earthZoomState();
}
function earthAnchor(pt,x,y){
 const v=earthScene(),row=v.proj.forward(pt[1]);
 earth.offset=clamp((y-(H+v.top-v.foot)*.5)/v.scale+row.y,-v.margin/v.scale,v.margin/v.scale);
 earth.lon=wrap(pt[0]-(x-v.cx)/(row.k*v.scale*rad));
}
globe.addEventListener('cancel',e=>{e.preventDefault();leaveEarth()});
globe.addEventListener('click',e=>{
 e.stopPropagation();
 const action=e.target.closest('button')?.dataset.earth;
 if(!action||!earth)return;
 if(action in earthCentres){earth.circles=false;resetEarth(earthCentres[action]);return}
 switch(action){
  case 'back':leaveEarth();break;
  case 'equal':case 'mercator':{
   const v=earthScene(),centre=globePoint(v,v.cx,(H+v.top-v.foot)*.5);
   earth.mode=action;
   if(centre)earthAnchor(centre,v.cx,(H+v.top-v.foot)*.5);
   earthStatus();break;
  }
  case 'plus':earthZoom(1.45,W/2,H/2);break;
  case 'minus':earthZoom(1/1.45,W/2,H/2);break;
  case 'home':resetEarth(earth.circles?-42:8);break;
  case 'greenland':case 'equator':
   earth.point=[-42,action==='greenland'?72:0];earthJump();break;
  case 'clear':earth.point=null;earthStatus();break;
  case 'circles':
   earth.circles=!earth.circles;
   if(earth.circles){earthCircles();resetEarth(-42)}else earthStatus();
   break;
  case 'share':shareEarth();break;
  case 'png':earthPNG();break;
  case 'enter':earthJump();break;
  case 'about':leaveEarth();panel('about');break;
 }
});
$('earthKm').onchange=e=>{
 earth.km=+e.target.value;earthCircles();invalidate(2);
};
globe.addEventListener('keydown',e=>{
 e.stopPropagation();
 if(e.target.closest('input,select')||e.metaKey||e.ctrlKey||e.altKey)return;
 const k=e.key;
 if(!['+','=','-','_','ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home'].includes(k))return;
 e.preventDefault();
 if(k==='Home')resetEarth();
 else if(k==='+'||k==='=')earthZoom(1.4,W/2,H/2);
 else if(k==='-'||k==='_')earthZoom(1/1.4,W/2,H/2);
 else{
  const v=earthScene();earthAfterMove();
  earth.lon=wrap(earth.lon+(k==='ArrowLeft'?-30:k==='ArrowRight'?30:0)/earth.mag);
  earth.offset=clamp(earth.offset+(k==='ArrowUp'?.3:k==='ArrowDown'?-.3:0)/earth.mag,-v.margin/v.scale,v.margin/v.scale);
  invalidate(2);
 }
});
const touchesEarth=new Map();
let earthMove=null;
function earthTouch(){
 const [a,b=a]=touchesEarth.values();
 return {x:(a[0]+b[0])*.5,y:(a[1]+b[1])*.5,dist:Math.max(8,Math.hypot(a[0]-b[0],a[1]-b[1]))};
}
function startEarthDrag(moved){
 const p=earthTouch(),v=earthScene();
 const pt=globePoint(v,p.x,p.y);
 earthMove={...p,v,pt,offset:earth.offset,mag:earth.mag,moved};
}
planet.onpointerdown=e=>{
 if(e.button!==0)return;
 planet.setPointerCapture(e.pointerId);
 touchesEarth.set(e.pointerId,[e.clientX,e.clientY]);startEarthDrag(touchesEarth.size>1);
};
planet.onpointermove=e=>{
 if(!earth||!touchesEarth.has(e.pointerId))return;
 touchesEarth.set(e.pointerId,[e.clientX,e.clientY]);
 const m=earthMove,{x,y,dist}=earthTouch();
 if(!m.moved&&Math.hypot(x-m.x,y-m.y)<4)return;
 m.moved=true;
 earth.mag=clamp(m.mag*dist/m.dist,1,8);
 if(m.pt)earthAnchor(m.pt,x,y);
 else{
  const v=earthScene();
  earth.lon=wrap(m.v.lon-(x-m.x)/v.scale/rad);
  earth.offset=clamp(m.offset+(y-m.y)/v.scale,-v.margin/v.scale,v.margin/v.scale);
 }
 earthZoomState();
};
planet.onpointerup=planet.onpointercancel=e=>{
 if(!touchesEarth.delete(e.pointerId))return;
 if(touchesEarth.size){startEarthDrag(true);return}
 if(!earthMove.moved&&e.type==='pointerup'){
  const x=e.clientX,y=e.clientY;
  const site=earth.sites?.find(o=>inside(o.rect,x,y,2)||Math.hypot(o.x-x,o.y-y)<7);
  if(site){leaveEarth();showSpot(site.index);return}
  earth.point=globePoint(earthScene(),x,y);earthStatus();
 }
 earthMove=null;invalidate();
};
planet.ondblclick=e=>{earth.point=null;earthStatus();earthZoom(e.shiftKey?.5:2,e.clientX,e.clientY)};
planet.addEventListener('wheel',e=>{
 e.preventDefault();earthAfterMove();earthZoom(2**clamp(-e.deltaY*(e.deltaMode===1?.05:e.ctrlKey?.012:.0029),-1,1),e.clientX,e.clientY);
},{passive:false});
