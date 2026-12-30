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
function rangeLength(res,span){
 if(!span||res.headers.get('Content-Range')!=='bytes '+span.start+'-'+(span.end-1)+'/'+span.total)
  throw Error('Wrong map byte range');
 return span.end-span.start;
}
function hasPiece(bytes,offset,n){
 return !!bytes&&(!bytes.span||(n&&offset>=bytes.span.start&&offset+n<=bytes.span.end));
}
async function reuseGroup(name,found,offset,n){
 const b=await found;
 if(hasPiece(b,offset,n))return b;
 // Crossing a slice boundary or saving the entire atlas promotes the group
 // to a full download. Other readers wait on that same request.
 if(groupCache.get(name)===b){
  groupCache.delete(name);groupBytes-=b.byteLength;
 }
 return getGroup(name);
}
function sliceBlock(b,off,n){
 if(!hasPiece(b,off,n))return null;
 const pos=off-(b.span?.start||0);
 return b.subarray(pos,pos+n);
}
function prefetchAllowed(){
 const link=navigator.connection;
 return navigator.onLine&&!link?.saveData&&!/2g|3g/.test(link?.effectiveType);
}
// Only warm same-origin relief packets. A foreground read may share a
// request; crossing an already-loaded slice must not pull the whole pack
// just in case. Metered or slow connections reuse existing bytes only.
function idlePacks(goals){
 let budget=compact()?3100000:3800000;
 const spans=new Map();
 if(prefetchAllowed()){
  for(const key of goals.keys()){
   const [name,off,n]=locations.get(key);
   const span=spans.get(name);
   if(span){span.start=Math.min(span.start,off);span.end=Math.max(span.end,off+n)}
   else spans.set(name,{start:off,end:off+n});
  }
 }
 return async key=>{
  const found=groupBlock(key);
  if(found)return found;
  const [name]=locations.get(key),span=spans.get(name);
  if(!span||groupCache.has(name)||pendingGroups.has(name))return;
  spans.delete(name);
  const {start,end}=span,wanted=viewWindow(name,start,end-start);
  if((wanted?wanted.end-wanted.start:groupSizes.get(name))>budget)return;
  try{
   const bytes=await getGroup(name,start,end-start,true);
   budget-=bytes.byteLength;
   return groupBlock(key);
  }catch{} // Normal visible loads still get their retry and error paths.
 };
}
