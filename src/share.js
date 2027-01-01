const changedScreen=screen=>screen?.length===2&&
 (Math.abs(W-screen[0])>W*.25||Math.abs(H-screen[1])>H*.25);
const storageKey='aztec-reader-'+D.version;
function cardState(){
 const layers={...L};
 if(['satellite','online'].includes(layers.base)){
  if(layers.base==='satellite')layers.modern=true;
  layers.base='terrain';
 }
 const v=screenCamera(),chapter=readingNumber();
 return {version:D.version,routeSchema:4,cam:{...cam},route:rid,leg,selected,minimized,overview,layers,
  ...(chapter?{chapter}:{}),
  ...(placeOnly&&selected>=0?{placeOnly:true}:{}),
  ...(selected>=0&&!inView(v,...xy(v,P[selected].co))?{free:true}:{}),
  ...(mingActive?{ming:mingActive}:{}),
  ...(inspected?{district:inspected.id,at:inspectedAt}:{}),
  ...(figure?{figure:figure.id,compare:figure.compare,road:figure.road}:{}),
  ...(landmark?{landmark:landmark.id,downstream:!!reach}:{}),
  taps:measure?taps:null,viewport:[W,H]};
}
function readLocal(){
 try{
  const current=localStorage.getItem(storageKey);
  if(current)return JSON.parse(current);
  // Stable IDs let readers keep a save across chapter updates. Never
  // overwrite an older edition's own progress when importing it.
  for(let version=D.version-1;version>=1789;version--){
   const legacy=JSON.parse(localStorage.getItem('aztec-reader-'+version)||'null');
   if(legacy?.version===version)return {...legacy,version:D.version,fromEdition:version};
  }
  return null;
 }catch{return null}
}
function restore(s){
 if(!s||s.version!==D.version||!s.cam||![s.cam.x,s.cam.y,s.cam.z].every(Number.isFinite))return false;
 trailViews.length=0;pause();stopMotion();finishMeasure(false);endDepth(false);clearSearch();
 cam=limit(s.cam);
 for(const k of Object.keys(layerDefaults)){
  L[k]=k==='base'?(s.layers?.base==='plain'?'plain':'terrain'):
   typeof s.layers?.[k]==='boolean'?s.layers[k]:layerDefaults[k];
 }
 districtTopic=enabledThemes()[0]||'clans';
 // v2 and v2.1 saved the same voyage under six IDs with a shared station
 // at each boundary. Preserve the actual visit, including return calls.
 if(!s.routeSchema&&Number.isInteger(s.route)&&s.route>=27&&s.route<=32){
  const offset=[0,7,16,22,28,32][s.route-27];
  s={...s,route:eastVoyage,leg:Number.isInteger(s.leg)&&s.leg>=0?s.leg+offset:-1};
 }
 numberMode='auto';
 rid=Number.isInteger(s.route)&&routes[s.route]?s.route:-1;
 if(rid>=0)retryTracks();
 const savedLeg=currentStop(rid,s.leg,s.routeSchema);
 leg=rid>=0&&Number.isInteger(savedLeg)&&routes[rid].pts[savedLeg]!=null?savedLeg:-1;
 selected=Number.isInteger(s.selected)&&P[s.selected]?s.selected:-1;
 placeOnly=!!s.placeOnly&&selected>=0;
 minimized=!!s.minimized;overview=!!s.overview;closePanel();
 if(Array.isArray(s.taps)){
  startMeasure();taps=s.taps.filter(p=>Array.isArray(p)&&p.length===2&&p.every(Number.isFinite)&&Math.abs(p[1])<=85.052&&Math.abs(p[0])<=180);meterInfo();
  if(changedScreen(s.viewport))fitMeasure(true);
 }else if(Number.isInteger(s.chapter)&&s.chapter>0&&s.chapter<=D.version){
  openChapter(s.chapter);
  if(changedScreen(s.viewport)&&rid<0&&selected<0){
   const f=chapterGuide('chapter-'+s.chapter);if(f)fitChapter(f,true);
  }
 }else if(hasMing(s.ming)){
  inspectMing(s.ming,!changedScreen(s.viewport),true);
 }else if(guideFor(s.figure)){
  showFigure(s.figure,true,!changedScreen(s.viewport),s.compare,s.road);
 }else if(landmarks.has(s.landmark)){
  inspectLandmark(s.landmark,!s.viewport||Math.abs(W-s.viewport[0])<=W*.25,true,s.downstream===true);
 }else if(districtById.has(s.district)){
  inspectField(s.district,fieldPoint(s.district,s.at),!s.viewport||Math.abs(W-s.viewport[0])<=W*.25,true);
 }else if(changedScreen(s.viewport)&&!s.free){
  // A different screen may put the active station behind its own card.
  if(selected>=0)revealSelection();
  else if(overview&&rid>=0)fitRoute(routes[rid],true);
 }
 invalidate();return true;
}
function sendFile(blob,name){
 const link=document.createElement('a'),url=URL.createObjectURL(blob);
 link.href=url;link.download=name;link.hidden=true;document.body.append(link);
 link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);
}
function progress(t){
 if($('busy'))$('busy').textContent=t;
}
let saving=false;
async function exportTask(fn){
 if(saving)return;
 saving=true;pause();stopMotion();atlas.inert=true;
 try{
  await fn();
  progress('已生成文件，请查看浏览器下载列表。');toast('已生成文件，可在下载列表中查看');
 }catch(e){
  console.error(e);const msg=webEdition?'生成失败，请检查网络和下载设置后重试。':'生成失败，请检查可用内存和下载设置。';progress(msg);toast(msg);
 }finally{
  exportLock=false;atlas.inert=false;saving=false;invalidate();
 }
}
function downloadHTML(){
 return exportTask(async()=>{
  progress('正在整理随身地图…');await tick();
  const data=JSON.stringify(cardState()).replaceAll('<','\\u003c');
  const parts=['<!doctype html><html lang="zh-CN">',document.head.outerHTML.replace('<meta charset="utf-8">',''),'<body>\n',openingGuide,$('shell').outerHTML,'\n',$('data').outerHTML,
   '\n<script type="application/json" id="state">'+data+'</scr'+'ipt>\n'];
  for(const id of ['atlas-codec','lookups','briefs'])parts.push($(id).outerHTML,'\n'); // @site
  const embedded=all('script[type="text/x-map"][id]');
  if(embedded.length)parts.push(tileGroup(embedded.map(el=>[el.id,bytes(el.id)])));
  const groups=all('script[data-tiles]');
  for(let i=0;i<groups.length;i++){
   parts.push(new Blob([wideText(groups[i].outerHTML+'\n')]));
   if(i%15===0){progress('打包离线图块 '+Math.round((i+1)*100/groups.length)+'%');await tick()}
  }
  await packForTravel(parts);
  parts.push($('logic').outerHTML,'\n</body></html>');
  const name=rid>=0?'-行程'+pad2(rid+1)+(leg>=0?'-第'+(leg+1)+'站':''):selected>=0?'-'+P[selected].t:'-阅读进度';
  const output=[new Uint8Array([255,254]),...parts.map(p=>typeof p==='string'?wideText(p):p)];
  sendFile(new Blob(output,{type:'text/html;charset=utf-16le'}),'阿兹特克的永生者-'+D.version+(D.coreOnly?'-轻量离线':D.mesh?'-矢量':'')+name+'.html');
 });
}
function pngCredits(w,h){
 const columns=w>=h?2:1;
 const fs=clamp(Math.floor(Math.min(w/columns/102,h/(columns===2?80:126))),10,40);
 const online=['online','satellite'].includes(L.base);
 const lines=[
  'IPDP CDMX · Lago de Texcoco 1519、GeoNames、ESA WorldCover 2020/21 改绘 · CC BY 4.0 · creativecommons.org/licenses/by/4.0/ · GLOBathy v1 CC0',
  'NOAA NCEI · ETOPO 2022 · Great Lakes Bathymetry (2026-12-27) · Superior draft · doi.org/10.7289/ + V5B85627, V5G15XS5, V5KS6PHK, V56H4FBH',
  '政区与族群为聚落周边示意，小说参照第 1439–1440 章尤卡坦战局。历史资料见各条目及 '+atlasRepo+'/blob/main/SOURCES.md',
  '海岸与湖泊改绘 · Wessel & Smith, GSHHG 2.3.6 / WDBII (LGPL-3.0-or-later)　其他水系 · Natural Earth · USGS NHD · BC Freshwater Atlas',
  usgsCredit,
  canadaCredit,
  bcCredit+(online?'  ·  在线图层与署名 mapterhorn.com/attribution/':''),
  'Raster Circumpolar Arctic Vegetation Map v1 · Raynolds & Walker (2019) · doi.org/10.17632/c4xj5rv6kv.1 · 改绘，限非商业使用 · CC BY-NC 3.0 · creativecommons.org/licenses/by-nc/3.0/',
  '北美河网改绘 · HydroSHEDS v2.0 RIV · WWF, McGill, DLR, Confluvio · Lehner et al. (2022) · doi.org/10.1029/2022EO220167 · hydrosheds.org · CC BY 4.0',
  '鄱阳湖、洞庭湖与墨西哥内陆 · 水面出现频率（1984–2024） · Global Surface Water v1.5 · Source: EC JRC/Google · Pekel et al. (2016) · doi.org/10.1038/nature20584',
  '亚欧及部分河口改绘 · SWOT River Database (SWORD) v17c · Gearon et al. (2026) · doi.org/10.5281/zenodo.23870877 · Altenau et al. (2021) · CC BY 4.0',
  glcnmoCredit,forestCredit,copCredit(30),copCredit(90)
 ];
 const rows=Math.ceil(lines.length/columns);
 return {fs,lines,rows,columns,height:Math.ceil(fs*(4.04+1.28*rows))};
}
function printCredits(c,v,footer=pngCredits(c.canvas.width,c.canvas.height)){
 const w=c.canvas.width,h=c.canvas.height;
 const {fs,lines,rows,columns,height}=footer;
 c.setTransform(1,0,0,1,0,0);c.globalAlpha=1;c.fillStyle='#fffffff0';c.fillRect(0,h-height,w,height);
 c.textBaseline='middle';c.textAlign='left';c.fillStyle='#19324b';c.font='600 '+fs*1.54+'px '+fontFamily;
 const str=v.proj?'阿兹特克的永生者 · '+(v.proj.equal?'Equal Earth · 等积世界地图':'Web Mercator · 墨卡托世界地图')+(rid<0?'':' · '+routes[rid].title):'阿兹特克的永生者　'+(measureCaption()||figure?.title||routes[rid]?.title||P[selected]?.t||'历史地形图')+'   ·   '+(nearHuang(v)?eraTitles[waterEra()]+' · '+(modern()?'现代河网':'水系示意，今岸线'):(modern()?'现代对照':'阅读地图'))+'   '+D.version;
 c.fillText(str,fs,h-height+fs*1.33,w*.7);
 if(!v.proj){
 const [size,m]=getScale(v,Math.min(110,v.w*.14));
 const x=w-fs*2,y=h-height+fs*1.9;
 c.strokeStyle='#21415e';c.lineWidth=Math.max(2,fs*.1);c.beginPath();c.moveTo(x-size*v.r,y-fs*.56);c.lineTo(x-size*v.r,y);c.lineTo(x,y);c.lineTo(x,y-fs*.56);c.stroke();
 c.font='500 '+fs*1.14+'px '+fontFamily;c.textAlign='right';c.fillText(m,x-fs*.2,y-fs*.8);
 }
 c.textAlign='left';c.font='600 '+fs*1.1+'px '+fontFamily;
 c.fillText('原著 · 挥剑斩云梦　非官方互动地图 · '+atlasRepo+'　仅供阅读，请勿用于导航。',fs,h-height+fs*2.99,w-2*fs);
 c.fillStyle='#385366';c.font=fs+'px '+fontFamily;
 const width=w/columns;
 lines.forEach((t,k)=>c.fillText(t,fs+Math.floor(k/rows)*width,h-height+fs*(4.43+1.28*(k%rows)),width-2*fs));
}
function downloadPNG(longside){
 return exportTask(async()=>{
  if(incoming.size){
   progress('正在收齐首屏地图数据…');
   await new Promise(ok=>document.addEventListener('DOMContentLoaded',ok,{once:true}));
  }
  progress('按输出尺寸读取地形和矢量…');await tick();
  const out=document.createElement('canvas');
  exportLock=true;dropBackdrop();
  try{
   const r=longside/Math.max(W,H),v=screenCamera(cam,W,H,r);
   sizeCanvas(out,W,H,r);
   const ctx=out.getContext('2d',{alpha:false}),footer=pngCredits(out.width,out.height);
   v.footerHeight=footer.height/r+2;
   let job=wantMap(v),started=performance.now();
   while((running.size||queue.length)&&performance.now()-started<36000){
    progress('正在绘制高清地图 · 待读取 '+(running.size+queue.length)+' 个图块');
    await new Promise(ok=>setTimeout(ok,60));
   }
   if(queue.length||running.size||webEdition&&[...failures].some(k=>!k.startsWith('net:')))throw Error('Map data still incomplete');
   job=wantMap(v);lastData=job;
   renderMap(ctx,v,job);drawInk(ctx,v);printCredits(ctx,v,footer);
   progress('正在编码 PNG…');
   const png=await new Promise(ok=>out.toBlob(ok,'image/png'));
   if(!png)throw Error('PNG encoding failed');
   sendFile(png,'阿兹特克的永生者-'+D.version+'-'+longside+'.png');
  }finally{out.width=out.height=1}
 });
}

// Reader links use one-based ordinals. A URL fragment never sends a search
// query, previous history, or local save data to the web host.
const readerURL='https://ekko82.github.io/aztec-immortal-map/';
function readerLink(){
 const q=new URLSearchParams(),chapter=readingNumber();
 if(chapter)q.set('chapter',chapter);
 const keys=measureKeys();
 if(keys){q.set('measure',keys);q.set('screen',[W,H].join(','))}
 if(rid>=0){
  q.set('route',rid+1);
  if(leg>=0)q.set('stop',leg+1);
  if(leg>=0&&tripEdition(rid))q.set('edition',tripEdition(rid));
  if(overview)q.set('overview','1');
 }
 if(selected>=0)q.set('place',selected+1);
 if(placeOnly&&selected>=0)q.set('placeOnly','1');
 if(L.ming)q.set('mnames','1');
 if(mingActive)q.set('ming',mingActive);
 if(landmark)q.set('landmark',landmark.id);
 if(figure)q.set('figure',figure.id);
 if(figure?.road!=null)q.set('road',figure.road+1);
 // A complete guide or itinerary may require a different zoom on a phone.
 // Do not reframe a close-up that was deliberately shared.
 if(figure||overview&&rid>=0&&!minimized&&selected<0){
  const v=screenCamera(),coords=figure?.road!=null?D.countyRoads[figure.road].path:
   figure?.frame||(figure?figure.points:routes[rid].pts).map(i=>P[i].co);
  if(coords.every(co=>inView(v,...xy(v,co))))q.set('screen',[W,H].join(','));
 }
 if(L.county)q.set('county','1');
 if(L.grades)q.set('grades','1');
 if(reach)q.set('downstream','1');
 // Retain an intentional pan away from a feature. Otherwise the point
 // should remain readable on a differently shaped recipient's screen.
 const anchor=mingActive?mingLocator(mingActive)?.co:landmark&&!reach?[landmark.lon,landmark.lat]:inspected?(inspectedAt||inspected.at):selected>=0?P[selected].co:null;
 if(anchor){
  const v=screenCamera();
  if(!inView(v,...xy(v,anchor)))q.set('free','1');
 }
 if(inspected){
  q.set('district',inspected.id);
  if(inspectedAt)q.set('at',inspectedAt.map(v=>fix(v,5)).join(','));
 }
 const layers=themeList.filter(k=>L[k]);
 if(layers.length)q.set('layers',layers.join(','));
 if(figure?.compare&&figure.compare!=='base')q.set('compare',figure.compare);
 eraLink(q);
 if((L.grades||roadGuiding())&&modern())q.set('era','modern');
 if(valleySite(selected)&&(modern()||ancient()))q.set('valley',modern()?'modern':'historic');
 if(lakeSite(selected)&&L.waters)q.set('lake',modern()?'modern':'story');
 q.set('view',[fix(cam.x,5),fix(latOf(cam.y),5),fix(cam.z,3)].join(','));
 if(minimized)q.set('small','1');
 return readerURL+'#'+q.toString().replaceAll('%2C',',');
}
async function copyReaderLink(value=readerLink()){
 try{
  await navigator.clipboard.writeText(value);
  toast('已复制地图链接，读者可直接打开',2700,true);
 }catch{
  const link=$('manualLink');
  if(link){
   link.hidden=false;link.value=value;link.focus();link.select();
   toast('请长按或右键复制链接',2700,true);
  }
 }
}
function fieldPoint(id,p){
 return Array.isArray(p)&&p.length===2&&p.every(Number.isFinite)&&Math.abs(p[0])<=180&&
  Math.abs(p[1])<=85.052&&inDistrict(districtById.get(id),p[0],merc(p[1]))?p:null;
}
function openReaderLink(hash=location.hash){
 if(!hash)return false;
 if(earth)leaveEarth();
 const params=new URLSearchParams(hash.slice(1));
 if(params.get('area')==='earth'||['equal','mercator'].includes(params.get('earth'))){
  const inner=new URLSearchParams(params);
  for(const k of ['earth','meridian','magnify','north','radius','point'])inner.delete(k);
  if(inner.get('area')==='earth')inner.delete('area');
  if(inner.has('view')||inner.has('route')||inner.has('place'))openReaderLink('#'+inner);
  else if(!lastData)region('mexico',true);
  showEarth(params);return true;
 }
 const chapter=chapterNumber(params.get('chapter')||'');
 if(chapter>=0){
  // A text-only preview may have been opened on top of a saved station.
  params.delete('chapter');
  const keep=(params.has('route')||params.has('view')||params.has('place'))&&openReaderLink('#'+params);
  const fresh=!lastData&&rid<0;
  if(chapter>0&&chapter<=D.version){recentChapter=chapter;openChapter(chapter)}
  else search('第 '+chapter+' 章');
  if(keep)return true;
  const f=rid<0&&chapterGuide('chapter-'+chapter);
  if(f)fitChapter(f,true);
  else if(fresh)region('mexico',true);
  return true;
 }
 const area=params.get('area'),page=params.get('figure'),mkey=params.get('ming');
 const grades=params.get('grades')==='1',county=!grades&&params.get('county')==='1';
 const district=params.get('district'),feature=params.get('landmark');
 if(Object.prototype.hasOwnProperty.call(areas,area)){
  pause();finishMeasure(false);endDepth(false);clearSearch();trailViews.length=0;
  rid=leg=selected=-1;minimized=overview=false;
  L.ming=params.get('mnames')==='1';L.grades=grades;L.county=county;setThemeFlags(params.get('layers'),area);waterLink(params,area);
  if(['valley','dike','capital'].includes(area)){
   setValleyWater(params.get('era')==='modern');
   if(area==='valley')L.streams=true;
  }
  closePanel();region(area,true);invalidate();return true;
 }
 const ordinal=(name,list)=>{
  const s=params.get(name);
  if(!list||!/^[1-9]\d{0,4}$/.test(s)||+s>list.length)return -1;
  return +s-1;
 };
 const r=ordinal('route',routes),i=currentStop(r,ordinal('stop',routes[r]?.pts),params.get('edition')),spot=ordinal('place',P);
 const keys=(params.get('measure')||'').split(',');
 const points=keys.length<=64&&keys.every(i=>/^[1-9]\d{0,4}$/.test(i)&&P[+i-1])?keys.map(i=>P[+i-1].co):null;
 const view=(params.get('view')||'').split(',').map(Number);
 const manual=view.length===3&&view.every(Number.isFinite)&&Math.abs(view[0])<=180&&Math.abs(view[1])<=85.052&&view[2]>=0&&view[2]<=15.5;
 if(r<0&&spot<0&&!manual&&!points&&!guideFor(page)&&!districtById.has(district)&&!landmarks.has(feature)&&!hasMing(mkey))return false;
 L.ming=params.get('mnames')==='1';
 L.grades=grades;L.county=county;setThemeFlags(params.get('layers')||'');waterLink(params);
 pause();stopMotion();finishMeasure(false);endDepth(false);clearSearch();trailViews.length=0;
 if(r>=0)retryTracks();
 numberMode='auto';
 rid=r;leg=i;minimized=params.get('small')==='1';overview=r>=0&&(i<0||params.get('overview')==='1');
 // A stop without an explicit view is a station shortcut. When a reader
 // shared a different view, the stop only marks where to resume.
 selected=spot>=0?spot:i>=0&&!overview&&!manual&&!district?routes[r].pts[i]:-1;
 placeOnly=spot>=0&&params.get('placeOnly')==='1'&&routes[r]?.pts[i]===spot;
 closePanel();
 if(manual)cam=limit({x:view[0],y:merc(view[1]),z:view[2]});
 const screen=(params.get('screen')||'').split(',').map(Number);
 const reframe=screen.every(n=>Number.isFinite(n)&&n>0)&&changedScreen(screen);
 if(points){
  startMeasure();taps=points;meterInfo();
  if(!manual||reframe)fitMeasure(true);
 }else if(hasMing(mkey)){
  inspectMing(mkey,manual&&(!reframe||params.get('free')==='1'),true);
 }else if(guideFor(page)){
  showFigure(page,true,manual&&!reframe,params.get('compare'),ordinal('road',D.countyRoads));
 }else if(landmarks.has(feature)){
  inspectLandmark(feature,manual,true,params.get('downstream')==='1');
  if(manual&&!reach&&params.get('free')!=='1')revealSelection([landmark.lon,landmark.lat]);
 }else if(districtById.has(district)){
  const at=fieldPoint(district,(params.get('at')||'').split(',').map(Number));
  inspectField(district,at,manual,true);
  if(manual&&params.get('free')!=='1')revealSelection(at||inspected.at);
 }else if(selected>=0){
  const era=params.get('valley');
  if(valleySite(selected)&&['modern','historic'].includes(era))setValleyWater(era==='modern');
  const lake=params.get('lake');
  if(lakeSite(selected)&&['modern','story'].includes(lake))setLakeWater(lake==='modern');
  if(era||lake)renderCard();
  if(!manual)focus(selected,true);
  else if(params.get('free')!=='1')revealSelection();
 }else if(r>=0&&(!manual||overview&&reframe))fitRoute(routes[r],true);
 invalidate();return true;
}
