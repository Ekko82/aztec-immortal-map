// Keep a limited share of the existing database for already-lit surfaces.
// A packed result belongs to an exact source packet and rendering revision.
// The original bytes remain available for contours, soundings and export.
const shadeRevision='atlas-colour-1';
const shadeBudget=()=> (compact()?8:17)*1048576;
let loadedShades=0,shadeGeneration=0;
// A region jump can reuse several older packs. Keep those still queued
// for the destination when another group arrives at the memory limit.
// If every pack is in use, the caller falls back to the oldest one.
function evictableGroup(arriving){
 for(const name of groupCache.keys()){
  if(name===arriving)break;
  if(!groupIndex[name].some(([key])=>needed.has(key)))return name;
 }
}
function releaseShades(packet){
 if(packet?.shadeBytes)loadedShades-=packet.shadeBytes;
}
function paintPacket(b,block){
 if(!packDB||!block||clearingPacks||saving)return;
 const [name,start]=locations.get('mesh_'+b.key)||[];
 const bytes=groupCache.get(name);
 if(!bytes||bytes.noStore||bytes.buffer!==block.buffer)return;
 const slot=start+'-'+(b.groundRim||0)+'-'+(b.rim||0);
 const tile=bytes.shades?.get(slot);
 if(tile&&tile.width===b.div+2&&tile.height===surfaceRows(b,b.div)+2&&
    tile.packed instanceof Uint8Array&&tile.length===tile.packed.length&&tile.length>0){
  // An evicted speculative surface must not resize the stored record.
  return {tile:{...tile}};
 }
 if(loadedShades>=shadeBudget()||b.div<128)return;
 return {name,bytes,slot,generation:shadeGeneration};
}
function rememberShade(target,img,packed){
 if(!packed||!packDB||!target||clearingPacks||target.generation!==shadeGeneration||
    groupCache.get(target.name)!==target.bytes)return;
 const {name,bytes,slot}=target,{width,height,rims,cols}=img;
 let cost=packed.length;
 for(const side of [rims,cols])if(side)for(const line of side)cost+=line.byteLength;
 if(loadedShades+cost>shadeBudget()||bytes.shades?.has(slot))return;
 (bytes.shades??=new Map()).set(slot,{width,height,rims,cols,packed,length:packed.length});
 bytes.shadeBytes=(bytes.shadeBytes||0)+cost;
 loadedShades+=cost;
 savePackLater(name);
}
// Same-origin, content-addressed binary packs only. Keep a single bounded
// directory so we can check a range without reading all the stored data.
const storedPacks=new Map(),packWrites=new Map(),recentPacks=new Set();
let clearingPacks=false;
let packDB=null,packOpening=null,writeTimer=0,packSession=0,startDeadline=null;
function openPackStore(){
 if(!webEdition||!/^https?:$/.test(location.protocol)||packOpening)return;
 const session=++packSession;
 packOpening=new Promise(done=>{
  // The initial draw can occupy the main thread. Count the wait from the
  // first request, giving all the tiles one deadline if storage is blocked.
  let timer;
  startDeadline=()=>{startDeadline=null;timer=setTimeout(done,120)};
  const finish=()=>{clearTimeout(timer);if(session===packSession)startDeadline=null;done()};
  try{
   const op=indexedDB.open('aztec-map-packs',1);
   op.onupgradeneeded=()=>op.result.createObjectStore('data');
   op.onerror=op.onblocked=finish;
   op.onsuccess=()=>{
    const db=op.result;
    if(session!==packSession){db.close();finish();return}
    db.onversionchange=()=>{db.close();if(packDB===db)storageUnavailable()};
    try{
     const read=db.transaction('data').objectStore('data').get('@index');
     read.onerror=()=>{db.close();finish()};
     read.onsuccess=()=>{
      try{
       if(session!==packSession){db.close();finish();return}
       for(const [name,span] of read.result||[])if(groupSizes.has(name))storedPacks.set(name,span);
       packDB=db;storedIndexReady();
      }catch{db.close();storedPacks.clear()}
      finish();
     };
    }catch{db.close();finish()}
   };
  }catch{finish()}
 });
}
function coversStored(name,start=0,length=groupSizes.get(name)){
 const span=storedPacks.get(name);
 return !!(span&&start>=span[0]&&start+length<=span[0]+span[1]);
}
async function storedGroup(name){
 if(startDeadline)startDeadline();
 if(!packDB)await packOpening;
 if(!packDB||!storedPacks.has(name))return null;
 return new Promise(resolve=>{
  const generation=shadeGeneration;
  const timer=setTimeout(()=>resolve(null),storedPacks.get(name)?.[2]?230:120);
  const finish=b=>{clearTimeout(timer);resolve(b)};
  try{
   const req=packDB.transaction('data').objectStore('data').get(name);
   req.onerror=()=>finish(null);
   req.onsuccess=()=>{
    const item=req.result,b=item?.bytes,total=groupSizes.get(name);
    if(!(b instanceof Uint8Array)||!Number.isInteger(item.start)||item.start<0||
       !b.length||item.start+b.length>total){storedPacks.delete(name);finish(null);return}
    if(b.length!==total)b.span={start:item.start,end:item.start+b.length,total};
    if(!clearingPacks&&generation===shadeGeneration&&item.revision===shadeRevision&&item.shades instanceof Map&&item.shadeBytes>0&&
       loadedShades+item.shadeBytes<=shadeBudget()){
     b.shades=item.shades;b.shadeBytes=item.shadeBytes;
    }
    recentPacks.add(name);
    finish(b);
   };
  }catch{finish(null)}
 });
}
function storageUnavailable(){
 packDB?.close();packDB=null;packWrites.clear();recentPacks.clear();clearingPacks=false;
 if(worldCache){worldCache.waiting='';pauseOverview('')}
}
function storedIndexReady(flush=false){
 if(worldCache?.waiting&&(coversStored(worldCache.waiting)||!packWrites.has(worldCache.waiting)))worldCache.waiting='';
 schedulePackWrites(flush);
 if(worldCache){refreshOverview();scheduleOverview()}
}
function savePackLater(name,packet=null){
 if(!packDB||clearingPacks||!/-[a-f0-9]{16}$/.test(name))return;
 if(packet||!packWrites.has(name))packWrites.set(name,packet);
 schedulePackWrites();
}
function schedulePackWrites(flush=false){
 if(!writeTimer&&packDB&&packWrites.size&&!document.hidden)
  // Debounce once, then drain the backlog in small interruptible batches.
  writeTimer=setTimeout(writePacks,worldCache?.waiting||flush?55:360);
}
function writePacks(){
 writeTimer=0;
 if(!packDB||!packWrites.size||document.hidden)return;
 if(quick||panActive||queue.length||running.size||exportLock||saving){schedulePackWrites();return}
 // For normal traffic queue only names. A user-requested overview can hold
 // one additional compressed packet until the write transaction completes.
 try{
  const tx=packDB.transaction('data','readwrite'),store=tx.objectStore('data');
  const req=store.get('@index');
  tx.onabort=()=>{if(tx.db===packDB)storageUnavailable()};
  req.onsuccess=()=>{
   try{
    if(clearingPacks||quick||panActive||queue.length||running.size||saving||exportLock||document.hidden){
     schedulePackWrites();return;
    }
    const index=new Map(req.result||[]);
    let used=0,written=0,shading=0;
    for(const [name,span] of index){
     if(!groupSizes.has(name)){index.delete(name);store.delete(name)}
     else {used+=span[1];shading+=span[2]||0}
    }
    // Batch recency updates into the next ordinary write, so merely
    // re-reading an area does not start a string of database writes.
    for(const name of recentPacks){
     const span=index.get(name);
     if(span){index.delete(name);index.set(name,span)}
    }
    recentPacks.clear();
    for(const [name,packet] of packWrites){
     packWrites.delete(name);
     const b=packet||groupCache.get(name);
     if(!b||b.noStore)continue;
     const start=b.span?.start||0,old=index.get(name);
     if(old&&old[0]===0&&old[1]===groupSizes.get(name)&&b.span)continue;
     if(old){index.delete(name);used-=old[1];shading-=old[2]||0}
     const cost=b.shadeBytes&&shading+b.shadeBytes<=shadeBudget()?b.shadeBytes:0;
     const record={start,bytes:b};
     if(cost)Object.assign(record,{revision:shadeRevision,shades:b.shades,shadeBytes:cost});
     index.set(name,[start,b.length,cost]);used+=b.length;shading+=cost;
     store.put(record,name);
     written+=b.length+cost;
     if(written>=768*1024)break;
    }
    const limit=(compact()?24:48)*1048576;
    used+=shading;
    if(used>limit){
     // Preserve the small shared overview before retaining local detail.
     const plan=overviewPlan(),base=new Set(plan.total<limit?plan.names:[]);
     for(const [name,span] of index){
      if(used<=limit)break;
      if(base.has(name))continue;
      index.delete(name);store.delete(name);used-=span[1]+(span[2]||0);
     }
    }
    store.put([...index],'@index');
    tx.oncomplete=()=>{
     if(tx.db!==packDB)return;
     storedPacks.clear();
     for(const [name,span] of index)storedPacks.set(name,span);
     storedIndexReady(true);
    };
   }catch{tx.abort()}
  };
 }catch{storageUnavailable()}
}
function bindPackStore(){
 openPackStore();
 document.addEventListener('visibilitychange',()=>{
  if(document.hidden)stopIdlePacks();
  else{schedulePackWrites();scheduleOverview()}
 });
 window.addEventListener('pagehide',()=>{
  stopIdlePacks();packSession++;
  clearTimeout(writeTimer);writeTimer=0;
  packDB?.close();packDB=packOpening=null;
  storedPacks.clear();recentPacks.clear();clearingPacks=false;
 });
 window.addEventListener('pageshow',event=>{
  if(event.persisted)openPackStore();
 });
}
// Explicit opt-in for distant regions. Cache compressed overview records,
// never render the whole world and never evict the current in-memory view.
let worldCache=null;
function overviewPlan(){
 if(worldCache)return worldCache;
 const names=[];
 let total=0;
 for(const [name,parts] of Object.entries(groupIndex)){
  if(!parts.some(([k])=>k===sheetKey(W*ratio)||/^(?:r?world)_/.test(k)||k.startsWith('ocean_')&&k.endsWith('_32')||
      k.startsWith('mesh_')&&Number(k.substring(k.lastIndexOf('_')+1))>=2.5))continue;
  names.push(name);total+=groupSizes.get(name);
 }
 worldCache={names,total,active:false,timer:0,fetching:'',waiting:'',note:''};
 return worldCache;
}
function clearMapCache(){
 if(!packDB||clearingPacks)return;
 clearingPacks=true;shadeGeneration++;
 pauseOverview('');stopIdlePacks();
 clearTimeout(writeTimer);writeTimer=0;
 packWrites.clear();recentPacks.clear();
 if(worldCache)worldCache.waiting='';
 try{
  const tx=packDB.transaction('data','readwrite');
  tx.objectStore('data').clear();
  tx.oncomplete=()=>{
   if(tx.db!==packDB)return;
   storedPacks.clear();clearingPacks=false;loadedShades=0;
   for(const b of groupCache.values()){delete b.shades;delete b.shadeBytes}
   refreshOverview();
   toast('已清除本机图块缓存，书签和进度已保留。');
  };
  tx.onabort=()=>{if(tx.db===packDB)storageUnavailable()};
 }catch{storageUnavailable()}
}
function overviewStatus(){
 const plan=overviewPlan();
 let left=0;
 for(const name of plan.names)if(!coversStored(name))left+=groupSizes.get(name);
 const label=left?(plan.active?'暂停预存':plan.note?'继续预存':'预存世界概览'):'世界概览已预存';
 const note=!packDB?'浏览器暂时无法保存图块，仍可正常看图。':
  !left?'概览已存入此浏览器。空间不足时，浏览器可能清理缓存。':
  (plan.note||'')+'剩余下载量不超过 '+(Math.ceil(left/1e4)/100).toFixed(2)+' MB';
 let used=0;
 for(const [,length,cost] of storedPacks.values())used+=length+(cost||0);
 return {label,note,done:!left||!packDB||clearingPacks,used,percent:100*(1-left/plan.total)};
}
function clearLabel(s){
 return !s.used?'清除缓存':'清除 '+(s.used/1e6).toFixed(1)+' MB';
}
function overviewHTML(){
 const s=overviewStatus();
 return '<div class="inset stack divider" id="overviewSave"><h2>地图缓存</h2>'+
  '<p class="intro">附近图块会自动缓存。预存其他地区的概览，可加快跨区缩放。打开网页和查看细节仍需联网。</p>'+
  '<progress aria-label="世界概览缓存进度" max="100" value="'+s.percent+'" style="width:100%;height:6px;accent-color:var(--blue)"></progress>'+
  '<p class="muted" id="overviewNote">'+s.note+'</p>'+
  '<div class="line">'+action('worldCache',worldCache.active?'pause':'download','<span>'+s.label+'</span>','soft grow',s.done?'disabled':'')+
  action('clearMaps','delete','<span>'+clearLabel(s)+'</span>','soft','aria-label="清除已存的地图图块，保留书签和阅读进度" '+(!s.used||clearingPacks?'disabled':''))+'</div></div>';
}
function refreshOverview(){
 const root=$('overviewSave');
 if(!root)return;
 const s=overviewStatus(),button=root.querySelector('button');
 button.disabled=s.done;
 if(button.textContent!==s.label)button.innerHTML=icon(worldCache.active?'pause':'download')+'<span>'+s.label+'</span>';
 const clear=root.querySelector('[data-do=clearMaps]');
 clear.disabled=!s.used||clearingPacks;
 clear.querySelector('span').textContent=clearLabel(s);
 root.querySelector('progress').value=s.percent;
 $('overviewNote').textContent=s.note;
}
function pauseOverview(note){
 if(!worldCache)return;
 worldCache.active=false;worldCache.note=note;
 clearTimeout(worldCache.timer);worldCache.timer=0;
 if(worldCache.fetching)pendingGroups.get(worldCache.fetching)?.idle?.abort();
 refreshOverview();
}
function toggleOverview(){
 const plan=overviewPlan();
 if(plan.active){pauseOverview('已暂停。');return}
 plan.active=true;plan.note='';refreshOverview();scheduleOverview(0);
}
function scheduleOverview(ms=120){
 if(worldCache?.active&&!worldCache.timer&&!worldCache.fetching&&!document.hidden)
  worldCache.timer=setTimeout(nextOverview,ms);
}
async function nextOverview(){
 const plan=worldCache;
 plan.timer=0;
 if(!plan.active||document.hidden)return;
 if(!packDB){pauseOverview('');return}
 if(!prefetchAllowed()){pauseOverview('网络较慢、离线或已开启省流量，预存暂停。');return}
 if(plan.waiting||quick||panActive||exportLock||saving||playing||warming||queue.length||
    running.size||incoming.size||pendingGroups.size){scheduleOverview(580);return}
 const name=plan.names.find(n=>!coversStored(n));
 if(!name){pauseOverview('');return}
 plan.fetching=name;
 try{
  const b=await getGroup(name,undefined,undefined,'overview');
  if(clearingPacks||!plan.active)return;
  if(!packDB||b.noStore){pauseOverview('此图块暂时不能保存。');return}
  plan.waiting=name;
  savePackLater(name,b);
 }catch(e){
  if(e?.name!=='AbortError')pauseOverview('下载中断，已保留进度。');
 }finally{
  plan.fetching='';
  if(!plan.waiting)scheduleOverview(620);
 }
}
