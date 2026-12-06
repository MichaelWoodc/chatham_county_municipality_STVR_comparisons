/* Greedy scenario engine. Parcel boundary distances use feet in Georgia East (EPSG:2239).
   Existing permits remain; the result is a feasible ordering, not a proven global maximum. */
function scenarioWorkerMain() {
 const sq=x=>x*x;
 function pointSegment(px,py,ax,ay,bx,by){let dx=bx-ax,dy=by-ay,t=((px-ax)*dx+(py-ay)*dy)/(dx*dx+dy*dy||1);t=Math.max(0,Math.min(1,t));return sq(px-ax-t*dx)+sq(py-ay-t*dy)}
 function orient(a,b,c){return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])}
 function intersects(a,b,c,d){let o1=orient(a,b,c),o2=orient(a,b,d),o3=orient(c,d,a),o4=orient(c,d,b);return o1*o2<=0&&o3*o4<=0&&Math.max(Math.min(a[0],b[0]),Math.min(c[0],d[0]))<=Math.min(Math.max(a[0],b[0]),Math.max(c[0],d[0]))&&Math.max(Math.min(a[1],b[1]),Math.min(c[1],d[1]))<=Math.min(Math.max(a[1],b[1]),Math.max(c[1],d[1]))}
 function inRing(point,r){let inside=false;for(let i=0,j=r.length-1;i<r.length;j=i++){let a=r[i],b=r[j];if(((a[1]>point[1])!==(b[1]>point[1]))&&(point[0]<(b[0]-a[0])*(point[1]-a[1])/(b[1]-a[1])+a[0]))inside=!inside}return inside}
 function tooNear(a,b,dist){
  if(!a._r.length||!b._r.length)return sq(a.x-b.x)+sq(a.y-b.y)<dist*dist;
  let bb=a._box,cc=b._box,dx=Math.max(0,bb[0]-cc[2],cc[0]-bb[2]),dy=Math.max(0,bb[1]-cc[3],cc[1]-bb[3]);if(dx*dx+dy*dy>=dist*dist)return false;
  for(const r of a._r)for(const s of b._r){
   if(inRing(r[0],s)||inRing(s[0],r))return true;
   for(let i=1;i<r.length;i++)for(let j=1;j<s.length;j++){
    let a1=r[i-1],a2=r[i],b1=s[j-1],b2=s[j];
    if(Math.max(Math.min(a1[0],a2[0]),Math.min(b1[0],b2[0]))-Math.min(Math.max(a1[0],a2[0]),Math.max(b1[0],b2[0]))>=dist||Math.max(Math.min(a1[1],a2[1]),Math.min(b1[1],b2[1]))-Math.min(Math.max(a1[1],a2[1]),Math.max(b1[1],b2[1]))>=dist)continue;
    if(intersects(a1,a2,b1,b2)||Math.min(pointSegment(...a1,...b1,...b2),pointSegment(...a2,...b1,...b2),pointSegment(...b1,...a1,...a2),pointSegment(...b2,...a1,...a2))<dist*dist)return true;
   }
  }return false;
 }
 function hash(s){let x=2166136261;for(const c of String(s))x=Math.imul(x^c.charCodeAt(0),16777619);return x>>>0}
 function prepare(p){p._r=(p.rings||[]).map(r=>r.map(v=>[v[0]+p.x,v[1]+p.y]));let xs=[],ys=[];for(const r of p._r)for(const v of r){xs.push(v[0]);ys.push(v[1])}p._box=xs.length?[Math.min(...xs),Math.min(...ys),Math.max(...xs),Math.max(...ys)]:[p.x,p.y,p.x,p.y]}
 function simulate(parcels,mode,cap,distance,areaLimit,region,includeOwner){
  const current=p=>p.lic.some(x=>includeOwner||!['owner','owner_proxy'].includes(x.occupancy));
  const counts=new Map(),totals=new Map(),existingCounts=new Map(),existing=[];let residentialExisting=0;for(let i=0;i<parcels.length;i++){const p=parcels[i];if(p.r){let g=p.g||'';totals.set(g,(totals.get(g)||0)+1)}if(current(p)){existing.push(i);if(p.r){residentialExisting++;let g=p.g||'';counts.set(g,(counts.get(g)||0)+1);existingCounts.set(g,(existingCounts.get(g)||0)+1)}}}
  const candidate=[];for(let i=0;i<parcels.length;i++){let p=parcels[i];if(!p.r||p.lic.length||p.eligible===false)continue;if((region==='unincorporated'||region==='city_of_savannah')&&!p.g&&(mode!=='spacing'))continue;if(p.area_box>areaLimit)continue;candidate.push(i)}
  candidate.sort((a,b)=>hash(parcels[a].p||a)-hash(parcels[b].p||b));let chosen=[],grid=new Map(),side=Math.max(distance,10);
  function keys(box,pad,fn){let x0=Math.floor((box[0]-pad)/side),x1=Math.floor((box[2]+pad)/side),y0=Math.floor((box[1]-pad)/side),y1=Math.floor((box[3]+pad)/side);if((x1-x0+1)*(y1-y0+1)>3000)return false;for(let x=x0;x<=x1;x++)for(let y=y0;y<=y1;y++)fn(x+','+y);return true}
  function insert(i){keys(parcels[i]._box,0,k=>{let v=grid.get(k);if(!v)grid.set(k,v=[]);v.push(i)})}
  const spacing=mode!=='cap'&&distance>0;if(spacing)existing.forEach(insert);
  const overallLimit=Math.floor([...totals.values()].reduce((a,b)=>a+b,0)*cap/100);
  for(const i of candidate){let p=parcels[i],g=p.g||'',n=counts.get(g)||0,limit=Math.floor((totals.get(g)||0)*cap/100);if(mode!=='spacing'&&(n>=limit||residentialExisting+chosen.length>=overallLimit))continue;
   if(spacing){let neighbors=new Set(),ok=keys(p._box,distance,k=>{for(const j of grid.get(k)||[])neighbors.add(j)});if(!ok)continue;let blocked=false;for(const j of neighbors)if(tooNear(p,parcels[j],distance)){blocked=true;break}if(blocked)continue}
   chosen.push(i);counts.set(g,n+1);if(spacing)insert(i)
  }return {chosen,existing:residentialExisting,otherExisting:existing.length-residentialExisting,total:residentialExisting+chosen.length,groups:[...totals].map(([name,n])=>({name,parcels:n,cap_limit:Math.floor(n*cap/100),existing:existingCounts.get(name)||0,selected:(counts.get(name)||0)-(existingCounts.get(name)||0)}))};
 }
 onmessage=event=>{let {parcels,region,jobs}=event.data;for(let p of parcels){prepare(p);p.area_box=(p._box[2]-p._box[0])*(p._box[3]-p._box[1])}let sizes=parcels.filter(p=>p.r&&p.area_box>0).map(p=>p.area_box).sort((a,b)=>a-b);let max=sizes[Math.floor(sizes.length*.99)]||Infinity;for(const job of jobs||[event.data]){let {cap,distance,mixedCap,mixedDistance,only,includeOwner}=job;for(const mode of (only?[only]:['spacing','mixed','cap'])){let c=mode==='mixed'?mixedCap:cap,d=mode==='mixed'?mixedDistance:distance;postMessage({type:'result',mode,key:job.key,result:simulate(parcels,mode,c,d,max,region,includeOwner)})}}postMessage({type:'complete'})}
}
