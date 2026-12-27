// Bathymetry lives in a separate TIN. The coastline, island holes and the
// historical/modern lake rings are always supplied by the vector layer.
const oceanBlocks=new Map(),basinBlocks=new Map(),oSpan=360/32;
const oKey=(x,y,div)=>'ocean_'+mod(x,32)+'_'+y+'_'+div;
for(const [tx,ty,div,count] of D.ocean||[]){
 const asset=oKey(tx,ty,div),w=tx*oSpan-180,n=180-ty*oSpan;
 oceanBlocks.set(asset,{asset,tx,ty,div,count,w,n,e:w+oSpan,s:n-oSpan,d:div/oSpan,pad:1,ocean:true});
}
for(const [i,name,mode,w,s,e,n,div,count,kind,models] of D.basins||[]){
 const asset='basin_'+i;
 basinBlocks.set(asset,{asset,name,mode,w,s,e,n,div,count,kind,models,d:div/(e-w),pad:1});
}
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
const seaTints=gradient([[0,202,240,245],[55,169,227,237],[200,137,210,237],
 [1000,119,191,236],[2200,103,174,229],[4000,85,151,215],[6500,67,128,199],[9000,51,101,175]],true);
const lakeTints=gradient([[0,190,235,249],[45,168,223,248],[110,126,199,241],[200,77,161,225]],false);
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
function waterTexture(b,n,h){
 const img=document.createElement('canvas'),w=n+2,step=n+1,marine=b.ocean;
 img.width=img.height=w;
 const ctx=img.getContext('2d'),data=ctx.createImageData(w,w),px=data.data;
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
 const rgba=new Uint32Array(px.buffer);
 for(let row=w;row<(n+1)*w;row+=w){
  rgba[row]=rgba[row+1];rgba[row+w-1]=rgba[row+w-2];
 }
 rgba.copyWithin(0,w,2*w);rgba.copyWithin((n+1)*w,n*w,(n+1)*w);
 ctx.putImageData(data,0,0);
 return img;
}
function oceanList(v){
 const list=[],levels=[[512,5.61],[256,4.44],[128,2.98],[32,0]];
 for(let y=Math.max(0,Math.floor((180-v.n)/oSpan));y<=Math.min(31,Math.floor((180-v.s)/oSpan));y++)
  for(let x=Math.floor((v.l+180)/oSpan);x<=Math.floor((v.e+180)/oSpan);x++){
   for(const [div,minZoom] of levels){
    if(div>32&&v.z<=minZoom)continue;
    const b=oceanBlocks.get(oKey(x,y,div));
    if(!b||failures.has(b.asset))continue;
    const f=div===32?1:clamp((v.z-minZoom)/.84,0,1),off=(x-b.tx)*oSpan;
    const item=asset(b.asset,-13+Math.log2(div)+Math.hypot((b.w+b.e)*.5+off-v.x,(b.n+b.s)*.5-v.y)*.05);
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
function basinList(v){
 const list={},modes=waterModes();
 if(L.waters)for(const b of basinBlocks.values()){
  if(!modes.includes(b.mode)||b.s>=v.n||b.n<=v.s)continue;
  const extent=Math.max(b.n-b.s,b.e-b.w)*v.k;
  if(extent<4)continue;
  for(const off of copies(v,b.w,b.e)){
   const item=asset(b.asset,extent>32?-9:8);
   if(item?.img)(list[b.mode]??=[]).push([b,off,item.img,clamp((extent-4)/8,0,1)]);
  }
 }
 return list;
}
// Cartographic rank only. Widths and colours are not soundings.
const riverTints=['','#80bde1','#63b4e3','#459ede','#2d8bd6','#1f74bc'];
function riverWidth(z,key){
 const level=key%100;
 if((key>=2000&&modern())||(key%200>=100&&!modern())||z+.16<level)return 0;
 const flow=Math.floor(key/200)%10,base=clamp((z-level)*.21+.79,.79,3.8);
 return depthEnabled()&&flow?base*(.84+.125*flow)+clamp((z-8)*.16,0,1.1)*Math.max(0,flow-2):base;
}
let soundings=false,depthPoint=null,depthField=null,depthVersion=-1,depthZoom=-1;
const checkWater=document.createElement('canvas').getContext('2d');
checkWater.lineCap=checkWater.lineJoin='round';
function sampleWater(b,x,y){
 if(depthField?.b!==b){
  const block=webEdition?groupBlock(b.asset):null;
  if(webEdition&&!block){requestDepth(b.asset);return null}
  depthField={b,h:unpackMesh(b,0,true,block)};
 }
 const n=b.div,u=clamp((x-b.w)*n/(b.e-b.w),0,n),v=clamp((b.n-y)*n/(b.n-b.s),0,n);
 const i=Math.min(n-1,Math.floor(u)),j=Math.min(n-1,Math.floor(v)),k=j*(n+1)+i;
 const h=depthField.h;
 return lerp(lerp(h[k],h[k+1],u-i),lerp(h[k+n+1],h[k+n+2],u-i),v-j);
}
function lakeReading(mode,x,y){
 let match=null,q=0;
 for(const b of basinBlocks.values()){
  if(b.mode!==mode||x<b.w||x>b.e||y<b.s||y>b.n)continue;
  const z=sampleWater(b,x,y);
  if(z===null)return failures.has(b.asset)?['湖泊资料未载入','请检查网络并重试']:['读取湖盆资料…',''];
  if(z>q){match=b;q=z}
 }
 if(!match)return ['湖岸附近','边缘或小水面，暂无可靠深浅资料'];
 const type={ancient:'1519 年古湖岸 · 岸距示意',shape:'岸距示意 · 无实测湖深',
   high:'高水位情景 · 湖盆模型与复原地形',model:'现代湖盆模型 · GLOBathy'}[match.kind];
 const label=q<38?'浅水':q<91?'较浅':q<142?'中等':'较深';
 const name=({'Lago de Nicaragua':'尼加拉瓜湖','Lago de Managua':'马那瓜湖'})[match.name]||match.name||'湖泊';
 return [name+' · '+label,type+'，仅限湖内比较'];
}
function marineReading(x,y){
 const tx=Math.floor((x+180)/oSpan),ty=clamp(Math.floor((180-y)/oSpan),0,31);
 for(const n of [512,256,128,32]){
  const b=oceanBlocks.get(oKey(tx,ty,n));if(!b)continue;
  const q=sampleWater(b,x,y);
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
 if(lastData.land.some(([rows])=>!rows))return ['正在载入海岸线',''];
 const land=lastData.land.some(([rows])=>rows?.[0]&&c.isPointInPath(rows[0].p,x,-y,'evenodd'));
 if(!land)return marineReading(x,y);
 if(L.waters)for(const m of waterModes()){
  const row=globalPaths.water.rows[m];
  if(row&&c.isPointInPath(row.p,x,-y,'evenodd'))return lakeReading(m,x,y);
 }
 if(L.streams)for(const tolerance of [1,5,11]){
  if(basinVisible(v))for(const row of inflows){
   if(v.z<row.level)continue;
   c.lineWidth=(2.4+tolerance)/v.k;
   if(c.isPointInStroke(row.p,x,-y))return [row.area+'来水 · 入湖方向示意','依据现代河谷与复原湖岸推绘，古河口和河深不详'];
  }
  for(const [rows] of lastData.rivers)if(rows)for(const key in rows){
   const w=riverWidth(v.z,key);if(!w)continue;
   c.lineWidth=(w+tolerance)/v.k;
   if(!c.isPointInStroke(rows[key].p,x,-y))continue;
   if(key>=2000)return ['塔巴斯科湿地 · 河道推定','地形与现代水面不一致。切换「现代地理对照」看现今水道'];
   const rank=Math.floor(key/200)%10;
   return [rank?'河道 · 制图等级 '+rank+' / 5':'河道位置示意','河宽和颜色表示图上层级，不能据此推断流量或水深'];
  }
 }
 return ['这里是陆地','请点选海面、湖泊或河道，可放大后再试'];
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
function beginDepth(){
 if(L.base==='satellite'){toast('请先切换到地形或简洁地图。');return}
 if(quiet)readingMode(false);
 pause();finishMeasure(false);clearSearch();cancelTap();L.bathymetry=true;
 depthPoint=null;depthVersion=-1;soundings=true;closePanel();
 $('depthBox').hidden=false;$('depthMark').hidden=true;$('tip').hidden=true;
 $('depthName').textContent='点选水面查看深浅';
 $('depthNote').textContent='海深为估算，湖泊看相对深浅，河流按制图等级显示';
 atlas.classList.add('sounding');invalidate();
}
function endDepth(repaint=true){
 if(!soundings)return;
 cancelTap();soundings=false;depthPoint=null;depthField=null;
 $('depthBox').hidden=$('depthMark').hidden=true;atlas.classList.remove('sounding');
 if(repaint){renderCard();invalidate(2)}
}
