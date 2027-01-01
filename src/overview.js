// A default whole-world camera uses one precomposed Mercator square. The
// usual map path owns every closer scale, non-default layer, query and export.
const unavailableSheets=new Set();
function sheetKey(pixels){
 return pixels<=1024.001?'overview_1024':pixels<=2048.001?'overview_2048':pixels<=2560.001?'overview_2560':null;
}
// After several smaller zoom steps the last view can already be fully
// covered. Don't request a second representation of data we have locally.
function locallyAvailable(key){
 if(cache.has(key)||firstView.has(key))return true;
 const where=locations.get(key);
 if(!where)return false;
 const [name,offset,n]=where;
 return hasPiece(groupCache.get(name),offset,n)||coversStored(name,offset,n);
}
function localWorld(v){
 if(!['world_0_0','rworld_0_0','water_2_0','water_3_0','ice_0_-90','ice_1_-90'].every(locallyAvailable))return false;
 if(nearPlateau(v)&&!D.plateauHeads&&!locallyAvailable('streams_0_0'))return false;
 let covered=true;
 const check=key=>{if(covered&&!locallyAvailable(key))covered=false};
 meshList(v,null,b=>check('mesh_'+b.key));
 if(covered&&depthEnabled()){oceanList(v,v,false,check);basinList(v,check)}
 return covered;
}
function requestSheet(v){
 if(!regularRelief()||exportLock||v.y!==0||v.w!==v.h||Math.abs(360*v.k-v.w)>1e-6||
    typeof createImageBitmap!=='function'||
    modern()||overlayComparison()||Object.keys(layerDefaults).some(k=>L[k]!==layerDefaults[k]))return null;
 const key=sheetKey(v.w*v.r);
 if(!key||!locations.has(key)||unavailableSheets.has(key))return null;
 if(!locallyAvailable(key)&&(!navigator.onLine||localWorld(v)))return null;
 const sheet=asset(key,-65)?.img;
 const worlds=copies(v,-180,180).map(off=>[globalPaths.world.rows,off]);
 // Keep the source grid for the scale readout. The forecast callback
 // returns metadata only, and cannot queue terrain decodes.
 const terrain=[];
 if(sheet){
  const z=Math.log2(sheet.width/256);
  meshList({...v,z},null,b=>terrain.push([b,0,null,meshOpacity(b.size,z,0)]));
 }
 return {sheet,key,worlds,land:worlds,terrain,lines:[],rivers:[],coastPending:!sheet};
}
async function decodeSheet(key,block){
 const img=await createImageBitmap(new Blob([block],{type:'image/webp'}));
 if(img.width!==+key.slice(9)||img.height!==img.width){
  img.close();throw Error('Unexpected overview dimensions');
 }
 return {img};
}
function drawSheet(c,v,{sheet,key}){
 const span=Math.round(360*v.k*v.r),x=-mod(Math.round((v.l+180)*v.k*v.r),span);
 const y=Math.round((v.n-180)*v.k*v.r);
 c.resetTransform();c.globalAlpha=1;c.imageSmoothingEnabled=true;
 c.drawImage(sheet,x,y,span,span);
 if(x+span<c.canvas.width)c.drawImage(sheet,x+span,y,span,span);
 resetTransform(c,v);polarMargins(c,v);
 // Only the retained world canvas needs to stay decoded. Release the
 // temporary bitmap after the final composition, keeping its packed bytes.
 if(!queue.length&&!running.size&&!incoming.size&&cache.get(key)?.img===sheet){
  cache.delete(key);totalPixels-=sheet.width*sheet.height;sheet.close();
 }
}
// Depth and ruler mode can reuse the retained pixels. Request only the
// coast, ice and water paths here. A sounding obtains its own original grid.
function inspectWorld(v){
 return (soundings||measure)&&!earth&&!exportLock&&v.z<=minimumZoom()+1e-9&&hasWorld(v,backdropKey());
}
function holdingSheet(v,key){
 return regularRelief()&&v.z<=minimumZoom()+1.8&&hasWorld(v,key)&&!failures.size&&
  (queue.length||[...running.keys()].some(k=>needed.has(k)));
}
