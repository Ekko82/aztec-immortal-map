// The Ming tables retain repeated titles by region and period. A textual
// mention never creates a point at the nearest city.
const ming=D.ming,hasMing=k=>Object.prototype.hasOwnProperty.call(ming.lines,k);
let mingActive='',mingFrom=null,mingIndex,mingNames,mingTitles;
const volumeOf=k=>Number(/^[a-z](\d+)-/.exec(k)?.[1])||90;
const mingBook=k=>'卷'+volumeOf(k)+' · '+ming.books[k[0]];
const mingCaption=k=>{
 const [,area,unit,kind,,year]=ming.lines[k];
 return [area,year,unit||kind].filter(Boolean).join(' · ');
};
function mingLocator(k){
 const ref=ming.anchor[k];
 if(typeof ref==='number'){
  const id=ref<0?-ref-1:ref;
  return {co:P[id].co,near:ref<0,ref:mapPlaceTitle(P[id]),p:id};
 }
 if(ref){
  const a=mingLocator(ref);
  return a&&{...a,near:true,ref:ming.lines[ref][0]};
 }
 const pin=ming.pins[k];
 return pin?{co:pin[0],near:k[0]==='n'||k==='d41-163',ref:'史料所指区域'}:null;
}
function mingEntry(){
 return row('data-ms-query=""','book','《明史》地名','查两京、各省府州县和卫所沿革','gold');
}
const mingPrefixes=/^(?:《?明史》?|明代地名|明代卫所表)(?:地名索引|地名)?[\s·:：]*/;
const mingKey=(key,title)=>chip(title,'data-ming="'+key+'"');
function mingCrossLink(id){
 const links=ming.linked[id];
 if(!links)return '';
 const names=[...new Set(links.map(k=>ming.lines[k][0]))];
 const direct=links.filter((k,i)=>i===links.findIndex(x=>ming.lines[x][0]===ming.lines[k][0]));
 return '<div class="mingCross"><span>《明史》</span>'+
  direct.slice(0,4).map((k,i)=>mingKey(k,names[i])).join('')+
  (links.length>4||links.length>direct.length?chip('全部 '+links.length+' 条','data-ms-list="'+esc(id)+'"'):'')+'</div>';
}
function indexMing(){
 if(mingIndex)return;
 mingIndex=[];mingNames=new Map();mingTitles=new Map();
 for(const k in ming.lines){
  const [title,area,unit,kind,more='',year='',dates='']=ming.lines[k];
  const word=normalize(title),alias=normalize(more);
  const region=normalize(area+' '+unit+' '+kind+' '+year+' '+ming.books[k[0]]+' 卷'+volumeOf(k))+' '+dates;
  mingIndex.push([k,word,alias,region]);
  if(!mingTitles.has(word))mingTitles.set(word,[]);
  mingTitles.get(word).push(k);
  for(const a of new Set([word,...more.split(/\s+/).map(normalize)]))if(a.length>1){
   if(!mingNames.has(a))mingNames.set(a,[]);
   mingNames.get(a).push(k);
  }
 }
}
function mingHits(s,full=false){
 if(!s||!full&&(s.length<2||!/[\u3400-\u9fff]/.test(s)))return [];
 indexMing();
 const exact=mingNames.get(normalize(s))||[];
 if(!full&&exact.length)return exact;
 const parts=s.trim().split(/\s+/).map(eventWord).filter(Boolean);
 const scored=[[],[],[],[]],military=parts.includes('卫所');
 const terms=parts.filter(t=>t!=='卫所');
 for(const [k,w,a,r]of mingIndex){
  if(military&&!'nhbj'.includes(k[0])&&!/(?:卫|所|司)$/.test(w))continue;
  if(!terms.every(t=>w.includes(t)||a.includes(t)||full&&r.includes(t)))continue;
  const rank=terms.some(t=>w===t)?0:terms.some(t=>w.startsWith(t))?1:terms.some(t=>w.includes(t))?2:3;
  scored[rank].push(k);
 }
 return scored.flat();
}
function mingRow(k){
 const loc=mingLocator(k);
 return row('data-ming="'+k+'"',loc&&!loc.near?'pin':'book',ming.lines[k][0],
  mingCaption(k)+' · '+mingBook(k)+(loc?loc.near?' · 借地参照':'':' · 仅条文'),loc&&!loc.near?'teal':'gold','msRow');
}
const mingChip=q=>chip(q,'data-ms-query="'+esc(q)+'"');
function mingResults(s,slots){
 const str=s.trim();
 if(str.startsWith('关联 ')){
  const n=str.slice(3);slots=ming.linked[P.find(p=>p.t===n)?.index??byName.get(n)?.id];
 }
 const keys=slots||mingHits(str,true);
 const groups=['d','n','h','b','j'].map(k=>ming.books[k]);
 const other=Object.keys(ming.books).filter(t=>!'dnhbj'.includes(t)).map(t=>mingChip(ming.books[t])).join('');
 const quick='弗提卫 满径卫 三万卫 辽东都司 顺天府 应天府'.split(' ');
 const q=keys.length===1?'与史籍对读':'各时期同名分列';
 if(!str&&!slots)return head('《明史》地名','卷 40–46 地理志 · 卷 90 兵志')+
  '<section class="msIndex"><button class="msPan" data-ms-pan="all">'+icon('map')+'看两京与各地府州'+icon('right')+'</button>'+
  '<div class="wrap">'+quick.map(mingChip).join('')+other+'</div></section>'+
  rowGroup('按原书查',groups.map((t,i)=>row('data-ms-query="'+t+'"','book',t,
    ['两京及十三布政司 · 府州县与各地卫所','卫、所、站、地面与寨 · 按置卫年代','洪武二十六年（1393）所定编制','后续设置、移调、裁撤，年代各异','南京五军都督府分表'][i],'gold')).join(''))+
  '<section class="msIndex"><div class="wrap">'+
  '京师 南京 山东 辽东 山西 河南 陕西 四川 江西 湖广 浙江 福建 广东 广西 云南 贵州'.split(' ').map(t=>chip(t,'data-ms-query="地理志 '+t+'"')).join('')+
  '</div><p>可搜“明史 辽东都司”，也可用“明史 三万卫 洪武20年”查沿革。跨时期条目并列，数量不能当作弘治时在设的卫所数。</p></section>';
 return head(str||'相关条目',keys.length+' 条 · '+q,ico('book','回到明史地名','data-ms-query=""'))+
  '<div class="list chronList msList">'+keys.slice(0,searchLimit).map(mingRow).join('')+'</div>'+
  (keys.length>searchLimit?'<div class="inside">'+action('moreResults','down','继续显示 · 余 '+(keys.length-searchLimit)+' 条','soft wide')+'</div>':'')+
  (!keys.length?'<div class="empty">没有查到这个写法。可以试试简称、别字或上一级地名。</div>':'');
}
function mingSuggestions(keys,s){
 if(!keys.length)return '';
 const top=keys.slice(0,4);
 return rowGroup('《明史》地名',top.map(mingRow).join('')+
  (top.length<keys.length?row('data-ms-query="'+esc(s)+'"','book','全部 '+keys.length+' 条','按时期与隶属分辨同名','gold'):''));
}
function mingOpenSearch(s=''){
 search('明史'+(s?' '+s:''));input.blur();
}
function inspectMing(key,keep=false,instant=false){
 if(!hasMing(key))return;
 if(pane==='search')mingFrom={query:input.value,top:drawer.scrollTop,limit:searchLimit};
 else if(pane!=='ming')mingFrom=null;
 pause();finishMeasure(false);clearSearch();
 mingActive=key;
 selected=-1;placeOnly=false;
 panel('ming');
 if(!keep)showMingLocation(key,instant);
 invalidate(2);
}
function showMingLocation(key,instant){
 const loc=mingLocator(key);
 if(loc){
  // A paired reference can be just a few km from a higher-priority label.
  // Use its comparison view, keeping the dashed ring for an indirect match.
  const pair=loc.near&&typeof ming.anchor[key]==='number'&&P[loc.p].counterpart!=null;
  const z=pair?(P[loc.p].target||8.6):loc.near?7.45:key[0]==='n'?8.25:8.6;
  fly(aimed(loc.co[0],merc(loc.co[1]),z-(compact()?.28:0)),instant);
 }
}
function mingBack(){
 if(!mingFrom){mingOpenSearch();return}
 const s=mingFrom;input.value=s.query;$('erase').hidden=!s.query;searchLimit=s.limit;
 panel('search');drawer.scrollTop=s.top;
}
function mingHeadline(k){
 const type=k[0],loc=mingLocator(k);
 const year=type==='h'?'洪武二十六年（1393）定制的名册，表年不等于始置年。':
  type==='j'?'南京分表与后定表可能重列，不能据此增计。':
  type==='b'?'后定表汇列多朝变更，同名机构的驻地和归属可能变化。':'';
 const ref=loc?(loc.near?'借地参照 · '+loc.ref:'区域参照'):'地望待考';
 return head(ming.lines[k][0],mingBook(k),ico('back',mingFrom?'返回搜索结果':'《明史》地名','data-ms-back'))+
  '<div class="msLead"><span class="msBadge">'+icon(loc?'map':'book')+esc(ref)+'</span>'+
  '<p>'+esc(mingCaption(k))+'</p>'+
  (loc?'':'<p class="msHint">史料可查，尚无可靠定位。地图沿用原视野。</p>')+
  (year?'<small>'+year+'</small>':'')+'</div>';
}
function mingArticle(){
 const k=mingActive;
 if(!k)return '';
 const top=mingHeadline(k);
 if(!ensureHistory('ming'))return top+'<div class="inset" data-wait-ming>'+waitingHistory('ming')+'</div>';
 const {entries,sources}=editions.ming.data,r=entries[k],loc=mingLocator(k);
 const p=r.p==null?null:P[r.p],term=gazetteer.get(r.term);
 const note=(a,b)=>b?'<div><dt>'+a+'</dt><dd>'+esc(b)+'</dd></div>':'';
 const related=loc?.p!=null&&r.p==null?loc.p:null;
 const actions=(p?chip((r.related?'参照 · ':'地点 · ')+p.t,'data-spot="'+p.index+'"'):'')+
  (term?chip('书中 · '+term.name,figureLink(term,term.prefer)):'')+
  (r.parent?mingKey(r.parent,'参照条目 · '+ming.lines[r.parent][0]):related!=null?chip('参照 · '+P[related].t,'data-spot="'+related+'"'):'')+
  (loc?chip('定位','data-ms-fit'):'');
 indexMing();
 const same=mingTitles.get(normalize(r.name)).filter(i=>i!==k);
 const variants=r.alias?.split(' ').filter(a=>a&&!r.variant?.split(' ').includes(a)).join('、');
 const links=r.refs.map((id,i)=>ext(sources[id][1],(i+1)+'. '+sources[id][0])).join('');
 const linksHere=r.p!=null?(ming.linked[r.p]||[]).filter(i=>i!==k&&i[0]==='d'&&ming.lines[i][0]!==r.name):[];
 return top+'<article class="msPaper">'+(actions?'<div class="wrap">'+actions+'</div>':'')+
  '<dl>'+note('志中方位',r.pos)+note('治所',r.seat)+note('今地参照',r.now)+
  note('弘治六年',r.early)+note('其他写法',r.variant)+'</dl>'+
  (r.note?'<p>'+esc(r.note)+'</p>':'')+
  (r.events||[]).map(([era,year,txt,source])=>'<p><b>'+esc([era,year].filter(Boolean).join(' · '))+'</b> '+ext(sources[source][1],'〔'+(r.refs.indexOf(source)+1)+'〕')+'<br>'+esc(txt)+'</p>').join('')+
  (loc?'<aside class="msHint">'+(r.co?'用现代地名帮助辨认大致位置，不表示卫城或官署遗址。':loc.near?'虚线圈出关联地点或上级府州，仅供辨认方位。':'图中沿用地点卡的定位范围，详见定位依据。')+'</aside>':'')+
  (variants?'<details class="msAlias"><summary>其他检索词</summary>'+esc(variants)+'</details>':'')+
  (linksHere.length?'<h3>同地对读</h3><div class="wrap">'+linksHere.map(i=>mingKey(i,ming.lines[i][0])).join('')+'</div>':'')+
  '<section class="msSource"><h3>史料与地望依据</h3>'+links+'</section></article>'+
  (same.length?rowGroup('同名对读',same.slice(0,10).map(mingRow).join('')):'');
}
// L.ming is opt-in. A selected record can have a focus ring without
// turning on unrelated regional labels or changing the story trip.
const currentMing=()=>mingActive||figure?.mingArea;
function mingWords(v,grid,place,label,around,words){
 const focusKey=currentMing(),focus=focusKey&&mingLocator(focusKey);
 function write(k,co,title,picked){
  const [x,y]=xy(v,co);
  if(!inView(v,x,y,4))return;
  const mark=box(x,y,picked?18:10,picked?18:10);
  if(!picked&&!grid.free(mark))return;
  if(words.some(t=>t.str===title&&Math.hypot(t.a-x,t.b-y)<95))return;
  const tag=label(title,v.w<760?12:13,'650',picked?'#804109':'#76502a',{ming:k,mingAt:[x,y]});
  const placed=place(tag,around(x,y,picked?(focus.near?27:14):7,'efnsabcd'),9,5);
  if(placed)grid.add(mark);
 }
 if(focus&&(!focus.near||ming.pins[focusKey]))
  write(focusKey,focus.co,ming.lines[focusKey][0]+(focus.near?'（参照）':''),true);
 if(!L.ming||v.z<4.1)return;
 for(const k in ming.pins){
  if(k===focusKey)continue;
  const [co,early,late]=ming.pins[k];
  if(late||early==='尚未复置')continue;
  const name=early||ming.lines[k][0];
  if(v.z<(name.endsWith('府')?4.25:5.8))continue;
  write(k,co,name,false);
 }
}
function paintMing(c,v,words){
 for(const t of words)if(t.ming&&t.ming!==currentMing())circ(c,...t.mingAt,3.4,'#a26a29','#fff',1.55);
 const focusKey=currentMing(),focus=focusKey&&mingLocator(focusKey);
 if(!focus)return;
 const [x,y]=xy(v,focus.co);
 c.save();
 if(focus.near)c.setLineDash([4,4]);
 circ(c,x,y,focus.near?22:11,'#f7b55126','white',4);
 circ(c,x,y,focus.near?22:11,'#0000','#a46317',2);
 c.restore();
}
