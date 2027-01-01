// Label priorities and collision boxes depend on geography, layer choices and the
// camera only. Routes consume the result and are never inputs to this function.
const fontFamily='"Segoe UI","Microsoft YaHei UI","PingFang SC",sans-serif';
const kindInfo={
 k:['都城','temple','red','#a03234'],p:['港口','anchor','teal','#0a706f'],d:['县域与卫所','square','ocean','#314976'],
 a:['族群与区域','map','violet','#67507b'],f:['要塞与战场','fort','gold','#764c2a'],s:['部落与村镇','hut','','#374c48'],m:['玛雅城镇','pyramid','violet','#6a4b86'],
 c:['城市与聚落','city','','#283945'],b:['支线地点','pin','','#3c4e63'],h:['地形与地标','mountain','gold','#5f5946'],
 g:['关津与桥梁','gate','gold','#844d19'],
 r:['河口与汇流处','waves','ocean','#14699a'],w:['河湖','waves','ocean','#17669c'],i:['岛屿','island','teal','#216460'],e:['海湾与海峡','waves','ocean','#146da7']
};
function placeKind(p){
 if(p.kind==='g'&&p.t.endsWith('桥'))return ['桥梁','bridge','gold','#724622'];
 if(!p.seat)return kindInfo[p.kind];
 return p.seat==='留都'?[p.seat,'palace','gold','#86501a']:[p.seat,'palace','red','#9c2832'];
}
function box(x,y,w,h){return [x-w/2,y-h/2,x+w/2,y+h/2]}
function overlaps(a,b,p=0){return a[0]<b[2]+p&&a[2]+p>b[0]&&a[1]<b[3]+p&&a[3]+p>b[1]}
function inside(b,x,y,p=0){return x>=b[0]-p&&x<=b[2]+p&&y>=b[1]-p&&y<=b[3]+p}
class Obstacles{
 constructor(w,h){
  this.w=w;this.h=h;this.cells=new Map();
 }
 visit(b,fn){
  for(let x=Math.floor(b[0]/64);x<=Math.floor(b[2]/64);x++)
   for(let y=Math.floor(b[1]/64);y<=Math.floor(b[3]/64);y++)if(fn(y*512+x))return true;
  return false;
 }
 free(b){
  if(b[0]<3||b[1]<2||b[2]>this.w-3||b[3]>this.h-3)return false;
  return !this.visit(b,i=>this.cells.get(i)?.some(q=>overlaps(b,q)));
 }
 add(b){
  this.visit(b,i=>{if(!this.cells.has(i))this.cells.set(i,[]);this.cells.get(i).push(b)});
 }
}
const wordWidth=new Map();
function textSize(c,str,font){
 const k=font+'|'+str;if(wordWidth.has(k))return wordWidth.get(k);
 c.font=font;const w=c.measureText(str).width;wordWidth.set(k,w);return w;
}
// Current exonyms are local to the Chinese reference layer. Preserve the
// original source names so that author notes and non-Chinese homonyms stay intact.
const localCities={
 Beijing:'北京',Tianjin:'天津',Hangu:'汉沽',Chengde:'承德',Taiyuan:'太原',Shanhaiguan:'山海关',Tangshan:'唐山',Qinhuangdao:'秦皇岛',Huanghua:'黄骅',
 Jinan:'济南',Zibo:'淄博',Weifang:'潍坊',Taian:'泰安',Qingdao:'青岛',Rizhao:'日照',Zhucheng:'诸城',Pingdu:'平度',Laiwu:'莱芜',Laiyang:'莱阳',
 Yantai:'烟台',Weihai:'威海',Buizhou:'滨州',Zaozhuang:'枣庄',Linyi:'临沂',Yishui:'沂水',Pingyi:'平邑',
 Zhengzhou:'郑州',Nanjing:'南京',Lianyungang:'连云港',Yancheng:'盐城',Xinyi:'新沂',Xuzhou:'徐州',Shuyang:'沭阳',Huaiyin:'淮安',Taizhou:'泰州',
 Yangzhou:'扬州',Zhenjiang:'镇江',Nantong:'南通',Changzhou:'常州',Suzhou:'苏州',Wuxi:'无锡',Shanghai:'上海',
 Hefei:'合肥',Bengbu:'蚌埠',Huainan:'淮南',Maanshan:'马鞍山',Anqing:'安庆',Wuhu:'芜湖',Tongling:'铜陵',Xuanzhou:'宣州',
 Wuhan:'武汉',Changsha:'长沙',Nanchang:'南昌',Jingdezhen:'景德镇',Shangrao:'上饶',Jiaxing:'嘉兴',Hangzhou:'杭州',Ningbo:'宁波',Huzhou:'湖州',
 Shaoxing:'绍兴',Jinhua:'金华',Linhai:'临海',Huangyan:'黄岩',Lishui:'丽水',Quzhou:'衢州',Wenzhou:'温州',Jiaojing:'椒江',Fuyang:'富阳',
 Dalian:'大连',Yingkow:'营口',Wafangdian:'瓦房店',Liaoyang:'辽阳',Fushun:'抚顺',Fuxin:'阜新',Zhuanghe:'庄河',Anshan:'鞍山',Dandong:'丹东',Jinzhou:'锦州',
 Jinxi:'葫芦岛',Chaoyang:'朝阳',Beipiao:'北票',Benxi:'本溪',Shenyang:'沈阳',Shenyeng:'沈阳',Lingyuan:'凌源',Tieling:'铁岭',Beizhen:'北镇',Sinuiju:'新义州'
};
const globeNames=[
 [-104,52,'北美洲'],[-59,-15,'南美洲'],[88,52,'亚洲'],[20,51,'欧洲'],
 [20,9,'非洲'],[133,-24,'大洋洲'],[38,-79,'南极洲'],
 [-147,1,'太平洋',1],[-34,21,'大西洋',1],[74,-19,'印度洋',1]
];
function layoutLabels(c,v){
 const grid=new Obstacles(v.w,v.h), badges=[], words=[], points=[], water=[], spots=[];
 const small=v.w<760, bonus=L.more?1.55:0;
 const crowded=v.z<7.9&&!L.more;
 // Reserve the fixed toolbar. A floating itinerary must never change this mask.
 if(v.footerHeight)grid.add([0,v.h-v.footerHeight,v.w,v.h]);
 if(soundings&&depthPoint)grid.add(box(...xy(v,depthPoint),25,25));
 if(!quiet){
  grid.add([0,0,v.w,v.h<441||shortGuide()?60:small?105:72]);
  if(!(figure&&pane==='figure'&&sheet()))grid.add([v.w-64,v.h-(v.h<441?198:small?298:320),v.w,v.h]);
  grid.add([0,v.h-(small?98:110),small?78:110,v.h]);
  if(!small)grid.add([95,v.h-54,365,v.h-8]);
 }else grid.add([v.w-146,v.h-94,v.w,v.h]);
 grid.add([v.w-(small?285:470),v.h-23,v.w,v.h]);
 if(!quiet&&!v.footerHeight&&panDistrict(v))grid.add([0,small&&v.h>440?105:60,235,v.h<=440?108:small?154:123]);
 if(!quiet&&!v.footerHeight&&nearHuang(v))grid.add([0,small&&v.h>440?105:60,small?271:320,v.h<=440?112:small?157:125]);
 // A guide labels its own gold rings even with general place names off.
 const featured=figure?new Set(figure.points):null;
 const tight=compactGuide(v);
 if(figure&&pane==='figure'&&!v.footerHeight&&!quiet){
  const r=drawer.getBoundingClientRect();
  grid.add([r.left-4,r.top-4,r.right+4,r.bottom+4]);
  const bar=$('foot').getBoundingClientRect();grid.add([bar.left-2,bar.top-2,bar.right+2,bar.bottom+2]);
 }
 const ranked=[];
 // A neighbouring label must not cover the selected dot at a close zoom.
 const ring=selected>=0&&!figure?box(...xy(v,P[selected].co),18,18):null;
 const label=(str,size,weight,color,options={})=>({
  str,size,color,font:weight+' '+size+'px '+fontFamily,...options
 });
 function place(t,positions,padX=6,padY=4,anchors){
  const w=textSize(c,t.str,t.font), h=t.size+1.8;
  for(const pos of positions(w,h)){
   const a=Math.round(pos[0]*2)/2,b=Math.round(pos[1]*2)/2;
   const rect=box(a,b,w+padX,h+padY);
   if(ring&&t.id!==selected&&overlaps(rect,ring)||!grid.free(rect)||anchors?.some(b=>overlaps(b,rect)))continue;
   grid.add(rect);const word={...t,a,b,rect};words.push(word);
   return word;
  }
 }
 function around(x,y,gap,order='efns'){
  return (w,h)=>{
   const dx=gap+w/2,dy=gap+h/2;
   const pos={e:[x+dx,y],f:[x-dx,y],n:[x,y-dy],s:[x,y+dy],
    a:[x+dx-3,y-dy+3],b:[x-dx+3,y-dy+3],c:[x+dx-3,y+dy-3],d:[x-dx+3,y+dy-3],o:[x,y]};
   return [...order].map(k=>pos[k]);
  };
 }
 const axis=figure?.term?.views&&figure.compare==='axis';
 if(L.names||featured)for(const p of P){
  const {index:i,co,kind:k,z}=p;
  const cutoff=z+(k==='f'&&z>7&&z<=7.3?.99:0);
  const chosen=featured?.has(i);
  if(i===608&&figure?.term?.layout&&figure.compare==='base')continue;
  // Modern comparison cities may orient a chapter without becoming story towns.
  if(p.referenceChapter&&!p.period&&!chosen&&i!==selected&&!modern())continue;
  if(!chosen&&(!L.names||cutoff>v.z+bonus&&i!==selected)||p.modern&&!modern())continue;
  if((p.ancient||i>=171&&i<=175)&&!ancient())continue;
  if(!chosen&&k==='w'&&!(/[河江川]/.test(p.t)?L.streams:L.waters))continue;
  let x=(near(co[0],v.x)-v.l)*v.k;
  if(!p.labelAnchors&&(x< -6||x>=v.w+6))continue;
  let y=(v.n-merc(co[1]))*v.k;
  // A long lake can fill a phone after its principal anchor leaves the screen.
  // Keep the original place coordinate and move only the text.
  if(p.labelAnchors&&v.z>7.3&&!inView(v,x,y,-36)){
   const anchor=p.labelAnchors.map(pair=>xy(v,pair)).find(pair=>inView(v,...pair,-42));
   if(anchor)[x,y]=anchor;
  }
  if(!inView(v,x,y,6))continue;
  const city=k==='k',sea=k==='e'||k==='w',major=city||k==='d'||k==='p';
  const priority=chosen?-30+figure.points.indexOf(i)*.05:city?-16+z*.1:p.summit?z-1.28:([61,62,163,164,171].includes(i)?1.7:z)+(k==='f'?.25:k==='w'?-.26:k==='p'?-.19:0);
  // At equal priority fit a double name first. A shorter neighbour
  // can usually move to the other side of its pin near a screen edge.
  const dual=p.storySpelling&&p.periodLabel&&!modern()?1:0;
  ranked.push({p,i,k,x,y,major,city,sea,priority,dual});
 }
 ranked.sort((a,b)=>a.priority-b.priority||b.dual-a.dual||a.i-b.i);
 // Reserve the circles of *all* sites on this reading page before
 // placing its first name. Otherwise a long name can obscure a neighbour.
 if(featured)for(const {i,x,y,city} of ranked){
  if(featured.has(i)){
   const w=tight&&figure.sections&&v.k<50?11:tight?16:23;
   grid.add(box(x,y-(city?10:0),w,city?44:w));
  }
 }
 // Keep room for both labels even when two nearby places share a symbol.
 // Linked neighbours can be different kinds, such as a port and a village.
 const majorRadius=5.1,padding=crowded?8:4;
 const pinSize=2*majorRadius+padding;
 const paired=t=>t.k==='d'||t.p.counterpart!=null;
 const neighbours=(a,b)=>a.k==='d'&&b.k==='d'||a.p.counterpart===b.i||b.p.counterpart===a.i;
 const compactPins=ranked.filter(paired);
 const pendingPins=compactPins.map(t=>box(t.x,t.y,pinSize,pinSize));
 function spacing(it,title){
  let gap=Infinity,side;
  for(const other of compactPins){
   if(it===other||!neighbours(it,other))continue;
   const dx=it.x-other.x,dy=it.y-other.y,d=Math.max(Math.abs(dx),Math.abs(dy));
   if(d>=gap||Math.abs(dy)>40)continue;
   const width=textSize(c,mapPlaceTitle(other.p),title.font);
   if(Math.abs(dx)>Math.max(width,textSize(c,title.str,title.font))/2+14)continue;
   gap=d;
   side=Math.abs(dx)>=Math.abs(dy)?(dx<0?'fbdnseac':'eacnsfbd'):(dy<0?'nabefscd':'scdefnab');
  }
  return {gap,side};
 }
 // Reserve regional text after the selected sites, before unrelated pins.
 let pendingCaptions=figure?.callouts;
 const placeCaptions=()=>{
  for(const {term,name,center} of pendingCaptions){
   const [x,y]=xy(v,center);
   if(!inView(v,x,y,6)||v.z>11.4)continue;
   const water=/河$/.test(name);
   const title=label(name,v.w<360?11.5:small?12:13,'600',water?'#155989':'#784721',{term,water});
   // At overview scale the two western settlements share a very
   // narrow strip of land. Fan the captions inland, past the gold rings.
   const pacific=figure.id==='zoque-coast'&&figure.compare==='base'&&v.k<195;
   const inland=pacific&&name==='豹丘城';
   const slots=inland?staggeredNames(x-26,y-26,56):
    staggeredNames(x,y-(pacific&&name==='硬树城'?6:0),v.w<360?74:small?58:68);
   const t=place(title,slots,v.w<360?10:14,v.w<360?7:9);
   if(t&&Math.hypot(t.a-x,t.b-y)>(inland?19:37))t.leader=[x,y,t.a,t.b];
  }
  pendingCaptions=null;
 };
 let roadLabels=false;
 for(const it of ranked){
  const {x,y,i,k,p,major,city,sea}=it;
  if(!roadLabels&&figure?.id==='roads'&&featured&&!featured.has(i)){
   countyLabels(v,place,label,around);roadLabels=true;
  }
  const focus=featured?.has(i);
  if(pendingCaptions&&!focus)placeCaptions();
  let r=tight&&focus&&figure.sections&&v.k<50?2.45:city?11:sea?0:p.summit?5.5:major?majorRadius:k==='f'?4.9:k==='i'?4.25:3.65;
  const sy=y-(city?13:0);
  let drawn=null,marker=null;
  const sz=tight&&focus?(major?13:12):city?(small?16:17.5):sea?(k==='e'?15:13):major?14.5:(v.z>=9.15?13.75:13);
  const color=p.summit?'#554337':placeKind(p)[3];
  const title=label((focus&&figure.names?.[i])||mapPlaceTitle(p),p.summit?sz+.5:sz,city||major||p.summit||k==='e'?'650':'500',color,{id:i,water:sea});
  if(!sea){
   let size=p.summit?(v.z<5.1?10.8:12):2*r+padding;
   // Earlier pins already occupy their exact (sometimes smaller) bounds in grid.
   if(paired(it))pendingPins.shift();
   const near=paired(it)&&!focus?spacing(it,title):null;
   // Tighten the padding first. Below eight CSS pixels one symbol can
   // serve two names, each of which still opens its own record.
   if(near&&near.gap<size){
    size=Math.max(8,near.gap-.1);
    r=Math.min(r,(size-2)/2);
   }
   const space=box(x,sy,city?24:size,city?29:size);
   if(focus||grid.free(space)){
    marker={...it,r,rect:space};
   }
   const shared=!marker&&near&&badges.some(b=>neighbours(it,b)&&overlaps(b.rect,space));
   if(marker||shared){
    const side=near?.side||(p.summit?([402,406,410].includes(i)?'fdsbneac':i===405?'nsefabcd':i===408?'nbeafscd':'eanfscbd'):city?(i===36?'fensabcd':'nfesabcd'):k==='d'?'nsefabcd':'efnsabcd');
    // An edge or the toolbar can force the first name back over a later square.
    const offset=p.counterpart!=null&&i===selected?19:city||near?.gap<18?17:r+5.5;
    if(!focus)drawn=place(title,around(x,sy,offset,side),L.more?5:8,L.more?3:5.5,near?pendingPins:null);
    if(marker)grid.add(space);
    if(!drawn&&near){
     // When the pair is next to a screen edge, try a short callout.
     drawn=place(title,staggeredNames(x,sy,56),6,4,pendingPins);
     if(drawn)drawn.fieldAnchor=[x,y];
    }
   }
  }else{
   const guess=p.basis==='小说水域';
   if(guess)title.str+='¹';
   if(!focus)drawn=place(title,around(x,y,soundings?17:3,'osnef'),8,6);
  }
  if(focus){
   // The two garrisons are almost aligned along the right edge in the overview.
   // Leave the west side of the isthmus open for the two coastal captions.
   const orderedCoast=figure.id==='zoque-coast'&&figure.compare==='base';
   const order=orderedCoast&&i===322?'neafsbcd':orderedCoast&&i===892?'ecansfdb':
    orderedCoast&&i===889?'abnefcsd':axis?(figure.points.indexOf(i)%2?'fbdneasc':'eacnfbds'):figure.id==='horses'&&i===478?'bfneacds':figure.id==='horses'&&i===239?'sdefcnab':
    figure.sections?(i===421?'fnsebdac':y<v.h/2?'nsabefcd':'sncdefab'):i===421?'fnsebdac':city?'nfesabcd':'efnsabcd';
   const positions=(w,h)=>[13,27,47,68,89,112].flatMap((gap,n)=>
    around(x,sy,gap+(city?5:0),order)(w,h).map(q=>[...q,n]));
   const shore=figure.id==='cuba'&&figure.compare==='base'&&v.k<89;
   if(shore)drawn=place(title,islandCaption(v,i,x,sy),4,3);
   if(tight&&figure.id==='gold-bay'&&bayOffsets[i]&&v.k<375){
    const [dx,dy]=bayOffsets[i];
    drawn=place(title,w=>[[clamp(x+dx,w/2+6,v.w-w/2-6),sy+dy]],4,3);
   }
   if(tight&&figure.id==='clans'&&clanOffsets[i]){
    const [dx,dy]=clanOffset(v,i);
    drawn=place(title,()=>[[x+dx,sy+dy]],5,4);
   }
   drawn??=place(title,positions,7,5);
   // A narrow screen may leave only staggered gaps between the rings.
   // Find the closest free baseline rather than omitting a guide name.
   if(!drawn&&(tight||figure.term))drawn=place(title,staggeredNames(x,sy),4,3);
   if(drawn){
    const [l,t,r,b]=drawn.rect,px=clamp(x,l,r),py=clamp(sy,t,b);
    if(shore){
     const dx=drawn.a-x,dy=drawn.b-sy;
     const span=1-Math.min((r-l)/(2*Math.abs(dx)),(b-t)/(2*Math.abs(dy)));
     if(Math.hypot(dx,dy)*span>10)drawn.leader=[x,y,x+dx*span,sy+dy*span];
    }else if(Math.hypot(px-x,py-sy)>(tight?12:21))drawn.leader=[x,y,px,py];
   }
   if(axis&&v.k<6600||badges.some(b=>Math.hypot(x-b.x,y-b.y)<10))marker=null;
  }
  // The pin of a capital can sit almost on top of an old gate or palace.
  // Keep both labels and draw a short leader to the selected site.
  if(!drawn&&!focus&&i===selected&&!sea){
   drawn=place(title,staggeredNames(x,sy,78),5,4);
   if(drawn)drawn.fieldAnchor=[x,y];
  }
  if(marker)badges.push(marker);
  // A guide ring is still a target over a lake or when two small
  // symbols share space. Retain each centre for nearest-point picking.
  if(marker||drawn||focus)spots.push({id:i,x,y,rect:drawn?.rect,
   icon:marker?.rect||(focus?box(x,y,18,18):undefined),water:sea});
 }
 if(pendingCaptions)placeCaptions();
 // These labels describe an area around a known feature. No extra point
 // symbol, no snapping a guessed settlement to the middle of a river.
 const priorityArea=figure?.term?.mapLabel?figure.term:null;
 if(L.names||featured)for(const t of priorityArea?[priorityArea,...areaLabels.filter(a=>a!==priorityArea)]:areaLabels){
  const {anchor:i,min}=t.mapLabel;
  const focus=t===priorityArea||featured?.has(i)&&termChapters.get(figure?.readingChapter)?.has(t.id);
  if(!visibleSite(i)||!focus&&(!L.names||v.z+bonus<min))continue;
  if(figure?.term?.labels?.[i]||words.some(w=>w.str===t.name||w.term===t.id))continue;
  const [x,y]=xy(v,P[i].co);
  if(!inView(v,x,y,6))continue;
  const title=label(t.name,small?12.5:13.5,'650','#784721',{term:t.id});
  const gap=focus?16:6;
  let drawn=place(title,around(x,y,gap,'nsefabcd'),14,8);
  if(!drawn)drawn=place(title,staggeredNames(x,y,focus?74:41),14,8);
 }
 if(!roadLabels)countyLabels(v,place,label,around);
 const storyCities=new Set(words.map(w=>P[w.id]?.modernName).filter(Boolean));
 cityLabels(v,place,label,around);
 huangLabels(v,place,label,around,points,storyCities);
 if(L.region&&v.z<1.82){
  for(const [lon,lat,name,ocean] of globeNames){
   const [x,y]=xy(v,[lon,lat]);
   place(label(name,v.z<1?11.5:13,'600',ocean?'#23567e':'#415c50',{region:true}),()=>[[x,y]],6,4);
  }
 }else if(L.region){
  for(const [lon,lat,original,min,max] of D.notes){
   if(v.z<min||v.z>max)continue;
   if(/[江河]$/.test(original)&&(!L.streams||L.landmarks&&
      D.landmarks.some(f=>f.name===original&&v.z>=f.min&&v.z<=f.max)))continue;
   const t=modern()&&original==='大明'?'中国':original;
   const [x,y]=xy(v,[lon,lat]);if(!inView(v,x,y))continue;
   const ocean=/海|洋|湾|江|[河湖]$/.test(t), str=t.length<6?[...t].join(' '):t;
   if(words.some(w=>w.str===t||w.str===str))continue;
   place(label(str,ocean?16:15.5,'500',ocean?'#3176a0':'#496352',{region:true}),()=>[[x,y]],16,11);
  }
 }
 if(ancient()&&L.dikes&&v.z>=11.12)for(const [i,[name,path]] of D.dikes.entries()){
  if(i===3){
   // Follow the line to the next clear space on narrow screens. Leave
   // island names, terrain marks and the navigation overlay independent.
   const slots=[];
   for(const [k,f] of [[1,.41],[1,.68],[1,.23],[1,.08],[0,.56],[0,.35],[0,.8]]){
    const [x,y]=xy(v,path[k].map((a,j)=>lerp(a,path[k+1][j],f)));
    if(inView(v,x,y))slots.push([x,y]);
   }
   // Try the open lake to the east before crossing the city causeways.
   place(label(name,12,'500','#315f74'),(w,h)=>[1,-1].flatMap(side=>
     slots.map(([x,y])=>[x+side*(8+w/2),y])),5,4);
  }else{
   const [x,y]=xy(v,path[1]);if(!inView(v,x,y,55))continue;
   place(label(name.split(' ')[0],12,'500','#855b2c'),around(x,y,5,i===0?'sn':'fe'),5,4);
  }
 }
 if(modern()){
  const cities=new Set([...storyCities,...words.filter(w=>w.hydro).map(w=>w.str)]);
  for(const list of [D.modern,D.modernRefs])for(const [lon,lat,key,z] of list){
   if(z>v.z+.01||Math.abs(near(lon,v.x)-v.x)*v.k>v.w*.5)continue;
   const str=lon>=110&&lon<125&&lat>=27&&lat<43?localCities[key]||key:key;
   if(cities.has(str))continue;
   const [x,y]=xy(v,[lon,lat]);if(!inView(v,x,y))continue;
   const added=place(label(str,z<6?13:12,'500','#615774',{modern:true}),around(x,y,11,'efnsabcd'),10,5);
   if(added){cities.add(str);if(grid.free(box(x,y,5,5)))points.push([x,y])}
  }
 }
 if(L.ming||currentMing())mingWords(v,grid,place,label,around,words);
 districtWords(v,place,label);
 landmarkWords(v,place,label);
 for(const [x,y,m] of reliefMarks(v)){
  if(water.some(p=>Math.hypot(p[0]-x,p[1]-y)<140))continue;
  const q=place(label(m+' m',10.6,'500','#735332',{contour:true}),()=>[[x,y]],5,3);
  if(q)water.push([x,y]);
 }
 return {labels:words,badges,grid,hits:spots,points,place,around,label};
}
function circ(c,x,y,r,fill,stroke,width=1.5){
 c.beginPath();c.arc(x,y,r,0,Math.PI*2);if(fill){c.fillStyle=fill;c.fill()}
 if(stroke){c.strokeStyle=stroke;c.lineWidth=width;c.stroke()}
}
function line(c,x,y,a,b,col,width){
 c.beginPath();c.moveTo(x,y);c.lineTo(a,b);c.lineWidth=width;c.strokeStyle=col;c.stroke();
}
const pinShape=new Path2D('M0 0 C-3 -6 -11 -12 -11 -18 A11 11 0 0 1 11 -18 C11 -12 3 -6 0 0 Z');
const bridgeSign=new Path2D('M-6 -3 H6V4H4A4 4 0 0 0-4 4H-6Z');
const gateSign=new Path2D('M-5 4V-2H-6L-3-4H3L6-2H5V4H1.5V2A1.5 1.5 0 0 0-1.5 2V4Z');
const castle=new Path2D('M-5 4 V-5 H-2.7 V-2.8 H-1 V-5 H1 V-2.8 H2.7 V-5 H5 V4 H1 V1 H-1 V4 Z');
// Eaves and two piers distinguish court cities from the stepped shrine pins.
const hall=new Path2D('M-7 -18 Q-4 -18 -1.3 -22 L-1 -23 L1 -23 L1.3 -22 Q4 -18 7 -18 L6 -17 H-6 Z M-5 -16H-3V-13H-5Z M-1 -16H1V-13H-1Z M3 -16H5V-13H3Z M-6 -12H6V-11H-6Z');
const temple=new Path2D('M-6 -14 H6 V-15.9 H3.8 V-18 H2.4 V-20.1 H1.8 V-23 H-1.8 V-20.1 H-2.4 V-18 H-3.8 V-15.9 H-6 Z');
function marker(c,it){
 const {x,y,k,r,city}=it;
 c.save();c.translate(x,y);
 if(city){
  c.fillStyle=it.p.seat==='留都'?'#a76319':it.p.seat?'#bf3343':'#d83e38';c.strokeStyle='white';c.lineWidth=2.1;
  c.shadowColor='#61252359';c.shadowOffsetY=1.5;c.shadowBlur=3;
  c.fill(pinShape);c.shadowColor='transparent';c.stroke(pinShape);
  c.fillStyle='white';c.fill(it.p.seat?hall:temple);
 }else if(k==='a'){
  circ(c,0,0,r+1,'#855e9b','#fff',1.8);
  circ(c,0,0,r*.38,'#fff');
 }else if(k==='d'){
  c.beginPath();c.roundRect(-r,-r,2*r,2*r,2);c.fillStyle='#405d8b';c.fill();
  c.strokeStyle='#fff';c.lineWidth=1.8;c.stroke();
 }else if(k==='g'){
  const shape=it.p.t.endsWith('桥')?bridgeSign:gateSign;
  c.lineWidth=2.5;c.strokeStyle='white';c.stroke(shape);c.fillStyle='#945b25';c.fill(shape);
 }else if(k==='f'){
  c.lineWidth=2.8;c.strokeStyle='white';c.stroke(castle);c.fillStyle='#ac6429';c.fill(castle);
 }else if(it.p.summit){
  c.beginPath();c.moveTo(-6.2,4.7);c.lineTo(0,-6.1);c.lineTo(6.2,4.7);c.closePath();
  c.lineWidth=2.6;c.strokeStyle='#fff';c.stroke();c.fillStyle='#755642';c.fill();
  c.beginPath();c.moveTo(-2.65,.7);c.lineTo(0,-3.9);c.lineTo(2.65,.7);
  c.lineTo(.52,-.28);c.lineTo(-.6,.86);c.lineTo(-1.5,0);c.fillStyle='white';c.fill();
 }else if(k==='h'){
  c.beginPath();c.moveTo(-5,4);c.lineTo(0,-5);c.lineTo(5,4);c.closePath();
  c.lineWidth=2;c.strokeStyle='white';c.stroke();c.fillStyle='#8f7560';c.fill();
 }else if(k==='r'){
  circ(c,0,0,r+1,'#137fb1','#fff',1.8);circ(c,0,0,1.65,'white');
 }else if(k==='p'||k==='i'){
  circ(c,0,0,r,'#12837f','#fff',1.7);circ(c,0,0,Math.min(1.75,r/3),'white');
 }else if(k==='m'){
  c.rotate(Math.PI/4);c.fillStyle='#79528c';c.fillRect(-3.8,-3.8,7.6,7.6);
  c.strokeStyle='white';c.lineWidth=1.7;c.strokeRect(-3.8,-3.8,7.6,7.6);
 }else circ(c,0,0,r,k==='s'?'#527064':'#445968','white',1.7);
 c.restore();
}
function lettering(c,t){
 c.font=t.font;c.textAlign='center';c.textBaseline='middle';
 if(t.territory){fieldLabel(c,t);return}
 if(t.term){
  const [l,n,r,b]=t.rect;
  c.save();c.beginPath();c.roundRect(l+1.5,n+1.5,r-l-3,b-n-3,5);
  c.fillStyle=t.water?'#f2faffed':'#fffbf2ed';c.fill();
  c.strokeStyle=t.water?'#5b87aa':'#a0764d';c.lineWidth=1;c.setLineDash([3,2]);c.stroke();
  c.fillStyle=t.color;c.fillText(t.str,t.a,t.b+.5);c.restore();return;
 }
 if(t.road!=null){
  const [l,n,r,b]=t.rect,active=figure?.road===t.road;
  c.beginPath();c.roundRect(l+.5,n+.5,r-l-1,b-n-1,6);
  c.fillStyle=active?(t.grade!=null?t.color:'#97410c'):'#fffcf5f5';c.fill();
  c.strokeStyle=active?'#fff':(paving[t.grade]?.tone||'#c79359');c.lineWidth=1;c.stroke();
  c.fillStyle=active?'#fff':t.color;c.fillText(t.str,t.a,t.b+.4);return;
 }
 c.lineJoin='round';c.strokeStyle=t.region?'#ffffffbb':t.contour?'#fff8e7dc':'#ffffffef';
 c.lineWidth=t.region?3.3:t.contour?2.8:t.size>15?4.3:3.5;
 c.strokeText(t.str,t.a,t.b+.5);
 c.fillStyle=t.color;c.fillText(t.str,t.a,t.b+.5);
}

// Project each segment continuously at the dateline and repeat only if visible.
function projected(v,co){
 const pts=[];let x=v.x;
 for(const [lon,lat] of co){
  x=near(lon,x);pts.push([(x-v.l)*v.k,(v.n-merc(lat))*v.k]);
 }
 const xs=pts.map(p=>p[0]),lo=Math.min(...xs),hi=Math.max(...xs),step=v.k*360;
 const copies=[];
 for(let j=Math.ceil((-8-hi)/step);j<=(v.w+8-lo)/step;j++)copies.push(pts.map(([x,y])=>[x+j*step,y]));
 return copies;
}
function trail(c,v,segs,spur=false,planned=false,back=false,palette){
 const p=new Path2D(),arrows=[];
 for(const seg of segs)for(const path of projected(v,seg)){
  let gap=45;
  for(let i=0;i<path.length;i++){
   const [x,y]=path[i];
   if(!i){p.moveTo(x,y);continue}
   p.lineTo(x,y);
   if(spur)continue;
   const [sx,sy]=path[i-1], dx=x-sx,dy=y-sy,d=Math.hypot(dx,dy);
   if(d===0)continue;
   const interval=v.w<760?81:102;
   if(Math.min(sx,x)<v.w+9&&Math.max(sx,x)>-9&&Math.min(sy,y)<v.h+9&&Math.max(sy,y)>-9){
    let shift=gap;
    // Skip even very long off-screen sections without iterating over the world.
    const part=Math.abs(dx)>Math.abs(dy)?[sx,dx,v.w]:[sy,dy,v.h];
    const low=part[1]>0?-10:part[2]+10,high=part[1]>0?part[2]+10:-10;
    shift+=Math.max(0,Math.ceil((((low-part[0])/part[1])*d-shift)/interval))*interval;
    const end=Math.min(d,(high-part[0])/part[1]*d);
    for(;shift<end;shift+=interval){
     const ax=sx+shift/d*dx,ay=sy+shift/d*dy;
     if(inView(v,ax,ay))arrows.push([ax,ay,Math.atan2(dy,dx)]);
    }
   }
   gap=mod(gap-d,interval);
  }
 }
 c.save();c.lineCap='round';c.lineJoin='round';
 if(spur||planned)c.setLineDash(spur?[6,6]:palette?[14,12]:[15,6]);
 const width=spur?3.4:v.w<760?5.5:6.4;
 const [edge,ink]=palette||[back?'#12449a':'#164ab9',spur?'#6da9ff':back?'#164fae':'#2478f3'];
 for(const [color,w] of [['#ffffffea',width+4.7],[edge,width+1.8],[ink,width]]){
  c.strokeStyle=color;c.lineWidth=w;c.stroke(p);
 }
 c.setLineDash([]);
 for(const [x,y,rot] of arrows){
  c.save();c.translate(x,y);c.rotate(rot);
  c.beginPath();c.moveTo(-3.4,-3.1);c.lineTo(1.4,0);c.lineTo(-3.4,3.1);
  c.strokeStyle='white';c.lineWidth=2.25;c.stroke();c.restore();
 }
 c.restore();
}
function routeLines(c,v){
 const r=routes[rid];if(!r||!ensureTracks())return;
 if(L.spur)for(const b of D.guides?.aux||D.aux)if(b.g===rid)trail(c,v,b.p,true);
 const access=[...new Set(r.pts)].filter(id=>P[id].offshore).map(id=>[P[id].offshore,P[id].co]);
 if(access.length)trail(c,v,access,true);
 const links=D.guides.routes[rid].accessPaths||D.guides.routes[rid].access;
 if(links?.length)trail(c,v,links,true);
 const paths=legsFor(r,false);
 const cuts=D.guides.routes[rid].cuts;
 if(cuts){
  // Adjacent pieces keep the same river vertex at each change of style.
  const [a,b]=cuts,line=paths[0];
  trail(c,v,[line.slice(b)],false,true,false,['#46586e','#78899e']);
  trail(c,v,[line.slice(0,a+1)],false,false,false,['#884d1c','#bd712f']);
  trail(c,v,[line.slice(a,b+1)]);
 }else if(r.turn!=null){
  // Opposite arrows on a retraced waterway can overlap or cancel.
  // Trim only the duplicate copy in this frame. Keep the nonshared
  // approaches, full itinerary and hit targets for both visits.
  for(const {first,back,turn,points,forward,stopover,depart,until} of D.guides.routes[rid].retraces||[]){
   if(stopover!=null)paths[stopover]=[];
   if(forward){
    if(leg>=turn)paths[first]=paths[first].slice(paths[back].length-1);
    else paths[back]=[];
    continue;
   }
   if(leg>=turn||stopover!=null&&leg>=depart&&leg<until)paths[first]=points?paths[first].slice(0,1-points):[];
   else paths[back]=points?paths[back].slice(points-1):[];
  }
  const draw=back=>{
   for(const broken of [false,true]){
    const group=paths.filter((p,i)=>p.length>1&&(i>=r.returnPath)===back&&r.dashed.includes(i)===broken);
    if(group.length)trail(c,v,group,false,broken,back);
   }
  };
  const inbound=leg<0||leg>=r.turn;
  draw(!inbound);draw(inbound);
 }else if(r.dashed?.length){
  // Parallel attacks share a reading order, not a direction of travel.
  const links=r.readingLinks||[];
  trail(c,v,paths.filter((_,i)=>!r.dashed.includes(i)));
  trail(c,v,paths.filter((_,i)=>r.dashed.includes(i)&&!links.includes(i)),false,true);
  if(links.length)trail(c,v,paths.filter((_,i)=>links.includes(i)),true);
 }else trail(c,v,paths,false,r.plan);
}
// On phones a tall trip card lifts the scale into the map. Move the scale
// along its row rather than displacing a name when a trip is highlighted.
function placeMobileScale(grid){
 const foot=$('foot'),{top,bottom,width}=foot.getBoundingClientRect();
 const left=foot.offsetLeft;
 let shift=0;
 for(let x=left;x+width<=W-left;x+=8){
  if(grid.free([x-2,top-2,x+width+2,bottom+2])){shift=x-left;break}
 }
 foot.style.setProperty('--bar-x',shift+'px');
}
// In a narrow overview several consecutive calls may occupy one pixel.
// Keep every anchor and the original station numbers. A range opens a
// closer map and never selects a stop, advances, or splits the trip.
// 'section' is a temporary zoom. Only 'all' is an explicit preference.
let numberMode='auto';
function rangeView(r,frame,v){
 if(!frame||v.w>=760||r.pts.length<18||selected>=0||pane||quiet||minimized||measure||soundings)return false;
 const root=P[r.pts[0]].co[0];
 const xs=r.pts.map(i=>near(P[i].co[0],root)),ys=r.pts.map(i=>merc(P[i].co[1]));
 return (Math.max(...xs)-Math.min(...xs))*v.k<frame.w*1.28&&
        (Math.max(...ys)-Math.min(...ys))*v.k<frame.h*1.28;
}
function inspectRange([first,last]){
 pause();cancelTap();
 // Even a zoomed section can fit the entire route on a short screen.
 // Keep it expanded until the reader asks for the overview again.
 numberMode='section';renderCard();
 const points=routes[rid].pts.slice(first,last+1).map(resolvePoint);
 fitLine(points,false,Math.min(36,Math.max(15,safeFrame().h*.13)));
}
function routeOverlay(c,v,layout){
 const r=routes[rid], placed=[];
 if(!r)return placed;
 const grid=layout.grid;
 // A free spot beside the controls may still be too close to the screen edge for a finger.
 const frame=overview&&!v.footerHeight?safeFrame():null;
 const canGroup=rangeView(r,frame,v),ranged=canGroup&&numberMode==='auto';
 if(!v.footerHeight){
  const toggle=travel.querySelector('[data-do=badges]');
  if(toggle)toggle.hidden=!canGroup;
 }
 const beyond=(x,y)=>frame&&(x<frame.left||x>frame.left+frame.w||y<frame.top||y>frame.top+frame.h);
 const occupied=v.footerHeight?[]:[travel,$('layers'),$('tools'),$('meter'),$('foot')].filter(el=>!el.hidden&&el.offsetWidth).map(el=>{
  const {left,top,right,bottom}=el.getBoundingClientRect();
  return [left-2,top-2,right+2,bottom+2];
 });
 for(const rect of occupied)grid.add(rect);
 // The selection halo is drawn after route numbers. Reserve its outer rim.
 if(P[selected]){
  const [sx,sy]=xy(v,P[selected].co);
  const halo=box(sx,sy,37,37);grid.add(halo);occupied.push(halo);
 }
 // When many stations share a bay, place nearby numbered badges on short leaders.
 const order=r.pts.map((id,i)=>({id,i})).sort((a,b)=>(b.i===leg)-(a.i===leg));
 const crosses=(x1,y1,x2,y2,q)=>{
  const side=(x,y,u,v,X,Y)=>(u-x)*(Y-y)-(v-y)*(X-x);
  return side(x1,y1,x2,y2,q.x,q.y)*side(x1,y1,x2,y2,q.ax,q.ay)<0&&
         side(q.x,q.y,q.ax,q.ay,x1,y1)*side(q.x,q.y,q.ax,q.ay,x2,y2)<0;
 };
 // Keep a single sequence. At phone overview scale, consecutive calls may be
 // closer than a finger width. On long trips use one tappable range.
 // The expanded mode keeps a button for every station in the same position.
 if(ranged||frame&&(r.turn!=null||r.pts.length>=6&&v.z<4.4)&&frame.w<585&&v.z<5.15&&!quick&&!panActive){
  const groups=[],links=[],capacity=ranged?7:r.turn==null&&v.z<3.3?9:4;
  const span=ranged?Math.min(68,frame.w*.20):34;
  for(let i=0;i<r.pts.length;i++){
   const id=r.pts[i], [x,y]=xy(v,P[id].co);
   if(!inView(v,x,y,8))continue;
   let g=groups.at(-1);
   if(!g||r.turn!=null&&i===r.turn+1||g.length===capacity||g.at(-1).i!==i-1||
      ranged&&(i===leg||i===leg+1&&leg>=0)||g.some(t=>Math.hypot(t.x-x,t.y-y)>span)){
    g=[];groups.push(g);
   }
   g.push({id,i,x,y,current:i===leg});
  }
  // Allocate tight bends near the two ends before the more open centre.
  const room=g=>Math.min(...g.map(t=>Math.min(t.x-frame.left,frame.left+frame.w-t.x)));
  const anchors=groups.flat();
  for(const g of groups.sort((a,b)=>room(a)-room(b)+6*(b.length-a.length))){
   const n=g.length,mx=g.reduce((s,t)=>s+t.x/n,0),my=g.reduce((s,t)=>s+t.y/n,0);
   // Put a range leader on an actual call, even when a long bend or a
   // crossing would place the arithmetic mean well away from the route.
   const dist=t=>Math.hypot(t.x-mx,t.y-my);
   const {x,y}=ranged?g.reduce((a,b)=>dist(a)<=dist(b)?a:b):{x:mx,y:my};
   const step=ranged?(frame.w<295?24:27):frame.w<295?21:23, radius=step/2-1.1, back=r.turn!=null&&g[0].i>r.turn;
   const range=ranged&&n>1?[g[0].i,g.at(-1).i]:null;
   const title=range?(range[0]+1)+'–'+(range[1]+1):'';
   let best=Infinity,group;
   for(const cols of ranged?[n]:n>4?[3,4,2]:n===4?[2,4,1]:n===1?[1]:[n,1]){
    const rows=Math.ceil(n/cols),w=range?title.length*7+(frame.w<295?8:15):cols*step,h=rows*step;
    // Stay on the same side as the direction of travel where space permits.
    for(let d=0;d<=168&&d<best;d+=7){
     const na=d?ranged?16:24:1;
     for(let j=0;j<na;j++){
      const a=j*Math.PI*2/na,ax=x+Math.sin(a)*d,ay=y+(back?-1:1)*Math.cos(a)*d;
      const rect=box(ax,ay,w+3,h+3);
      if(!grid.free(rect)||rect[0]<frame.left-12||rect[2]>frame.left+frame.w+24||
       rect[1]<frame.top-9||rect[3]>frame.top+frame.h+10)continue;
      let score=d+Math.abs(ax-x)*.28+(r.turn!=null&&(back?ay>y:ay<y)?30:0)+(cols===1&&n>1?8:0);
      if(ranged){
       if(anchors.some(t=>inside(rect,t.x,t.y,6)))score+=76;
       if(links.some(l=>inside(l.rect,ax,ay,5)))score+=14;
      }
      if(score>=best)continue;
      // A group placed beyond a name looks like another port. Keep the
      // short leader visible where it meets a dense island group.
      if(n>=2&&capacity>4&&(!ranged||!panActive&&!quick)){
       score+=(rows*cols-n)*3;
       const blocked=layout.labels.some(({rect:b})=>{
        for(let l=5;l<d-5;l+=5)if(inside(b,x+(ax-x)*l/d,y+(ay-y)*l/d,1))return true;
        return false;
       });
       if(blocked)score+=72;
       if(n>4&&ay>y&&y>frame.cy-30)score+=14;
      }
      for(const link of links)if(crosses(x,y,ax,ay,link))score+=60;
      if(score<best){best=score;group={x,y,ax,ay,cols,rows,rect,w,h}}
     }
    }
   }
   if(!group)continue;
   const {ax,ay,cols,rows,rect}=group;
   grid.add(rect);links.push(group);
   if(range){
    for(const t of g)placed.push({...t,found:true,radius,ax,ay,range,title,rect});
    continue;
   }
   g.forEach((t,j)=>placed.push({...t,found:true,radius,
    ax:ax+((j%cols)-(Math.min(cols,n-Math.floor(j/cols)*cols)-1)/2)*step,ay:ay+(Math.floor(j/cols)-(rows-1)/2)*step}));
  }
  for(const {ax,ay,x,y} of links){
   line(c,x,y,ax,ay,'#ffffffdf',3);line(c,x,y,ax,ay,'#2a569d',1.2);
  }
  for(const {x,y} of placed)circ(c,x,y,2.6,'white','#184899',1.2);
  for(const {ax,ay,w,h} of links){
   c.beginPath();c.roundRect(ax-w/2-1,ay-h/2-1,w+2,h+2,Math.min(13,Math.min(w,h)/2));
   c.fillStyle='white';c.fill();
  }
 }
 for(const {id,i} of order){
  if(placed.some(t=>t.i===i))continue;
  const p=P[id], [x,y]=xy(v,p.co);
  if(!inView(v,x,y,8))continue;
  const current=i===leg, radius=current?13.7:(r.pts.length>=17&&v.z<6?9.75:11);
  let ax=x,ay=y,found=false,best=Infinity;
  // A line crossing an existing badge or leader is costlier than a slightly longer one.
  for(const d of [0,18,23,29,36,44,54,65,80,98,116,137]){
   if(d>best)break;
   const n=d===0?1:d<43?16:32;
   for(let a=0;a<n;a++){
    const angle=-Math.PI/2+(i%2?1:-1)*Math.PI*2*a/n;
    const px=x+Math.cos(angle)*d,py=y+Math.sin(angle)*d;
    const b=box(px,py,2*radius+3,2*radius+3);
    if(!grid.free(b))continue;
    let score=d+(beyond(px,py)?112:0);
    for(const t of placed){
     if(crosses(x,y,px,py,t))score+=38;
     if(d>0){
      const u=clamp(((t.ax-x)*(px-x)+(t.ay-y)*(py-y))/(d*d),0,1);
      if(Math.hypot(t.ax-x-(px-x)*u,t.ay-y-(py-y)*u)<t.radius+2)score+=46;
     }
    }
    if(score<best){best=score;ax=px;ay=py;found=true}
    if(score===d)break;
   }
  }
  if(found)grid.add(box(ax,ay,2*radius+3,2*radius+3));
  if(!found){
   for(const d of [0,16,27,39,54,76,109,140,160]){
    for(let a=0;a<20;a++){
     const px=x+Math.cos(a*.314)*d,py=y+Math.sin(a*.314)*d;
     const b=box(px,py,2*radius+2,2*radius+2);
     if(!beyond(px,py)&&inView(v,px,py,-radius)&&py>=(v.w<760?110:77)&&!occupied.some(r=>overlaps(r,b))&&!layout.labels.some(t=>overlaps(b,t.rect))&&!placed.some(t=>Math.hypot(t.ax-px,t.ay-py)<radius+t.radius+2)){
      ax=px;ay=py;grid.add(b);found=true;break;
     }
    }
    if(found)break;
   }
  }
  const point={id,i,x,y,ax,ay,radius,current,found};
  placed.push(point);
  if(Math.hypot(ax-x,ay-y)>5){
   line(c,x,y,ax,ay,'white',3.8);line(c,x,y,ax,ay,'#1755bf',1.65);
   circ(c,x,y,3.3,'#135ad1','white',1.3);
  }
 }
 for(const p of placed){
  const {ax,ay,radius,current,i}=p;
  if(p.range){
   if(i!==p.range[0])continue;
   const w=p.rect[2]-p.rect[0]-5;
   c.beginPath();c.roundRect(ax-w/2,ay-radius,w,2*radius,radius);
   c.fillStyle=r.turn!=null&&i>r.turn?'#164486':'#1267d2';c.fill();
   c.font='bold '+(radius<11?'11':'12')+'px "Segoe UI",sans-serif';c.fillStyle='white';
   c.textAlign='center';c.textBaseline='middle';c.fillText(p.title,ax,ay+.4);continue;
  }
  if(current)circ(c,ax,ay,radius+5,'#3479ff40');
  circ(c,ax,ay,radius,current?'#0d357d':r.turn!=null&&i>r.turn?'#174da3':'#1764da','white',2.25);
  c.font='650 '+(current?14:radius>10?12:11)+'px "Segoe UI",sans-serif';
  c.textAlign='center';c.textBaseline='middle';c.fillStyle='white';c.fillText(i+1,ax,ay+.35);
 }
 return placed;
}
function highlightName(c,rect){
 const [l,n,r,s]=rect;
 c.beginPath();c.roundRect(l-1,n-1,r-l+2,s-n+2,7);
 c.fillStyle='#ffffffef';c.fill();c.strokeStyle='#1767be';c.lineWidth=1.5;c.stroke();
}
function chosen(c,v,layout){
 const p=P[selected];if(!p||soundings||measure)return;
 const [x,y]=xy(v,p.co);
 if(!inView(v,x,y,12))return;
 const ln=layout.hits.find(t=>t.id===selected);
 // Water names can sit directly on the anchor. Frame the name instead
 // of drawing a location ring through the middle of its characters.
 if(ln?.water&&ln.rect&&inside(ln.rect,x,y,14)){highlightName(c,ln.rect);return}
 circ(c,x,y,15.5,'#2477f326','#ffffffee',4.2);
 circ(c,x,y,15.5,null,'#196bee',2.15);
 if(!ln?.icon)circ(c,x,y,5.5,'#176be7','white',2);
 if(!ln?.rect){
  const t=layout.label(mapPlaceTitle(p),15,'650','#163e82',{id:selected,extra:true});
  const w=layout.place(t,layout.around(x,y,18,'nsefabcdo'));
  if(w)layout.hits.push({id:selected,x,y,rect:w.rect,icon:box(x,y,12,12)});
 }
}
function drawInk(c,v){
 resetTransform(c,v);
 if(c===fg)c.clearRect(0,0,v.w,v.h);
 c.lineJoin=c.lineCap='round';
 const layout=layoutLabels(c,v);
 if(c===fg&&sheet()&&!quiet&&!travel.hidden)placeMobileScale(layout.grid);
 cityDiagram(c,v);
 drawGradedRoads(c,v);
 routeLines(c,v);
 drawMeasure(c,v,layout);
 drawReferenceInk(c,v,layout);
 if(reach)drawReach(c,v,layout);
 for(const t of layout.labels)if(t.anchor&&!inside(t.rect,...t.anchor,1)){
  circ(c,...t.anchor,2.9,'#87d1d4','white',2.5);
  circ(c,...t.anchor,2.9,'#87d1d4','#267782',1.1);
 }
 drawFieldLeaders(c,layout.labels);
 layout.stations=routeOverlay(c,v,layout);
 chosen(c,v,layout);
 for(const [x,y] of layout.points)circ(c,x,y,2.3,'#735782','white',1);
 for(const t of layout.badges)marker(c,t);
 if(landmark){
  const [x,y]=xy(v,[landmark.lon,landmark.lat]);
  const t=layout.labels.find(t=>t.landmark===landmark.id);
  if(t)highlightName(c,t.rect);
  else circ(c,x,y,5,'#1767be','white',2);
 }
 if(L.ming||currentMing())paintMing(c,v,layout.labels);
 drawMeasurePins(c,v);
 for(const t of layout.labels)lettering(c,t);
 return layout;
}
function hitAt(x,y,touch=false){
 const fuzz=touch?6:1;
 let badge=null,gap=Infinity;
 for(const s of stations){
  if(s.range){
   if(inside(s.rect,x,y,touch?1:0))return {id:s.id,range:s.range};
   continue;
  }
  const d=Math.hypot(s.ax-x,s.ay-y);
  if(d<=s.radius+fuzz&&d<gap){badge=s;gap=d}
 }
 if(badge)return {id:badge.id,leg:badge.i};
 let spot=hits.find(h=>h.rect&&inside(h.rect,x,y));
 // Overlapping touch padding should not give the earlier pin every tap.
 if(!spot){
  let best=Infinity;
  for(const h of hits)if(h.icon&&inside(h.icon,x,y,fuzz+2)){
   const d=Math.hypot(h.x-x,h.y-y);
   if(d<best){spot=h;best=d}
  }
 }
 spot??=stations.find(h=>Math.hypot(h.x-x,h.y-y)<7+fuzz);
 if(spot){
  // Numbered badges navigate the route. A guide's own pins open its place cards.
  const n=figure||inspected||landmark?-1:visitIndex(routes[rid],spot.id);
  return {id:spot.id,leg:n};
 }
 if(mingActive||L.ming){
  const item=labels.find(t=>t.ming&&(inside(t.rect,x,y,fuzz)||Math.hypot(x-t.mingAt[0],y-t.mingAt[1])<=6+fuzz));
  if(item)return {ming:item.ming};
 }
 const nearby=labels.find(t=>t.term&&inside(t.rect,x,y,fuzz));
 if(nearby)return {term:nearby.term};
 const ref=labels.find(t=>t.landmark&&(inside(t.rect,x,y,fuzz)||t.anchor&&Math.hypot(x-t.anchor[0],y-t.anchor[1])<=6+fuzz));
 if(ref)return {landmark:ref.landmark};
 const road=labels.find(t=>t.road!=null&&inside(t.rect,x,y,fuzz));
 if(road)return {road:road.road};
 if(onRoads()){
  const stroke=roadAt(x,y,touch);
  if(stroke)return stroke;
 }
 const basin=labels.find(t=>t.hydro&&inside(t.rect,x,y,fuzz));
 if(basin)return {hydro:basin.hydro};
 if(!pane||pane==='district'||pane==='territories')return districtPick(x,y);
 return null;
}
