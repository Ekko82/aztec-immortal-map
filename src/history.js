// Offline editorial notes are keyed by stable story / gazetteer IDs. An
// entry can have a place and sources but no securely dated event.
const canalID='term-87c20cbbfe', tonghuiID='term-02d9299748';
const historyZones=['大明内地','京杭漕运','东北与草原','日本与琉球','朝鲜','墨西哥与玛雅','北太平洋与北美','加勒比与南美','亚洲与南太平洋','伊比利亚与外岛','欧洲其他地区','非洲与西亚'];
// Story notes and the Ming gazetteer travel independently. Searching
// either index and travelling do not require both sets of articles.
const archiveKeys=new Set(D.historyIds);
const editions={history:{},ming:{}};
let archives,historyEntries;
const hasHistory=key=>archiveKeys.has(String(key));
function ensureHistory(kind='history'){
 const state=editions[kind],key=kind+'_0_0';
 if(state.data)return true;
 if(state.pending||state.failed)return false;
 function unpack(block){
  const data=JSON.parse(new TextDecoder().decode(expand(key,block)));
  if(!data.sources)throw Error('Missing sources');
  if(kind==='history'){
   if(!data.cards||!D.historyIds.every(k=>data.cards[k]))throw Error('Incomplete archive');
   historyEntries=Object.entries(data.cards);archives=data;
  }else if(!data.entries||!Object.keys(ming.lines).every(k=>data.entries[k]))throw Error('Incomplete gazetteer');
  state.data=data;
 }
 if(!webEdition){unpack();return true}
 state.pending=true;
 loadBlock(key).then(unpack).catch(()=>{
  rejectGroup(locations.get(key)?.[0]);state.failed=true;
 }).finally(()=>{
  state.pending=false;
  // Update only the cards that are still visible. A slow response must not
  // bring back an old page or rebuild the controls of an active trip.
  if(kind==='history')for(const el of atlas.querySelectorAll('[data-wait-card]')){
   const focus=el.contains(document.activeElement),parent=el.parentElement;
   el.outerHTML=historyNotes(el.dataset.waitCard,el.hasAttribute('data-short'));
   if(focus)parent.querySelector('.hist button')?.focus({preventScroll:true});
  }
  if(drawer.querySelector(kind==='ming'?'[data-wait-ming]':'[data-wait-shelf]')){
   const top=drawer.scrollTop;drawer.innerHTML=htmlFor(pane);drawer.scrollTop=top;
  }
 });
 return false;
}
function waitingHistory(kind='history'){
 return editions[kind].failed?'<button class="soft smallAction" data-retry-history="'+kind+'">史料载入失败 · 点此重试</button>':'<span tabindex="-1" role="status">正在加载史料…</span>';
}
function retryHistory(kind){
 editions[kind].failed=false;
 const buttons=atlas.querySelectorAll('[data-retry-history="'+kind+'"]');
 if(!buttons.length)return;
 for(const b of buttons)b.outerHTML=waitingHistory(kind);
 ensureHistory(kind);
}
if(webEdition)window.addEventListener('online',()=>{
 for(const kind in editions)if(editions[kind].failed)retryHistory(kind);
});
const pendingShelf=()=>head('历史地理与出处','')+'<div class="inset" data-wait-shelf>'+waitingHistory()+'</div>';
const isCanalGuide=f=>f?.id===canalID||f?.id===tonghuiID;
const sourceLine=(card,s)=>card.refs.indexOf(s)+1;
const mapPlaceTitle=p=>modern()?(p.modernName||(p.periodLabel?p.t:p.label||p.t)):periodTitle(p)||p.label||p.t;
const storyTitle=p=>p.seat||p.periodLabel?mapPlaceTitle(p):p.t;
const presentTitle=p=>p.ref&&!normalize(p.v).includes(normalize(p.ref))?p.v+' · '+p.ref:p.v;
const outlineTitle=p=>[p.seat,p.group].filter(Boolean).join(' · ');
function historyNotes(key,skipIntro=false){
 if(!hasHistory(key))return '';
 if(!ensureHistory())return '<section class="hist" data-wait-card="'+esc(key)+'"'+(skipIntro?' data-short':'')+'>'+waitingHistory()+'</section>';
 const card=archives.cards[key];
 const refs=card.refs.map((id,j)=>{
  const [title,url]=archives.sources[id];
  return '<li><span>'+(j+1)+'</span>'+ext(url,title)+'</li>';
 }).join('');
 const events=card.events.map(([when,year,story,s])=>{
  const n=sourceLine(card,s);
  return '<li><div class="factDate">'+(when?'<b>'+esc(when)+'</b>':'')+
     (year?'<span>'+esc(year)+'</span>':'')+
     '<button class="citeMark" data-cite="'+n+'" aria-label="查看出处 '+n+'" title="'+esc(archives.sources[s][0])+'">'+n+'</button></div><div>'+esc(story)+'</div></li>';
 }).join('');
 return '<section class="hist" data-history="'+esc(key)+'" aria-label="史料与沿革">'+
   '<div class="histTop"><h3>'+icon('book')+'历史地理</h3>'+
     '<button data-cite="0" title="在卡片下方列出资料名称与链接">出处 '+card.refs.length+icon('down')+'</button></div>'+
   (skipIntro?'':'<p class="histWhere">'+esc(card.where)+'</p>')+
   mingCrossLink(key)+
   (events?'<ol class="chronicle">'+events+'</ol>':'')+
   (card.note?'<div class="histNote">'+esc(card.note)+'</div>':'')+
   '<details class="sources"><summary>史料与参考资料<span>'+card.refs.length+' 项</span></summary>'+
     '<ol>'+refs+'</ol><small>资料标题和摘要可离线阅读，原页需联网打开。</small></details></section>';
}
function revealSource(button){
 const doc=button.closest('.hist').querySelector('details'),i=Number(button.dataset.cite);
 doc.open=true;
 doc.querySelectorAll('li').forEach((li,j)=>li.classList.toggle('cited',j+1===i));
 const target=i?doc.querySelectorAll('a')[i-1]:doc.querySelector('summary');
 target?.focus({preventScroll:true});
 target?.scrollIntoView({block:'center',behavior:reduce.matches?'instant':'smooth'});
}
function modernReference(p){
 if(!hasHistory(p.index))return '<p class="small">'+esc(p.geo)+'</p>';
 return '<details class="placeCompare"'+(modern()?' open':'')+'><summary>'+icon('globe')+'今地与定位说明</summary>'+
   '<b>'+esc(presentTitle(p))+'</b><p>'+esc(p.geo)+'</p></details>';
}
function sourceEntry(){
 return row('data-open="records"','book','历史地理与出处',archiveKeys.size+' 条 · 查年号、建置与地名沿革','gold');
}
let historyZone='大明内地';
function historyRow(key,card,caption=''){
 const term=gazetteer.get(key),p=term?null:P[key];
 const title=term?.name||storyTitle(p);
 return row(term?figureLink(term,term.prefer):'data-spot="'+key+'"',term?'book':placeKind(p)[1],
   title,caption||card.where,term?'gold':placeKind(p)[2]);
}
function historyShelf(){
 if(!ensureHistory())return pendingShelf();
 const hits=historyEntries.filter(([,c])=>c.region===historyZone);
  const rank=k=>P[k]?.seat==='留都'?1:P[k]?.seat?0:2;
  hits.sort(([a],[b])=>rank(a)-rank(b));
  const regions=historyZones.map(t=>'<option'+(t===historyZone?' selected':'')+'>'+t+'</option>').join('');
  return head('历史地理与出处',archiveKeys.size+' 条资料 · 当前地区 '+hits.length+' 条')+
    '<div class="chronFilters"><div class="selectWrap"><select id="archiveZone" aria-label="选择史料地区">'+regions+'</select>'+icon('down')+'</div>'+
    (historyZone==='京杭漕运'?chip('全程图',figureLink(gazetteer.get(canalID))):chip('京杭漕运','data-archive="京杭漕运"'))+'</div>'+
    mingEntry()+'<div class="recordsIntro">可搜“永乐十年”或“史料 1412 满泾卫”。单输数字查小说章节。</div>'+
    '<div class="list chronList">'+(historyZone==='京杭漕运'?canalEntry():'')+
    hits.filter(([k])=>historyZone!=='京杭漕运'||k!==canalID).map(([k,c])=>historyRow(k,c)).join('')+'</div>';
}
// Keep ordinary chapter searches separate. A bare "1412" still opens the
// novel, while an era or "史料 1412 满境卫" searches the historical records.
const reignQuery=/^(?:洪武|建文|永乐|洪熙|宣德|正统|景泰|天顺|成化|弘治|正德|嘉靖|隆庆|万历|泰昌|天启|崇祯|应仁|文明|延德|明应|文龟|永正|宽正|文正|承和|天历|文安|长享|明德|元弘|应永|永享|嘉吉|康正|享德|长禄|宝德|大永|历应|天正|庆长|弘安|宽文|建久|至正|顺治|康熙|乾隆|雍正|嘉庆)(?:[一二三四五六七八九十元]+年?|\d{1,2}年?|年间)?$/;
const eraWord=s=>normalize(s).replace(/応/g,'应').replace(/禎/g,'祯').replace(/祿/g,'禄');
function historyQuery(str){
 if(/^(?:史料|史实|历史地理|公元)/.test(str))return true;
 return str.split(/\s+/).some(w=>reignQuery.test(eraWord(w)));
}
function eventWord(s){
 let q=eraWord(s);
 if(!reignQuery.test(q))return q;
 const d='零一二三四五六七八九';
 return q.replace(/年间$/,'').replace(/(\d+)年?$/,(_,digits)=>{
   const n=Number(digits);
   return (n===1?'元':n<10?d[n]:(n>=20?d[Math.floor(n/10)]:'')+'十'+(n%10?d[n%10]:''))+'年';
 }).replace(/一年$/,(m,offset)=>offset===2?'元年':m);
}
let historyIndex;
function historySearch(str){
 if(!ensureHistory())return pendingShelf();
 const q=str.replace(/^(?:史料|史实|历史地理)(?:索引)?\s*/,'').replace(/^公元\s*/,'').trim();
 if(!q)return historyShelf();
 const words=q.split(/\s+/).map(eventWord);
 const ce=words.find(w=>/^\d{3,4}年?$/.test(w));
 const era=words.find(w=>reignQuery.test(w));
 const rest=words.filter(w=>w!==ce&&w!==era);
 const yearMatch=ce&&new RegExp('(^|[^0-9])'+parseInt(ce)+'(?![0-9])');
 historyIndex??=historyEntries.map(([key,c])=>{
  const p=gazetteer.get(key)||P[key];
  const names=[p.name,p.t,p.label,p.periodLabel,...(p.aliases||'').split(/\s+/)].filter(Boolean).map(eraWord);
  const info=[...names,c.where,c.note,c.region,...c.refs.map(r=>archives.sources[r][0])].map(eraWord).join(' ');
  return {key,c,names,info,events:c.events.map(([w,y,s])=>[eraWord(w),y,eraWord(s)])};
 });
 const results=[];
 for(const {key,c,names,info,events} of historyIndex){
  const needed=rest.filter(w=>!info.includes(w));
  const index=events.findIndex(([when,y,txt])=>
   (!ce||!/公元前|前\s*\d+年?/.test(y)&&yearMatch.test(y))&&(!era||when.includes(era))&&
   needed.every(w=>when.includes(w)||txt.includes(w)||y.includes(w)));
  if(index<0&&(ce||era||needed.length))continue;
  const direct=rest.some(w=>names.includes(w));
  const evt=c.events[index];
  const excerpt=evt&&(ce||era||needed.length||rest.some(w=>events[index].some(field=>field.includes(w))));
  results.push([key,c,excerpt?evt.slice(0,3).filter(Boolean).join(' · '):'',direct?0:excerpt?1:2]);
 }
 results.sort((a,b)=>a[3]-b[3]);
 const title=ce&&words.length===1?parseInt(ce)+' 年':q;
 return head('史料 · '+title,results.length+' 条相关地点记录')+
   '<div class="list chronList">'+results.map(([k,c,caption])=>historyRow(k,c,caption)).join('')+
   (results.length?'':'<div class="empty">目前没有查到相应记载。</div>')+sourceEntry()+'</div>';
}
// Diagrams share the same geographic anchor points as the linked cards.
function cityPlaces(p){
 const links=[];
 if(p.cityAccess){
  const [id,part,title]=p.cityAccess,term=gazetteer.get(id);
  links.push(chip(title,figureLink(term,part)));
  for(const [key,t] of p.cityLinks||[])links.push(chip(t,figureLink(term,key)));
 }
 if(p.twin!=null)links.push(chip('另见'+(p.twin<826?'北京':'南京')+'的'+(p.label||p.t),'data-spot="'+p.twin+'"'));
 if(p.cityIndex!=null)links.push(spotChips([p.cityIndex]));
 return links.length?'<div class="waterAccess cityLinks">'+links.join('')+'</div>':'';
}
// Kyoto's excavated road relationships are clearer in a small schematic.
// The schematic has no projected coordinates and cannot be used for distances.
function kyotoStreets(part){
 if(part!=='duel'&&part!=='south')return '';
 const upper=part==='duel';
 const name=upper?'上京 · 两座战桥':'下京 · 沿四条往东';
 const text=(x,y,s,cls='')=>'<text x="'+x+'" y="'+y+'" class="'+cls+'">'+s+'</text>';
 const paths=(line,cls)=>'<path class="'+cls+'" d="'+line+'"/>';
 const bridge=(x,y,s)=>'<rect x="'+(x-10)+'" y="'+(y-5)+'" width="20" height="10" rx="2"/>'+text(x,y+22,s,'main');
 const g=upper?
  paths('M28 8Q40 73 29 118T33 182 M114 8Q119 38 113 69L113 105','stream')+
  paths('M85 42H146 M169 19V124 M249 19V124 M142 98H270 M11 139H258 M253 167H310 M260 149V180','street')+
  text(55,18,'堀川','river')+text(89,18,'小川','river')+
  bridge(117,42,'百百桥')+bridge(28,139,'一条戻桥')+text(74,95,'山名邸','red')+
  text(169,18,'室町小路')+text(249,18,'乌丸小路')+text(208,75,'室町殿','red')+
  text(288,46,'相国寺')+text(209,115,'北小路')+text(147,157,'一条大路')+
  text(286,155,'御所','red')+text(283,183,'土御门'):
  paths('M228 5Q238 54 226 95L227 140','stream')+
  paths('M10 66H307 M35 17V107 M105 17V125 M162 21V104 M76 124H184','street')+
  text(35,23,'町小路')+text(105,23,'室町小路')+text(162,23,'乌丸')+text(228,23,'鸭川','river')+
  text(37,55,'四条町','main')+text(106,55,'四条室町','main')+
  text(181,85,'四条大路')+bridge(231,66,'四条桥')+text(291,55,'祇园社','red')+
  text(105,100,'酒坊','red')+text(136,139,'绫小路');
 return '<figure class="streetGuide"><figcaption>'+name+'<span>北 ↑　方位示意</span></figcaption>'+
  '<svg role="img" aria-label="'+name+'，仅表示街道、桥梁与地标的相对位置" viewBox="0 0 320 '+(upper?190:147)+'">'+g+'</svg></figure>';
}
function cityArticle(f){
 const t=f.term,[part,,description,ids]=t.views.find(a=>a[0]===f.compare);
 const citySite=t.city??608;
 const inset=citySite!==608&&D.cityWater.find(m=>m.name===(citySite===731?'京都':'南京'));
 const more=citySite===731?chip('和国商路','data-route="4"'):
  (part==='water'&&citySite===608?chip('上游 · 京西西湖','data-spot="825"')+chip('下游 · 通惠河',figureLink(gazetteer.get(tonghuiID))):'')+
  chip('看京杭漕运',figureLink(gazetteer.get(canalID)));
 return '<p>'+esc(description)+'</p>'+(citySite===731?kyotoStreets(part):'')+
   '<div class="wrap figPlaces">'+spotChips(ids)+'</div>'+
  '<aside class="basisNote">'+(part==='base'?'第 '+chapterLinks(t.chapters)+' 章 · '+esc(t.note):
   part==='water'?esc(inset?inset.note:D.beijing.scope):
   part==='avenue'?'金线表示中轴方向。皇城与宫城以内只列门殿次序，没有逐处定位。':
   inset?.wall?esc(inset.wallNote):part==='duel'?'北小路在室町殿南面，约当今出川通一带。战乱中街道曾被截断，图上不连接上下京。':part==='south'?'四条町与四条室町是两个路口。鸡鉾町一带出土的埋瓮与酒坊有关。':'所列为历史地标。金圈用来辨认方位，不表示人物走过的路线。')+'</aside>'+
   '<div class="waterAccess">'+(part==='base'||ids.includes(citySite)?'':chip(P[citySite].label,'data-spot="'+citySite+'"'))+more+'</div>'+
  historyNotes(t.id)+restoreTrip()+'</article>';
}
const city=D.beijing;
const nearOldCity=v=>!modern()&&v.z>=9.3&&v.s<merc(40.002)&&v.n>merc(39.894)&&copies(v,116.26,116.44).length;
function cityLabels(v,place,label,around){
 if(!L.region)return;
 for(const m of D.cityWater)if(insetVisible(m,v))for(const [text,co,min] of m.labels){
  if(v.z<min||!(text==='后湖'?L.waters:L.streams)||text==='后湖'&&v.z<13)continue;
  const [x,y]=xy(v,co);
  if(inView(v,x,y,1))place(label(text,12.5,'550','#146689',{water:true}),around(x,y,6,'nsefabcd'),8,4);
 }
 for(const m of D.cityWater)if(m.axis&&insetVisible(m,v)&&v.z>11.6){
  const [a,b]=m.axis.map(resolvePoint);
  const [x,y]=xy(v,[(a[0]+b[0])/2,(a[1]+b[1])/2]);
  if(inView(v,x,y,2))place(label('御道中轴',12.5,'600','#925414'),around(x,y,6,'efabcd'),6,4);
 }
 if(!nearOldCity(v))return;
 for(const [text,co,min] of city.labels){
  if(v.z<min||!(text==='太液池'?L.waters:L.streams))continue;
  const [x,y]=xy(v,co);
  if(inView(v,x,y,1))place(label(text,12.5,'550','#146689',{water:true}),around(x,y,6,'nsefabcd'),8,4);
 }
}
// Pass through the shared gates and confluences, including the two bridges.
function cityWater(v,nodes,ring=false){
 return curveThrough(nodes.map(t=>xy(v,resolvePoint(t))),ring);
}
function curveThrough(pts,ring=false){
 const n=pts.length;
 const at=i=>pts[ring?(i+n)%n:clamp(i,0,n-1)];
 const p=new Path2D();
 p.moveTo(...pts[0]);
 for(let i=0;i<(ring?n:n-1);i++){
  const [u,w]=at(i-1),[x,y]=at(i),[a,b]=at(i+1),[r,s]=at(i+2);
  p.bezierCurveTo(x+(a-u)/7,y+(b-w)/7,a+(x-r)/7,b+(y-s)/7,a,b);
 }
 if(ring)p.closePath();
 return p;
}
// Secondary city waterways show the historic relationships at local scale.
// Stream termini match the actual level at which adjoining reaches are visible.
function insetVisible(m,v){
 const [w,s,e,n]=m.bounds;
 return !modern()&&v.z>=m.level&&v.n>=merc(s)&&v.s<=merc(n)&&copies(v,w,e).length;
}
function insetStroke(m,v,size){
 if(m.name==='京都')return riverWidth(v.z,410);
 return clamp(1.16+(v.z-9)*.54,1.1,6)*(size||.65);
}
function insetWall(c,v,m){
 if(!m.wall||v.z<9.24)return;
 const path=polyPath(v,m.wall.map(resolvePoint),true);
 const axis=polyPath(v,m.axis.map(resolvePoint));
 const width=clamp((v.z-9)*.46+.57,.84,3.56);
 c.save();
 c.globalAlpha*=clamp((v.z-9.24)*1.45,0,1);
 c.lineJoin='round';
 c.fillStyle='rgba(253,237,203,.49)';c.fill(path);
 c.strokeStyle='#fff4d9';c.lineWidth=width+1.55;c.stroke(path);
 c.strokeStyle='#916548';c.lineWidth=width;c.stroke(path);
 c.strokeStyle='rgba(255,253,240,.97)';c.lineWidth=width+1.65;c.stroke(axis);
 c.strokeStyle='#cf922e';c.lineWidth=width;c.stroke(axis);
 c.restore();
}
function drawInset(c,v,m){
 c.save();
 c.globalAlpha*=clamp((v.z-m.level)*1.6+.35,.35,1);
 insetWall(c,v,m);
 if(L.streams){
  c.strokeStyle='#76bbd6';
  for(const [,nodes,size] of m.lines){
   const weight=insetStroke(m,v,size),path=cityWater(v,nodes);
   if(weight>2.2){
    c.strokeStyle='#5aabca91';c.lineWidth=weight+.88;c.stroke(path);
   }
   c.lineWidth=weight;c.strokeStyle=weight<1.55?'#73bdd9':riverTint;c.stroke(path);
  }
 }
 if(L.waters&&m.lake){
  c.strokeStyle='#569cb9';c.lineWidth=.78;
  for(const ring of [m.lake,...m.islands]){
   const path=cityWater(v,ring,true);
   c.fillStyle=ring===m.lake?'#8aceed':'#e0edc9';c.fill(path);c.stroke(path);
  }
 }
 c.restore();
}
function insetReading(m,v,c,a,b){
 if(m.lake&&L.waters&&c.isPointInPath(cityWater(v,m.lake,true),a,b)){
  if(m.islands.some(r=>c.isPointInPath(cityWater(v,r,true),a,b)))return ['后湖 · 湖中岛屿',m.note];
  return ['后湖 · 湖面推绘',m.note];
 }
 if(L.streams)for(const [title,pts,w] of m.lines){
  c.lineWidth=insetStroke(m,v,w)+3;
  if(c.isPointInStroke(cityWater(v,pts),a,b))return [title+(w?' · 水系推绘':' · 上游方向示意'),m.note];
 }
 if(m.wall&&v.z>=9.6){
  c.lineWidth=6;
  if(c.isPointInStroke(polyPath(v,m.axis.map(resolvePoint)),a,b))return ['南京 · 御道中轴','金线表示正阳门至午门的中轴方向，未测绘路宽。'];
  if(c.isPointInStroke(polyPath(v,m.wall.map(resolvePoint),true),a,b))return ['南京 · 京城墙',m.wallNote];
 }
}
function cityDiagram(c,v){
 for(const m of D.cityWater)if(insetVisible(m,v))drawInset(c,v,m);
 if(!nearOldCity(v))return;
 const wall=polyPath(v,city.wall.map(resolvePoint),true),unit=v.k/85460;
 c.save();
 c.globalAlpha*=clamp((v.z-9.3)*1.15,0,1);
 c.fillStyle='rgba(251,234,207,.53)';c.fill(wall);
 if(L.streams){
  c.strokeStyle='#76bbd6';c.lineWidth=clamp(unit*90,2.1,19);c.stroke(wall);
  c.lineWidth=clamp(unit*30,1.5,6.5);
  for(const [,nodes] of city.ways)c.stroke(cityWater(v,nodes));
 }
 if(L.waters){
  c.strokeStyle='#569cb9';c.lineWidth=.78;
  for(const group of [city.lakes,city.islands]){
   c.fillStyle=group===city.lakes?'#8aceed':'#e0edc9';
   for(const [,nodes] of group){
    const path=cityWater(v,nodes,true);
    c.fill(path);c.stroke(path);
   }
  }
 }
 c.strokeStyle='#94624c';c.lineWidth=clamp(unit*19,1,4.6);c.stroke(wall);
 c.restore();
 drawPalace(c,v);
}
const palaceLayout=byName.get('紫禁城').layout;
function palacePlan(v){
 if(v.z<10.8)return;
 const {north,south,length,width,moat}=palaceLayout;
 const [nx,ny]=xy(v,P[north].co),[sx,sy]=xy(v,P[south].co);
 const k=Math.hypot(nx-sx,ny-sy)/length,w=width*k,h=length*k,r=moat*k;
 const x=(nx+sx)/2,y=(ny+sy)/2;
 if(x+h<0||x-h>v.w||y+h<0||y-h>v.h)return;
 const angle=Math.atan2(nx-sx,sy-ny);
 const river=L.streams&&w>28?curveThrough(city.inner.map(([a,b])=>[a*w,b*h])):null;
 return {x,y,w,h,k,r,angle,river};
}
function drawPalace(c,v){
 const plan=palacePlan(v);
 if(!plan)return;
 const {x,y,w,h,k,r,angle,river}=plan;
 c.save();
 c.translate(x,y);
 c.rotate(angle);
 c.globalAlpha*=clamp((v.z-10.8)*.91,0,1);
 // The wall and moat are dimensioned diagrams, not surveyed footprints.
 if(L.waters){
  c.fillStyle='#78c1e1';c.strokeStyle='#529bb9';c.lineWidth=.8;
  c.fillRect(-w/2-r,-h/2-r,w+2*r,h+2*r);
  c.strokeRect(-w/2-r,-h/2-r,w+2*r,h+2*r);
 }
 c.fillStyle='#fff0d9';c.fillRect(-w/2,-h/2,w,h);
 c.strokeStyle='#9b5746';c.lineWidth=clamp(12*k,1.4,4.2);c.lineJoin='miter';
 c.strokeRect(-w/2,-h/2,w,h);
 if(river){
  c.strokeStyle='#60aecf';c.lineWidth=clamp(9*k,1.2,4);
  c.stroke(river);
 }
 c.restore();
}
function cityReading(point,v,c){
 for(const m of D.cityWater)if(insetVisible(m,v)){
  const result=insetReading(m,v,c,...xy(v,point));if(result)return result;
 }
 if(!nearOldCity(v))return;
 const [a,b]=xy(v,point),plan=palacePlan(v);
 const water=name=>[name+' · 水系推绘','这里表示明代水系的大致位置，没有可用于估算水深的测量数据。'];
 if(plan){
  const {x,y,w,h,k,r,angle,river}=plan;
  const dx=(a-x)*Math.cos(angle)+(b-y)*Math.sin(angle);
  const dy=(b-y)*Math.cos(angle)-(a-x)*Math.sin(angle);
  if(river){
   c.lineWidth=clamp(9*k,1.2,4)+3;
   if(c.isPointInStroke(river,dx,dy))return water('内金水河');
  }
  if(L.waters&&Math.max(Math.abs(dx)-w/2,Math.abs(dy)-h/2)>0&&
     Math.abs(dx)<=w/2+r&&Math.abs(dy)<=h/2+r)return water('紫禁城筒子河');
 }
 if(L.waters){
  for(const [name,ring] of city.islands)if(c.isPointInPath(cityWater(v,ring,true),a,b))return [name+' · 岛屿推绘','岛岸与湖面均为示意，未复原岛上的历史地形。'];
  for(const [name,ring] of city.lakes)if(c.isPointInPath(cityWater(v,ring,true),a,b))return water(name);
 }
 if(L.streams){
  c.lineWidth=clamp(v.k/85460*30,1.5,6.5)+3;
  for(const [name,path] of city.ways)if(c.isPointInStroke(cityWater(v,path),a,b))return water(name);
  c.lineWidth=clamp(v.k/85460*90,2.1,19);
  if(c.isPointInStroke(polyPath(v,city.wall.map(resolvePoint),true),a,b))return water('京城护城河');
 }
}
function canalEntry(){
 return row('data-figure="'+canalID+'"','route','京杭大运河','杭州北郭务 → 北京朝阳门 · 六段看漕运','gold');
}
function canalPlace(i){
 const guide=gazetteer.get(canalID);
 const seg=guide.legs?.find(t=>t.points.includes(i));
 const part=i===768?'jing':i===550?'jiangnan':seg?.key;
 if(!part)return '';
 return '<div class="waterAccess">'+chip('看京杭漕运',figureLink(guide))+
  chip(guide.legs.find(a=>a.key===part).keys.split(' ')[0],figureLink(guide,part))+'</div>';
}
function canalArticle(f){
 const t=f.term,part=t.legs.find(a=>a.key===f.compare),index=t.legs.indexOf(part);
 const jumps=part?'<div class="wrap figPlaces canalPoints">'+spotChips(part.points)+
   (part.key==='jing'?chip('通惠河旧道',figureLink(gazetteer.get(tonghuiID))):'')+'</div>'+
   '<div class="canalNext">'+(index>0?chip('上一段 · '+t.legs[index-1].title,'data-viewtheme="'+t.legs[index-1].key+'"'):'')+
   (index+1<t.legs.length?chip('下一段 · '+t.legs[index+1].title,'data-viewtheme="'+t.legs[index+1].key+'"'):chip('全程','data-viewtheme="base"'))+'</div>':
   '<div class="readingSteps ports canalSteps">'+t.legs.map((seg,i)=>'<button data-viewtheme="'+seg.key+'"><span>'+(i+1)+'</span><b>'+esc(seg.keys.split(' ')[0])+'</b>'+
    '<small>'+esc(P[seg.points[0]].t+' → '+P[seg.points.at(-1)].t)+'</small></button>').join('')+'</div>';
 return '<div class="canalKey"><span>北上漕船</span><span>陆路转运</span><span>河流方向</span></div>'+
   '<p class="canalIntro">'+esc(part?.text||'弘治年间，从杭州登船，渡长江、借黄河、过南旺，溯白河到张家湾。进京的最后一段，漕粮常要从船上搬到车上。')+'</p>'+
   jumps+(part?'':termPlaces(t))+'<aside class="basisNote">线路按文献所载的河段、关津和转运方向推绘，不能据此确定当年的岸线或航迹。</aside>'+
   '<div class="chapters">'+icon('book')+'<span>'+esc(t.note.replace(/^第 1526 章，/,''))+' 第 '+chapterLinks(t.chapters)+' 章</span></div>'+
   historyNotes(t.id,true)+restoreTrip()+'</article>';
}
