// In local files a tile has an offset in an inert script, with no network fallback.
function bytes(key){
 const el=$(key);
 return el?parseBlock(el.textContent):localTile(key);
}
function parseBlock(raw){
 if(raw.charCodeAt(0)>=256)return unpackTile(raw);
 if(raw[0]==='~')return travelBytes(raw);
 if(Uint8Array.fromBase64)return Uint8Array.fromBase64(raw);
 const bin=atob(raw), arr=new Uint8Array(bin.length);
 for(let i=0;i<arr.length;i++)arr[i]=bin.charCodeAt(i);
 return arr;
}
const lakeIslands=new Path2D(),amurWater=new Path2D(),amurIsland=new Path2D();
// St Marys, Detroit and the Amur at its generalized floodplain island.
// Match the exact start nodes in both grids. These reaches are for the
// rivers-only view. With the water layer on, leave all islands unpainted.
function submerged(x,y,overview){
 return overview?x===-170661&&y===94264||x===-165403&&y===84822||
     x===273823&&y===100343||x===273933&&y===100386:
  x===-853307&&y===471321||x===-827015&&y===424110||
     x===1369114&&y===501714||x===1369665&&y===501931||x===1370624&&y===502111;
}
// Round only the inside of a bend. Keep every confluence and the endpoints
// of each shoreline tile cut exact. Fill, outline and hit testing share a path.
function bankCurve(row,coords,closed,limit){
 const size=coords.length-1,ring=closed&&size>2;
 const p=row.p,e=row.edge;
 function cut(a,b){
  return e&&((a[0]===b[0]&&a[2])||(a[1]===b[1]&&a[3]));
 }
 let a=coords[0],b=coords[1];
 const start=ring?[(a[0]+b[0])/2,(a[1]+b[1])/2]:a;
 p.moveTo(start[0],start[1]);e?.moveTo(start[0],start[1]);
 const step=(x,y,skip)=>{
  p.lineTo(x,y);
  if(e){if(skip)e.moveTo(x,y);else e.lineTo(x,y)}
 };
 for(let i=1;i<=size;i++){
  a=coords[i-1];b=coords[i];
  const q=coords[i+1]||(ring?coords[1]:null);
  const gap=cut(a,b);
  if(!q||gap||b[4]===true||cut(b,q)){step(b[0],b[1],gap);continue}
  const dx=a[0]-b[0],dy=a[1]-b[1],ux=q[0]-b[0],uy=q[1]-b[1];
  const inD=Math.sqrt(dx*dx+dy*dy),outD=Math.sqrt(ux*ux+uy*uy);
  // Shorten both handles equally at a narrow headland. Straight reaches
  // remain straight and cannot overshoot the original triangle.
  const d=Math.min(.42*inD,.42*outD,limit);
  if(!d||Math.abs(dx*uy-ux*dy)<inD*outD*.035){step(b[0],b[1],false);continue}
  step(b[0]+dx*d/inD,b[1]+dy*d/inD,false);
  const x=b[0]+ux*d/outD,y=b[1]+uy*d/outD;
  p.quadraticCurveTo(b[0],b[1],x,y);e?.quadraticCurveTo(b[0],b[1],x,y);
 }
 if(ring){step(start[0],start[1],cut(coords[0],coords[1]));p.closePath()}
 else if(closed)p.closePath();
}
// Coarse keys only group nearby records. Use the bounds of all the
// vertices to keep long rivers, complete lake rings and interior islands.
function featureCell(index,row,curve,step){
 let cells=index.get(row);
 if(!cells)index.set(row,cells=new Map());
 const [x,y]=curve[0],id=Math.floor(x/step)*2048+Math.floor(y/step);
 let cell=cells.get(id);
 if(!cell){
  cell={p:new Path2D()};cells.set(id,cell);
  (row.cells??=[]).push(cell);
 }
 boundWater(cell,curve);
 return cell;
}
function visiblePath(row,v,off){
 if(!row.cells)return row.p;
 const saved=outlines?.paths.get(row);
 // Historical and modern lake rings can arrive in separate batches.
 if(saved&&saved.off===off&&saved.length===row.cells.length)return saved.path;
 let first,path;
 // Include line caps and the outline of wide trunks at close zoom.
 for(const cell of row.cells)if(waterInView(cell,v,off,10)){
  if(!first)first=cell.p;
  else (path??=new Path2D(first)).addPath(cell.p);
 }
 if(path)outlines?.paths.set(row,{off,length:row.cells.length,path});
 return path||first||new Path2D();
}
function decodePaths(b,kind,modernOnly,runoff,rules){
 const pathIndex=new Map(),river=kind==='river'||kind==='rworld';
 // On wide 1x displays, whole river groups usually cost less than reassembly.
 const localLines=(river||kind==='borders')&&(compact()||ratio>1.5);
 let ptr=0, count=0, record=0;
 const factor=D.scales?.[kind]||1e5;
 const rows={}, coast=kind==='coast', world=kind==='world'||kind==='ice', area=coast||world||kind==='water';
 const polarEdge=world&&Math.round(-85.05112878*factor);
 const read=()=>{
  let n=0;
  for(let shift=0;shift<=28&&ptr<b.length;shift+=7){
   const t=b[ptr++];n|=(t&127)<<shift;
   if(t<128)return n;
  }
  throw Error('Incomplete vector coordinate');
 };
 const signed=()=>{const n=read();return (n>>>1)^-(n&1)};
 // Whole land cells and water bodies retain their interior rings.
 while(ptr<b.length){
  const tag=read()+(modernOnly?.includes(record)?100:0), len=read();
  const lakes=kind==='water'&&tag===0;
  let row=rows[tag]??={p:new Path2D(),edge:coast||world?new Path2D():null,marks:[]};
  // Group complete closed-basin networks separately from ordinary channels.
  const inferred=runoff?.includes(record);
  if(inferred)row=(row.runoff??={p:new Path2D()});
  if(rules?.[record])row=riverPart(row,rules[record],record);
  record++;
  let x=0,y=0,split=false,area2=0,nearLakes=false,signedRegion=false;
  const limit=coast?.00135:kind==='river'?.00040:kind==='water'&&tag!==3?.00021:0;
  const indexed=localLines&&!row.basin&&!inferred?row:null;
  const curve=(limit>0&&len>2||indexed)?[]:null;
  for(let i=0;i<len;i++){
   const prevX=x,prevY=y;
   x+=signed();y+=signed();const a=x/factor,u=y===polarEdge?180:-merc(y/factor);
   if(!i&&river&&submerged(x,y,kind==='rworld')){
    row=(row.channel??={p:new Path2D()});
   }
   if(lakes&&!i)nearLakes=a>-93&&a<-75&&y>41*factor&&y<49.1*factor;
   if(!i&&kind==='water'&&(tag===0||tag===2))
    signedRegion=a>-98.45&&a<-97.80&&y>22*factor&&y<22.55*factor||
      tag===2&&a>126.65&&a<127.31&&y>43.11*factor&&y<43.82*factor;
   if(curve&&row.basin&&plateauJunction(x,y))curve.push([a,u,0,0,true]);
   else if(curve&&(nearLakes||signedRegion)){
    area2+=prevX*y-prevY*x;
    curve.push([a,u]);
   }else if(curve)curve.push([a,u,coast&&x%(5*factor)===0,coast&&y%(5*factor)===0]);
   else if(!i)row.p.moveTo(a,u);
   else row.p.lineTo(a,u);
   // GSHHG closes each half of a land mass at ±180°. Keep that cut in
   // the fill mask, but lift the outline pen along the artificial edge.
   if(world){
    const cut=i&&(x===prevX&&Math.abs(x)===180*factor||prevY===polarEdge&&y===polarEdge);
    if(cut)split=true;
    if(!i||cut)row.edge.moveTo(a,u);
    else row.edge.lineTo(a,u);
   }
   if(kind==='contour'&&tag%500===0&&len>15&&i%66===9)row.marks.push([a,u,tag]);
  }
  // Two floodplain rings conflate the Amur with adjoining lakes. Reuse
  // shore vertices up to each narrow neck. Clip against the full water
  // path below, keeping the island and all three side lobes separate.
  if(lakes&&curve){
   let part;
   if(len===138&&x===14074741&&y===5165837)part=curve.slice(43,67);
   if(len===214&&x===13744494&&y===5037053)part=[...curve.slice(31,85),...curve.slice(158,204)];
   if(part)bankCurve({p:amurWater},[...part,part[0]],true,limit);
   if(len===20&&x===13709406&&y===5024601)bankCurve({p:amurIsland},curve,true,limit);
  }
  // Great Lakes, Pánuco and Songhua islands have opposite winding. In Pátzcuaro and
  // Cuitzeo the enclosing ring instead precedes each island in
  // both lake scenarios. The rings share a winding, so use the preceding
  // even-odd fill to distinguish an island from an outer shore.
  const seasonal=kind==='water'&&(tag===1||tag===2)&&x/factor>-101.75&&x/factor<-100.82&&
    y/factor>19.51&&y/factor<20.10&&checkWater.isPointInPath(row.p,x/factor,-merc(y/factor),'evenodd');
  if(row.basin&&curve)boundWater(row,curve);
  const regional=seasonal||signedRegion&&area2>0;
  if(row===indexed){
   // Store the arc once. Special submerged and seasonal reaches retain
   // their separate pens and hit testing.
   bankCurve(featureCell(pathIndex,row,curve,kind==='river'?.5:3),curve,false,limit);
  }else if(curve&&kind==='water'){
   const p=new Path2D();
   bankCurve({p},curve,area,limit);
   row.p.addPath(p);
   if(regional)(row.islands??=new Path2D()).addPath(p);
   else if(nearLakes&&area2>0)lakeIslands.addPath(p);
   featureCell(pathIndex,row,curve,3).p.addPath(p);
  }else if(curve&&coast){
   // Group whole rings so islets outside the screen do not enter the
   // clipping path. Never cut the filled polygon or its shoreline.
   const cell=featureCell(pathIndex,row,curve,.5);
   cell.edge??=new Path2D();
   bankCurve(cell,curve,true,limit);
  }else if(curve)bankCurve(row,curve,area,limit);
  else if(area)row.p.closePath();
  if(world&&!split)row.edge.closePath();
  count+=len;
 }
 return {rows,count};
}
// The temporary outline is used only while the selected coast is loading.
// Large-scale views do not need the full small-scale world geometry.
const globalPaths={world:decodePaths(expand('',parseBlock(D.outline)),'world'),
 water:decodePaths(expand('water_0_0'),'water')};
const channelPaths=decodePaths(expand('',parseBlock(D.channels.grid)),'water').rows;
const channels=D.channels.areas.map(({id,name,bounds:[w,s,e,n]})=>({p:channelPaths[id].p,name,w,e,s:merc(s),n:merc(n)}));
channels.push({p:amurWater,name:'黑龙江水系',w:136.69,e:140.12,s:merc(49.75),n:merc(51.77),
 note:'江面与汊道 · 岸线和通湖水口均为概略位置，未套用湖泊深浅示意'});
const vectorKeys=Object.fromEntries(Object.entries(D.vector).map(([name,arr])=>[name,new Set(arr)]));
const tiles=D.tiles.map(([w,s,e,n,d,pad,key])=>({w,s:merc(s),e,n:merc(n),d,pad,key}));
const rawGrids=new Map(D.dem.map(([x,y,d])=>[x+','+y,d]));
const cache=new Map(), failures=new Set(), running=new Map();
let surfaceBuilds=0;
let needed=new Map(), queue=[], totalPixels=0, totalPoints=0, version=0, refreshID=0, onlineFailed=false;
// A larger retention budget must not increase idle decoding, data traffic
// or the detail level selected for the current camera.
const forecastPixels=()=>smallScreen?7200000:14000000;
const memoryCap=()=>D.mesh?capacity.tiles*(MiB/4):compact()?24500000:42500000;
// Mountain terrain and dense coastlines compete for memory in different
// ways. Lend a limited part of unused phone pixel space to river paths.
// Each extra vertex reserves 64 RGBA pixels as a conservative scheduling
// allowance, not a measurement of the browser's internal Path2D format.
const maxPoints=(spare=forecastPixels()-totalPixels)=>!D.mesh?1550000:
 smallScreen?290000+clamp(Math.floor(spare/64),0,22000):530000;
function cacheTrim(saved,visibleOnly=false){
 // The retained pixels include room for the previous view and edge strips.
 // The current viewport takes precedence even if it alone exceeds this cap.
 const max=visibleOnly?0:memoryCap();
 const limit=()=>maxPoints()+(D.mesh&&!visibleOnly?(smallScreen?55000:96000):0);
 if(totalPixels<=max&&totalPoints<=limit())return;
 // A forecast was inserted more recently than the actual view. Reclaim
 // those unused neighbours before evicting a just-visible return tile.
 const back=visibleOnly||saved?null:resting?.tiles;
 for(let pass=back?0:1;pass<=1;pass++){
  for(const [key,item] of cache){
   // This single global shoreline is reused on every comparison. Keep it
   // within the same total point budget after its first request.
   if((!pass&&back.has(key))||needed.has(key)||saved?.has(key)||key==='water_1_0')continue;
   // Switching to the novel should not discard the compact next zoom.
   if(visibleOnly&&document.hidden&&item.img?.packed)continue;
   if(item.img&&totalPixels>max){
    totalPixels-=item.img.width*item.img.height;
    if(item.img.close)item.img.close();else item.img.width=item.img.height=1;
    cache.delete(key);
   }else if(item.rows&&totalPoints>limit()){
    totalPoints-=item.count;cache.delete(key);
   }
   if(totalPixels<=max&&totalPoints<=limit())return;
  }
 }
}
function wakeMap(){
 version++;
 const waiting=queue.length||running.size&&Array.from(running.keys()).some(k=>needed.has(k));
 if(refreshID&&!waiting){clearTimeout(refreshID);refreshID=0}
 // A full water/terrain composite can block the next mobile texture
 // upload. Once there is relief on screen, combine intermediate batches.
 // The first pass and the final, fully loaded pass keep their normal timing.
 if(!refreshID){
  const pending=queue.length&&lastData?.terrain?.length;
  // A slow connection still gets progressive updates. The final block
  // always schedules the finished map immediately.
  const wait=regularRelief()&&waiting?1000:
   pending?(compact()?235:168):queue.length>6?(compact()?96:68):12;
  refreshID=setTimeout(()=>{refreshID=0;invalidate(1)},wait);
 }
}
function asset(key,priority=10,url=null){
 if(failures.has(key))return null;
 needed.set(key,{key,priority,url});
 const found=cache.get(key);
 if(found){cache.delete(key);cache.set(key,found)}
 return found;
}
async function decodeAsset({key,url,ahead=false,source},signal){
 if(warming?.key===key){
  const item=await warming.task;
  if(item)return item;
 }
 if(D.mesh&&!url){
  const block=source||(webEdition?await loadBlock(key):null);
  if(webEdition&&key.startsWith('overview_'))return decodeSheet(key,block); // @site
  if(key==='water_2_0'||key==='water_3_0'){
   // Merge each set of rings once. The small cache entry has no rows
   // to evict, so revisiting a lake cannot add an even-odd path twice.
   const extra=decodePaths(expand(key,block),'water');
   if(!extra.rows[0]||(key==='water_2_0'&&!extra.rows[1]))throw Error('Incomplete lake shores');
   const rows=globalPaths.water.rows;
   for(const [mode,row] of Object.entries(extra.rows)){
    if(!rows[mode]){rows[mode]=row;continue}
    rows[mode].p.addPath(row.p);
    if(row.cells)(rows[mode].cells??=[]).push(...row.cells);
    if(row.islands)(rows[mode].islands??=new Path2D()).addPath(row.islands);
   }
   return {count:extra.count};
  }
  if(key==='streams_0_0'){
   const rows=JSON.parse(new TextDecoder().decode(expand(key,block)));
   if(!Array.isArray(rows)||!rows.length)throw Error('Incomplete tributaries');
   D.plateauHeads=rows;
   return {count:0};
  }
  if(key==='cities_0_0'){
   const names=JSON.parse(new TextDecoder().decode(expand(key,block)));
   if(!Array.isArray(names))throw Error('Invalid city labels');
   return {names,count:0};
  }
  if(key.startsWith('survey_'))return decodeLake(key,block);
  if(key.startsWith('ocean_'))return unpackMesh(oceanBlocks.get(key),0,false,block);
  if(key.startsWith('basin_'))return unpackMesh(basinBlocks.get(key),0,false,block);
  if(key.startsWith('mesh_')){
   return makeSurface(blocks.get(key.slice(5)),block,ahead);
  }
  if(key.startsWith('cut'))return unpackMesh(blocks.get(key.slice(7)),Number(key.slice(3,6)),false,block);
  releaseWhenIdle();
  return decodePaths(expand(key,block,true),key.split('_')[0],D.modernReaches[key],D.runoff[key],D.riverVisibility[key]);
 }
 if(url||key[0]==='t'){
  let source;
  if(url){
   const res=await fetch(url,{mode:'cors',credentials:'omit',referrerPolicy:'no-referrer',signal});
   if(!res.ok)throw Error('HTTP '+res.status);source=await res.blob();
  }else source=new Blob([bytes(key)],{type:'image/webp'});
  let img=await createImageBitmap(source);
  if(key.startsWith('net:online/'))img=await shadeDEM(img,key);
  if(signal.aborted){img.close?.();return null}
  return {img};
 }
 const stream=new Blob([bytes(key)]).stream().pipeThrough(new DecompressionStream('gzip'));
 const buf=await new Response(stream).arrayBuffer();
 return decodePaths(new Uint8Array(buf),key.split('_')[0]);
}
let workStart=0,workTimer=0;
function pump(){
 // Some mobile HTTP/2 clients time out requests queued behind the HTML.
 // Keep the last camera's queue and start it when the inline tiles arrive.
 if(webEdition&&incoming.size)return; // @site
 if(D.mesh&&queue.length){
  if(workTimer)return;
  const now=performance.now();
  if(!workStart||now-workStart>45)workStart=now;
  if(now-workStart>11){
   workTimer=setTimeout(()=>{workTimer=0;workStart=0;pump()},2);
   return;
  }
 }
 while(running.size<6&&queue.length){
  // Fill the network slots with distinct groups before waiting on the
  // same response several times. Decoding still observes the frame budget.
  let pick=0;
  if(webEdition&&pendingGroups.size){
   const at=queue.findIndex(q=>!pendingGroups.has(locations.get(originalKey(q.key))?.[0]));
   if(at>0)pick=at;
  }
  const q=queue.splice(pick,1)[0],key=q.key;
  if(running.has(key)||cache.has(key)||failures.has(key))continue;
  const controller=new AbortController(),timeout=q.url?setTimeout(()=>controller.abort('timeout'),12000):0;
  running.set(key,controller);
  decodeAsset(q,controller.signal).then(item=>{
   if(!item)return;
   if(item.img)totalPixels+=item.img.width*item.img.height;else totalPoints+=item.count;
   cache.set(key,item);
   // Stay within one small batch of the pixel budget even while new
   // requests keep arriving. Visible tiles always take precedence.
   if(totalPixels>memoryCap()+262144)cacheTrim();
  }).catch(err=>{
   if(controller.signal.aborted&&controller.signal.reason!=='timeout')return;
   if(webEdition&&key.startsWith('overview_')){unavailableSheets.add(key);rejectGroup(locations.get(key)[0]);return} // @site
   failures.add(key);
   if(q.url){
    if(!onlineFailed)toast('在线图块不可用，缺图处继续显示基础地形。',4200);
    onlineFailed=true;
   }else if(webEdition){
    const name=locations.get(originalKey(key))?.[0];
    if(name&&groupCache.has(name))rejectGroup(name);
    if(name)for(const [k] of groupIndex[name])if(!groupBlock(k)&&!cache.has(k))failures.add(k);
    groupError();
   }else {console.error('地图数据解码失败',key,err);toast('本机未能解码部分数据，请用新版 Edge 或 Chrome 打开。')}
  }).finally(()=>{
   clearTimeout(timeout);running.delete(key);
   if(needed.has(key))wakeMap();
   if(!running.size&&!queue.length){cacheTrim();atlas.classList.remove('loading')}
   pump();
  });
  if(D.mesh&&!q.url&&(!webEdition||groupBlock(key)))break;
 }
}
function submit(){
 if(webEdition&&pendingGroups.size)stopIdlePacks(true); // @site
 for(const [k,c] of running)if(k.startsWith('net:')&&!needed.has(k))c.abort();
 queue=Array.from(needed.values()).filter(t=>!cache.has(t.key)&&!running.has(t.key)&&!incoming.has(originalKey(t.key))).sort((a,b)=>a.priority-b.priority);
 if(webEdition)atlas.classList.toggle('loading',!!(queue.length||running.size));
 cacheTrim();pump();
}
function readyMap(){return (!earth||earth.ready&&!earth.wait)&&!(rid>=0&&tracksPending)&&!(editions.history.pending&&atlas.querySelector('[data-wait-card],[data-wait-shelf]'))&&!(editions.ming.pending&&atlas.querySelector('[data-wait-ming]'))&&!incoming.size&&!depthRequests.size&&!frameID&&!refreshID&&!running.size&&!queue.length&&!anim&&!dirty&&!panActive}
function sourceAt(lon,lat,visible=true){
 if(lat<-60)return '南极陆岸与冰架 · 现代轮廓示意';
 if(D.mesh)return meshSource(lon,lat,visible);
 const x=wrap(lon), y=merc(lat), d=rawGrids.get(Math.floor(x)+','+Math.floor(lat));
 if(d===3600)return 'GLO-30 · 纬向约 31 米';
 if(d===1200)return 'GLO-90 · 纬向约 93 米';
 const t=tiles.findLast(a=>x>=a.w&&x<=a.e&&y>=a.s&&y<=a.n);
 return t?({12:'全球概览 · 约 9.3 公里',60:'全球地形 · 约 1.85 公里',120:'区域概览 · 约 930 米',240:'区域地形 · 约 460 米'}[t.d]||'覆盖边缘'):'无陆地地形';
}
function copies(v,w,e,slack=0){
 const first=Math.ceil((v.l-slack-e)/360),last=Math.floor((v.e+slack-w)/360);
 const list=[];for(let i=first;i<=last;i++)list.push(360*i);
 return list;
}
const riverWindows=Object.entries(D.riverExtents).map(([key,[w,s,e,n]])=>({key,w,e,s:merc(s),n:merc(n),level:Number(key.split('_')[2])||0}));
D.riverExtents=null;
function riverGroups(v,forecast,crossing=true){
 // Include the next stream class when a short wheel turn can cross it. // @site
 if(webEdition&&forecast&&crossing)v={...v,z:v.z+.35}; // @site
 // A reach is filed by its head. Its mouth can lie in another cell.
 const result=[],pad=5/v.k;
 for(const b of riverWindows){
  if(v.z+.16<b.level||b.n<v.s-pad||b.s>v.n+pad)continue;
  for(const offset of copies(v,b.w,b.e,pad)){
   if(forecast){forecast('river_'+b.key);continue}
   const item=asset('river_'+b.key,-16);
   result.push([item?.rows,offset]);
  }
 }
 return result;
}
function groups(v,name,pad=0,step=0,forecast=null){
 const result=[], keys=vectorKeys[name],tile=name==='contour'?1:5;
 const south=latOf(v.s),north=latOf(v.n);
 for(let y=tile*Math.floor((south-pad)/tile);y<=north+pad;y+=tile){
  for(let u=tile*Math.floor((v.l-pad)/tile);u<=v.e+pad;u+=tile){
   const x=wrap(u),k=x+'_'+y;
   const key=step?k+'_'+(step===100&&keys.has(k+'_100')?100:250):k;
   if(!keys.has(key))continue;
   if(forecast){forecast(name+'_'+key);continue}
   const item=asset(name+'_'+key,name==='coast'?-60:name==='river'?-16:15);
   result.push([item?.rows,u-x]);
  }
 }
 return result;
}
function rasterList(v){
 const list=[],z=v.z;
 const effective=z+clamp(Math.log2(v.r)*.82,0,1.35);
 // Retain one parent under transparent outer edges. Do not decode a country's
 // entire native pyramid at world zoom, even on very large monitors.
 const levels={12:-99,60:3.44,120:4.65,240:6.05,400:7.03,1200:8.88,3600:10.02};
 const byLevel={};
 for(const t of tiles){
  if(t.n<=v.s||t.s>=v.n||effective<levels[t.d])continue;
  for(const off of copies(v,t.w,t.e)){
   (byLevel[t.d]??=[]).push([t,off]);
  }
 }
 let cost=0;
 for(const [d,rows] of Object.entries(byLevel)){
  const size=d==12?130000:d<=240?270000:d==400?164000:365000;
  // This cap controls peak residency. A clipped level always falls back as a whole.
  if(cost+rows.length*size>memoryCap()*1.13&&d>12)continue;
  cost+=rows.length*size;
  const opacity=d==12?1:clamp(.42+(effective-levels[d])*1.55,.42,1);
  for(const [t,off] of rows){
   const dx=((t.w+t.e)*.5+off-v.x)*v.k/v.w,dy=((t.n+t.s)*.5-v.y)*v.k/v.h;
   const priority=Math.log2(t.d)-12+Math.hypot(dx,dy)*9;
   const img=asset(t.key,priority)?.img;
   if(img)list.push([t,off,img,opacity]);
  }
 }
 return list;
}
function netList(v){
 const satellite=L.base==='satellite';
 const zoom=clamp(Math.round(v.z+Math.log2(v.r)-.84),1,satellite?16:12);
 const count=2**zoom, step=360/count, list=[];
 if(!navigator.onLine||quick||panActive)return list;
 const low=Math.max(0,Math.floor((180-v.n)/step)),high=Math.min(count-1,Math.floor((180-v.s)/step));
 for(let j=low;j<=high;j++)for(let i=Math.floor((180+v.l)/step);i<=(180+v.e)/step;i++){
  const path=zoom+'/'+mod(i,count)+'/'+j+'.webp';
  const key='net:'+L.base+'/'+path;
  const url='https://tiles.mapterhorn.com/'+(satellite?'imagery/':'')+path;
  const dx=(i+.5)*step-180-v.x,dy=180-(j+.5)*step-v.y;
  const img=asset(key,2+Math.hypot(dx,dy)/step,url)?.img;
  if(img)list.push([{w:i*step-180,s:180-(j+1)*step,n:180-j*step,e:(i+1)*step-180,pad:0},0,img,1]);
 }
 return list;
}
function wantMap(v,cachedOnly=false,visible=v,passing=false){
 const previous=needed;
 needed=new Map();
 if(webEdition&&!cachedOnly){const sheet=requestSheet(v);if(sheet){submit();return sheet}} // @site
 // Modern reservoirs and present-day shores also travel inside the offline file.
 D.modern=modern()?asset('cities_0_0',-48)?.names||[]:[];
 if(L.waters&&copies(v,0,180).length)asset('water_2_0',-63);
 if(L.waters&&v.n>merc(33)&&copies(v,-180,0).length)asset('water_3_0',-63);
 if(L.streams&&nearPlateau(v)&&!D.plateauHeads)asset('streams_0_0',-52);
 const now=modern()&&L.waters?asset('water_1_0',-62)?.rows:null;
 for(const mode of [2,4])globalPaths.water.rows[mode]=now?.[mode];
 const shores=v.z>=5.27?groups(v,'coast'):null;
 const overview=!shores||failures.size&&shores.some(([p])=>!p)?asset('world_0_0',-64):cache.get('world_0_0');
 const worlds=copies(v,-180,180).map(offset=>[overview?.rows||globalPaths.world.rows,offset]);
 const coastPending=shores?shores.some(([p])=>!p):!overview;
 const baseLand=shores&&!coastPending?shores:worlds;
 // The coast and terrain packets stop at 60° S. Keep the independent
 // Antarctic mask at every zoom, including in the land/water query.
 const polar=v.s<merc(-60);
 const shelves=polar?asset('ice_1_-90',-59)?.rows[0]:null;
 const south=polar?asset('ice_0_-90',-60)?.rows:null;
 const land=polar?baseLand.concat(worlds.map(([,off])=>[south,off])):baseLand;
 const rivers=!L.streams?[]:v.z<5.98?worlds.map(([,o])=>[asset('rworld_0_0',-16)?.rows,o]):riverGroups(v);
 if(webEdition&&!cachedOnly&&inspectWorld(visible)){ // @site
  submit();return {queryOnly:true,worlds,land,rivers,shelves,terrain:worldSheet.info.terrain,lines:[],coastPending:coastPending||polar&&(!shelves||!south)}; // @site
 } // @site
 const lines=!D.mesh&&L.contours&&v.z>=8.65?groups(v,'contour',0,v.z>10.56?100:250):[];
 const borders=modern()?asset('borders_0_0',0)?.rows:null;
 const terrain=L.base!=='plain'||D.mesh&&L.contours?(D.mesh?meshList(v,lines,null,passing):rasterList(v)):[];
 const online=L.base==='satellite'||L.base==='online'?netList(v):[];
 const ocean=depthEnabled()?oceanList(v,visible,passing):null,basins=depthEnabled()?basinList(v):null;
 if(cachedOnly)needed=previous;
 else submit();
 return {worlds,land,rivers,lines,borders,terrain,online,ocean,basins,shelves,
  coastPending:coastPending||polar&&(!shelves||!south)};
}
// Bleed-free drawing uses identical rounded boundaries at every shared tile edge.
function imageTiles(c,v,tiles){
 const r=v.drawR||v.r,px=d=>Math.round(d*v.k*r)/r;
 c.imageSmoothingEnabled=true;c.imageSmoothingQuality='low';
 for(const [b,off,img,alpha] of tiles){
  const left=px(b.w+off-v.l),right=px(b.e+off-v.l),top=px(v.n-b.n),bottom=px(v.n-b.s),p=b.pad;
  c.globalAlpha=alpha;
  if(D.mesh&&p&&v.k*v.r>b.d){
   // Draw through the shared one-sample border. Clip at the same physical
   // pixel on both sides so no driver can clamp its filter to a single tile.
   const sx=(right-left)/(img.width-2),sy=(bottom-top)/(img.height-2);
   c.save();c.beginPath();c.rect(left,top,right-left,bottom-top);c.clip();
   c.drawImage(img,left-sx,top-sy,right-left+2*sx,bottom-top+2*sy);
   c.restore();
  }else c.drawImage(img,p,p,img.width-2*p,img.height-2*p,left,top,right-left,bottom-top);
 }
 c.globalAlpha=1;
}
function worldTransform(c,v,off=0){
 const k=(v.drawR||v.r)*v.k;c.setTransform(k,0,0,k,(off-v.l)*k,v.n*k);
}
function resetTransform(c,v){const r=v.drawR||v.r;c.setTransform(r,0,0,r,0,0)}
function polyPath(v,pts,close=false){
 const p=new Path2D();let ref=v.x;
 for(let i=0;i<pts.length;i++){
  const a=pts[i];ref=near(a[0],ref);
  const x=(ref-v.l)*v.k,y=(v.n-merc(a[1]))*v.k;
  if(!i)p.moveTo(x,y);else p.lineTo(x,y);
 }
 if(close)p.closePath();return p;
}
function drawContext(c,v){
 if(v.z<4)return;
 for(const key of Object.keys(zones)){
  if(!L[key])continue;
  const [,color,path]=zones[key],p=polyPath(v,path,true);
  c.fillStyle=color+'30';c.fill(p);c.strokeStyle=color+'a8';c.lineWidth=1.4;
  c.setLineDash([5,4]);c.stroke(p);c.setLineDash([]);
 }
 if(L.roads&&v.z>=6.5){
  c.setLineDash([6,3]);c.strokeStyle='#956944cd';c.lineWidth=1.8;
  // 0–1 are replaced by the four county-road plans. 5 follows the
  // Balsas river and belongs exclusively to the river itinerary.
  // The Colima supply road already includes the segment to 手蛇城.
  for(const i of (gradedView()?[2,4]:[2,3,4]))c.stroke(polyPath(v,D.guides.roads[i]));
  c.setLineDash([]);
 }
}
function drawRivers(c,v,groups){
 const islands=groups.length&&v.n>merc(41)&&v.s<merc(49.1)?copies(v,-93,-75):[];
 const local=groups.length&&L.waters&&v.n>merc(19.51)&&v.s<merc(22.55)?
   copies(v,-101.75,-97.8):[];
 if(groups.length&&L.waters&&modern()&&v.n>merc(43.11)&&v.s<merc(43.82)){
  for(const off of copies(v,126.65,127.31))if(!local.includes(off))local.push(off);
 }
 if(islands.length||local.length){
  const view=new Path2D();view.rect(0,0,v.w,v.h);
  for(const off of islands)view.addPath(lakeIslands,new DOMMatrix([v.k,0,0,v.k,(off-v.l)*v.k,v.n*v.k]));
  for(const off of local)for(const mode of waterModes()){
   const holes=globalPaths.water.rows[mode]?.islands;
   if(holes)view.addPath(holes,new DOMMatrix([v.k,0,0,v.k,(off-v.l)*v.k,v.n*v.k]));
  }
  c.save();c.clip(view,'evenodd');
 }
 for(const [rows,offset] of groups)if(rows){
  worldTransform(c,v,offset);
  for(const key in rows){
   const weight=riverWidth(v.z,key);if(!weight)continue;
   const flow=Math.floor(key/200)%10,row=rows[key],{runoff}=row;
   if(runoff&&L.runoff){
    c.strokeStyle='#4599a6';c.lineWidth=Math.min(1.8,weight)/v.k;
    c.setLineDash([4/v.k,4/v.k]);paintRiverPart(c,runoff,v,offset);
    if(runoff.parts)for(const part of Object.values(runoff.parts))if(riverVisible(part,v.z))paintRiverPart(c,part,v,offset);
    c.setLineDash([]);
   }
   const parts=row.parts&&Object.values(row.parts);
   const draw=()=>{
    paintRiverPart(c,row,v,offset);
    if(parts)for(const part of parts)if(!part.basin&&riverVisible(part,v.z))paintRiverPart(c,part,v,offset);
   };
   const liao=+key===3004;
   if(!liao&&key>=2000&&v.z>=10)c.setLineDash([7/v.k,6/v.k]);
   if(flow&&weight>2.2){
    c.strokeStyle='#5aabca91';c.lineWidth=(weight+.88)/v.k;draw();
   }
   c.lineWidth=weight/v.k;
   c.strokeStyle=weight<1.55?'#73bdd9':riverTint;
   draw();
   if(liao&&v.z>=4.15){
    c.strokeStyle='#2d83a6';c.lineWidth=Math.max(.95,weight*.42)/v.k;
    c.setLineDash([6.5/v.k,4.5/v.k]);draw();
   }
   if(key>=2000)c.setLineDash([]);
   if(parts)seasonalChannels(c,v,parts,weight,offset);
  }
 }
 if(islands.length||local.length)c.restore();
 resetTransform(c,v);
}
// The schematized streams end on the same historic bank that clips the lake
// fill. Never substitute the cross-basin modern drainage for an ancient outlet.
const inflows=D.valley.map(({area,level,path})=>{
 const p=new Path2D(),points=path.map(([x,y])=>[x,-merc(y)]);
 let length=0;
 for(let i=0;i<points.length;i++){
  const [x,y]=points[i];
  if(i){
   length+=Math.hypot(x-points[i-1][0],y-points[i-1][1]);p.lineTo(x,y);
  }else p.moveTo(x,y);
  points[i].push(length);
 }
 return {p,points,length,area,level};
});
function basinVisible(v){
 return L.streams&&ancient()&&v.z>=7.35&&inView(v,...xy(v,[-99.05,19.5]),v.k*.54);
}
function drawInflows(c,v){
 if(!basinVisible(v))return;
 const offset=near(-99.05,v.x)+99.05;
 for(const {level,points,length,p} of inflows){
  if(level>v.z)continue;
  const w=clamp(1.15+.33*(v.z-8)-(level>9?.38:0),.95,3.25);
  worldTransform(c,v,offset);
  c.strokeStyle='#e7fbffbf';c.lineWidth=(w+1.45)/v.k;c.stroke(p);
  c.strokeStyle='#79c2df';c.lineWidth=w/v.k;c.stroke(p);
  if(v.z<8.1||length*v.k<35)continue;
  resetTransform(c,v);
  // Take the tangent just upstream of the mouth. The chevron indicates
  // direction, with no assertion about the speed or permanence of the flow.
  const at=length-Math.min(23/v.k,length*.33);
  const i=points.findIndex(q=>q[2]>=at),a=points[i-1],b=points[i];
  const t=(at-a[2])/(b[2]-a[2]);
  const x=(lerp(a[0],b[0],t)+offset-v.l)*v.k,y=(v.n+lerp(a[1],b[1],t))*v.k;
  if(!inView(v,x,y,5))continue;
  c.save();c.translate(x,y);c.rotate(Math.atan2(b[1]-a[1],b[0]-a[0]));
  c.beginPath();c.moveTo(-2.6,-3.3);c.lineTo(1.9,0);c.lineTo(-2.6,3.3);
  c.strokeStyle='white';c.lineWidth=3.85;c.stroke();c.strokeStyle='#19729e';c.lineWidth=1.95;c.stroke();
  c.restore();
 }
 resetTransform(c,v);
}
function drawDikes(c,v){
 if(!L.dikes||!ancient()||v.z<9||!inView(v,...xy(v,P[36].co),v.k*.24))return;
 const w=clamp(1.75+(v.z-9)*.77,1.6,7);
 for(const [i,[name,ps]] of D.dikes.entries()){
  const p=polyPath(v,ps),last=i===3;
  // Keep the flood barrier continuous, with no implied gate positions.
  c.strokeStyle=last?'#386c82':'#ac8a5e';c.lineWidth=w+(last?2.2:1.75);c.stroke(p);
  c.strokeStyle=last?'#d9f1ed':'#fff5cc';c.lineWidth=w;c.stroke(p);
  if(!last){
   c.setLineDash([2.5,3.7]);c.strokeStyle='#ae7844';c.lineWidth=.95;c.stroke(p);c.setLineDash([]);
  }
 }
}
// Intermediate terrain batches share the same projected coast and water
// paths. Reuse only this camera, including its wrap offsets and source rows.
// A new shore packet replaces the loading outline even if the view is fixed.
let outlines=null;
function screenOutlines(v,land){
 const {k,l,n,w,h}=v,old=outlines;
 if(old&&k===old.k&&l===old.l&&n===old.n&&w===old.w&&h===old.h&&
    land.length===old.land.length&&land.every(([r,off],i)=>old.land[i][0]===r&&old.land[i][1]===off))return old;
 const mask=new Path2D(),shore=new Path2D();
 for(const [rows,off] of land)if(rows?.[0]){
  const x=(off-v.l)*v.k,y=v.n*v.k;
  const matrix=new DOMMatrix([v.k,0,0,v.k,x,y]);
  const row=rows[0];
  if(row.cells){
   for(const cell of row.cells)if(waterInView(cell,v,off,3)){
    mask.addPath(cell.p,matrix);
    shore.addPath(cell.edge,matrix);
   }
  }else{
   mask.addPath(row.p,matrix);
   shore.addPath(row.edge||row.p,matrix);
  }
 }
 return outlines={k,l,n,w,h,land,mask,shore,paths:new WeakMap()};
}
function renderMap(c,v,job){
 if(job.sheet){drawSheet(c,v,job);return} // @site
 resetTransform(c,v);c.globalAlpha=1;
 const {land,worlds,rivers,lines,borders,terrain,online}=job;
 const sea=L.base==='plain'?'#a6dcfc':'#a5d6f7';
 c.fillStyle=job.ocean?'#c9f0f5':sea;c.fillRect(0,0,v.w,v.h);
 if(job.ocean)imageTiles(c,v,job.ocean);
 c.lineJoin=c.lineCap='round';
 if(job.shelves){
  for(const [,off] of worlds){
   worldTransform(c,v,off);
   c.fillStyle='#dfedf7';c.fill(job.shelves.p,'evenodd');
   c.lineWidth=.7/v.k;c.strokeStyle='#8eb2c9';c.stroke(job.shelves.edge);
  }
  resetTransform(c,v);
 }
 const {mask,shore}=screenOutlines(v,land);
 c.save();c.clip(mask,'evenodd');
 c.fillStyle=L.base==='plain'?'#f7f6ee':'#ecf1dd';c.fillRect(0,0,v.w,v.h);
 if(v.s<merc(-60)){
  c.fillStyle='#f5f9fd';c.fillRect(0,Math.max(0,(v.n-merc(-60))*v.k),v.w,v.h);
 }
 if(L.base!=='plain')imageTiles(c,v,terrain);
 if(L.base==='online')imageTiles(c,v,online);
 for(const [rows,off,holes,block] of lines)if(rows){
  worldTransform(c,v,off);
  if(holes?.length){
   c.save();
   const clip=new Path2D();
   clip.rect(block.w,-block.n,block.size,block.n-block.s);
   for(const t of holes)clip.rect(t.w,-t.n,t.size,t.n-t.s);
   c.clip(clip,'evenodd');
  }
  for(const tag in rows){
   const major=tag%500===0;
   c.strokeStyle=major?'#68492a80':'#694a2847';c.lineWidth=(major?1.05:.66)/v.k;
   c.stroke(rows[tag].p);
  }
  if(holes?.length)c.restore();
 }
 resetTransform(c,v);
 if(L.base!=='satellite'){drawContext(c,v);paintDistricts(c,v)}
 drawRivers(c,v,rivers);paintTributaries(c,v);drawInflows(c,v);drawHuang(c,v);paintSalt(c,v);
 if(L.waters)for(const [,off] of worlds){
  worldTransform(c,v,off);
  for(const key of waterModes()){
   const r=globalPaths.water.rows[key];if(!r)continue;
   const path=visiblePath(r,v,off);
   c.fillStyle=job.basins?'#c8edf7':key===3?'#9cd4f5':'#9ed3f7';c.fill(path,'evenodd');
   const lakes=job.basins?.[key];
   if(lakes?.length){
    c.save();c.clip(path,'evenodd');resetTransform(c,v);
    imageTiles(c,v,lakes.filter(t=>t[1]===off));c.restore();
   }
   // Connecting rivers and the Amur must not inherit lake depth tints.
   if(key===0)for(const b of channels){
    if(b.w+off>v.e||b.e+off<v.l||b.s>v.n||b.n<v.s)continue;
    c.save();c.clip(path,'evenodd');c.fillStyle=riverTint;c.fill(b.p,'evenodd');c.restore();
   }
   c.lineWidth=.84/v.k;c.strokeStyle=key===3?'#68afcd':'#78bcd5';c.stroke(path);
  }
 }
 c.restore();resetTransform(c,v);
 // Stroke in screen space. At large scales WebKit can fill the
 // interiors of bends when stroking a subpixel world-space outline.
 c.lineWidth=.78;c.strokeStyle='#70accc';c.stroke(shore);
 if(L.base==='satellite'){
  imageTiles(c,v,online);
  c.save();c.clip(mask,'evenodd');
  if(L.waters&&thematicLayers())for(const [,off] of worlds){
   worldTransform(c,v,off);
   for(const mode of waterModes()){
    const outline=globalPaths.water.rows[mode]?.p;if(!outline)continue;
    const keep=new Path2D();keep.rect(v.l-off,-v.n,v.w/v.k,v.h/v.k);keep.addPath(outline);
    c.clip(keep,'evenodd');
   }
  }
  resetTransform(c,v);drawContext(c,v);paintDistricts(c,v);c.restore();
 }
 if(borders)for(const [,off] of worlds){
  worldTransform(c,v,off);
  for(const tag in borders){
   if(tag==2&&v.z<5.35)continue;
   c.setLineDash([5.5/v.k,3/v.k]);c.lineWidth=(tag==1?1.65:1.1)/v.k;
   c.strokeStyle=L.base==='satellite'?'#fff9':tag==1?'#82618ccc':'#837d96a3';c.stroke(visiblePath(borders[tag],v,off));
  }
  c.setLineDash([]);
 }
 if(!queue.length&&!running.size&&!incoming.size)outlines=null;
 resetTransform(c,v);drawDikes(c,v);
 polarMargins(c,v);
}
function polarMargins(c,v){
 // Beyond the Mercator square there is no geographic coverage. In portrait
 // make this a page margin instead of implying an unbroken shallow sea.
 if(v.n>180||v.s< -180){
  for(const [edge,outer] of [[(v.n-180)*v.k,0],[(v.n+180)*v.k,v.h]]){
   if(edge<=0||edge>=v.h)continue;
   const wash=c.createLinearGradient(0,edge,0,outer);
   wash.addColorStop(0,'#dce8f0');wash.addColorStop(.12,'#edf4f8');wash.addColorStop(1,'#f7fafe');
   c.fillStyle=wash;c.fillRect(0,edge,v.w,outer-edge);
  }
 }
}

// Terrarium is elevation encoded in RGB. Shade it locally before compositing.
async function shadeDEM(img,key){
 const [z,x,y]=key.split('/').slice(-3).map(parseFloat);
 const size=img.width, c=document.createElement('canvas');
 c.width=c.height=size;
 const ctx=c.getContext('2d',{willReadFrequently:true});
 ctx.drawImage(img,0,0);img.close();
 const data=ctx.getImageData(0,0,size,size),b=data.data,h=new Float32Array(size*size);
 for(let i=0,j=0;i<h.length;i++,j+=4)h[i]=b[j]*256+b[j+1]+b[j+2]/256-32768;
 const cells=2**z, unit=40030230/(cells*size);
 const palette=[[0,225,238,206],[650,206,230,188],[1500,215,233,198],[2300,239,234,199],[3200,224,209,180],[4600,253,249,240]];
 for(let row=0;row<size;row++){
  const lat=latOf(180-360*(y+(row+.5)/size)/cells);
  const gain=clamp(1/unit**.81,.001,.66)/Math.cos(lat*rad);
  for(let col=0;col<size;col++){
   const i=row*size+col,j=i*4;
   const dx=(h[i+(col<size-1?1:0)]-h[i-(col?1:0)])*gain;
   const dy=(h[i+(row<size-1?size:0)]-h[i-(row?size:0)])*gain;
   const shade=clamp(100*((.75+.51*dx+.42*dy)/Math.sqrt(1+dx*dx+dy*dy)-.75),-88,36);
   let t=1;while(t<palette.length-1&&h[i]>palette[t][0])t++;
   const a=palette[t-1],e=palette[t],w=clamp((h[i]-a[0])/(e[0]-a[0]),0,1);
   for(let k=0;k<3;k++)b[j+k]=lerp(a[k+1],e[k+1],w)+shade;
  }
 }
 ctx.putImageData(data,0,0);
 return createImageBitmap(c);
}
function regularRelief(){
 return D.mesh&&L.base==='terrain'&&!L.contours&&!soundings&&!measure;
}
// Warm one level on either side of a settled camera. Protect both
// settled views on a round trip and let visible requests take over a job.
let warmTimer=0,parkTimer=0,warming=null,resting=null,lastWarm=null;
function parkNeighbours(owner){
 const keys=[];
 for(const [key,item] of cache){
  if(key.startsWith('mesh_')&&!needed.has(key)&&!item.img.packed&&item.img.width>=128&&blocks.get(key.slice(5)).size<1)keys.push(key);
 }
 function next(){
  parkTimer=0;
  if(buffer!==owner||quick||panActive||earth||exportLock||document.hidden)return;
  const stop=performance.now()+2;
  while(keys.length){
   const key=keys.pop(),item=cache.get(key);
   if(!item||needed.has(key)||item.img.packed)continue;
   releaseWhenIdle();
   parkSurface(item/*@site*/,key/*@end*/);
   if(performance.now()>=stop)break;
  }
  if(keys.length)parkTimer=setTimeout(next,20);
 }
 if(keys.length)parkTimer=setTimeout(next,2400);
}
function prepareNeighbours(v){
 clearTimeout(warmTimer);clearTimeout(parkTimer);parkTimer=0;
 const back=resting;
 const overlaps=back&&Math.abs(near(back.x,v.x)-v.x)<=(v.w/v.k+back.w/back.k)/2&&
    Math.abs(back.y-v.y)<=(v.h/v.k+back.h/back.k)/2;
 // Keep distant visits on the same LRU as nearby levels. A jump changes
 // the forecast, not whether the old view is worth keeping.
 const view=resting={...v,tiles:needed,fresh:false};
 if(document.hidden||!regularRelief()||!workersOK||failures.size||v.z<5||v.z>=15.5)return;
 const owner=buffer;
 if(back)parkNeighbours(owner);
 view.fresh=!overlaps;
 if(webEdition&&!prefetchAllowed())view.fresh=false; // @site
 view.coldWide=view.fresh&&v.z>5.8;
 warmTimer=setTimeout(()=>{view.fresh=false;warmRelief(v,owner,overlaps?back:null)},slowMotion?1350:650);
}
// Spread a cold wake-up over the beginning of the gesture, while the
// existing backdrop is still moving. The final draw handles any remainder.
function wakeSurfaces(v){
 if(!resting||document.hidden)return;
 const dz=(zoomGoal??v.z)-resting.z;
 if(Math.abs(dz)<.22)return;
 // When zooming out before preparation has finished, start only one
 // destination. Do not submit a fresh queue on every touch or wheel frame.
 if(resting.coldWide&&dz<-.82){
  resting.coldWide=false;
  prepareArrival(limit({...v,z:Math.min(v.z,resting.z-1.35)}));
 }
 const direction=Math.sign(dz);
 if(resting.direction!==direction){
  const tasks=resting.tasks=[];
  resting.direction=direction;
  const target=limit({...v,z:resting.z+(dz>0?1.2:-1.4)});
  meshList(screenCamera(target,v.w+56,v.h+56,v.r),null,(b,weight)=>{
   const key='mesh_'+b.key;
   if(cache.get(key)?.img.packed)tasks.push({key,weight,size:b.size});
  });
  tasks.sort((a,b)=>b.weight-a.weight);
 }
 const tasks=resting.tasks,until=performance.now()+2,retina=Math.max(0,Math.log2(v.r));
 for(let j=tasks.length-1;j>=0;j--){
  const {key,size}=tasks[j];
  if(!meshOpacity(size,zoomGoal??v.z,retina))continue;
  tasks.splice(j,1);
  const item=cache.get(key);
  if(item?.img.packed)restoreSurface(item);
  if(performance.now()>=until)break;
 }
}
async function warmRelief(v,owner,back){
 const busy=()=>buffer!==owner||earth||exportLock||saving||quick||panActive||document.hidden||
  !regularRelief()||!workersOK||queue.length||running.size||incoming.size||failures.size;
 if(busy()||warming)return;
 // Returning to the same camera must not spend another idle download
 // allowance on the outer fringe. Retry if a prepared tile was evicted.
 const stamp=[v.x.toFixed(7),v.y.toFixed(7),v.z.toFixed(7),v.w,v.h,v.r,L.streams,L.waters,L.bathymetry].join('/');
 if(lastWarm?.stamp===stamp&&lastWarm.keys.length&&lastWarm.keys.every(key=>cache.has(key)))return;
 const started=performance.now(),warmed=[];
 const saved=new Set(needed.keys());
 if(back)for(const key of back.tiles.keys())if(cache.has(key))saved.add(key);
 // Merged water rings have a point count but no evictable row of their own.
 for(const [key,item] of cache)if((item.count&&!item.rows)||key==='water_1_0')saved.add(key);
 let room=forecastPixels(),vertices=0;
 const points=()=>maxPoints(room)-vertices;
 for(const key of saved){
  const item=cache.get(key),img=item?.img;
  if(item?.count)vertices+=item.count;
  if(img)room-=img.width*img.height;
 }
 if(room<16000)return;
 const allowance={bytes:smallScreen?3500000:3800000,failed:new Set()}; // @site
 // Both forecasts, the prior view and the current view share one pixel budget.
 function choose(list,goals,cap){
  for(const {b} of list.sort((a,b)=>a.weight-b.weight)){
   const key='mesh_'+b.key,size=(b.div+2)*(surfaceRows(b,b.div)+2);
   if(size>room||size>cap||saved.has(key)||goals.has(key)||vertices>maxPoints(room-size))continue;
   room-=size;cap-=size;
   if(cache.has(key))saved.add(key);
   else goals.add(key);
  }
 }
 async function prepare(goals,packets,outer){
  const readAhead=webEdition&&idlePacks(packets,allowance,busy,outer?(smallScreen?1:2):3); // @site
  for(const key of goals){
   if(busy()||warming)return;
   if(cache.has(key)||outer&&points()<2000&&/^(?:river|coast)_/.test(key))continue;
   let block=null;
   if(webEdition&&!(block=await readAhead(key)))continue; // @site
   await new Promise(ok=>setTimeout(ok,outer&&!widerFirst?10:6));
   if(busy()||warming)return;
   if(cache.has(key))continue;
   const task=decodeAsset({key,ahead:true,source:block}).catch(()=>null);
   warming={key,task};
   const item=await task;
   warming=null;
   if(!item||running.has(key))continue;
   if(busy()){if(item.img)item.img.width=1;return}
   if(item.img)totalPixels+=item.img.width*item.img.height;
   else{
    if(item.count>points())continue;
    vertices+=item.count;totalPoints+=item.count;
   }
   cache.set(key,item);saved.add(key);warmed.push(key);
   cacheTrim(saved);
  }
  if(readAhead&&!busy())await readAhead(null); // @site
  return !busy();
 }
 // A close-up often has no finer layer. Prepare the adjacent wider
 // scale first on a phone showing local detail, or when zooming out.
 const widerFirst=v.z>=(smallScreen?7.35:9)||back?.z>v.z+.2;
 function inward(){
  const next=limit({...v,z:v.z+1.2});
  const area=/*@site*/webEdition?forecastWindow(next,v):/*@end*/screenCamera(next,v.w+56,v.h+56,v.r),list=[],goals=new Set();
  // A fringe river can displace a visible reach from the point budget
  // and force a second full repaint on the first pinch. Keep fringe data
  // compressed until needed, as for relief below.
  if(L.streams&&area.z>=5.98&&points()>0)riverGroups(smallScreen?screenCamera(next):area,key=>{
   if(!cache.has(key))goals.add(key);
  });
  function consider(b,weight){
   // Include already-prepared neighbours in the same budget. Otherwise
   // a second idle pass spends their space again on ever more distant tiles.
   if(b.div>=128)list.push({b,weight});
  }
  // Leave the outer fringe compressed even on desktop, reserving pixels
  // for the wider view. The inner margin covers off-centre pinches.
  const centre=smallScreen?screenCamera(next,v.w+40,v.h+40,v.r):
   screenCamera(next,v.w+64,v.h+Math.max(64,v.h*.14),v.r);
  meshList(centre,null,consider);
  choose(list,goals,room);
  const packets=new Set(goals);
  if(webEdition)meshList(area,null,b=>{if(b.div>=128&&!cache.has('mesh_'+b.key))packets.add('mesh_'+b.key)}); // @site
  if(webEdition&&smallScreen&&L.streams&&area.z>=5.98&&points()>0)riverGroups(area,key=>{if(!cache.has(key))packets.add(key)}); // @site
  return prepare(goals,packets,false);
 }
 function outward(){
  if(v.z<=5.8||playing)return true;
  const wide=screenCamera(limit({...v,z:v.z-1.4}),v.w+Math.max(50,v.w*.095),v.h*1.15,v.r);
  // Anticipate an off-centre pinch at the edges, but keep the fringe
  // compressed when the current phone view already uses half the budget.
  const core=smallScreen&&widerFirst?screenCamera(wide,v.w+32,v.h+40,v.r):wide;
   const land=room<forecastPixels()/2?core:wide,parents=[],outer=new Set();
  meshList(land,null,(b,weight)=>parents.push({b,weight}));
  choose(parents,outer,smallScreen?3600000:6000000);
  const packets=new Set(outer);
  if(webEdition)meshList(wide,null,b=>{if(!cache.has('mesh_'+b.key))packets.add('mesh_'+b.key)}); // @site
  // Account for sea, lake and vector records in the same budgets.
  function add(key){
   if(saved.has(key)||packets.has(key))return;
   const old=cache.get(key);
   if(old){
    if(old.img)room-=old.img.width*old.img.height;
    if(old.rows)vertices+=old.count;
    saved.add(key);
    return;
   }
   packets.add(key);
   const b=oceanBlocks.get(key)||basinBlocks.get(key),survey=surveyLakes.get(key);
   if(b||survey){
    // Survey rasters retain both an RGBA canvas and a 16-bit depth grid.
    const pixels=b?(b.div+2)**2:Math.ceil(survey.cols*survey.rows*1.5);
    if(pixels>room||vertices>maxPoints(room-pixels))return;
    room-=pixels;
   }else if(points()<2000)return;
   outer.add(key);
  }
  if(wide.z>=5.27)groups(wide,'coast',0,0,add);else add('world_0_0');
  if(L.streams){if(wide.z<5.98)add('rworld_0_0');else riverGroups(wide,add,false)}
  if(depthEnabled()){
   oceanList(core,core,false,add);basinList(wide,add);
   if(webEdition&&core!==wide)oceanList(wide,wide,false,k=>{if(!cache.has(k))packets.add(k)}); // @site
  }
  return prepare(outer,packets,true).then(done=>{
   if(done&&buffer===owner&&resting)resting.coldWide=false;
   return done;
  });
 }
 if(!await (widerFirst?outward():inward()))return;
 function finish(){lastWarm={stamp,keys:warmed}}
 if((!widerFirst&&v.z<=5.8)||playing||slowMotion||limitedMemory){finish();return}
 // A real gesture cancels the second pass. Even when decoded pixels
 // are full we can still keep the other direction in compressed form.
 warmTimer=setTimeout(async()=>{
  if(busy()||warming||playing)return;
  if(webEdition&&!prefetchAllowed())return; // @site
  if(await (widerFirst?inward():outward()))finish();
 },Math.max(0,(widerFirst?700:1600)-(performance.now()-started)));
}
// Keep a padded canvas during a pan. Moving the composited surface avoids
// copying all of its pixels through a second canvas on each pointer move.
// Restore a one-to-one viewport and its full quality when the gesture ends.
let buffer=null,lastData=null,exportLock=false;
// Finished views have independent count and byte limits. Hot canvases
// support immediate returns. Older views keep their pixels losslessly.
const recentViews=[];
let squeezeTimer=0,packing=false,viewVisit=0;
function usableCanvas(image){
 const ctx=image?.width>1&&image.getContext('2d');
 return !!ctx&&!ctx.isContextLost?.();
}
function releasePan(pan){
 if(pan&&!recentViews.some(view=>view.pan===pan))pan.canvas.width=1;
}
function discardView(view){
 recentViews.splice(recentViews.indexOf(view),1);
 if(view.pan!==buffer?.pan)releasePan(view.pan);
}
function forgetViews(){
 clearTimeout(squeezeTimer);squeezeTimer=0;
 for(const view of recentViews)if(view.pan&&view.pan!==buffer?.pan)view.pan.canvas.width=1;
 recentViews.length=0;
}
function sameView(a,b){
 return Math.abs(a.z-b.z)<1e-9&&Math.abs(near(a.x,b.x)-b.x)+Math.abs(a.y-b.y)<1e-9;
}
function stopView(v,key){
 const a=recentViews.find(a=>a.key===key&&a.w===v.w&&a.h===v.h&&a.r===v.r&&sameView(a,v));
 if(a?.pan&&!usableCanvas(a.pan.canvas)){discardView(a);return}
 // Touch the destination at departure, before the outgoing view takes
 // a slot. A long flight may start before the packing callback can run.
 if(a&&a!==recentViews.at(-1))recentViews.push(recentViews.splice(recentViews.indexOf(a),1)[0]);
 return a;
}
function viewData(job){
 // A stopped view never needs the individual drawing surfaces. Keep
 // the paths and scale information for water, location and district hits.
 const {land,rivers,shelves,coastPending}=job;
 const terrain=job.terrain.map(([b,off,,a])=>[b,off,null,a]);
 return {land,rivers,shelves,coastPending,terrain,lines:[]};
}
function coldView(){
 const hot=recentViews.filter(a=>a.pan);
 let bytes=hot.reduce((n,a)=>n+a.cost,0);
 while(hot.length>capacity.count||bytes>capacity.hot*MiB){
  const old=hot[0];
  // A short pan needs no second copy. Same-scale cities do.
  const overlaps=hot.slice(1).some(a=>Math.abs(old.z-a.z)<.12&&
   Math.abs(near(a.x,old.x)-old.x)*old.k<old.w*.25&&Math.abs(a.y-old.y)*old.k<old.h*.25);
  // A bounded grace period lets a gesture finish before taking a readback.
  if(!overlaps&&hot.length<=capacity.count+2&&bytes<=capacity.hot*(1+2/capacity.count)*MiB)return old;
  bytes-=old.cost;
  discardView(hot.shift());
 }
}
function trimViews(){
 while(recentViews.length>capacity.stops)discardView(recentViews[0]);
 let room=capacity.frames*MiB;
 for(let i=recentViews.length-1;i>=0;i--){
  const a=recentViews[i];
  if(a.packed&&(room-=a.packed.length)<0)discardView(a);
 }
 if(coldView()&&!squeezeTimer&&!packing&&!document.hidden&&!quick&&!panActive)
  squeezeTimer=setTimeout(squeezeView,slowMotion?32:0);
}
async function squeezeView(){
 squeezeTimer=0;
 if(document.hidden||earth||exportLock||quick||panActive||packing||queue.length||running.size)return;
 const a=coldView();
 if(!a||buffer?.pan===a.pan)return;
 // Take a free slot between visits. A settled paint will retry after
 // foreground work. Never add a second worker to a single-worker device.
 if(surfaceQueue.length||surfacePool.length&&surfacePool.every(s=>s.job)){
  squeezeTimer=setTimeout(squeezeView,60);
  return;
 }
 const {canvas,pad}=a.pan;
 let packed;
 packing=true;
 try{
  const c=canvas.getContext('2d');
  if(c&&!c.isContextLost?.()){
   const pixels=c.getImageData(0,0,canvas.width,canvas.height);
   if(!workersOK)releaseWhenIdle();
   packed=await packFrame(pixels.data);
  }
 }catch{}
 packing=false;
 // Rotation and layer changes invalidate membership. A reorder does not
 // change the pixels. Finish that job once, even on a fast round trip.
 if(recentViews.includes(a)&&a.pan?.canvas===canvas){
  if(packed){
   const pan=a.pan;
   a.pan=null;a.pad=pad;a.packed=packed;
   if(buffer?.pan!==pan)releasePan(pan);
  }else discardView(a);
 }
 trimViews();
}
function keepView(view){
 if(!view.complete||view.active||view.w*view.h*view.r*view.r>Math.min(capacity.hot*MiB/8,6500000))return;
 const index=recentViews.findIndex(a=>sameView(a,view));
 if(index>=0){
  recentViews.push(recentViews.splice(index,1)[0]);
  return;
 }
 let pan=view.pan;
 if(!pan){
  const canvas=document.createElement('canvas');
  canvas.width=map.width;canvas.height=map.height;
  const ctx=canvas.getContext('2d',{alpha:false});
  if(!ctx||ctx.isContextLost?.()){canvas.width=1;return}
  ctx.drawImage(map,0,0);pan={canvas,pad:0};
 }
 recentViews.push({...view,pan,info:viewData(lastData),visit:++viewVisit,cost:pan.canvas.width*pan.canvas.height*4});
 trimViews();
}
function putSaved(ctx,a,offset=0){
 const width=Math.round((a.w+2*a.pad)*a.r),height=Math.round((a.h+2*a.pad)*a.r);
 releaseWhenIdle();
 const rgba=unpackColours({width,height,packed:a.packed});
 ctx.putImageData(new ImageData(rgba,width,height),-offset,-offset);
}
function restorePan(a){
 if(!a.packed)return;
 const canvas=document.createElement('canvas');
 sizeCanvas(canvas,a.w+2*a.pad,a.h+2*a.pad,a.r);
 try{
  const c=canvas.getContext('2d',{alpha:false});
  if(!c||c.isContextLost?.()){canvas.width=1;return}
  putSaved(c,a);
  a.pan={canvas,pad:a.pad};a.packed=null;
 }catch{canvas.width=1}
}
// On a restored view the individual terrain tiles may already be gone.
// During a pan keep the previous pixels where they still overlap the map.
// A wider saved view can also cover the newly revealed edges.
function coverDrag(v,source,r){
 const k=v.k/source.k,pad=source.pan?.pad??source.pad;
 const width=(source.w+2*pad)*k,height=(source.h+2*pad)*k;
 const x=(v.w-width)/2+(near(source.x,v.x)-v.x)*v.k;
 const y=(v.h-height)/2+(v.y-source.y)*v.k;
 if(x>=v.w||y>=v.h||x+width<=0||y+height<=0)return;
 restorePan(source);
 if(usableCanvas(source.pan?.canvas)){
  bg.resetTransform();bg.globalAlpha=1;
  bg.drawImage(source.pan.canvas,Math.round(x*r),Math.round(y*r),Math.round(width*r),Math.round(height*r));
 }
}
function drawView(v,a){
 // Admit an older stop back to the hot set only on a short round trip.
 // A one-way tour through the archive should never repack every frame.
 if(a.packed&&viewVisit-a.visit<capacity.count){
  // All the more recent stops must fit together, including drag borders.
  // Otherwise a tablet can spend every lap packing the next stop again.
  let bytes=a.cost;
  for(const b of recentViews)if(b.visit>a.visit)bytes+=b.cost;
  if(bytes<=capacity.hot*MiB)restorePan(a);
 }
 const {pan,packed}=a;
 try{
  sizeCanvas(map,v.w,v.h,v.r);
  map.style.width=map.style.height=map.style.transform='';
  bg.resetTransform();bg.globalAlpha=1;
  if(buffer?.preview===a)return true;
  if(pan){
   if(!usableCanvas(pan.canvas)){discardView(a);return false}
   bg.drawImage(pan.canvas,-pan.pad*v.r,-pan.pad*v.r);
  }else putSaved(bg,a,a.pad*v.r);
 }catch{discardView(a);return false}
 return true;
}
function resumeView(v,a){
 if(!drawView(v,a))return false;
 a.visit=++viewVisit;
 const {key,pan,tiles}=a;
 if(buffer?.pan!==pan)releasePan(buffer?.pan);
 buffer={...v,width:v.w,height:v.h,key,active:false,version,drawR:v.r,pan,complete:true,tiles,kept:true};
 lastData=a.info;
 needed=tiles;queue=[];
 atlas.classList.remove('loading');
 clearTimeout(parkTimer);parkTimer=0;clearTimeout(warmTimer);
 if(!running.size&&[...tiles.keys()].every(k=>cache.has(k)))prepareNeighbours(v);
 else {resting={...v,tiles};buffer.retained=a}
 trimViews();drawPreviews(true);
 return true;
}
function dropBackdrop(keep=false){
 clearTimeout(previewTimer);
 clearTimeout(warmTimer);clearTimeout(parkTimer);parkTimer=0;
 if(!keep)forgetViews();
 releasePan(buffer?.pan);
 buffer=outlines=null;
}
// Keep the displayed map and current data if the reader switches apps.
function hideBackdrop(){
 if(!D.mesh||earth||exportLock||quick||panActive)return;
 // The visible canvas already contains the complete frame. It needs
 // neither the pan copy nor a repaint when the same tab returns.
 const still=buffer;
 dropBackdrop(true);
 if(still&&!still.active){still.pan=null;still.kept=false;buffer=still}
 cacheTrim(null,true);
 clearTimeout(planeTimer);releasePlanes();
}
function resumeBackdrop(){
 if(earth||exportLock)return;
 trimViews();
 if(!buffer)invalidate();
 else if(readyMap())prepareNeighbours(screenCamera());
}
// Draw the last loading pass once, including a small border for the first
// pan. Keep the visible canvas at viewport size for export and water queries.
// Do not prepare during a gesture, fetch a wider view, or trade a detailed
// shoreline for the overview just because an outer tile is still absent.
function panSurface(v){
 if(!D.mesh||buffer?.active||queue.length||running.size||incoming.size||
    L.base==='online'||L.base==='satellite'||L.contours||failures.size)return;
 const pad=compact()?60:84;
 const outer=screenCamera(v,v.w+2*pad,v.h+2*pad,v.r);
 if(!Number.isInteger(pad*v.r)||outer.w*outer.h*v.r*v.r>2400000)return;
 const job=wantMap(outer,true);
 if(job.coastPending)return;
 const canvas=document.createElement('canvas');
 sizeCanvas(canvas,outer.w,outer.h,outer.r);
 const context=canvas.getContext('2d',{alpha:false});
 if(!context||context.isContextLost?.())return;
 renderMap(context,outer,job);
 return {canvas,pad};
}
// Keep the completed base of the world view independent of local tile
// eviction. A rotation through 180 degrees only changes its horizontal cut.
// Text, pins and the current route are always drawn live on the ink canvas.
let worldSheet=null;
function backdropKey(){
 return JSON.stringify(L)+overlayComparison()+modern()+(L.roads&&gradedView());
}
function atWorld(v){
 return v.z<=minimumZoom()+1e-9&&regularRelief();
}
function worldRequest(v){
 // A phone shows the whole Mercator square. There is no reason to retain
 // the blank space above and below it. On a large desktop keep the visible
 // strip if the rest of the square would take over 36 MiB.
 const side=360*v.k;
 return side*v.r<=3072||v.h>=side?
  screenCamera({...v,y:0},side,side,v.r):v;
}
function keepWorld(v,job,key){
 if(worldSheet)worldSheet.image.width=1;
 worldSheet=null;
 const image=document.createElement('canvas');
 sizeCanvas(image,v.w,v.h,v.r);
 const ctx=image.getContext('2d',{alpha:false});
 if(!ctx||ctx.isContextLost?.()){image.width=1;return false}
 renderMap(ctx,v,job);
 worldSheet={...v,key,image,info:viewData(job)};
 return true;
}
function hasWorld(v,key){
 const a=worldSheet;
 return a&&a.key===key&&a.r===v.r&&Math.abs(a.z-minimumZoom())<1e-9&&
  Math.min(v.n,180)<=a.n+1e-7&&Math.max(v.s,-180)>=a.s-1e-7&&
  usableCanvas(a.image);
}
function useWorld(v,key,active){
 const a=worldSheet;
 // While moving this is a short-lived preview. Only the native zoom
 // can become a settled view. Round shared edges once at device scale.
 sizeCanvas(map,v.w,v.h,v.r);
 map.style.width=map.style.height=map.style.transform='';
 const span=Math.round(360*v.k*v.r);
 const x=-mod(Math.round((v.l-a.l)*v.k*v.r),span);
 const y=Math.round((v.n-a.n)*v.k*v.r),h=Math.round(a.h*v.r*v.k/a.k);
 bg.resetTransform();bg.globalAlpha=1;bg.imageSmoothingEnabled=true;
 bg.drawImage(a.image,x,y,span,h);
 if(x+span<map.width)bg.drawImage(a.image,x+span,y,span,h);
 resetTransform(bg,v);polarMargins(bg,v);
 releasePan(buffer?.pan);
 buffer={...v,width:v.w,height:v.h,key,active,version,drawR:v.r,pan:null,complete:!active,world:true};
 lastData=a.info;
 if(!active){
  clearTimeout(warmTimer);clearTimeout(parkTimer);parkTimer=0;
  needed=new Map();
  if(queue.length||running.size)submit();
  resting={...v,tiles:needed};
  trimViews();drawPreviews(true);
 }
}
function paintBackground(v,flags=0){
 if(exportLock)return;
 const active=quick||panActive;
 const key=backdropKey();
 if(webEdition&&buffer?.world&&(soundings||measure))buffer.version=-1; // @site
 const scale=buffer?2**(v.z-buffer.z):0;
 const dx=buffer?(v.w-buffer.w*scale)/2+(near(buffer.x,v.x)-v.x)*v.k:0;
 const dy=buffer?(v.h-buffer.h*scale)/2+(v.y-buffer.y)*v.k:0;
 const same=buffer&&buffer.key===key&&v.r===buffer.r&&
  buffer.width===v.w&&buffer.height===v.h&&map.width===Math.round(buffer.w*buffer.drawR)&&map.height===Math.round(buffer.h*buffer.drawR);
 // Avoid a second render for a translation exactly at the padded edge.
 const slack=1e-7;
 const browsing=same&&active&&(zoomGoal!==null||pointers.size>1)&&regularRelief();
 // One touch gesture often spans a little over a full zoom level.
 // Avoid rebuilding the entire surface just before the finger lifts.
 const reuseLimit=browsing?2.8:2.12;
 const local=same&&regularRelief()&&!failures.size;
 if(recentViews.length&&(!local||recentViews.some(a=>a.key!==key)))forgetViews();
 if(browsing&&!zoomSaved)wakeSurfaces(v);
 const jumpAway=Math.abs(dx)>v.w/2||Math.abs(dy)>v.h/2;
 if(local&&!buffer.active&&!buffer.world&&(active||jumpAway||Math.abs(buffer.z-v.z)>.15||atWorld(v))&&!sameView(buffer,v)){
  if(!buffer.kept){
   buffer.kept=true;
   keepView(buffer);
   for(const slot of surfacePool)if(!slot.job){
    clearTimeout(slot.timer);slot.timer=setTimeout(()=>stopSurface(slot),3900);
   }
  }
 }
 if(same&&active&&scale<reuseLimit&&dx<=slack&&dy<=slack&&dx+buffer.w*scale>=v.w-slack&&dy+buffer.h*scale>=v.h-slack){
  map.style.transform='translate3d('+dx+'px,'+dy+'px,0) scale('+scale+')';
  return;
 }
 if(same&&!active&&!buffer.active&&buffer.version===version&&
    Math.abs(scale-1)<1e-9&&Math.abs(dx)+Math.abs(dy)<1e-5){
  map.style.transform='';return;
 }
 const saved=!active&&local&&!incoming.size&&stopView(v,key);
 if(saved&&resumeView(v,saved))return;
 // A cached stop along the zoom ladder is sharper than a magnified
 // world image. Reveal it once and just change its transform until release.
 const shelf=browsing&&scale<1&&recentViews.findLast(a=>a.z<v.z+slack&&v.z-a.z<1.5&&
  Math.abs(near(a.x,v.x)-v.x)*v.k<=a.w*(2**(v.z-a.z)-1)/2+slack&&
  Math.abs(a.y-v.y)*v.k<=a.h*(2**(v.z-a.z)-1)/2+slack);
 if(shelf){
  const ratio=2**(v.z-shelf.z);
  const left=(v.w-shelf.w*ratio)/2+(near(shelf.x,v.x)-v.x)*v.k;
  const top=(v.h-shelf.h*ratio)/2+(v.y-shelf.y)*v.k;
  if(ratio>=1&&ratio<reuseLimit&&left<=slack&&top<=slack&&left+v.w*ratio>=v.w-slack&&top+v.h*ratio>=v.h-slack&&drawView(v,shelf)){
   map.style.transform='translate3d('+left+'px,'+top+'px,0) scale('+ratio+')';
   releasePan(buffer?.pan);
   buffer={...shelf,drawR:v.r,width:v.w,height:v.h,active:true,version,pan:null,preview:shelf};
   return;
  }
 }
 const whole=!active&&atWorld(v);
 if((whole||active&&regularRelief()&&v.z<=Math.max(3.45,minimumZoom()+1.8))&&hasWorld(v,key)){
  useWorld(v,key,active);return;
 }
 const held=same&&active&&scale===1&&buffer.version===version&&buffer.pan;
 const reuse=held&&Math.max(Math.abs(dx),Math.abs(dy))<=held.pad;
 // Keep the usual request area centred on the live camera, including
 // the small halo that will be needed once the gesture ends.
 const margin=active?(compact()?76:126):12;
 // During wheel and two-finger zoom, a transient level may need more
 // tiles than both endpoints together. Use cached layers for these frames.
 // A slightly wider frame on the way out survives the next few inputs.
 const travelling=quick&&zoomGoal===null&&regularRelief();
 const wider=(browsing||travelling)&&scale<1?Math.min(browsing?.65:.35,v.z-minimumZoom()):0;
 const request=whole?worldRequest(v):screenCamera(wider?{...v,z:v.z-wider}:v,v.w+2*margin,v.h+2*margin,v.r);
 // Use the current surface on a short drag. A fling or flight has already
 // queued its destination. Don't replace it with tiles for each passing view.
 const sliding=panActive&&same&&scale===1&&lastData?.terrain?.length&&regularRelief();
 const pass=!!(browsing||travelling||sliding);
 const transient=pass&&local&&(browsing||sliding||travelling&&resting&&
  Math.abs(v.y-resting.y)<v.h/v.k&&Math.abs(near(v.x,resting.x)-resting.x)<v.w/v.k);
 const job=reuse?lastData:wantMap(request,pass,active?request:v,transient?'local':pass);
 if(job.queryOnly){useWorld(v,key,true);lastData=job;return} // @site
 if(webEdition&&!active&&!whole&&holdingSheet(v,key)){useWorld(v,key,true);return} // @site
 if(!active&&D.mesh&&same&&!L.contours&&
    L.base!=='online'&&L.base!=='satellite'&&!failures.size&&dx<=slack&&dy<=slack&&
    dx+buffer.w*scale>=v.w-slack&&dy+buffer.h*scale>=v.h-slack&&
     ((regularRelief()&&scale<=2.8)||buffer.active&&scale===1)&&
    (queue.length||Array.from(running.keys()).some(k=>needed.has(k)))){
  // A few late vectors otherwise force two full shoreline and relief
  // repaints. Hold the current image briefly only when it covers every edge.
  const now=performance.now(),remaining=(buffer.until??=now+(regularRelief()?260:68))-now;
  if(remaining>0){
   if(!refreshID)refreshID=setTimeout(()=>{refreshID=0;invalidate(1)},remaining);
   map.style.transform='translate3d('+dx+'px,'+dy+'px,0) scale('+scale+')';
   return;
  }
 }
 const complete=!active&&!queue.length&&!running.size&&!incoming.size&&!failures.size;
 if(whole&&complete&&!job.coastPending&&keepWorld(request,job,key)){
  useWorld(v,key,false);return;
 }
 const pad=reuse?held.pad:active?margin:0;
 const bv=reuse?screenCamera(buffer,v.w+pad*2,v.h+pad*2,v.r):active?request:v;
 // All requested tiles and terrain levels still use the true device ratio.
 // Only a freshly rasterized touch or wheel frame may draw fewer pixels.
 const moving=active&&!reuse&&smallScreen&&D.mesh&&(panActive||zoomGoal!=null||travelling)&&
  !soundings&&!measure&&!L.contours&&L.base!=='online'&&L.base!=='satellite';
 const drawR=moving?Math.min(bv.r,1):bv.r;
 sizeCanvas(map,bv.w,bv.h,drawR);
 map.style.width=pad?bv.w+'px':'';
 map.style.height=pad?bv.h+'px':'';
 const factor=2**wider;
 const tx=wider?(v.w-bv.w*factor)/2:(reuse?dx:0)-pad;
 const ty=wider?(v.h-bv.h*factor)/2:(reuse?dy:0)-pad;
 map.style.transform=pad?'translate3d('+tx+'px,'+ty+'px,0) scale('+factor+')':'';
 const pan=!whole&&!active&&panSurface(v);
 if(reuse||pan){
  bg.resetTransform();
  if(reuse)bg.drawImage(held.canvas,0,0);
  else bg.drawImage(pan.canvas,-pan.pad*v.r,-pan.pad*v.r);
 }else renderMap(bg,drawR===bv.r?bv:{...bv,drawR},job);
 const retained=local&&!complete&&scale===1&&buffer.retained;
 if(retained&&!reuse){
  const wide=recentViews.findLast(a=>a.z<retained.z-.1&&a.z>=retained.z-2.5&&
   Math.abs(near(a.x,bv.x)-bv.x)*2+v.w/v.k<=a.w/a.k&&
   Math.abs(a.y-bv.y)*2+v.h/v.k<=a.h/a.k);
  if(wide)coverDrag(bv,wide,drawR);
  coverDrag(bv,retained,drawR);
 }
 if(buffer?.pan!==pan)releasePan(buffer?.pan);
 buffer={...bv,drawR,width:v.w,height:v.h,key,active,version,pan,complete,tiles:needed,retained};lastData=job;
 if(L.contours&&!((flags|dirty)&2))invalidate(2);
 if(!active&&!queue.length&&!running.size&&!incoming.size){
  trimViews();drawPreviews(true);prepareNeighbours(v);
 }
}
function reliefMarks(v){
 if(!L.contours||v.z<9.38||!lastData)return [];
 const list=[];
 for(const [rows,off,holes] of lastData.lines){
  if(!rows)continue;
  for(const tag in rows)for(const [x,y,m] of rows[tag].marks){
   const a=(x+off-v.l)*v.k,b=(y+v.n)*v.k;
   if(inView(v,a,b)&&!holes?.some(t=>x>=t.w&&x<t.e&&-y>=t.s&&-y<t.n))list.push([a,b,m]);
  }
 }
 return list;
}
// Reading a full-size canvas for a small swatch can stall the next
// gesture. Let the compositor finish first. The picker updates immediately.
let previewTimer=0,previewStamp='';
function drawPreviews(later=false){
 clearTimeout(previewTimer);
 const stamp=buffer&&[buffer.key,buffer.x.toFixed(7),buffer.y.toFixed(7),
  buffer.z.toFixed(7),buffer.width,buffer.height].join('/');
 if(later&&previewStamp&&pane!=='layers'){
  if(stamp!==previewStamp)previewTimer=setTimeout(()=>{
   if(!quick&&!panActive&&!earth&&!exportLock&&!document.hidden)drawPreviews();
  },380);
  return;
 }
 previewStamp=stamp;
 const targets=pane==='layers'?[$('sample'),...all('.base canvas',drawer)]:[$('sample')];
 for(const target of targets){
  const ctx=target.getContext('2d'),w=target.width,h=target.height;
  const base=target.dataset.preview;
  if(!base||base===L.base){
   const size=Math.min(map.width,map.height)*.51;
   ctx.drawImage(map,(map.width-size)/2,(map.height-size)/2,size,size,0,0,w,h);
   continue;
  }
  const sea=base==='satellite'?'#234e61':'#97d1f5';
  ctx.fillStyle=sea;ctx.fillRect(0,0,w,h);
  ctx.save();
  ctx.beginPath();ctx.moveTo(0,0);ctx.lineTo(.88*w,0);ctx.bezierCurveTo(.65*w,h*.5,.91*w,h*.6,.43*w,h*.65);
  ctx.lineTo(w*.32,h);ctx.lineTo(0,h);ctx.closePath();ctx.clip();
  ctx.fillStyle=base==='plain'?'#f4f2e9':base==='satellite'?'#618250':'#d8e8bb';ctx.fillRect(0,0,w,h);
  if(base==='plain'){
   ctx.lineWidth=8;ctx.strokeStyle='#d4d9c5';ctx.beginPath();ctx.moveTo(0,h*.93);ctx.lineTo(.54*w,h*.2);ctx.lineTo(w,h*.58);ctx.stroke();
   ctx.lineWidth=4;ctx.strokeStyle='white';ctx.stroke();
  }else{
   const first=Array.from(cache.entries()).find(([k,v])=>D.mesh?k.startsWith('mesh_')&&!v.img?.packed&&v.img?.width>=128:k[0]==='t'&&v.img?.width>396);
   if(first){
    ctx.filter=base==='satellite'?'saturate(1.7) brightness(.57)':'none';
    ctx.drawImage(first[1].img,0,0,w,h);
   }
  }
  ctx.restore();
 }
}
