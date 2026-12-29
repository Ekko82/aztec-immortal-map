// The portable file carries a UTF-16LE BOM. Each 15- or 16-bit code
// occupies one safe code unit. Unpack only the requested tile, without
// expanding a whole group into a byte buffer. See tools/portable_tiles.py.
function unpackTile(text,start=0,end=text.length){
 const size=(text.charCodeAt(start)-256)*32768+text.charCodeAt(start+1)-256;
 if(size<0||size>2*(end-start-2)||size<Math.floor(15*(end-start-3)/8))throw Error('Invalid tile size');
 const data=new Uint8Array(size);
 let n=0,bits=0,acc=0;
 for(let i=start+2;i<end;i++){
  const c=text.charCodeAt(i);
  if(c>=256&&c<0xd800){
   const code=c-256;
   acc|=((code>>1)|((code&1)<<15))<<bits;bits+=16;
  }else if(c>=0xe000&&c<0xf480){
   acc|=(c-0xe000+0x6b80)<<bits;bits+=15;
  }else throw Error('Invalid tile symbol');
  while(bits>=8&&n<size){data[n++]=acc;bits-=8;acc>>>=8}
 }
 if(n!==size||acc||bits>=16)throw Error('Invalid tile tail');
 return data;
}
function localTile(key){
 if(!localTile.index){
  const table=new Map();
  for(const el of document.querySelectorAll('script[data-tiles]')){
   let start=0;
   for(const pair of el.dataset.tiles.split(' ')){
    const [name,len]=pair.split(':'),end=start+Number(len);
    table.set(name,[el,start,end]);start=end;
   }
  }
  localTile.index=table;
 }
 const row=localTile.index.get(key);
 if(!row)throw Error('Missing tile '+key);
 return unpackTile(row[0].textContent,row[1],row[2]);
}
// Blob turns JS strings into UTF-8. Use explicit little-endian bytes for
// all pieces, including the small text header and the final script.
function wideText(s){
 const raw=new Uint8Array(s.length*2);
 for(let i=0;i<s.length;i++){
  const n=s.charCodeAt(i);raw[2*i]=n;raw[2*i+1]=n>>>8;
 }
 return raw;
}
function packTile(data){
 const n=data.length;
 const out=new Uint8Array(4+2*Math.ceil(n*8/15));
 let pos=0,bits=0,acc=0;
 function put(c){out[pos++]=c;out[pos++]=c>>>8}
 put(256+(n>>>15));put(256+(n&32767));
 for(const byte of data){
  acc|=byte<<bits;bits+=8;
  if(bits>=16){
   const low=acc&32767;
   if(low<0x6b80){
    put(256+low*2+((acc>>>15)&1));acc>>>=16;bits-=16;
   }else{
    put(0xe000+low-0x6b80);acc>>>=15;bits-=15;
   }
  }
 }
 if(bits)put(acc<0x6b80?256+2*acc:0xe000+acc-0x6b80);
 return out.subarray(0,pos);
}
function tileGroup(items){
 const table=[],chunks=[];
 for(const [key,bytes] of items){
  const words=packTile(bytes);
  table.push(key+':'+words.length/2);chunks.push(words);
 }
 return new Blob([wideText('<script type="text/x-map" data-tiles="'+table.join(' ')+'">'),...chunks,wideText('</scr'+'ipt>\n')]);
}
