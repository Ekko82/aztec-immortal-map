// The payload is a conforming, adaptive triangular surface, with two root
// faces per block. Edges have a shared split flag and optional elevation vertex.
// Contours are intersections with faces, not embedded lines from the HD atlas.
const blocks=new Map(), levels=[10,2.5,5,1.25,1,.5,.25,.125,.08];
// A 0.08° inset is not exactly representable as a binary fraction.
// Keep its key identical for a direct lookup and a walk through adjacent cells.
const tileOf=(x,y,size)=>size===.08
 ?Math.round(wrap(x)*100)/100+'_'+Math.round(y*100)/100+'_'+size
 :wrap(x)+'_'+y+'_'+size;
for (const [i,[x,y,size,n,dz,tol,count]] of D.mesh.entries()) {
 const key=tileOf(x,y,size);
 blocks.set(key,{key,source:D.detail[i],w:x,s:merc(y),e:x+size,n:merc(y+size),south:y,size,div:n,d:n/size,pad:1,dz,tol,count});
}
for(const [key,mask] of Object.entries(D.groundRims||{})){
 const b=blocks.get(key);
 if(b)b.groundRim=mask;
}
// The geographic lookup now owns these rows. A saved HTML uses the original
// embedded directory, so it never needs a second copy of the decoded index.
D.mesh=true;D.detail=D.groundRims=null;
function finestMesh(lon,lat){
 let best;
 for(const s of [.08,.125,.25,.5,1,1.25,5,2.5,10]){
  const block=blocks.get(tileOf(Math.floor(wrap(lon)/s+1e-10)*s,Math.floor(lat/s+1e-10)*s,s));
  if(block&&s<=1)return block;
  if(block&&(!best||block.d>best.d))best=block;
 }
 return best;
}
// The most detailed mesh may still be fading in, or at its feathered
// boundary. Report the level contributing the most colour at this point.
function visibleDensity(lon,lat){
 const x=wrap(lon),layers=lastData?.terrain||[];
 let d=0,weight=0,through=1;
 for(let i=layers.length-1;i>=0&&through>.001;i--){
  const [b,,,opacity]=layers[i];
  if(x<b.w||x>=b.e||lat<b.south||lat>=b.south+b.size)continue;
  surfaceRim(b);
  let alpha=opacity;
  if(b.rim){
   const u=(x-b.w)/b.size,v=(lat-b.south)/b.size;
   let margin=1;
   for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++){
    if(!(b.rim&(1<<((dy+1)*3+dx+1))))continue;
    margin=Math.min(margin,Math.hypot(dx<0?u:dx>0?1-u:0,dy<0?v:dy>0?1-v:0));
   }
   const f=Math.min(1,margin/featherWidth(b.size));
   alpha*=f*f*(3-2*f);
  }
  if(through*alpha>weight){d=b.d;weight=through*alpha}
  through*=1-alpha;
 }
 return d;
}
function meshSource(lon,lat,visible){
 const block=finestMesh(lon,lat);
 if(!block)return '矢量海岸与水域';
 const d=visible&&L.base==='terrain'?visibleDensity(lon,lat):0;
 const here=d&&d<block.d?'当前层约 '+distText(111.195/d)+' · ':'';
 const label=block.source?'GLO-'+block.source+' 三角网':block.size===1.25?'ETOPO 2022 三角网':'三角网';
 return here+label+' · 此处最细约 '+distText(111.195/block.d);
}
function expand(key,block,transient=false){
 const b=block||bytes(key),size=new DataView(b.buffer,b.byteOffset,4).getUint32(0,true);
 if((b[3]===128||b[3]===129)&&key.startsWith('mesh_'))return expandSurface(b);
 // Some decoded arrays feed workers or long-lived water grids, so only
 // opt in when the caller consumes the bytes synchronously.
 return atlasInflate(b.subarray(4),transient?scratchBytes(size):new Uint8Array(size));
}
function unpackMesh(b,interval=0,fieldOnly=false,block=null/*@site*/,target=null/*@end*/) {
 releaseWhenIdle();
 const raw=expand(b.asset||'mesh_'+b.key,block,true);
 if(!fieldOnly&&!interval&&!b.asset)surfaceRim(b);
 const result=meshFaces(b,raw,interval,fieldOnly);
 if(b.asset||fieldOnly||interval)return result;
 if(target)rememberShade(target,result.img,packColours(result.img.rgba)); // @site
 return installSurface(result);
}
// Keep the transferable part self-contained. Worker and main thread use
// the same closure, including when the release compiler renames local variables.
function terrainKernel({clamp,lerp,rad,merc,latOf}){
 // A kernel handles one tile synchronously. Reuse its working planes across
 // tiles, never the depth grid or the rim samples retained by a caller.
 let planes={};
 function plane(name,Type,length,reset=false){
  let a=planes[name];
  if(!a||a.length<length)a=planes[name]=new Type(length);
  else if(reset)a.fill(0,0,length);
  return a.length===length?a:a.subarray(0,length);
 }
 function releasePlanes(){planes={}}
 function scratchBytes(size){return plane('stream',Uint8Array,size)}
 // Both range codecs restore the original TIN byte stream. The second
 // length is the land-class tail for 128, or the full vertex count for 129.
 function expandSurface(data,tile=null){
  const size=data[0]+(data[1]<<8)+(data[2]<<16);
  const tree=data[3]===129,entries=data[7]+(data[8]<<8)+(data[9]<<16);
  const tail=tree&&!(data[6]&2)?0:entries;
  if(size<7||size>400000||tail>size-4||data.length<14)throw Error('Invalid surface sizes');
  const result=plane('stream',Uint8Array,size,true),stop=size-tail;
  result.set(data.subarray(4,7));
  const forest=result[2]&1;
  if(Boolean(result[2]&2)!==Boolean(tail))throw Error('Invalid surface classes');
  const model=plane('model',Uint16Array,4096).fill(2048);
  let next=14,code=new DataView(data.buffer,data.byteOffset+10,4).getUint32(0),range=4294967295;
  function bit(index,rate=5){
   const p=model[index],span=Math.imul(range>>>12,p)>>>0;
   const yes=code<span;
   if(yes){model[index]=p+((4096-p)>>rate);range=span}
   else{model[index]=p-(p>>rate);range-=span;code-=span}
   while(range<16777216){
    if(next>=data.length)throw Error('Truncated surface');
    code=((code<<8)|data[next++])>>>0;range=(range<<8)>>>0;
   }
   return yes?1:0;
  }
  // Contexts for split flags, forest cover, and length of the height residual.
  if(tree){
   const depth=result[0],ground=result[2]&2;
   if(depth<1||depth>8||!result[1]||result[2]>3)throw Error('Invalid terrain parameters');
   const n=1<<depth,stride=n+1,last=stride*stride-1;
   if(entries<4||entries>Math.min(last+1,stop-3))throw Error('Invalid surface count');
   // Keep the field we just decoded when the caller only needs lighting.
   // This avoids a second traversal and rebuilding a stream of vertex deltas.
   const direct=tile&&!ground, state=plane('flags',Uint8Array,last+1,true);
   const height=direct?plane('height',Float32Array,last+1,true):plane('delta',Int32Array,last+1,true);
   const cover=direct?plane('forest',Float32Array,last+1,!forest):null;
   let faces=2;
   let pos=3,verts=0,prev=0,power=8;
   // Low bits of state: unseen, omitted, retained, or required by a
   // neighbouring triangle. The other bits hold canopy and land class.
   function take(m,a,b,c,level){
    const col=m%stride,edge=m<=n||m>=last-n||col===0||col===n;
    const d=edge?m:a+b-c,opposite=state[d]&3,known=opposite===2;
    if(level&&state[m]!==3){
     const context=edge?72:8*Math.min(level,8)+4*known+Math.min(3,power>>2);
     if(opposite===1||!bit(context,4)){state[m]=1;pos++;return}
    }
    if(!edge&&!opposite)state[d]=3;
    if(verts>=entries)throw Error('Excess terrain vertices');
    let v=0,g=0;
    if(forest){
     let tip=(state[c]>>2)&3;
     if(known)tip=(tip+((state[d]>>2)&3)+1)>>1;
     const pair=((state[a]>>2)&3)+((state[b]>>2)&3);
     const ctx=128+3*(4*pair+tip),high=bit(ctx,4);
     v=high*2+bit(ctx+1+high,4);
    }
    const group=level?4*Math.min(7,power>>2)+Math.min(4,level)-1:32;
    const ctx=256+24*group;
    let k=0;
    while(bit(ctx+k))if(++k>21)throw Error('Invalid terrain residual');
    power+=k-((power+1)>>2);
    const base=height[a]+height[b],pred=known?(base+height[c]+height[d]+1)>>2:base>>1;
    const low=1088+24*Math.min(k,17);
    let value=1;
    for(let h=k-1;h>=0;h--)value=value*2+bit(low+h,6);
    value--;
    height[m]=pred+((value>>1)^-(value&1));
    const delta=height[m]-(base>>1);
    let q=(delta<<1)^(delta>>31);
    if(forest)q=q*4+v;
    q++;
    if(ground){
     const left=state[a]>>4,right=state[b]>>4;
     const base=1536+64*(left===right?left:prev)+16*v;
     let node=1;
     for(let h=0;h<4;h++)node=node*2+bit(base+node,4);
     result[stop+verts]=prev=g=node-16;
    }
    state[m]=2|(v<<2)|(g<<4);
    verts++;
    if(q>=2097152)throw Error('Invalid terrain vertex');
    if(direct){
     if(forest)cover[m]=v/3;
     pos+=q<128?1:q<16384?2:3;
    }else{
     while(q>=128){result[pos++]=128+(q&127);q>>>=7}
     result[pos++]=q;
    }
   }
   function visit(a,b,c,level){
    const m=(a+b)>>1;
    if(!state[m]||state[m]===3)take(m,a,b,c,level);
    if((state[m]&3)===2){
     faces++;
     if(level===1)return;
     visit(c,a,m,level-1);
     visit(b,c,m,level-1);
    }
   }
   for(const i of [0,n,last,last-n])take(i,i,i,i,0);
   visit(0,last,n,2*depth);
   visit(last,0,last-n,2*depth);
   if(pos!==stop||verts!==entries||next!==data.length)throw Error('Incorrect surface length');
   if(direct){
    if(verts!==tile.count||n!==tile.div)throw Error('Incorrect mesh '+tile.key);
    return paintField(tile,n,result[1],forest,state,height,cover,null,false,verts,faces);
   }
   return result;
  }
  let flags=0,previous=0,energy=8,i=3;
  while(i<stop){
   const split=bit(flags);flags=(2*flags+split)&127;
   if(!split){i++;continue}
   if(forest){
    const group=1024+previous*3,high=bit(group);
    previous=(previous*4+high*2+bit(group+1+high))&15;
   }
   const len=1408+24*Math.min(12,energy>>2);
   let k=0;
   while(bit(len+k))if(++k>21)throw Error('Invalid surface height');
   energy+=k-((energy+1)>>2);
   let value=1;
   const base=2290+24*Math.min(k,17);
   for(let j=k-1;j>=0;j--)value=value*2+bit(base+j,6);
   let q=forest?(value-1)*4+(previous&3)+1:value;
   while(q>=128){result[i++]=128+(q&127);q>>>=7}
   result[i++]=q;
  }
  if(i!==stop)throw Error('Misaligned surface fields');
  previous=0;
  for(;i<size;i++){
   let a=1;
   for(let j=0;j<4;j++)a=a*2+bit(3072+previous*16+a);
   result[i]=previous=a-16;
  }
  if(next!==data.length)throw Error('Incorrect surface length');
  return result;
 }
 // The last run in a northern block contains one observed class per vertex.
 // Mix colours, never numerical class IDs. An ice/rock edge cannot turn into
 // shrubland just because a triangle crosses it.
 const groundColours=[
  [215,214,202,.76], [156,190,156,.59], [190,199,163,.84],
  [210,207,173,.91], [203,199,191,.95], [242,248,253,1],
  [184,201,174,.88], [217,212,199,.96], [209,202,181,.92]
 ];
 function meshFaces(b,raw,interval=0,fieldOnly=false){
  const depth=raw[0]*2,n=1<<raw[0],dz=raw[1],forested=raw[2]&1,withGround=raw[2]&2,stride=n+1,last=stride*stride-1;
  const status=plane('flags',Uint8Array,last+1,true);
  const height=fieldOnly?new Float32Array(last+1):plane('height',Float32Array,last+1);
  const forest=plane('forest',Float32Array,last+1,!forested);
  const end=raw.length-(withGround?b.count:0);
  const ground=withGround&&!interval&&!fieldOnly?plane('ground',Float32Array,(last+1)*4):null;
  let pos=3,verts=4,faces=0,lines=0,biome=end;
  const take=()=>{let r=raw[pos++];if(r<128)return r;
   let t=raw[pos++];r=(r&127)+((t&127)<<7);if(t>=128)r+=raw[pos++]<<14;return r};
  function vertex(i,q,predict) {
   q-=1;
   if(forested){forest[i]=(q&3)/3;q>>=2}
   height[i]=predict+((q>>>1)^-(q&1));
   if(ground){
    const code=raw[biome++],swatch=groundColours[code],j=i*4;
    const lat=b.south+b.size*(1-Math.floor(i/stride)/n);
    let strength=code===5?1:swatch[3]*clamp((lat-42)*.1,0,1);
    // A rim-only stream stores padding zeros between observed edges.
    // Keep measured colours (including ordinary soil on surveyed sheets).
    if(!code&&b.groundRim!=null){
     const m=b.groundRim,x=i%stride,y=Math.floor(i/stride);
     const dist=Math.min(m&1?y:n,m&2?n-y:n,m&4?x:n,m&8?n-x:n);
     const p=Math.min(1,4*dist/n);
     strength*=1-p*p*(3-2*p);
    }
    ground[j]=swatch[0]*strength;ground[j+1]=swatch[1]*strength;
    ground[j+2]=swatch[2]*strength;ground[j+3]=strength;
   }
   status[i]=2;
  }
  for(const i of [0,n,last,last-n])vertex(i,take(),0);
  const rows={};
  function intersection(a,d,c) {
   let ha=height[a]*dz,hd=height[d]*dz,hc=height[c]*dz;
   if(ha>hd){let u=a;a=d;d=u;u=ha;ha=hd;hd=u}
   if(hd>hc){let u=d;d=c;c=u;u=hd;hd=hc;hc=u}
   if(ha>hd){let u=a;a=d;d=u;u=ha;ha=hd;hd=u}
   const first=Math.max(interval,Math.ceil(ha/interval)*interval);
   if(first>=hc)return;
   const step=b.size/n;
   const ax=a%stride,ay=(a/stride)|0,dx=d%stride,dy=(d/stride)|0,cx=c%stride,cy=(c/stride)|0;
   for(let h=first;h<hc;h+=interval) {
    const t=(h-ha)/(hc-ha), from=h<hd,u=from?(h-ha)/(hd-ha):(h-hd)/(hc-hd);
    const x=b.w+lerp(ax,cx,t)*step,y=-merc(b.south+b.size-lerp(ay,cy,t)*step);
    const xx=b.w+(from?lerp(ax,dx,u):lerp(dx,cx,u))*step;
    const yy=-merc(b.south+b.size-(from?lerp(ay,dy,u):lerp(dy,cy,u))*step);
    const row=rows[h]??={p:new Path2D(),marks:[],i:0};
    row.p.moveTo(x,y);row.p.lineTo(xx,yy);lines+=2;
    if(h%500===0&&++row.i%75===9)row.marks.push([x,y,h]);
   }
  }
  function visit(a,d,c,k) {
   if(k){
    const m=(a+d)>>1;
    if(!status[m]){
     const tok=take();
     if(tok){vertex(m,tok,(height[a]+height[d])>>1);verts++}
     else status[m]=1;
    }
    if(status[m]===2){
     visit(c,a,m,k-1);visit(d,c,m,k-1);return;
    }
   }
   faces++;
   if(interval)intersection(a,d,c);
  }
  visit(0,last,n,depth);visit(last,0,last-n,depth);
  if(pos!==end||verts!==b.count||ground&&biome!==raw.length)throw Error('Incorrect mesh '+(b.asset||b.key));
  if(interval)return {rows,count:lines};
  return paintField(b,n,dz,forested,status,height,forest,ground,fieldOnly,verts,faces);
 }
 function paintField(b,n,dz,forested,status,height,forest,ground,fieldOnly,verts,faces){
  const stride=n+1;
  // Rasterize the face planes only for a transient lighting buffer. At each
  // unsplit midpoint the two endpoints give the exact height on that edge.
  const mix=(m,delta)=>{
   if((status[m]&3)===2)return;
   height[m]=(height[m-delta]+height[m+delta])*.5;
   if(forested)forest[m]=(forest[m-delta]+forest[m+delta])*.5;
   if(ground){
    const j=m*4,k=delta*4;
    for(let i=j;i<j+4;i++)ground[i]=(ground[i-k]+ground[i+k])*.5;
   }
  };
  for(let h=n>>1;h>0;h>>=1){
   const step=h*2;
   for(let y=h;y<n;y+=step)for(let x=h;x<n;x+=step)
     mix(y*stride+x,(((x^y)&step)?stride-1:stride+1)*h);
   for(let y=0;y<=n;y+=step)for(let x=h;x<n;x+=step)mix(y*stride+x,h);
   for(let y=h;y<n;y+=step)for(let x=0;x<=n;x+=step)mix(y*stride+x,h*stride);
  }
  if(fieldOnly)return height;
  if(b.asset)return {img:waterTexture(b,n,height,plane('colour',Uint8ClampedArray,(n+2)**2*4,true)),vertices:verts,faces};
  return {img:lightMesh(b,n,dz,height,forest,ground),vertices:verts,faces};
 }
 function surfaceRows(b,n){
  return Math.min(n*3,Math.max(n,Math.round((b.n-b.s)/b.size*n)));
 }
 function lightMesh(b,n,dz,height,forest,ground) {
  const stride=n+1;
  const img={};
  const rows=surfaceRows(b,n);
  img.width=n+2;img.height=rows+2;
  const rgba=img.rgba=plane('colour',Uint8ClampedArray,img.width*img.height*4);
  const projected=rows===n?rgba:plane('project',Uint8ClampedArray,(n+2)*(n+2)*4);
  const step=111195*b.size/n, boost=clamp(1.91*(step/35)**.24,2.2,8.5);
  const gx=clamp(Math.cos((b.south+b.size*.5)*rad),.23,1);
  // The smoothing passes finish before lighting starts.
  const light=plane('light',Float32Array,stride*stride);
  const edge=(x,y)=>y*stride+x;
  const tint=[[0,214,236,205],[450,203,230,192],[1100,216,233,193],[1850,231,236,211],
              [2280,239,236,218],[2770,240,233,210],[3550,227,216,199],[4200,233,229,223],[5000,255,254,253]];
  // Adjacent face colours are averaged in linear map coordinates before
  // lighting. Both mountain shading and the original forest relief survive.
  function colourAt(a,d,channel){
   const i=a*4+channel,k=d*4+channel;
   return (ground[i]+ground[i+4]+ground[k]+ground[k+4])*.25;
  }
  // The broad northern land-cover source has 240 cells per degree.
  // Soften the colour of these cells, including the premultiplied class
  // weights. Shrink each pass near its own ends to preserve the shared
  // edge in the other direction. Heights, normals and contours stay intact.
  if(ground&&step<220){
   const detailed=(b.w>=-147&&b.w<-144&&b.south>=60&&b.south<63)||
    (b.w>=-129&&b.w<-123&&b.south>=48&&b.south<54);
   const radius=Math.min(7,Math.round((detailed?90:375)/step));
   if(radius){
    const tmp=light;
    function smooth(values,channels){
     for(let c=0;c<channels;c++){
      for(let y=0;y<=n;y++)for(let x=0;x<=n;x++){
       const i=edge(x,y),j=i*channels+c,r=Math.min(radius,x,n-x);
       let a=values[j]*(r+1);
       for(let k=1;k<=r;k++)a+=(values[j-k*channels]+values[j+k*channels])*(r+1-k);
       tmp[i]=a/((r+1)*(r+1));
      }
      for(let y=0;y<=n;y++){
       const r=Math.min(radius,y,n-y);
       for(let x=0;x<=n;x++){
        const i=edge(x,y);
        let a=tmp[i]*(r+1);
        for(let k=1;k<=r;k++)a+=(tmp[i-k*stride]+tmp[i+k*stride])*(r+1-k);
        values[i*channels+c]=a/((r+1)*(r+1));
       }
      }
     }
    }
    smooth(ground,4);smooth(forest,1);
   }
  }
  // Forest cover can be much coarser than the DEM. Blend this colour
  // channel only, preserving the common rim and every measured height.
  if(step<220&&!ground){
   const detailed=(b.w>=-105&&b.w<-96&&b.south>=18&&b.south<21)||
    (b.w>=-93&&b.w<-90&&b.south>=12&&b.south<15);
   const radius=Math.min(6,Math.round((detailed?62:240)/step));
   if(radius){
    const tmp=light;
    const tap=(i,h,values)=>{
     let a=values[i]*(radius+1);
     for(let j=1;j<=radius;j++)a+=(values[i-j*h]+values[i+j*h])*(radius+1-j);
     return a/((radius+1)*(radius+1));
    };
    for(let y=0;y<=n;y++)for(let x=radius;x<=n-radius;x++){
     const i=edge(x,y);
     tmp[i]=tap(i,1,forest);
    }
    for(let y=radius;y<=n-radius;y++)for(let x=radius;x<=n-radius;x++){
     const i=edge(x,y);
     const fade=Math.min(1,(Math.min(x,y,n-x,n-y)-radius+1)/radius);
     forest[i]=lerp(forest[i],tap(i,stride,tmp),fade);
    }
   }
  }
  // Combine normals at two distances so broad ranges remain legible in overview.
  for(let y=0;y<n;y++)for(let x=0;x<n;x++){
   const a=edge(x,y),c=a+stride,scale=dz*boost/step;
   const tx=(height[a+1]+height[c+1]-height[a]-height[c])*.5;
   const ty=(height[c]+height[c+1]-height[a]-height[a+1])*.5;
   const l=Math.max(0,x-2),r=Math.min(n,x+3),u=Math.max(0,y-2),d=Math.min(n,y+3);
   const dx=(tx*.76+(height[edge(r,y)]-height[edge(l,y)])*.54/(r-l))*scale/gx;
   const dy=(ty*.76+(height[edge(x,d)]-height[edge(x,u)])*.54/(d-u))*scale;
   const q=(.75+.505*dx+.43*dy)/Math.sqrt(1+dx*dx+dy*dy);
   light[y*n+x]=clamp((q-.75)*130,-82,33);
  }
  // A different split depth is still a neighbour. Fading both sides would
  // expose a stripe of the parent mesh. Only feather the boundary of the
  // entire coverage, including its re-entrant corners.
  const missing=(dx,dy)=>b.rim&(1<<((dy+1)*3+dx+1));
  const left=missing(-1,0),right=missing(1,0),top=missing(0,1),bottom=missing(0,-1);
  const nw=!left&&!top&&missing(-1,1),ne=!right&&!top&&missing(1,1);
  const sw=!left&&!bottom&&missing(-1,-1),se=!right&&!bottom&&missing(1,-1);
  const feather=n*featherWidth(b.size);
  for(let row=0;row<n;row++){
   const y=row;
   for(let x=0;x<n;x++){
    const a=edge(x,y),d=a+stride,j=((row+1)*img.width+x+1)*4;
    const h=(height[a]+height[a+1]+height[d]+height[d+1])*.25*dz;
    const f=(forest[a]+forest[a+1]+forest[d]+forest[d+1])*.2*clamp((4160-h)/600,0,1);
    const m=y*n+x;
    const shade=.68*light[m]+.08*(light[x>0?m-1:m]+light[x<n-1?m+1:m]+light[y>0?m-n:m]+light[y<n-1?m+n:m]);
    let k=1;while(k<tint.length-1&&h>tint[k][0])k++;
    const p=tint[k-1],q=tint[k],t=clamp((h-p[0])/(q[0]-p[0]),0,1);
    let red=lerp(lerp(p[1],q[1],t),139,f),green=lerp(lerp(p[2],q[2],t),198,f);
    let blue=lerp(lerp(p[3],q[3],t),150,f);
    if(ground){
     const original=1-colourAt(a,d,3);
     red=original*red+colourAt(a,d,0);
     green=original*green+colourAt(a,d,1);
     blue=original*blue+colourAt(a,d,2);
    }
    const snow=clamp((blue-216)*.029,0,1);
    const lightness=shade*(shade>0?1-.72*snow:1-.20*snow);
    projected[j]=red+lightness;
    projected[j+1]=green+lightness*(.97-.09*snow);
    projected[j+2]=blue+lightness*(.85-.21*snow);
    if(!b.rim){projected[j+3]=255;continue}
    const u=x+.5,v=y+.5;
    let margin=Math.min(left?u:n,right?n-u:n,top?v:n,bottom?n-v:n);
    if(nw&&u<feather&&v<feather)margin=Math.min(margin,Math.hypot(u,v));
    if(ne&&n-u<feather&&v<feather)margin=Math.min(margin,Math.hypot(n-u,v));
    if(sw&&u<feather&&n-v<feather)margin=Math.min(margin,Math.hypot(u,n-v));
    if(se&&n-u<feather&&n-v<feather)margin=Math.min(margin,Math.hypot(n-u,n-v));
    const t0=Math.min(1,margin/feather);
    projected[j+3]=255*t0*t0*(3-2*t0);
   }
  }
  // Project row centres continuously. At 80° N a single source row may
  // span many screen pixels. Do not repeat it as horizontal colour strips.
  if(projected!==rgba){
   const stride4=img.width*4;
   // The centre of the first projected row can lie between two blocks.
   // Keep just the two source rows needed for cross-boundary sampling.
   img.rims=[1,n].map(r=>projected.slice(r*stride4+4,(r+1)*stride4-4));
   for(let row=0;row<rows;row++){
    const lat=latOf(b.n-(row+.5)*(b.n-b.s)/rows);
    const y=clamp((b.south+b.size-lat)*n/b.size-.5,0,n-1);
    const base=Math.floor(y),t=y-base;
    let i=(base+1)*stride4+4,j=(row+1)*stride4+4;
    for(let k=0;k<n*4;k++,i++,j++)rgba[j]=lerp(projected[i],projected[i+stride4],t);
   }
  }
  // Start with a clamp-to-edge gutter. Adjacent meshes supply their real
  // facing texels as soon as they are ready, also when revisiting a view.
  // Keep original facing samples on close-up meshes. Averaging both
  // sides from immutable colours makes the result independent of load order.
  if(b.size<=.5){
   const stride4=img.width*4;
   if(!img.rims)img.rims=[1,n].map(r=>rgba.slice(r*stride4+4,(r+1)*stride4-4));
   img.cols=[1,n].map(x=>{
     const col=new Uint8ClampedArray(rows*4);
     const target=new Uint32Array(col.buffer),pixels=new Uint32Array(rgba.buffer);
     for(let i=0;i<rows;i++)target[i]=pixels[(i+1)*img.width+x];
     return col;
   });
  }
  const texels=new Uint32Array(rgba.buffer,0,rgba.length/4),w=img.width;
  for(let j=w;j<(rows+1)*w;j+=w){
   texels[j]=texels[j+1];texels[j+w-1]=texels[j+w-2];
  }
  texels.copyWithin(0,w,2*w);
  texels.copyWithin((rows+1)*w,rows*w,(rows+1)*w);
  return img;
 }
 // Build the same face planes and illumination off the UI thread. Keep the
 // small overview on the synchronous path. No external script or fetch.
 function featherWidth(s){
  return s===1.25?.995:s===1?.72:s===.5?.48:s<=.25?.23:s===5?.28:.29;
 }
 // Park speculative colours without a backing canvas. Consecutive pixels
 // often differ only in illumination. Encode green and the two remaining
 // differences exactly, with literal RGB / RGBA escapes and flat runs.
 function packColours(rgba){
  const bytes=plane('deltas',Uint8Array,rgba.length+5);
  let r=0,g=0,b=0,a=255,k=0,run=0;
  for(let i=0;i<rgba.length;i+=4){
   const x=rgba[i],y=rgba[i+1],z=rgba[i+2],w=rgba[i+3];
   if(x===r&&y===g&&z===b&&w===a&&run<62){run++;continue}
   if(run){bytes[k++]=191+run;run=0}
   const dg=y-g,dr=x-r-dg,db=z-b-dg;
   if(w!==a){
    bytes[k++]=255;bytes[k++]=x;bytes[k++]=y;bytes[k++]=z;bytes[k++]=w;
   }else if(dg>=-4&&dg<4&&dr>=-2&&dr<2&&db>=-2&&db<2){
    bytes[k++]=(dg+4)*16+(dr+2)*4+db+2;
   }else if(dg>=-32&&dg<32&&dr>=-8&&dr<8&&db>=-8&&db<8){
    bytes[k++]=160+dg;bytes[k++]=(dr+8)*16+db+8;
   }else{
    bytes[k++]=254;bytes[k++]=x;bytes[k++]=y;bytes[k++]=z;
   }
   if(k>=rgba.length)return null;
   r=x;g=y;b=z;a=w;
  }
  if(run)bytes[k++]=191+run;
  return bytes.slice(0,k);
 }
 function unpackColours({width,height,packed}){
  const pixels=plane('colour',Uint8ClampedArray,width*height*4);
  const out=new Uint8Array(pixels.buffer,0,pixels.length);
  let r=0,g=0,b=0,a=255,k=0;
  for(let i=0;i<packed.length;){
   const code=packed[i++];
   let run=1;
   if(code<128){
    const dg=(code>>4)-4;
    g+=dg;r+=dg+((code>>2)&3)-2;b+=dg+(code&3)-2;
   }else if(code<192){
    const dg=code-160,pair=packed[i++];
    g+=dg;r+=dg+(pair>>4)-8;b+=dg+(pair&15)-8;
   }else if(code<254)run=code-191;
   else{
    r=packed[i++];g=packed[i++];b=packed[i++];
    if(code===255)a=packed[i++];
   }
   do{out[k++]=r;out[k++]=g;out[k++]=b;out[k++]=a}while(--run);
  }
  return pixels;
 }
 function surfaceJob({data:{b,bytes,packed,spare,ahead/*@site*/,memo/*@end*/}}){
  // Finished views share the existing renderer. Only their disposable
  // readback is transferred. The original canvas remains usable on a return.
  if(!b){
   const frame=packColours(bytes);
   postMessage(frame,frame?[frame.buffer]:[]);
   return;
  }
  if(spare)planes.colour=new Uint8ClampedArray(spare);
  const item=packed&&bytes[3]===129&&!(bytes[6]&2)?
   expandSurface(bytes,b):meshFaces(b,packed?expandSurface(bytes):bytes);
  const img=item.img;
  if(ahead&&(img.packed=packColours(img.rgba))){
   delete img.rgba;
   postMessage(item,[img.packed.buffer]);
  }else if(memo&&(item.memo=packColours(img.rgba))){ // @site
   postMessage(item,[img.rgba.buffer,item.memo.buffer]); // @site
  }else postMessage(item,[img.rgba.buffer]);
 }
 return {meshFaces,expandSurface,featherWidth,surfaceJob,surfaceRows,scratchBytes,releasePlanes,unpackColours,packColours};
}
const {meshFaces,expandSurface,featherWidth,surfaceRows,scratchBytes,releasePlanes,unpackColours,packColours}=terrainKernel(projectionMath());
let planeTimer=0;
function releaseWhenIdle(){
 clearTimeout(planeTimer);
 planeTimer=setTimeout(releasePlanes,1600);
}
// Derive the eight neighbours once, without cloning the global block table.
function surfaceRim(b){
 if(b.rim!=null)return;
 b.rim=0;
 if(b.size===10)return;
 for(let y=-1;y<=1;y++)for(let x=-1;x<=1;x++){
  if(!blocks.has(tileOf(b.w+x*b.size,b.south+y*b.size,b.size)))b.rim|=1<<((y+1)*3+x+1);
 }
}
// A recently used level stays ready during a round trip. Once the reader
// stops, put only its off-screen tiles back into compact storage. Keep the
// joined gutters as drawn, including translucent shoreline samples.
function parkSurface(item/*@site*/,key/*@end*/){
 const canvas=item.img,{width,height,rims,cols}=canvas;
 // Prefer the worker's lossless colours over a GPU readback. The original // @site
 // border samples are unjoined, so link them against the next visible set. // @site
 if(webEdition){ // @site
  const raw=groupBlock(key); // @site
  const tile=raw&&paintPacket(blocks.get(key.slice(5)),raw)?.tile; // @site
  if(tile){item.img=tile;item.joined=0;canvas.width=canvas.height=1;return} // @site
 } // @site
 const ctx=canvas.getContext('2d');
 if(!ctx||ctx.isContextLost?.())return;
 let pixels;
 try{pixels=ctx.getImageData(0,0,width,height)}catch{return}
 const packed=packColours(pixels.data);
 if(!packed)return;
 item.img={width,height,rims,cols,packed};
 canvas.width=canvas.height=1;
}
function restoreSurface(item){
 if(item.img.packed){
  releaseWhenIdle();
  try{installSurface(item,unpackColours(item.img))}
  catch(error){
   // Keep the compact source if the browser temporarily refuses a canvas.
   // Allow one repaint, without a retry loop or an incomplete export.
   if(exportLock)throw error;
   if(!item.img.retry){item.img.retry=true;queueMicrotask(wakeMap)}
   return null;
  }
 }
 return item.img;
}
function installSurface(result,rgba=result.img.rgba){
 const {width,height,rims,cols}=result.img;
 const img=document.createElement('canvas');
 img.width=width;img.height=height;img.rims=rims;img.cols=cols;
 const ctx=img.getContext('2d');
 if(!ctx||ctx.isContextLost?.())throw Error('Terrain canvas unavailable');
 ctx.putImageData(new ImageData(rgba,width,height),0,0);
 result.img=img;
 return result;
}
const surfacePool=[],surfaceQueue=[];
let surfaceCode,workersOK=typeof Worker==='function';
function stopSurface(slot){
 clearTimeout(slot.timer);
 slot.worker.terminate();
 surfacePool.splice(surfacePool.indexOf(slot),1);
}
function assignSurface(slot){
 const job=surfaceQueue.shift();
 if(!job){
  slot.job=null;
  // Keep a trained worker for the first follow-up pan. Recreating a
  // worker per small batch costs more than decoding a few adjacent cells.
  slot.timer=setTimeout(()=>stopSurface(slot),3900);
  return;
 }
 clearTimeout(slot.timer);
 slot.job=job;
 try{
  const transfer=[job.msg.bytes.buffer];
  if(job.msg.b&&slot.spare){transfer.push(job.msg.spare=slot.spare);slot.spare=null}
  slot.worker.postMessage(job.msg,transfer);
  // Request another block while this worker is busy.
  if(queue.length)queueMicrotask(pump);
 }catch{noSurfaceWorker()}
}
function noSurfaceWorker(){
 workersOK=false;
 for(const slot of [...surfacePool]){
  stopSurface(slot);
  if(slot.job)slot.job.done(null);
 }
 for(const job of surfaceQueue.splice(0))job.done(null);
}
function surfaceWorker(){
 surfaceCode??=new Blob([
  "'use strict';onmessage=(",String(terrainKernel),")((",String(projectionMath),")()).surfaceJob;"
 ],{type:'text/javascript'});
 const url=URL.createObjectURL(surfaceCode);
 let worker;
 try{worker=new Worker(url)}finally{URL.revokeObjectURL(url)}
 const slot={worker};
 surfacePool.push(slot);
 worker.onerror=e=>{e.preventDefault();noSurfaceWorker()};
 worker.onmessage=e=>{
  if(!slot.job.msg.b){slot.job.done(e.data);assignSurface(slot);return}
  // putImageData copies the pixels. Transfer that same backing store back
  // to this worker only after the copy, never while a canvas is using it.
  if(webEdition)rememberShade(slot.job.target,e.data.img,e.data.img.packed||e.data.memo); // @site
  delete e.data.memo; // @site
  if(e.data.img.packed)slot.job.done(e.data);
  else{
   slot.spare=e.data.img.rgba.buffer;
   try{slot.job.done(installSurface(e.data))}catch{slot.job.done(null)}
  }
  assignSurface(slot);
 };
 return slot;
}
// Never queue a screenshot behind a batch of visible terrain. At most
// one readback is outstanding, regardless of how fast the camera moves.
function packFrame(pixels){
 if(!workersOK)return packColours(pixels);
 return new Promise(done=>{
  try{
   const slot=surfacePool.find(s=>!s.job)||surfaceWorker();
   surfaceQueue.push({msg:{bytes:pixels},done});
   assignSurface(slot);
  }catch{done(null)}
 });
}
async function makeSurface(b,block,ahead=false){
 if(!workersOK||b.div<128){surfaceBuilds++;return unpackMesh(b,0,false,block)}
 const data=block||bytes('mesh_'+b.key),packed=data[3]===128||data[3]===129;
 // Small, inline overview blocks are cheaper locally on phones.
 // Hand the 256-cell sheets and the adaptive codec to a background worker.
 surfaceRim(b);
 const target=webEdition&&paintPacket(b,block); // @site
 if(target?.tile){ // @site
  const item={img:target.tile}; // @site
  if(ahead&&b.size<1||restoreSurface(item))return item; // @site
 } // @site
 surfaceBuilds++;
 if(!ahead&&!packed&&compact()&&b.div<=128&&(!resting||!surfacePool.length))
  return unpackMesh(b,0,false,data/*@site*/,target/*@end*/);
 // Never transfer a subarray of a shared pack. Keep it for later contours.
 const raw=packed?data.slice():expand('mesh_'+b.key,data);
 const item=await new Promise(done=>{
  // Keep the nearby parent level drawable during a drag. Packing it here
  // would force the first exposed strip to use the world overview.
  surfaceQueue.push({/*@site*/target,/*@end*/msg:{b,bytes:raw,packed,ahead:ahead&&b.size<1/*@site*/,memo:!!target/*@end*/},done});
  try{
    const slot=surfacePool.find(s=>!s.job)||(surfacePool.length<(smallScreen?1:2)&&surfaceWorker());
   if(slot)assignSurface(slot);
  }catch{noSurfaceWorker()}
 });
 return item||unpackMesh(b,0,false,data);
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
function linkEdges(b,item){
 if(item.joined===255)return;
 const img=item.img, w=img.width-2,h=img.height-2;
 let bit=1;
 for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++){
  if(!dx&&!dy)continue;
  const flag=bit;bit<<=1;
  if(item.joined&flag)continue;
  const key=b.ocean?oKey(b.tx+dx,b.ty+dy,b.div):tileOf(b.w+dx*b.size,b.south-dy*b.size,b.size);
  if(!(b.ocean?oceanBlocks:blocks).has(key)){item.joined|=flag;continue}
  const neighbour=cache.get(b.ocean?key:'mesh_'+key),side=neighbour?.img;
  if(!side)continue;
  const ctx=img.getContext('2d'),x=dx<0?0:dx>0?w+1:1,y=dy<0?0:dy>0?h+1:1;
  const sw=side.width-2,sh=side.height-2;
  // Leave the four corners to the horizontal pass so each pixel has
  // one owner regardless of which neighbour arrived first.
  if(dx&&!dy&&h===sh&&img.cols&&side.cols){
   const west=dx<0?side.cols[1]:img.cols[1],east=dx<0?img.cols[0]:side.cols[0];
   const strip=ctx.createImageData(2,h-2);
   for(let row=0;row<h-2;row++)for(let channel=0;channel<4;channel++){
    const i=(row+1)*4+channel,j=row*8+channel;
    strip.data[j]=lerp(west[i],east[i],.25);
    strip.data[j+4]=lerp(east[i],west[i],.25);
   }
   ctx.putImageData(strip,dx<0?0:w,2);
   originalCorners(ctx,side,x,y,h,dx,dy);
   item.joined|=flag;
   continue;
  }
  if(!dx&&dy&&w===sw&&img.rims&&side.rims){
   // Interpolate both the visible row and its gutter at the projected
   // sample spacing. Use the untouched rows regardless of load order.
   const north=dy<0?side.rims[1]:img.rims[1],south=dy<0?img.rims[0]:side.rims[0];
   const strip=ctx.createImageData(w,2),weight=.5-(img.cols&&side.cols ? .25 : .5)*w/h;
   for(let i=0;i<north.length;i++){
    strip.data[i]=lerp(north[i],south[i],weight);
    strip.data[i+north.length]=lerp(south[i],north[i],weight);
   }
   ctx.putImageData(strip,1,dy<0?0:h);
   item.joined|=flag;
   continue;
  }
  if(!(dx&&dy&&side.rims)){
   const source=restoreSurface(neighbour);
   if(!source)continue;
   ctx.clearRect(x,y,dx?1:w,dy?1:h);
   ctx.drawImage(source,dx<0?sw:1,dy<0?sh:1,dx?1:sw,dy?1:sh,x,y,dx?1:w,dy?1:h);
  }
  if(dx&&side.rims)originalCorners(ctx,side,x,y,h,dx,dy);
  item.joined|=flag;
 }
}
// When a finer patch is available, don't paint its parent's isolines twice.
function childMasks(b,z){
 const masks=[],s=b.size/2;
 if(s<.125||s===.125&&z<11.78||s===.25&&z<10.56)return masks;
 for(const dx of [0,s])for(const dy of [0,s]){
  const child=blocks.get(tileOf(b.w+dx,b.south+dy,s));
  if(child)masks.push(child);
 }
 return masks;
}
// Move the fine grids forward on high-density displays. Overview thresholds
// remain in CSS pixels so the initial frame does not fetch local inserts.
function meshOpacity(s,z,retina){
 const fine=z+Math.min(retina*.85,1.2);
 const t=clamp(s===.08?(fine-11.28)/.9:s===.125?(fine-10.33)/.9:
  s===.25?(fine-9.35)/.92:s===.5?(z+Math.min(retina*.25,.45)-7.52)/.9:
  s===1?(z-6.12)/.58:s===1.25?(z-5.4)/.72:s===5?(z-4.35)/.65:
  s===2.5?(z-3.25)/.8:1,0,1);
 return t*t*(3-2*t);
}
// Cull a parent only if the intersection with the viewport, including
// space for any feather, is entirely contained in a fully opaque finer grid.
function hasDetail(v,b,w,full){
 const l=Math.max(v.l,w),r=Math.min(v.e,w+b.size);
 const south=Math.max(b.south,latOf(v.s)),north=Math.min(b.south+b.size,latOf(v.n));
 candidate:for(const s of full){
  if(s>=b.size)continue;
  const rim=s*(featherWidth(s)+1/64);
  for(let y=Math.floor((south-rim)/s)*s;y<north+rim;y+=s){
   for(let x=Math.floor((l-rim)/s)*s;x<r+rim;x+=s){
    const child=blocks.get(tileOf(x,y,s));
    if(!child||child.d<=b.d)continue candidate;
   }
  }
  return true;
 }
 return false;
}
function meshList(v,lines,forecast,passing=false){
 const result=[],z=passing==='local'?Math.max(v.z,cam.z):v.z;
 const passes=levels.map(s=>[s,meshOpacity(s,z,Math.max(0,Math.log2(v.r)))]).filter(([,a])=>a>0);
 const full=failures.size||L.contours||L.base==='plain'?[]:
  passes.filter(([s,a])=>s<=1&&a===1).map(([s])=>s);
 for(const [s,opacity] of passes){
  // During a flight, don't draw half a cached level over a blank area.
  // Keep the last complete scale or the vector base until arrival.
  let incomplete=false;
  const start=result.length;
  const lo=Math.floor(latOf(v.s)/s)*s,hi=latOf(v.n);
  for(let y=lo;y<=hi;y+=s){
   for(let w=Math.floor(v.l/s)*s;w<=v.e;w+=s){
    const b=blocks.get(tileOf(w,y,s));if(!b)continue;
    if(s!==10&&full.length&&!cache.has('mesh_'+b.key)&&hasDetail(v,b,w,full))continue;
    const dx=(w+s*.5-v.x)*v.k/v.w,dy=((b.s+b.n)*.5-v.y)*v.k/v.h;
    const weight=-s*1.5+Math.hypot(dx,dy)*9,offset=w-b.w;
    if(forecast){forecast(b,weight);continue}
    const tile=asset('mesh_'+b.key,weight);
    if(passing&&(!tile||tile.img.packed)){
     // A missing margin tile must not blank the entire visible level.
     if(passing==='local')continue;
     incomplete=true;break;
    }
    if(tile&&restoreSurface(tile)){
     if(v.k*v.r>b.d||tile.img.cols)linkEdges(b,tile);
     result.push([b,offset,tile.img,opacity]);
    }
    // Keep the continuous contours from the aligned parent grids. The
    // 0.08° insets refine relief and elevation without introducing open cuts.
    if(s>=.125&&s<=1&&L.contours&&v.z>=8.65&&(s!==.25||z>=10.56)&&(s!==.125||z>=11.78)){
     const hidden=childMasks(b,z);
     if(hidden.length===4)continue;
     const interval=v.z>=10.56?100:250;
     const cuts=asset('cut'+interval+'_'+b.key,weight+5);
     if(cuts)lines.push([cuts.rows,offset,hidden,b]);
    }
   }
   if(incomplete)break;
  }
  if(incomplete)result.length=start;
 }
 return result.sort((a,b)=>a[0].d-b[0].d);
}
