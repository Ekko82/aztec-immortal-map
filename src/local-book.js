// The portable HTML can use a reader's own EPUB as a last-resort chapter finder.
// Keep all book data in a closure. Never put file contents, names, titles or
// passages in a URL, exported map, browser storage or the DOM.
(()=>{
 if(location.protocol!=='file:')return null;
 let rows=[],job=0,busy=false,message='';
 const MiB=1048576;
 const check=ok=>{if(!ok)throw Error('unreadable')};
 const normalizeLocal=s=>s.normalize('NFKC').toLowerCase().replace(/[\u3400-\u9fff]/g,c=>readingForms.get(c)||c).replace(/[\t \u3000]/g,'');
 async function readEpub(file,run){
  check(file.size>22&&file.size<=96*MiB);
  const bytes=new Uint8Array(await file.arrayBuffer()),view=new DataView(bytes.buffer);
  const u16=p=>view.getUint16(p,true),u32=p=>view.getUint32(p,true);
  const decoder=new TextDecoder('utf-8',{fatal:true});
  const entries=new Map();
  let end=bytes.length-22;
  while(end>=Math.max(0,bytes.length-65557)&&(u32(end)!==0x06054b50||end+22+u16(end+20)!==bytes.length))end--;
  check(end>=0&&u32(end)===0x06054b50&&!u16(end+4)&&!u16(end+6)&&u16(end+10)<=12000);
  let pos=u32(end+16),budget=64*MiB;
  for(let i=0;i<u16(end+10);i++){
   check(u32(pos)===0x02014b50&&!(u16(pos+8)&1));
   const size=u16(pos+28),key=decoder.decode(bytes.subarray(pos+46,pos+46+size));
   check(!entries.has(key)&&key!=='META-INF/encryption.xml');
   entries.set(key,pos);
   pos+=46+size+u16(pos+30)+u16(pos+32);
   check(pos<=end);
  }
  async function read(name){
   const at=entries.get(name);
   check(at!==undefined&&run===job);
   const method=u16(at+10),length=u32(at+20),size=u32(at+24),local=u32(at+42);
   check((method===0||method===8)&&size<=4*MiB&&(budget-=size)>=0&&u32(local)===0x04034b50&&u16(local+8)===method);
   const start=local+30+u16(local+26)+u16(local+28);
   check(start+length<=u32(end+16));
   const raw=bytes.subarray(start,start+length);
   if(!method){check(length===size);return decoder.decode(raw)}
   const pipe=new Blob([raw]).stream().pipeThrough(new DecompressionStream('deflate-raw'));
   const input=pipe.getReader(),out=new Uint8Array(size);
   let p=0;
   try{
    for(;;){
     const {value,done}=await input.read();
     if(done)break;
     check(p+value.length<=size&&run===job);
     out.set(value,p);p+=value.length;
    }
   }finally{await input.cancel()}
   check(p===size);
   return decoder.decode(out);
  }
  // Only the package metadata is parsed as XML. Paths are keys inside
  // the memory buffer, never URLs to fetch or files to extract.
  function nodes(s){
   check(!/<!DOCTYPE|<!ENTITY|<\?xml-stylesheet/i.test(s));
   const meta=new DOMParser().parseFromString(s,'application/xml');
   check(!meta.querySelector('parsererror'));
   return name=>Array.from(meta.getElementsByTagNameNS('*',name));
  }
  const root=nodes(await read('META-INF/container.xml'))('rootfile')[0].getAttribute('full-path');
  const pkg=nodes(await read(root)),items=new Map(),index=[];
  for(const item of pkg('item')){
   if(!/^(application\/xhtml\+xml|text\/html)$/.test(item.getAttribute('media-type'))||/\bnav\b/.test(item.getAttribute('properties')))continue;
   const path=root.slice(0,root.lastIndexOf('/')+1)+decodeURIComponent(item.getAttribute('href').split('#')[0]);
   const parts=[];
   for(const part of path.split('/')){
    if(part==='..'){check(parts.length);parts.pop()}
    else if(part&&part!=='.')parts.push(part);
   }
   items.set(item.getAttribute('id'),parts.join('/'));
  }
  const spine=pkg('itemref');
  check(spine.length&&spine.length<=6000);
  for(let j=0;j<spine.length;j++){
   const ref=spine[j],path=items.get(ref.getAttribute('idref'));
   if(!path||ref.getAttribute('linear')==='no')continue;
   const source=await read(path);
   const heading=source.match(/<title\b[^>]*>([\s\S]*?)<\/title\s*>/i)?.[1];
   const other=source.match(/<h[1-3]\b[^>]*>([\s\S]*?)<\/h[1-3]\s*>/i)?.[1];
   let n=-1;
   for(const title of [heading,other])if(title){
    const label=title.replace(/<[^>]*>/g,'').trim().normalize('NFKC').replaceAll('兩','两');
    if(/^[第\d零〇一二两三四五六七八九十百千\s]+章/.test(label)){
     n=chapterNumber(label);if(n>0)break;
    }
   }
   if(n>0){
    // Treat chapter markup strictly as text. No document, image or iframe
    // from the archive is ever mounted or executed.
    const plain=source.replace(/<(script|style|nav)\b[^>]*>[\s\S]*?<\/\1\s*>/gi,'\n')
     .replace(/<\/?(?:p|br|div|h[1-6]|li|section|title|body)\b[^>]*>/gi,'\n').replace(/<[^>]*>/g,'')
     .replace(/&#(x[\da-f]+|\d+);/gi,(_,v)=>String.fromCodePoint(v[0].toLowerCase()==='x'?parseInt(v.slice(1),16):Number(v)));
    index.push([n,normalizeLocal(plain)]);
   }
   if(j%100===0){
    if(run!==job)return [];
    const status=$('epubStatus');
    if(status)status.textContent='正在本机查章号 · '+Math.floor(j/spine.length*100)+'%';
    await new Promise(done=>setTimeout(done,0));
   }
  }
  check(index.length);
  return index;
 }
 function refresh(){
  if(pane==='search'||pane==='menu')panel(pane);
 }
 function clear(){
  ++job;busy=false;rows=[];message='';
 }
 window.addEventListener('pagehide',clear);
 function open(){
  const picker=document.createElement('input');picker.type='file';picker.accept='.epub,application/epub+zip';
  picker.onchange=async()=>{
   const file=picker.files[0];if(!file)return;
   clear();const run=job;
   busy=true;panel('search');
   try{
    const out=await readEpub(file,run);
    if(run===job)rows=out;
   }catch{
    if(run===job)message='未能读出章号。请用近期浏览器和未加密的 UTF-8 EPUB，每篇单独一章。';
   }finally{
    picker.value='';
    if(run===job){busy=false;refresh()}
   }
  };
  picker.click();
 }
 function controls(){
  const status=busy?'正在本机查章号':rows.length?'已读入 '+rows.length+' 篇编号章节':'在自己的 EPUB 里查章号';
  return '<section class="epubLookup"><div class="line"><b id="epubStatus" role="status">'+status+'</b>'+
   (busy||rows.length?action('forgetEpub','close',busy?'停止':'移除','soft'):action('pickEpub','book','选择 EPUB','soft'))+
   '</div><p>'+(message||'仅在本机内存中查找，关闭后清除。书和查询词不会写进地图。')+'</p></section>';
 }
 function results(q,empty){
  if(!rows.length)return empty||busy||message?controls():'';
  const key=normalizeLocal(q.trim());
  if(key.length<2)return '';
  const ns=[...new Set(rows.filter(([,s])=>s.includes(key)).map(r=>r[0]))].sort((a,b)=>a-b);
  if(!ns.length)return empty?'<div class="epubLookup">本机读本未查到这个写法。</div>':'';
  const links=ns.map(n=>n<=D.version?'<button class="chapterRef" data-chapter="'+n+'">'+n+'</button>':'<span>'+n+'</span>').join('');
  return '<details class="epubLookup"'+(empty?' open':'')+'><summary>我的 EPUB · '+ns.length+' 个章号</summary><p>按字面查找，含题头和注记，同号合并。点章号查地图线索。</p><div class="wrap">'+links+'</div></details>';
 }
 return {open,controls,results,forget(){clear();refresh()}};
})()
