// Embedded map tiles carry a ~ prefix. Ascii85 uses an extra
// digit per byte group, so the final short group is padded with digit 84.
function travelBytes(raw){
 const bytes=new Uint8Array(Math.floor((raw.length-1)*4/5));
 let out=0;
 for(let i=1;i<raw.length;i+=5){
  let x=0;
  for(let k=i;k<i+5;k++){
   const c=k<raw.length?raw.charCodeAt(k):117;
   x=x*85+(c===118?27:c-33);
  }
  bytes[out++]=x>>>24;
  if(out<bytes.length)bytes[out++]=x>>>16;
  if(out<bytes.length)bytes[out++]=x>>>8;
  if(out<bytes.length)bytes[out++]=x;
 }
 return bytes;
}
