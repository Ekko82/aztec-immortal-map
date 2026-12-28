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

// A neighbour's top or bottom row may already have been blended with
// another tile. Copy the original corner colours so the arrival order
// cannot move a speck of shade at the junction of four tiles.
function originalCorners(ctx,side,x,y,h,dx,dy){
 const sw=side.width-2,start=dx<0?(sw-1)*4:0;
 const cell=ctx.createImageData(1,1);
 function put(row,at){
  cell.data.set(side.rims[row].subarray(start,start+4));
  ctx.putImageData(cell,x,at);
 }
 if(dy)put(dy<0?1:0,y);
 else{put(0,1);put(1,h)}
}
