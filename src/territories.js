// Approximate activity areas, not surveyed limits. Labels are laid out
// after all ordinary place names and before the route badges.
const themes={
 clans:['小说势力','尤卡坦战局与湖中王国四县','#197b6a'],
 polities:['历史政区','约 1500 年 · 政治中心与邻近聚落','#98632d'],
 peoples:['族群与语言','约 1500 年 · 多语地区可重叠','#8059a1']
};
const sideKey={
 royal:['玛雅潘一方','#148675'],opposition:['希乌一方','#bf5731'],
 lost:['战败或易主','#805396'],district:['王国县域','#376eb6']
};
const themeList=Object.keys(themes);
// An author's page compares one period at a time. Leaving the page
// restores the reader's own layer choices, including combinations.
// Changing the wording of a gazetteer label leaves the reader's layers alone.
const overlayComparison=()=>figure?.compare&&!figure.regional&&!figure.term?figure.compare:'';
const themeOn=k=>overlayComparison()?figure.compare===k:L[k];
const enabledThemes=()=>themeList.filter(themeOn);
const fieldColors=['#ac6a2e','#397785','#96587c','#5a6faa','#718334','#b7554d','#278968','#9666a9'];
const languageColors=['#955486','#7555a1','#24786c','#886123','#5567a8','#ab5b37','#437d90'];
function corePath(coords){
 const p=new Path2D(),q=coords.map(([x,y])=>[x,-merc(y)]);
 // Rounded ends signal uncertainty at the scale of the settlement cluster.
 for(let i=0;i<q.length;i++){
  const a=q[(i+q.length-1)%q.length],b=q[i],d=q[(i+1)%q.length];
  const before=[lerp(b[0],a[0],.27),lerp(b[1],a[1],.27)];
  if(!i)p.moveTo(...before);else p.lineTo(...before);
  p.quadraticCurveTo(...b,lerp(b[0],d[0],.27),lerp(b[1],d[1],.27));
 }
 p.closePath();return p;
}
const districts=D.territories.features.map((f,i)=>{
 const xs=f.ring.map(q=>q[0]),ys=f.ring.map(q=>merc(q[1]));
 const w=Math.min(...xs),e=Math.max(...xs),s=Math.min(...ys),n=Math.max(...ys);
 const color=sideKey[f.side]?.[1]||(f.layer==='polities'?fieldColors[i%fieldColors.length]:languageColors[i%languageColors.length]);
 return {...f,w,e,s,n,color,shape:corePath(f.ring),
  keys:normalize([f.title,f.aliases,f.area,...f.places.map(id=>P[id].t)].join(' '))};
});
const districtById=new Map(districts.map(d=>[d.id,d]));
const districtGeo=document.createElement('canvas').getContext('2d');
let districtTopic='clans',inspected=null,inspectedAt=null;
const inDistrict=(f,x,y)=>x>=f.w&&x<=f.e&&y>=f.s&&y<=f.n&&districtGeo.isPointInPath(f.shape,x,-y);
const thematicLayers=()=>themeList.some(themeOn);
function districtsAt(co,enabled=false){
 const x=wrap(co[0]),y=merc(co[1]);
 return districts.filter(f=>(!enabled||themeOn(f.layer))&&inDistrict(f,x,y)).sort((a,b)=>
  (a.e-a.w)*(a.n-a.s)-(b.e-b.w)*(b.n-b.s));
}
function districtLand(co){
 const x=wrap(co[0]),y=-merc(co[1]);
 if(!lastData?.land.some(([rows])=>rows?.[0]&&districtGeo.isPointInPath(rows[0].p,x,y,'evenodd')))return false;
 if(L.waters)for(const mode of waterModes()){
  const r=globalPaths.water.rows[mode];
  if(r&&districtGeo.isPointInPath(r.p,x,y,'evenodd'))return false;
 }
 return true;
}
function districtPick(x,y){
 if(!thematicLayers()||cam.z<3.9)return null;
 const word=labels.find(w=>w.territory&&inside(w.rect,x,y));
 if(word)return {territory:word.territory};
 const at=geoAt(screenCamera(),x,y),here=districtsAt(at,true);
 if(!here.length||!districtLand(at))return null;
 const first=here.find(f=>f.layer===districtTopic)||here.find(f=>f.layer==='clans')||here[0];
 return {territory:first.id,at};
}
// A small alpha mask is calculated once for each language area. Decay is
// measured from the nearest edge, even on long coasts and concave foothills.
function languageMask(f){
 if(f.mask)return f.mask;
 const size=148,canvas=document.createElement('canvas');
 canvas.width=canvas.height=size;
 const c=canvas.getContext('2d',{willReadFrequently:true});
 c.setTransform(size/(f.e-f.w),0,0,size/(f.n-f.s),-f.w*size/(f.e-f.w),f.n*size/(f.n-f.s));
 c.fillStyle=f.color;c.fill(f.shape);
 const image=c.getImageData(0,0,size,size),p=image.data,dist=new Float32Array(size*size);
 for(let j=0;j<size;j++)for(let i=0;i<size;i++){
  const k=j*size+i;
  if(p[4*k+3]<128||!i||!j||i===size-1||j===size-1)continue;
  dist[k]=Math.min(1+dist[k-1],1+dist[k-size],1.414+dist[k-size-1],1.414+dist[k-size+1]);
 }
 for(let j=size-2;j>0;j--)for(let i=size-2;i>0;i--){
  const k=j*size+i;
  dist[k]=Math.min(dist[k],1+dist[k+1],1+dist[k+size],1.414+dist[k+size+1],1.414+dist[k+size-1]);
 }
 for(let k=0;k<dist.length;k++){
  const t=Math.min(1,dist[k]/(size*.27));p[4*k+3]*=t*t*(3-2*t);
 }
 c.putImageData(image,0,0);return f.mask=canvas;
}
function paintDistricts(c,v){
 if(!thematicLayers()||v.z<3.9)return;
 const overlay=enabledThemes().length>1;
 c.save();
 for(const key of ['peoples','polities','clans']){
  if(!themeOn(key))continue;
  for(const f of districts){
   if(f.layer!==key||f.s>=v.n||f.n<=v.s)continue;
   const active=inspected===f,people=key==='peoples',history=key==='polities';
   for(const off of copies(v,f.w,f.e)){
    worldTransform(c,v,off);
    if(people){
     c.globalAlpha=active?.61:overlay?.27:.46;
     c.drawImage(languageMask(f),f.w,-f.n,f.e-f.w,f.n-f.s);c.globalAlpha=1;
     if(!active)continue;
    }else{
     c.fillStyle=f.color+(active?'68':overlay?history?'18':'33':history?'3c':'4e');
     c.fill(f.shape);
    }
    c.setLineDash((history?[5,3]:people||f.id==='reed'||f.id==='cocom'?[1.5,4]:[]).map(a=>a/v.k));
    c.lineWidth=(active?3.9:2.7)/v.k;c.strokeStyle='#ffffffa3';c.stroke(f.shape);
    c.lineWidth=(active?2.5:history?1.4:1.5)/v.k;
    c.strokeStyle=f.color+(active?'ff':history?'eb':'d2');c.stroke(f.shape);
   }
  }
 }
 c.restore();
}
const fieldDirections={
 feather:[-.75,-1],deer:[.25,-1],salt:[0,-1],xiu:[-.48,1],ishi:[.6,-1],
 canul:[-1,-.25],chel:[.1,-1],swallow:[1,.2],'tulum-party':[.5,.9],
 ahcanul:[-1,0],cehpech:[-.2,-1],chikinchel:[0,-1],ahkinchel:[.25,-1],
 mexica:[.45,-1],nahua:[.15,1],huastec:[1,-.45],totonac:[1,0],purepecha:[-.55,-1],
 mixtec:[-.55,1],zapotec:[0,1],yucatec:[-.22,-1],chontal:[-.5,-1],kiche:[-.5,1],itza:[0,.5]
};
function districtWords(v,place,label){
 if(!thematicLayers()||v.z<3.9)return;
 const small=v.w<760,combined=enabledThemes().length>1;
 const priority=f=>f===inspected?-10:f.z-(f.layer==='clans'?.55:0)-(['feather','deer','mexica'].includes(f.id)?2:0);
 const list=districts.filter(f=>themeOn(f.layer)&&v.z>=f.z-(small?f.layer==='peoples'?1.17:.53:.16)&&f.s<v.n&&f.n>v.s)
  .sort((a,b)=>priority(a)-priority(b));
 const deferred=[];
 for(const f of list){
  const [x,y]=xy(v,f.at),dx=(f.e-f.w)*v.k,dy=(f.n-f.s)*v.k;
  if(!inView(v,x,y))continue;
  const people=f.layer==='peoples';
  const name=small&&v.z<7.4?f.title.replace(/氏族$|酋邦$/,''):f.title;
  const size=people?(small?12.4:14):small?11.8:13;
  const tag=label(name,size,'650',f.color,{territory:f.id,theme:f.layer});
  const slots=[[x,y]];
  const shiftX=Math.min(86,dx*.35),shiftY=Math.min(71,dy*.36);
  for(const [a,b] of [[0,-.55],[0,.55],[-.55,0],[.55,0],[0,-1],[0,1],[-1,0],[1,0],[-1,1],[1,-1],[1,1],[-1,-1],[-.5,-.5],[.5,.5],[-.5,.5],[.5,-.5]]){
   const px=x+a*shiftX,py=y+b*shiftY;
   if(inDistrict(f,wrap(v.l+px/v.k),v.n-py/v.k))slots.push([px,py]);
  }
  const added=place(tag,()=>slots,people?10:17,people?7:10);
  if(!added&&fieldDirections[f.id]&&(!combined||f.layer==='clans'||f===inspected)){
   deferred.push({f,x,y,tag});
  }
 }
 for(const {f,x,y,tag} of deferred){
  const [dx,dy]=fieldDirections[f.id],angle=Math.atan2(dy,dx);
  const top=small?121:88;
  const loose=[];
  for(const d of [28,43,57,73,92])for(const shift of [0,.36,-.36,.7,-.7]){
   const a=angle+shift,px=x+Math.cos(a)*d,py=y+Math.sin(a)*d;
   if(py>top&&py<v.h-42)loose.push([px,py]);
  }
  if(f.id==='feather'||f.id==='deer')tag.str=f.title;
  place({...tag,fieldAnchor:[x,y]},()=>loose,tag.theme==='peoples'?12:18,10);
 }
}
function drawFieldLeaders(c,words){
 for(const t of words){
  if(!t.fieldAnchor)continue;
  const [x,y]=t.fieldAnchor;
  line(c,x,y,t.a,t.b,'#ffffffdf',3.25);line(c,x,y,t.a,t.b,t.color,1.15);
  circ(c,x,y,2.5,t.color,'white',1.2);
 }
}
function fieldLabel(c,t){
 c.save();
 const [l,u,r,b]=t.rect;
 if(t.theme!=='peoples'){
  c.beginPath();c.roundRect(l+1,u+1,r-l-2,b-u-2,6);
  c.fillStyle='#fffffff1';c.fill();
  c.lineWidth=1;c.strokeStyle=t.color+'c0';
  if(t.theme==='polities')c.setLineDash([3,2]);
  c.stroke();
 }else{
  c.strokeStyle='#ffffffed';c.lineWidth=4;c.strokeText(t.str,t.a,t.b+.5);
 }
 c.fillStyle=t.color;c.fillText(t.str,t.a,t.b+.5);c.restore();
}
const fieldSwatch=f=>'<i class="fieldSwatch '+f.layer+'" style="--tone:'+f.color+'"></i>';
const fieldPill=f=>'<button data-district="'+f.id+'" class="fieldPill">'+fieldSwatch(f)+esc(f.title)+'</button>';
function fieldRow(f){
 const note=f.side?sideKey[f.side][0]+' · '+(f.places.length?P[f.places[0]].t:f.area):
  f.aliases.split(' ').slice(0,2).join(' ')+' · '+f.area;
 return '<button class="item fieldRow" data-district="'+f.id+'">'+fieldSwatch(f)+'<span><b>'+esc(f.title)+'</b><small>'+esc(note)+'</small></span>'+icon('right')+'</button>';
}
function fieldMatches(q,n){
 if(n>=0)return districts.filter(f=>chapterHit(f.chapters,n));
 if(!q)return [];
 function score(f){
  if(normalize(f.title)===q)return 0;
  if(f.aliases.split(' ').some(k=>normalize(k)===q))return 1;
  return normalize(f.title).includes(q)?2:3;
 }
 return districts.filter(f=>f.keys.includes(q)).sort((a,b)=>score(a)-score(b));
}
function contextPlaces(id){
 const p=P[id];
 if(p.modern||p.kind==='e'||p.kind==='w')return '';
 const matches=districtsAt(p.co);
 if(!matches.length)return '';
 const pins=themeList.map(k=>matches.find(f=>f.layer===k)).filter(Boolean);
 return '<section class="fieldContext"><h3>周边政区与族群</h3><div class="wrap">'+pins.map(fieldPill).join('')+'</div></section>';
}
const fieldDescription={
 clans:'按第 1439–1440 章回看 1494 年的尤卡坦。色块标出氏族据点附近的活动区。湖中王国四县按县治与聚落示意。',
 polities:'约 1500 年，玛雅诸邦往往依靠聚落间的隶属关系维系。虚线圈出重要中心的周边，真实辖地可能不连续。',
 peoples:'约 1500 年的主要聚落带。渐淡的色块可以重叠，表示多种语言和文化可能共存。留白处资料有限。'
};
function themeLegend(k,campaign=false){
 if(k==='clans')return '<div class="sideLegend">'+Object.entries(sideKey).filter(([id])=>!campaign||id!=='district')
  .map(([, [name,color]])=>'<span><i style="background:'+color+'"></i>'+name+'</span>').join('')+'</div>';
 return '<div class="sideLegend"><span>'+fieldSwatch({layer:k,color:themes[k][2]})+
 (k==='polities'?'虚线表示历史核心区，颜色帮助区分邻近政区':'柔和渐变表示族群活动区，深浅不代表人口数量')+'</span></div>';
}
function themeSwitch(k){
 const [title,hint,color]=themes[k];
 return sw(k,'<b>'+title+'</b><small>'+hint+'</small>',null,color);
}
function layerThemes(){
 return '<div class="group divider themeTitle">政区与族群<button class="blue" data-open="territories">查看名录 '+icon('right')+'</button></div>'+
  '<div class="list themeToggles">'+themeList.map(themeSwitch).join('')+'</div>';
}
function themeHTML(){
 const k=districtTopic,fs=districts.filter(f=>f.layer===k);
 const groups=Array.from(new Set(fs.map(f=>f.area)));
 return head('政区与族群','三组图层可叠加 · 点地图上的名称或色块查看')+
  '<div class="themeControls"><div class="list themeToggles">'+themeList.map(themeSwitch).join('')+'</div>'+
  '<div class="fieldTours"><button data-tour="yucatan">看尤卡坦</button><button data-tour="kingdom">湖中王国</button><button data-tour="heartlands">中美洲</button></div>'+
  '<button class="wolfTour" data-wolf="journey">'+icon('route')+'黑狼东征 · 沿 12 站读战局'+icon('right')+'</button></div>'+
  '<div class="themeIndex"><div class="filters">'+themeList.map(t=>chip(themes[t][0]+' '+districts.filter(f=>f.layer===t).length,'data-topic="'+t+'"',k===t)).join('')+'</div>'+
  themeLegend(k)+'<p class="fieldIntro">'+fieldDescription[k]+'</p></div>'+
  groups.map(a=>rowGroup(a,fs.filter(f=>f.area===a).map(fieldRow).join(''))).join('')+
  '<div class="inside">'+action('noThemes','close','关闭这三组图层','soft wide')+'</div>';
}
function comparison(f,point){
 // A place associated in the story can be outside the area, for example an ally.
 const nearby=districtsAt(point).filter(o=>o.id!==f.id);
 return themeList.map(k=>{
  const matches=nearby.filter(o=>o.layer===k);
  if(!matches.length)return '';
  return '<div class="locationRead"><small>'+themes[k][0]+'</small><div class="wrap">'+matches.map(fieldPill).join('')+'</div></div>';
 }).join('');
}
function districtHTML(){
 const f=inspected,k=f.layer,side=sideKey[f.side]?.[0];
 const point=inspectedAt||f.at,compare=comparison(f,point);
 const basis=k==='clans'?(f.area==='尤卡坦'?'1494 年战局回顾':'小说设定'):k==='polities'?'约 1500 年 · 历史重建':'约 1500 年 · 语言与聚落';
 const related=f.places.map(i=>chip(P[i].t,'data-spot="'+i+'"')).join('');
 const evidence=f.sources.map(ref=>{const [title,url]=D.territories.sources[ref];return ext(url,title)}).join(' · ');
 const link=k==='clans'&&f.area==='尤卡坦'&&rid!==wolfVoyage?'<button class="soft smallAction" data-wolf="journey">'+icon('route')+'黑狼东征</button>':'';
 return head(f.title,themes[k][0]+' · '+basis)+
  '<article class="fieldDetail"><div class="fieldLine">'+fieldSwatch(f)+'<b>'+esc(side||f.area)+'</b>'+
  (f.chapters?'<small>第 '+esc(f.chapters)+' 章</small>':'')+'</div>'+
  '<p>'+esc(f.description)+'</p>'+
  '<div class="wrap fieldActions">'+(rid>=0?action('resume','route','继续行程','action'):'')+
  '<button class="soft smallAction" data-focusfield="'+f.id+'">'+icon('target')+'看范围</button>'+link+
  '<button class="smallAction" data-open="territories">'+icon('layers')+'图层</button></div>'+
  (compare?'<section><h3>'+(inspectedAt?'点击处的其他图层':'同一带的其他图层')+'</h3>'+compare+'</section>':'')+
  (related?'<section><h3>关联地点</h3><div class="wrap">'+related+'</div></section>':'')+
  '<aside class="basisNote">'+fieldDescription[k]+'<br>'+evidence+'</aside></article>';
}
function focusField(f,instant=false){
 const box=safeFrame(),mx=(f.w+f.e)/2,my=(f.n+f.s)/2;
 const scale=Math.min(box.w*.85/(f.e-f.w),box.h*.83/(f.n-f.s));
 fly(aimed(mx,my,Math.min(11.9,Math.log2(scale*360/256)),box),instant);
}
function inspectField(id,where=null,stay=false,instant=false){
 const f=districtById.get(id);if(!f)return;
 finishMeasure(false);endDepth(false);clearSearch();pause();stopMotion();
 L[f.layer]=true;districtTopic=f.layer;inspected=f;inspectedAt=where;
 panel('district');invalidate();
 if(!stay)focusField(f,instant);
}
function fieldTour(key){
 if(key==='heartlands')districtTopic='peoples';
 else if(!L[districtTopic])districtTopic=enabledThemes()[0]||'clans';
 L[districtTopic]=true;jump(key);invalidate();
}
function setThemeFlags(str,area=''){
 const keys=(str??({yucatan:'clans',heartlands:'peoples'}[area]||'')).split(',');
 for(const key of themeList)L[key]=keys.includes(key);
 districtTopic=enabledThemes()[0]||'clans';
}
