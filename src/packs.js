// The portable edition has no group index and makes no requests for base data.
// On the web, one compressed group serves adjacent tiles at the same detail.
const groupIndex=$('packs')?JSON.parse(new TextDecoder().decode(expand('packs'))):null;
const webEdition=!!groupIndex;
const locations=new Map(),groupSizes=new Map(),pendingGroups=new Map(),groupCache=new Map();
const rejectedGroups=new Set();
let groupBytes=0,reportedDownload=false;
if(webEdition){
 const keys=D.mesh.map(([x,y,s])=>'mesh_'+x+'_'+y+'_'+s).concat(Object.keys(D.riverExtents).map(k=>'river_'+k));
 for(const [name,parts] of Object.entries(groupIndex)){
  let off=0,idx=0;
  for(const part of parts){
   if(typeof part[0]==='number')part[0]=keys[idx+=part[0]];
   const [key,n]=part;
   locations.set(key,[name,off,n]);off+=n;
  }
  groupSizes.set(name,off);
 }
}
if(webEdition)bindPackStore(); // @site
function originalKey(key){return key.startsWith('cut')?'mesh_'+key.slice(7):key}
function cachedGroup(name){
 const found=groupCache.get(name);
 if(found){groupCache.delete(name);groupCache.set(name,found)}
 return found;
}
// A slow but active transfer should reach its end. Restart the watchdog
// on each chunk instead of cancelling a whole pack after a fixed duration.
async function fetchGroup(name,attempt/*@site*/,windowBytes,low=false/*@end*/){
 const ctrl=/*@site*/low||/*@end*/new AbortController();
 const span=!attempt&&windowBytes; // @site
 if(incoming.size)await new Promise(ok=>document.addEventListener('DOMContentLoaded',ok,{once:true})); // @site
 let timer;
 function arm(){
  clearTimeout(timer);
  timer=setTimeout(()=>ctrl.abort(new DOMException('Map transfer stalled','TimeoutError')),/*@site*/low?6500:/*@end*/30000);
 }
 try{
  arm();
  const folder=name.startsWith('overlays/')?'data/':'data/packs/';
  const res=await fetch(folder+name+'.bin',{
   priority:low?'low':'auto', // @site
   ...(span?{headers:{Range:'bytes='+span.start+'-'+(span.end-1)}}:{}), // @site
   credentials:'omit',referrerPolicy:'no-referrer',mode:'same-origin',
   cache:attempt?'reload':'force-cache',signal:ctrl.signal
  });
  if(!res.ok)throw Error('HTTP '+res.status);
  const size=/*@site*/res.status===206?rangeLength(res,span):/*@end*/groupSizes.get(name);
  let b;
  arm();
  if(res.body?.getReader){
   const reader=res.body.getReader();
   b=new Uint8Array(size);
   let offset=0;
   for(;;){
    const {value,done}=await reader.read();
    if(done)break;
    if(offset+value.length>size){ctrl.abort();throw Error('Oversized map group')}
    b.set(value,offset);offset+=value.length;
    if(value.length)arm();
   }
   if(offset!==size)throw Error('Incomplete map group');
  }else{
   b=new Uint8Array(await res.arrayBuffer());
   if(b.length!==size)throw Error('Incomplete map group');
  }
  if(res.status===206)b.span=span; // @site
  if(/\bno-store\b/i.test(res.headers.get('cache-control')||''))b.noStore=true; // @site
  return b;
 }finally{clearTimeout(timer)}
}
async function getGroup(name/*@site*/,offset,length,low=false/*@end*/){
 if(!groupSizes.has(name))throw Error('Unknown map group');
 const current=cachedGroup(name);
 if(current&&(!webEdition||hasPiece(current,offset,length)))return current;
 const pending=pendingGroups.get(name);
 if(pending){
  if(!low)pending.idle=null; // @site
  let result;
  try{result=await pending}catch(error){
   if(pending.low&&!low)return getGroup(name,offset,length); // @site
   throw error;
  }
  if(webEdition&&!hasPiece(result,offset,length))return getGroup(name,offset,length); // @site
  return result;
 }
 // Readers of the old span need not wait for the full group to arrive.
 const wanted=viewWindow(name,offset,length); // @site
 const idle=low?new AbortController():null; // @site
 const request=(async()=>{
  let problem;
  const known=current||!rejectedGroups.has(name)&&await storedGroup(name); // @site
  const local=hasPiece(known,offset,length)?known:null; // @site
  if(idle?.signal.aborted)throw idle.signal.reason; // @site
  for(let attempt=0;attempt<2;attempt++){
   try{
    const retry=attempt||rejectedGroups.has(name);
    const upgrade=!retry&&!local&&known?.span; // @site
    const b=/*@site*/upgrade?await extendGroup(name,known,wanted,idle):local||/*@end*/await fetchGroup(name,retry/*@site*/,wanted,idle/*@end*/);
    if(upgrade&&!b.noStore&&known.shades){b.shades=known.shades;b.shadeBytes=known.shadeBytes} // @site
    rejectedGroups.delete(name);
    if(low==='overview'&&pendingGroups.get(name)?.idle)return b; // @site
    const old=groupCache.get(name);
    if(webEdition){releaseShades(old);loadedShades+=b.shadeBytes||0} // @site
    if(old){groupBytes-=old.byteLength;groupCache.delete(name)}
    groupCache.set(name,b);groupBytes+=b.byteLength;
    if(!local&&!b.noStore&&!saving)savePackLater(name); // @site
    const max=(compact()?8:16)*1048576;
    while(groupBytes>max&&groupCache.size>1){
     const k=/*@site*/evictableGroup(name)||/*@end*/groupCache.keys().next().value;
     if(webEdition)releaseShades(groupCache.get(k)); // @site
     groupBytes-=groupCache.get(k).byteLength;groupCache.delete(k);
    }
    return b;
   }catch(error){problem=error}
   if(low)break; // @site
   if(!navigator.onLine)break;
  }
  throw problem;
 })();
 if(low){request.low=true;request.idle=idle} // @site
 pendingGroups.set(name,request);
 try{return await request}finally{pendingGroups.delete(name)}
}
// Let readers use the vector map while the rest of the phone viewport
// streams into this response. A portable save uses normal binary blocks.
const incoming=new Set(webEdition?JSON.parse($('initial').textContent):[]);
const firstView=new Map();
if(incoming.size){
 atlas.classList.add('receiving');
 const total=Array.from(incoming).reduce((sum,k)=>sum+locations.get(k)[2],0);
 let received=0;
 function batch(e){
  let updated=false;
  for(const k of incoming){
   const el=$('first_'+k);
   if(!el)continue;
   const n=locations.get(k)[2];
   if(/*@site*/webEdition?el.textContent.length!==1+Math.ceil(n*5/4):/*@end*/el.textContent.length!==4*Math.ceil(n/3))continue;
   const block=bytes(el.id);
   if(block.length!==n)continue;
   firstView.set(k,block);incoming.delete(k);received+=n;el.remove();
   if(needed.has(k))updated=true;
  }
  // If the document was cut short, fall back to the same hashed packs.
  if(e.type==='DOMContentLoaded'&&incoming.size){incoming.clear();updated=true}
  atlas.style.setProperty('--loaded',Math.round(100*received/total)+'%');
  if(!incoming.size){
   if(queue.length)updated=true; // @site
   atlas.classList.remove('receiving');
   document.removeEventListener('atlas-tiles',batch);
   document.removeEventListener('DOMContentLoaded',batch);
  }
  if(updated||soundings){depthVersion=-1;version++;invalidate(1)}
 }
 document.addEventListener('atlas-tiles',batch);
 document.addEventListener('DOMContentLoaded',batch);
}
function groupBlock(key){
 if(firstView.has(originalKey(key)))return firstView.get(originalKey(key)); // @site
 const info=locations.get(originalKey(key));
 if(!info)return null;
 const [name,off,n]=info;
 if(webEdition)return sliceBlock(cachedGroup(name),off,n); // @site
 return cachedGroup(name)?.subarray(off,off+n)||null;
}
async function loadBlock(key){
 if(firstView.has(originalKey(key)))return firstView.get(originalKey(key)); // @site
 const info=locations.get(originalKey(key));
 if(!info)return null;
 const [name,off,n]=info;
 const b=await getGroup(name/*@site*/,off,n/*@end*/);
 if(webEdition)return sliceBlock(b,off,n); // @site
 return b.subarray(off,off+n);
}
// Fine geometry is shared by all trips. Fetch once, only after a reader
// requests a route. The local file already has this same compressed block.
let tracksPending=false;
function retryTracks(){
 // Retry only on a fresh selection, never on each repaint.
 if(failures.has('tracks_0_0'))retryMap();
}
function ensureTracks(){
 if(D.guides.routes[0].path)return true;
 const key='tracks_0_0';
 if(tracksPending||failures.has(key))return false;
 function install(block){
  const array=JSON.parse(new TextDecoder().decode(expand(key,block)));
  const paths=array.map(legs=>legs.map(p=>routeLine(p)));
  if(paths.length!==routes.length)throw Error('Missing itinerary');
  D.guides.routes.forEach((r,i)=>{r.path=paths[i]});
 }
 if(!webEdition){install();return true}
 tracksPending=true;
 loadBlock(key).then(install).catch(()=>{
  // Valid byte length does not guarantee a decodable route file.
  // Evict rejected bytes and bypass the HTTP cache on the next request.
  rejectGroup(locations.get(key)?.[0]);
  failures.add(key);groupError();
 }).finally(()=>{
  tracksPending=false;invalidate(2);
 });
 return false;
}
function rejectGroup(name){
 if(!name)return;
 const bad=groupCache.get(name);
 if(webEdition)releaseShades(bad); // @site
 if(bad){groupBytes-=bad.byteLength;groupCache.delete(name)}
 rejectedGroups.add(name);
}
function groupError(){
 if(!reportedDownload){
  toast('部分地图数据未加载。联网后可点「重新加载底图」。',5000);
  reportedDownload=true;
 }
 $('retryData').hidden=false;
}
function retryMap(){
 if(!webEdition)return;
 reportedDownload=false;version++;
 $('retryData').hidden=true;
 for(const key of failures)if(!key.startsWith('net:'))failures.delete(key);
 depthVersion=-1;invalidate();
}
$('retryData').onclick=retryMap;
if(webEdition)window.addEventListener('online',retryMap);
// A sounding can require a finer group than the visible ocean texture.
const depthRequests=new Set();
function requestDepth(key){
 if(depthRequests.has(key)||failures.has(key)||incoming.has(key))return;
 depthRequests.add(key);
 loadBlock(key).then(()=>{depthVersion=-1;invalidate(2)}).catch(()=>{
  failures.add(key);groupError();depthVersion=-1;invalidate(2);
 }).finally(()=>depthRequests.delete(key));
}
async function packForTravel(parts){
 if(!webEdition)return;
 const names=Object.keys(groupIndex)/*@site*/.filter(n=>!n.startsWith('overlays/overview'))/*@end*/;
 let next=0,done=0,problem=null;
 const out=new Array(names.length);
 async function job(){
  while(next<names.length&&!problem){
   const i=next++,name=names[i];
   try{
    const b=await getGroup(name),pieces=[];
    let off=0;
    for(const [key,n] of groupIndex[name]){
     pieces.push([key,b.subarray(off,off+n)]);
     off+=n;
    }
    out[i]=tileGroup(pieces);
    progress('正在下载完整离线地图 '+Math.floor(++done*100/names.length)+'%');
    if(done%7===0)await tick();
   }catch(err){problem=err}
  }
 }
 await Promise.all(Array.from({length:4},job));
 if(problem)throw problem;
 parts.push(...out);
}
