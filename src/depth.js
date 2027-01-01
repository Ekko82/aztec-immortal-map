// Bathymetry lives in a separate TIN. The coastline, island holes and the
// historical/modern lake rings are always supplied by the vector layer.
const oceanBlocks=new Map(),basinBlocks=new Map(),oSpan=360/32;
const oKey=(x,y,div)=>'ocean_'+mod(x,32)+'_'+y+'_'+div;
for(const [tx,ty,div,count] of D.ocean||[]){
 const asset=oKey(tx,ty,div),w=tx*oSpan-180,n=180-ty*oSpan;
 oceanBlocks.set(asset,{asset,tx,ty,div,count,w,n,e:w+oSpan,s:n-oSpan,d:div/oSpan,pad:1,ocean:true});
}
const surveyLakes=new Map(D.lakes.map(l=>['survey_'+l.id,{...l,asset:'survey_'+l.id,pad:0,mode:0}]));
const surveyedIds=new Set(D.lakes.flatMap(l=>l.basinIds));
for(const [i,name,mode,w,s,e,n,div,count,kind,models] of D.basins||[]){
 // Solís has two modern outlines in the old atlas. Keep its detailed basin (868).
 if(surveyedIds.has(i)||i===152)continue;
 const asset='basin_'+i;
 basinBlocks.set(asset,{asset,name,mode,w,s,e,n,div,count,kind,models,d:div/(e-w),pad:1});
}
D.ocean=!!D.ocean;D.basins=null;
const depthEnabled=()=>L.bathymetry&&L.base!=='satellite'&&!!D.ocean;
const waterModes=()=>modern()?[0,2,4]:ancient()?[0,1,3]:[0,1];
const metresAt=q=>120*Math.sinh(q/100);
function gradient(knots,marine){
 const ramp=[];
 for(let i=0;i<=550;i++){
  const h=marine?metresAt(i):i;
  let j=1;while(j<knots.length-1&&h>knots[j][0])j++;
  const a=knots[j-1],b=knots[j],t=clamp((h-a[0])/(b[0]-a[0]),0,1);
  ramp.push([1,2,3].map(k=>lerp(a[k],b[k],t)));
 }
 return ramp;
}
// One physical scale for the Great Lakes and ocean. The marine TIN uses
// inverse hyperbolic sine, while the lake packets store whole metres.
const metreKnots=[[0,201,240,245],[20,173,230,242],[60,155,219,240],
 [100,144,212,239],[200,124,200,233],[400,107,185,228],[1000,85,167,220],
 [2200,67,142,207],[4000,48,111,187],[6500,37,89,158],[9000,25,61,121]];
const seaTints=gradient(metreKnots,true),surveyTints=gradient(metreKnots,false);
// Unsurveyed basins use muted cyan. A local, unitless shape index must
// never land at the deep end of the metre scale.
const lakeTints=gradient([[0,200,237,247],[50,182,230,245],[110,163,222,242],[200,144,211,237]],false);
function decodeLake(key,block){
 const lake=surveyLakes.get(key),raw=expand(key,block),w=lake.cols,h=lake.rows;
 if(raw.byteLength!==w*h*2)throw Error('Invalid bathymetry grid');
 // The inflater already owns a little-endian grid. Use that buffer for
 // depth queries as well, with a byte-order conversion only if necessary.
 const grid=new Uint16Array(raw.buffer,raw.byteOffset,w*h),img=document.createElement('canvas');
 if(new Uint8Array(Uint16Array.of(1).buffer)[0]!==1){
  for(let i=0;i<grid.length;i++)grid[i]=grid[i]>>>8|grid[i]<<8;
 }
 img.width=w;img.height=h;
 const ctx=img.getContext('2d'),pixels=ctx.createImageData(w,h),px=pixels.data;
 for(let i=0;i<grid.length;i++){
  const d=grid[i];
  if(d===65535)continue;
  const tint=surveyTints[Math.min(d,550)],k=i*4;
  px[k]=tint[0];px[k+1]=tint[1];px[k+2]=tint[2];px[k+3]=255;
 }
 ctx.putImageData(pixels,0,0);
 return {img,grid};
}
function surveyDepth(b,grid,x,y){
 const u=(x-b.w)*b.cols/(b.e-b.w)-.5,v=(b.n-y)*b.rows/(b.n-b.s)-.5;
 const i=Math.floor(u),j=Math.floor(v);
 let sum=0,weight=0;
 for(let yy=j;yy<=j+1;yy++)for(let xx=i;xx<=i+1;xx++){
  if(xx<0||xx>=b.cols||yy<0||yy>=b.rows)continue;
  const d=grid[yy*b.cols+xx];
  if(d===65535)continue;
  const f=(1-Math.abs(u-xx))*(1-Math.abs(v-yy));
  sum+=d*f;weight+=f;
 }
 return weight>=.5?sum/weight:null;
}
function marineEdges(b){
 if(!b.ocean||b.div===32)return {};
 if(b.edges)return b.edges;
 const missing=(dx,dy)=>!oceanBlocks.has(oKey(b.tx+dx,b.ty+dy,b.div));
 const l=missing(-1,0),r=missing(1,0),t=missing(0,-1),s=missing(0,1);
 return b.edges={l,r,t,s,nw:!l&&!t&&missing(-1,-1),ne:!r&&!t&&missing(1,-1),
  sw:!l&&!s&&missing(-1,1),se:!r&&!s&&missing(1,1)};
}
const seaBlend=.18;
function opaqueOcean(b,v,off){
 // Stop at the finest opaque surface. Keep the parent in every feathered
 // area, including diagonal corners and the interpolation footprint.
 const {l,r,t,s,nw,ne,sw,se}=marineEdges(b);
 const pad=(seaBlend+2/b.div)*oSpan;
 const left=v.l<b.w+off+pad,right=v.e>b.e+off-pad,top=v.n>b.n-pad,bottom=v.s<b.s+pad;
 return !(l&&left||r&&right||t&&top||s&&bottom||nw&&left&&top||ne&&right&&top||sw&&left&&bottom||se&&right&&bottom);
}
function waterTexture(b,n,h,px){
 const img=document.createElement('canvas'),w=n+2,step=n+1,marine=b.ocean;
 img.width=img.height=w;
 const ctx=img.getContext('2d'),data=new ImageData(px,w,w);
 const ramp=marine?seaTints:lakeTints;
 // A shared edge is never faded. Soft transitions occur only at a change
 // in regional coverage. This includes all four concave corners.
 const {l,r,t,s,nw,ne,sw,se}=marineEdges(b);
 const fade=n*seaBlend,relative=b.kind==='ancient'?.79:b.kind==='shape'?.72:1;
 for(let y=0;y<n;y++)for(let x=0;x<n;x++){
  const i=y*step+x,j=i+step,k=((y+1)*w+x+1)*4;
  const a=h[i],d=h[i+1],c=h[j],e=h[j+1],q=(a+d+c+e)*.25;
  if(!marine&&q<.1)continue;
  const tint=ramp[clamp(Math.round(q*relative),0,550)];
  const shade=marine?clamp((a-e+.14*(d-c))*.127,-8,8):0;
  px[k]=tint[0]+shade;px[k+1]=tint[1]+shade;px[k+2]=tint[2]+shade*.7;
  let alpha=1;
  if(marine&&n>32){
   const u=x+.5,v=y+.5;
   let margin=Math.min(l?u:n,r?n-u:n,t?v:n,s?n-v:n);
   if(nw&&u<fade&&v<fade)margin=Math.min(margin,Math.hypot(u,v));
   if(ne&&n-u<fade&&v<fade)margin=Math.min(margin,Math.hypot(n-u,v));
   if(sw&&u<fade&&n-v<fade)margin=Math.min(margin,Math.hypot(u,n-v));
   if(se&&n-u<fade&&n-v<fade)margin=Math.min(margin,Math.hypot(n-u,n-v));
   const f=Math.min(1,margin/fade);alpha=f*f*(3-2*f);
  }
  px[k+3]=Math.round(255*alpha);
 }
 const rgba=new Uint32Array(px.buffer,0,px.length/4);
 for(let row=w;row<(n+1)*w;row+=w){
  rgba[row]=rgba[row+1];rgba[row+w-1]=rgba[row+w-2];
 }
 rgba.copyWithin(0,w,2*w);rgba.copyWithin((n+1)*w,n*w,(n+1)*w);
 ctx.putImageData(data,0,0);
 return img;
}
function oceanList(v,visible=v,passing=false,forecast=null){
 const list=[],levels=[[512,5.61],[256,4.44],[128,2.98],[32,0]];
 for(let y=Math.max(0,Math.floor((180-v.n)/oSpan));y<=Math.min(31,Math.floor((180-v.s)/oSpan));y++)
  for(let x=Math.floor((v.l+180)/oSpan);x<=Math.floor((v.e+180)/oSpan);x++){
   // The entire northern part of this plateau view lies inside the land
   // mask, including three samples beyond the seam (see tests/opening.py).
   // Ignore the prefetch margin here. The inline overview covers the
   // margin until the visible rectangle starts including coastal water.
   const inland=y===13&&(x===6||x===7)&&visible.z>=6.45&&visible.l>=-104&&visible.e<=-97.96&&visible.n<=25.5;
   for(const [div,minZoom] of levels){
    if(div>32&&(inland||v.z<=minZoom))continue;
    const b=oceanBlocks.get(oKey(x,y,div));
    if(!b||failures.has(b.asset))continue;
    const f=div===32?1:clamp((v.z-minZoom)/.84,0,1),off=(x-b.tx)*oSpan;
    if(forecast){
     forecast(b.asset);
     if(f===1&&opaqueOcean(b,v,off)){
      if(div>32&&oceanBlocks.has(oKey(x,y,32)))forecast(oKey(x,y,32));
      break;
     }
     continue;
    }
    const item=asset(b.asset,-13+Math.log2(div)+Math.hypot((b.w+b.e)*.5+off-v.x,(b.n+b.s)*.5-v.y)*.05);
    // Keep one continuous sea colour between incomplete depth grids.
    if(passing&&!item?.img){
     if(passing==='local')continue;
     return null;
    }
    if(item?.img){
     if(v.k*v.r>b.d)linkEdges(b,item);
     list.push([b,off,item.img,f*f*(3-2*f)]);
    }
    if(f===1&&opaqueOcean(b,v,off)){
     if(!item&&div>32){
      const base=oceanBlocks.get(oKey(x,y,32)),low=base&&asset(base.asset,-12);
      if(low)list.push([base,off,low.img,1]);
     }
     break;
    }
   }
  }
 return list.reverse();
}
function basinList(v,forecast=null){
 const list={},modes=waterModes();
 if(L.waters)for(const b of basinBlocks.values()){
  if(!modes.includes(b.mode)||b.s>=v.n||b.n<=v.s)continue;
  const extent=Math.max(b.n-b.s,b.e-b.w)*v.k;
  if(extent<4)continue;
  for(const off of copies(v,b.w,b.e)){
   if(forecast){forecast(b.asset);continue}
   const item=asset(b.asset,extent>32?-9:8);
   if(item?.img)(list[b.mode]??=[]).push([b,off,item.img,clamp((extent-4)/8,0,1)]);
  }
 }
 if(L.waters)for(const b of surveyLakes.values()){
  if(b.s>=v.n||b.n<=v.s||Math.max(b.n-b.s,b.e-b.w)*v.k<4)continue;
  for(const off of copies(v,b.w,b.e)){
   if(forecast){forecast(b.asset);continue}
   const item=asset(b.asset,-9);
   if(item?.img)(list[0]??=[]).push([b,off,item.img,1]);
  }
 }
 return list;
}
// Rank changes width only. There is no continuous depth survey for the rivers.
const riverTint='#8dd2ed';
function riverWidth(z,key){
 const level=key%100;
 if((key>=2000&&modern())||(key%200>=100&&!modern())||(level>3&&z+.16<level))return 0;
 const flow=Math.floor(key/200)%10,base=clamp((z-level)*.21+.79,.79,3.8);
 // The major trunks remain visible below the former world-view cutoff.
 if(z<2.84)return .54+z*.215;
 return flow?base*(.84+.125*flow)+clamp((z-8)*.16,0,1.1)*Math.max(0,flow-2):base;
}
let soundings=false,depthPoint=null,depthField=null,depthVersion=-1,depthZoom=-1;
const checkWater=document.createElement('canvas').getContext('2d');
checkWater.lineCap=checkWater.lineJoin='round';
// Water packets use Mercator Y. Terrain packets are sampled on a geographic
// grid, with a quantisation step in metres per unit of decoded height.
function sampleField(b,x,y){
 if(depthField?.b!==b){
  const key=b.asset||'mesh_'+b.key,block=webEdition?groupBlock(key):null;
  if(webEdition&&!block){requestDepth(key);return null}
  depthField={b,h:unpackMesh(b,0,true,block)};
 }
 const n=b.div,u=clamp((x-b.w)*n/(b.e-b.w),0,n);
 const v=clamp(b.asset?(b.n-y)*n/(b.n-b.s):(b.south+b.size-y)*b.d,0,n);
 const i=Math.min(n-1,Math.floor(u)),j=Math.min(n-1,Math.floor(v)),k=j*(n+1)+i;
 const h=depthField.h;
 const z=lerp(lerp(h[k],h[k+1],u-i),lerp(h[k+n+1],h[k+n+2],u-i),v-j);
 return b.asset?z:z*b.dz;
}
function landReading(x,lat,island=false){
 const b=finestMesh(x,lat);
 if(!soundings||!b||b.size>1)return ['这里是陆地',island==='amur'?'江中岛屿，请点选周围的水面':island?'湖中岛屿，请点选周围的水面':'此处只有概览地形，无法可靠估计海拔'];
 const h=sampleField(b,x,lat);
 if(h===null)return failures.has('mesh_'+b.key)?['近景地形未载入','请检查网络并重试']:['读取地表高程…',''];
 const step=b.d>=512?10:b.d>=256?20:50;
 const z=Math.round(h/step)*step,source=b.source;
 const value=z?'海拔约 '+z.toLocaleString('zh-CN')+' 米':'接近海平面';
 return ['陆地 · '+value,(source?'GLO-'+source:'地形网格')+' · 最细约 '+distText(111.195/b.d)+
  ' · 现代地表，可能含林冠和建筑'];
}
function lakeReading(mode,x,y){
 let match=null,q=0,edge=false;
 if(mode===0)for(const b of channels){
  if(x>=b.w&&x<=b.e&&y>=b.s&&y<=b.n&&checkWater.isPointInPath(b.p,x,-y,'evenodd'))
   return [b.name+' · 暂无河深数据',b.note||'USGS 现代河面 · 水位基准沿河变化，未套用相邻湖深'];
 }
 if(mode===0)for(const b of surveyLakes.values()){
  if(x<b.w||x>b.e||y<b.s||y>b.n)continue;
  const item=cache.get(b.asset);
  if(!item)return failures.has(b.asset)?['测深资料未载入','请检查网络并重试']:['读取湖底测深…',''];
  const m=surveyDepth(b,item.grid,x,y);
  if(m===null){edge=true;continue}
  const depth=m<2?'浅水区':m<30?'约 '+Math.round(m)+' 米':'约 '+Math.round(m/5)*5+' 米';
  return [b.name+' · '+depth,'NOAA NCEI'+(b.draft?' 草案':'')+' · 本湖低水位基准 · 网格'+b.stepText];
 }
 for(const b of basinBlocks.values()){
  if(b.mode!==mode||x<b.w||x>b.e||y<b.s||y>b.n)continue;
  const z=sampleField(b,x,y);
  if(z===null)return failures.has(b.asset)?['湖泊资料未载入','请检查网络并重试']:['读取湖盆资料…',''];
  if(z>q){match=b;q=z}
 }
 if(!match)return edge?['近岸或测深缺失','五大湖测深网格未覆盖这里，未推算米数']:['湖岸附近','边缘或小水面，暂无可靠深浅资料'];
 if(match.kind==='occurrence'){
  const level=q>=160?'常见水面':q>=100?'水面涨落区':'季节淹水区';
  return [match.name+' · '+level,'1984–2024 年水面出现频率示意，颜色越深越常被水覆盖。未测定水深，明代湖岸待考。'];
 }
 const type={ancient:'1519 年古湖岸 · 岸距示意',shape:'岸距示意 · 未采用实测湖深',
   high:'高水位情景 · 湖盆模型与复原地形',model:'现代湖盆模型 · GLOBathy'}[match.kind];
 const label=q<38?'浅水':q<91?'较浅':q<142?'中等':'较深';
 const name=({'Lago de Nicaragua':'尼加拉瓜湖','Lago de Managua':'马那瓜湖'})[match.name]||match.name||'湖泊';
 return [name+' · '+label,type+'，仅限湖内比较'];
}
function marineReading(x,y){
 const tx=Math.floor((x+180)/oSpan),ty=clamp(Math.floor((180-y)/oSpan),0,31);
 for(const n of [512,256,128,32]){
  const b=oceanBlocks.get(oKey(tx,ty,n));if(!b)continue;
  const q=sampleField(b,x,y);
  if(q===null)return failures.has(b.asset)?['海深资料未载入','请检查网络并重试']:['读取海底地形…',''];
  const h=metresAt(q);
  if(h<6)break;
  const step=h>=1000?100:h>=200?50:10;
  const spacing=(111.195/b.d)*Math.cos(latOf(y)*rad);
  const approx=spacing<1.86?'1.85':spacing.toFixed(1);
  return ['海深约 '+(Math.round(h/step)*step).toLocaleString('zh-CN')+' 米',
    'ETOPO 2022 · 最细间距约 '+approx+' 公里，非航海测深'];
 }
 return ['近岸水域','海陆边缘或数据不足，无法可靠估深'];
}
function readingAt(point,v){
 const x=wrap(point[0]),y=merc(point[1]),c=checkWater;
 if(!lastData)return ['正在载入水系',''];
 if(lastData.coastPending||lastData.land.some(([rows])=>!rows))return failures.size?
  ['岸线资料未载入','请检查网络并重试']:['正在载入海岸线',''];
 const land=lastData.land.some(([rows])=>{
  const r=rows?.[0];
  if(!r?.cells)return r&&c.isPointInPath(r.p,x,-y,'evenodd');
  // The even-odd fill rule still spans the whole grid, including holes.
  let inCell=false;
  for(const p of r.cells)if(c.isPointInPath(p.p,x,-y,'evenodd'))inCell=!inCell;
  return inCell;
 });
 const historic=cityReading(point,v,c)||huangReading(x,y,v);
 if(historic)return historic;
 if(!land&&lastData.shelves&&c.isPointInPath(lastData.shelves.p,x,-y,'evenodd'))
  return ['南极地区 · 冰架','浮在海上的大陆冰体，未提供冰厚或冰下水深'];
 if(!land)return marineReading(x,y);
 if(point[1]<-60)return ['南极地区 · 陆地','陆地与浮冰架分层绘制，仅提供概览岸线，暂无近景高程'];
 const packet=x>=0?'water_2_0':point[1]>33?'water_3_0':null;
 if(L.waters&&packet&&!cache.has(packet))return failures.has(packet)?
  ['湖岸资料未载入','请检查网络并重试']:['正在载入湖岸',''];
 if(L.waters&&modern()&&!globalPaths.water.rows[2])return failures.has('water_1_0')?
  ['现代水面未载入','请检查网络并重试']:['正在载入现代水面',''];
 if(L.waters)for(const m of waterModes()){
  const row=globalPaths.water.rows[m];
  if(row&&c.isPointInPath(row.p,x,-y,'evenodd'))return lakeReading(m,x,y);
  if(row?.islands&&c.isPointInPath(row.islands,x,-y,'evenodd'))return landReading(x,point[1],true);
 }
 if(L.waters&&c.isPointInPath(amurIsland,x,-y,'evenodd'))return landReading(x,point[1],'amur');
 if(c.isPointInPath(lakeIslands,x,-y,'evenodd'))return landReading(x,point[1],true);
 const pan=panReading(c,x,y,v);if(pan)return pan;
 if(L.streams)for(const tolerance of [1,5,11]){
  const head=headwaterAt(c,v,x,y,tolerance);if(head)return head;
  if(basinVisible(v))for(const row of inflows){
   if(v.z<row.level)continue;
   c.lineWidth=(2.4+tolerance)/v.k;
   if(c.isPointInStroke(row.p,x,-y))return [row.area+'来水 · 入湖方向示意','依据现代河谷与复原湖岸推绘，古河口和河深不详'];
  }
  for(const [rows] of lastData.rivers)if(rows)for(const key in rows){
   const w=riverWidth(v.z,key);if(!w)continue;
   c.lineWidth=(w+tolerance)/v.k;
   const row=rows[key],{runoff}=row;
   if(L.runoff&&runoff&&(riverHit(c,runoff,x,y)||runoff.parts&&
     Object.values(runoff.parts).some(part=>riverVisible(part,v.z)&&riverHit(c,part,x,y))))
    return ['尤卡坦洼地 · 推测汇流线','虚线按地势推算。是否有明水、何时有水尚不确定，不能据此判断河深。'];
   let hit=riverHit(c,row,x,y);
   if(row.parts)for(const part of Object.values(row.parts)){
    if(!riverVisible(part,v.z)||!riverHit(c,part,x,y))continue;
    if(part.basin)return saltReading(part.basin);
    hit=true;
   }
   if(!hit)continue;
   if(+key===3004)return ['辽河故道 · 弘治时流向示意','辽河向南汇入今大辽河一带，向海州卫西南入海。河槽与海岸均有变迁，图上接点为概略位置。'];
   if(+key===1104&&x>121&&x<123&&point[1]>40&&point[1]<42)
    return ['辽河 · 现代入海方向','清末水流分向双台子河。20 世纪中叶外辽河截流后，干流经今盘锦一带入海。'];
   if(key>=2000)return ['塔巴斯科湿地 · 河道推定','地形与现代水面不一致。切换「现代地理对照」看现今水道'];
   return ['河道 · 暂无测深数据','线宽区分主流与支流。浅蓝色不代表米数'];
  }
 }
 return landReading(x,point[1]);
}
function updateSounding(v=screenCamera()){
 const mark=$('depthMark');
 if(depthPoint){
  const [x,y]=xy(v,depthPoint);
  mark.hidden=!inView(v,x,y);
  mark.style.transform='translate('+x+'px,'+y+'px)';
  if(!mark.hidden&&(depthVersion!==version||depthZoom!==v.z||depthVersion<0)&&!(panActive||quick||anim)){
   const [name,note]=readingAt(depthPoint,v);
   $('depthName').textContent=name;$('depthNote').textContent=note;
   depthVersion=version;depthZoom=v.z;
  }
 }
}
function beginDepth(point=null,origin=null){
 if(L.base==='satellite'){toast('请先切换到地形或简洁地图。');return}
 if(quiet)readingMode(false);
 pause();finishMeasure(false);clearSearch();cancelTap();L.bathymetry=true;
 probeLandmark=origin;depthPoint=point;depthVersion=-1;soundings=true;closePanel();
 $('depthBox').hidden=false;$('depthMark').hidden=true;$('tip').hidden=true;
 $('depthName').textContent='点选陆地或水面';
 $('depthNote').textContent='近景可查海拔，海洋和北美五大湖可查水深。洞庭湖、鄱阳湖看水面涨落，其他湖看相对深浅。';
 if(point){
  const v=screenCamera(),[x,y]=xy(v,point);
  if(!inView(v,x,y)||y>H-$('depthBox').offsetHeight-48)fly(aimed(point[0],merc(point[1]),cam.z));
 }
 atlas.classList.add('sounding');invalidate();
}
function endDepth(repaint=true){
 if(!soundings)return;
 const origin=probeLandmark;probeLandmark=null;
 cancelTap();soundings=false;depthPoint=null;depthField=null;
 $('depthBox').hidden=$('depthMark').hidden=true;atlas.classList.remove('sounding');
 if(repaint&&origin){inspectLandmark(origin.id,true,true);return}
 if(repaint){renderCard();invalidate(2)}
 if(origin?.modern)invalidate();
}
