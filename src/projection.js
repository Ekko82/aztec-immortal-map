// WGS 84, Equal Earth, EPSG method 1078. Use the authalic latitude and
// express the plane in units of the authalic radius (6371007.181 m).
// A row has one northing and a constant easting per radian of longitude.
function earthProjection(equal){
 const e=.08181919084262149,m=Math.sqrt(3)/2;
 const q=s=>(1-e*e)*(s/(1-e*e*s*s)+Math.atanh(e*s)/e),pole=q(1);
 const y=t=>t*(1.340264-.081106*t*t+t**6*(.000893+.003796*t*t));
 const dy=t=>1.340264-.243318*t*t+t**6*(.006251+.034164*t*t);
 const width=t=>Math.cos(t)/(m*dy(t));
 const forward=lat=>{
  if(!equal)return {y:merc(lat)*rad,k:1};
  const t=Math.asin(m*q(Math.sin(lat*rad))/pole);
  return {y:y(t),k:width(t)};
 };
 const maxLat=latOf(180),top=forward(maxLat).y,half=Math.PI*forward(0).k;
 const inverse=north=>{
  if(Math.abs(north)>top+1e-9)return null;
  if(!equal)return {lat:latOf(north/rad),k:1};
  let t=north/1.34;
  for(let j=0;j<5;j++)t-=(y(t)-north)/dy(t);
  const target=pole*Math.sin(t)/m;
  let s=target/pole;
  for(let j=0;j<3;j++)s-=(q(s)-target)*(1-e*e*s*s)**2/(2*(1-e*e));
  return {lat:Math.asin(clamp(s,-1,1))/rad,k:width(t)};
 };
 return {equal,top,half,maxLat,forward,inverse};
}
function globeXY(v,co){
 const r=v.proj.forward(co[1]);
 return [v.cx+wrap(co[0]-v.lon)*rad*v.scale*r.k,v.cy-v.scale*r.y];
}
function globePoint(v,x,y){
 const r=v.proj.inverse((v.cy-y)/v.scale);
 if(!r)return null;
 const d=(x-v.cx)/(r.k*v.scale*rad);
 return Math.abs(d)<=180+1e-10?[wrap(v.lon+d),r.lat]:null;
}
// Solve the ellipsoidal direct problem for a short geodesic on WGS 84.
// All measured circles use the same ground radius, whatever the projection.
function groundCircle(lon,lat,km){
 const a=6378.137,f=1/298.257223563,b=a*(1-f);
 const u=Math.atan((1-f)*Math.tan(lat*rad)),c=Math.cos(u),s=Math.sin(u);
 const points=[];
 for(let deg=0;deg<=360;deg+=3){
  const ca=Math.cos(deg*rad),sa=Math.sin(deg*rad);
  const p=Math.atan2(s,c*ca),sinA=c*sa,cos2A=1-sinA*sinA;
  const h=cos2A*(a*a-b*b)/(b*b);
  const A=1+h/16384*(4096+h*(-768+h*(320-175*h)));
  const B=h/1024*(256+h*(-128+h*(74-47*h)));
  let sigma=km/(b*A);
  for(let j=0;j<5;j++){
   const t=Math.cos(2*p+sigma),d=Math.sin(sigma);
   sigma=km/(b*A)+B*d*(t+B/4*(Math.cos(sigma)*(2*t*t-1)-B/6*t*(4*d*d-3)*(4*t*t-3)));
  }
  const t=Math.cos(2*p+sigma),d=Math.sin(sigma),g=Math.cos(sigma);
  const z=s*d-c*g*ca,C=f/16*cos2A*(4+f*(4-3*cos2A));
  const phi=Math.atan2(s*g+c*d*ca,(1-f)*Math.hypot(sinA,z));
  const delta=Math.atan2(d*sa,c*g-s*d*ca)-(1-C)*f*sinA*(sigma+C*d*(t+C*g*(2*t*t-1)));
  points.push([wrap(lon+delta/rad),phi/rad]);
 }
 return points;
}
