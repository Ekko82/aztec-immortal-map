// One cold view needs only a few neighbouring records from most packs.
// Ask for a single continuous byte interval, never one request per tile.
// Intervals are half-open here; Content-Range uses an inclusive last byte.
function viewWindow(name,offset,length){
 const total=groupSizes.get(name);
 if(!length||length===total)return null;
 let start=offset,end=offset+length;
 for(const k of needed.keys()){
  const loc=locations.get(originalKey(k));
  if(!loc||loc[0]!==name)continue;
  start=Math.min(start,loc[1]);end=Math.max(end,loc[1]+loc[2]);
 }
 // Keep small savings for the next pan. A whole group is cacheable by URL.
 if(total-(end-start)<Math.max(16384,total*.18))return null;
 return {start,end,total};
}
// A second view may need a prefix, a suffix, or both. Keep the old bytes
// usable while filling the gaps. Accept a full reply from a non-Range host.
async function extendGroup(name,old,wanted,idle){
 const {start,end,total}=old.span;
 const a=Math.min(start,wanted?.start??0),b=Math.max(end,wanted?.end??total);
 const pieces=[old];
 for(const [lo,hi] of [[a,start],[end,b]]){
  if(hi<=lo)continue;
  const part=await fetchGroup(name,false,{start:lo,end:hi,total},idle);
  if(!part.span)return part;
  pieces.push(part);
 }
 const result=new Uint8Array(b-a);
 for(const piece of pieces)result.set(piece,piece.span.start-a);
 if(a||b!==total)result.span={start:a,end:b,total};
 if(pieces.some(p=>p.noStore))result.noStore=true;
 return result;
}
function rangeLength(res,span){
 if(!span||res.headers.get('Content-Range')!=='bytes '+span.start+'-'+(span.end-1)+'/'+span.total)
  throw Error('Wrong map byte range');
 return span.end-span.start;
}
function hasPiece(bytes,offset,n){
 return !!bytes&&(!bytes.span||(n&&offset>=bytes.span.start&&offset+n<=bytes.span.end));
}
function sliceBlock(b,off,n){
 if(!hasPiece(b,off,n))return null;
 const pos=off-(b.span?.start||0);
 return b.subarray(pos,pos+n);
}
// An off-centre zoom moves the visible edge as well. Allow a small
// margin on either side to avoid a late request for a single corner.
function forecastWindow(next,v){
 return screenCamera(next,v.w+Math.max(56,v.w/6),v.h+Math.max(56,v.h/6),v.r);
}
function prefetchAllowed(){
 const link=navigator.connection;
 return navigator.onLine&&!link?.saveData&&!/2g|3g/.test(link?.effectiveType);
}
// The next viewport wins. Only cancel work still owned by a forecast.
// A foreground user of the same promise takes ownership in getGroup().
function stopIdlePacks(keepVisible=false){
 for(const [name,job] of pendingGroups){
  if(!job.idle)continue;
  if(keepVisible&&groupIndex[name].some(([key])=>needed.has(key)))continue;
  job.idle.abort();
 }
}
// A pack can be present without covering the requested records. Keep the
// usable slice while a single low-priority request fills in the missing area.
function idlePacks(goals,allowance,busy,parallel=3){
 const spans=new Map();
 if(prefetchAllowed()){
  for(const key of goals){
   const loc=locations.get(key);
   if(!loc||firstView.has(key))continue;
   const [name,off,n]=loc,span=spans.get(name);
   if(span){span.start=Math.min(span.start,off);span.end=Math.max(span.end,off+n)}
   else spans.set(name,{start:off,end:off+n});
  }
 }
 const remaining=spans.entries(),pending=new Map();
 function fill(){
  while(pending.size<parallel&&!busy()&&prefetchAllowed()){
   const next=remaining.next();
   if(next.done)break;
   const [name,{start,end}]=next.value,old=groupCache.get(name);
   if(hasPiece(old,start,end-start)||pendingGroups.has(name)||allowance.failed.has(name))continue;
   // Reserve the entire file in case the origin ignores Range. Credit any
   // unused bytes on completion. Both zoom directions share one allowance.
   const size=groupSizes.get(name);
   if(size>allowance.bytes)continue;
   allowance.bytes-=size;
   pending.set(name,getGroup(name,start,end-start,true).then(
    b=>{allowance.bytes+=size-b.byteLength},
    ()=>allowance.failed.add(name)
   ).finally(()=>pending.delete(name)));
  }
 }
 return async key=>{
  fill();
  if(key===null){
   // The rest are compressed-only neighbours. Do not wake terrain workers.
   while(pending.size&&!busy()){
    await Promise.race(pending.values());
    fill();
   }
   return;
  }
  const request=pending.get(locations.get(key)?.[0]);
  if(request)await request;
  return groupBlock(key);
 };
}
