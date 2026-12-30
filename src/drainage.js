// Keep the original rank groups. A few paths need a second visibility
// threshold or an intermittent style. Painting and hit testing share both.
function riverPart(row,[past,present,basin],ordinal){
 const id=basin?'s'+ordinal:past+'-'+present;
 row.parts??={};
 return row.parts[id]??={p:new Path2D(),past:past/100,present:present/100,basin};
}
function riverVisible(part,z){
 return z>=(modern()?part.present:part.past);
}
function riverHit(c,row,x,y){
 const pad=c.lineWidth;
 const hit=row.cells?row.cells.some(b=>x>=b.w-pad&&x<=b.e+pad&&y>=b.s-pad&&y<=b.n+pad&&
  c.isPointInStroke(b.p,x,-y)):c.isPointInStroke(row.p,x,-y);
 return hit||row.channel&&!L.waters&&c.isPointInStroke(row.channel.p,x,-y);
}
function paintRiverPart(c,part,v,off){
 c.stroke(visiblePath(part,v,off));
 if(part.channel&&!L.waters)c.stroke(part.channel.p);
}
function boundWater(row,curve){
 for(const [x,y] of curve){
  row.w=Math.min(row.w??x,x);row.e=Math.max(row.e??x,x);
  row.n=Math.max(row.n??-y,-y);row.s=Math.min(row.s??-y,-y);
 }
}
function waterInView(b,v,off,margin=3){
 const pad=margin/v.k;
 return !(b.w+off>v.e+pad||b.e+off<v.l-pad||b.s>v.n+pad||b.n<v.s-pad);
}
function seasonalChannels(c,v,parts,weight,off,head=false){
 const shown=parts.filter(p=>p.basin&&riverVisible(p,v.z)&&waterInView(p,v,off));
 if(!shown.length)return;
 const path=new Path2D();
 for(const part of shown){
  path.addPath(part.p);
  if(part.channel&&!L.waters)path.addPath(part.channel.p);
 }
 c.save();
 // A light bed keeps even the shortest bends legible between dashes.
 c.lineWidth=(Math.min(2.4,weight)+.8)/v.k;c.strokeStyle='#e9fbf7a6';
 c.stroke(path);
 c.lineWidth=(head?clamp(.95+(v.z-10)*.13,.95,1.4):clamp(weight,1.2,2.05))/v.k;
 c.strokeStyle=head?'#529fa5':'#318d99';
 c.setLineDash([(head?3.2:4.4)/v.k,(head?2.8:3.2)/v.k]);
 c.stroke(path);
 c.restore();
}

// Extra upstream tributaries of the reviewed plateau basins. They attach
// only at existing integer vertices, some in the middle of a longer arc.
let tributaries;
const joinVertices=new Set(D.plateauJunctions);
function plateauJunction(x,y){
 return joinVertices.has(x*1e6+y);
}
function nearPlateau(v){
 return v.z>=9.84&&v.s<=merc(24.8)&&v.n>=merc(22.15)&&copies(v,-102.94,-101.3).length;
}
function highlandStreams(v){
 if(!nearPlateau(v)||!D.plateauHeads)return;
 if(tributaries)return tributaries;
 const groups={};
 for(const [i,[id,z,d]] of D.plateauHeads.entries()){
  const row=riverPart(groups,[z,z,id],i);
  const line=routeLine(d,1e4).map(([x,y])=>[x,-merc(y)]);
  boundWater(row,line);bankCurve(row,line,false,.00035);
 }
 return tributaries=Object.values(groups.parts);
}
function paintTributaries(c,v){
 const parts=L.streams&&highlandStreams(v);if(!parts)return;
 c.save();
 for(const off of copies(v,-102.94,-101.3)){
  worldTransform(c,v,off);
  seasonalChannels(c,v,parts,1,off,true);
 }
 c.restore();
}
function headwaterAt(c,v,x,y,tolerance){
 const parts=highlandStreams(v);if(!parts)return;
 c.lineWidth=(1+tolerance)/v.k;
 for(const part of parts)if(riverVisible(part,v.z)&&riverHit(c,part,x,y))
  return saltReading(part.basin);
}

// A water-occurrence outline is neither a depth contour nor a historic shore.
const saltLabels=new Map(D.landmarks.filter(f=>f.salt).map(f=>[f.salt,f]));
let saltPaths;
function wetPans(){
 if(saltPaths)return saltPaths;
 const pathFor=rings=>{
  const row={p:new Path2D()};
  for(const ring of rings){
   const pts=routeLine(ring).map(([x,y])=>[x,-merc(y)]);
   boundWater(row,pts);bankCurve(row,pts,true,.00035);
  }
  return row;
 };
 return saltPaths=Object.entries(D.plateau).map(([id,[level,outer,core]])=>({
  f:saltLabels.get(+id),level,outer:pathFor(outer),core:core.length?pathFor(core).p:null
 }));
}
function nearSalt(v){
 return v.z>=6.6&&v.s<=merc(24.9)&&v.n>=merc(22.4)&&copies(v,-103.45,-101.3).length;
}
function paintSalt(c,v){
 if(!L.waters||!nearSalt(v))return;
 for(const offset of copies(v,-103.45,-101.3)){
  const wet=new Path2D(),frequent=new Path2D();
  let found=false,central=false;
  for(const {f,outer,core} of wetPans()){
   if(f.modern&&!modern()||!waterInView(outer,v,offset))continue;
   found=true;wet.addPath(outer.p);
   if(core){central=true;frequent.addPath(core)}
  }
  if(!found)continue;
  c.save();worldTransform(c,v,offset);
  c.fillStyle='#bce4e1e6';c.fill(wet,'evenodd');
  if(central){
   c.save();c.clip(wet,'evenodd');
   c.fillStyle='#8bcdda';c.fill(frequent,'evenodd');c.restore();
  }
  c.lineWidth=1.1/v.k;c.strokeStyle='#398991';
  c.setLineDash([3.3/v.k,2.3/v.k]);c.stroke(wet);
  c.restore();
 }
}
function panReading(c,x,y,v){
 if(!L.waters||!nearSalt(v))return;
 for(const {f,level,outer,core} of wetPans()){
  if(f.modern&&!modern()||!c.isPointInPath(outer.p,x,-y,'evenodd'))continue;
  const threshold=core&&c.isPointInPath(core,x,-y,'evenodd')?25:level;
  return [f.name+' · 季节性水面','1984—2024 年卫星观测有水频率 ≥ '+threshold+'%。颜色表示积水频率，水深不详。'];
 }
}
function saltReading(id){
 const name=id===1?'圣克拉拉一带':id===2?'卡莱拉一带':saltLabels.get(id).name;
 return [name+' · 间歇汇流','雨季的沟谷和推算的汇流线可能在旱季断流。'+
  (id===1||id===2||id===8?'相邻洼地可能仅在高水位时相通。':'径流在内陆洼地汇集，未见常年对外河道。')];
}
function panKey(){
 return '<p class="muted runoffNote">蓝绿虚线表示间歇河沟或按地势推算的水路。浅青色圈出近几十年卫星观测到的积水区，颜色较深处更常有水。</p>';
}
function panDistrict(v){
 return L.streams&&L.waters&&L.base!=='satellite'&&v.z>=7.84&&v.z<14&&
  v.x>=-103.2&&v.x<=-101.4&&v.y>merc(22.45)&&v.y<merc(24.85);
}
function showPanLegend(v){
 $('panLegend').hidden=quiet||!!pane||!travel.hidden||soundings||measure||!panDistrict(v);
}
function highlandGuide(){
 return head('高原内流湖群','萨卡特卡斯一带 · 河沟与洼地')+
  '<article class="fieldDetail"><p>这片高原有许多封闭的小盆地。雨季，水沿沟谷流向低处。旱季，水渗入地下或蒸发，湖底有时会留下盐壳。</p>'+
  panKey()+'<div class="wrap">'+chip('顺耶斯克尼奥沟往北看','data-landmark="yesqueno" data-trace="1"')+
  chip('瓜基利余部','data-spot="466"')+'</div></article>'+
  rowGroup('湖盆与洼地 · 点开查看水文资料',Array.from(saltLabels.values(),landmarkRow).join(''));
}
function plateauGuide(id){
 if(id!==466)return '';
 return '<section class="localGeo panGuide"><h3>河水流到哪里？</h3>'+
  '<p>东侧的耶斯克尼奥沟雨季才有水。沿沟往北，雨水汇到高原洼地，有的渗入地下，有的蒸发后留下盐分。</p>'+
  '<div class="wrap">'+chip('顺沟往北看','data-landmark="yesqueno" data-trace="1"')+
  chip('高原湖群','data-area="salinas"')+'</div></section>';
}
