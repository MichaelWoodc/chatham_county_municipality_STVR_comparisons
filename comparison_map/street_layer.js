/* Local SAGIS centerline chunks are loaded only for the visible area at street-level zoom. */
{
 const streetLayer=L.layerGroup().addTo(map),streetLabels=L.layerGroup().addTo(map),renderer=L.svg({pane:'streets'}).addTo(map),cache=new Map();
 let manifest=null,generation=0,timer=null;
 async function getManifest(){if(!manifest){let response=await fetch('data/streets/manifest.json');if(!response.ok)throw new Error('Street manifest unavailable');manifest=new Set((await response.json()).chunks)}return manifest}
 async function getChunk(key){if(!cache.has(key)){let promise=fetch('data/streets/'+key+'.json').then(r=>{if(!r.ok)throw new Error('Street chunk unavailable: '+key);return r.json()});cache.set(key,promise);promise.catch(()=>cache.delete(key))}return cache.get(key)}
 function nearestAddresses(latlng){let matches=[];for(const d of Object.values(otherData))for(const p of d.parcels){if(!p.a||!/^\s*[1-9]\d*/.test(p.a))continue;let distance=map.distance(latlng,[p.lat,p.lon]);if(distance<=160)matches.push({address:p.a,distance})}matches.sort((a,b)=>a.distance-b.distance);return [...new Map(matches.map(x=>[x.address,x])).values()].slice(0,6)}
 function streetPopup(name,latlng){let addresses=nearestAddresses(latlng),list=addresses.length?addresses.map(x=>esc(x.address)+' <small>('+Math.round(x.distance)+' m)</small>').join('<br>'):'No nearby saved parcel addresses found.';return '<b>'+esc(name)+'</b><br><small>Nearby saved parcel addresses (distance from clicked point):</small><br>'+list+'<br><small>Source: SAGIS road centerlines</small>'}
 async function drawStreets(){let seq=++generation;streetLayer.clearLayers();streetLabels.clearLayers();if(map.getZoom()<17)return;
  try{let keys=await getManifest(),bounds=map.getBounds().pad(.1),requests=[];for(let x=Math.floor(bounds.getWest()*100);x<=Math.floor(bounds.getEast()*100);x++)for(let y=Math.floor(bounds.getSouth()*100);y<=Math.floor(bounds.getNorth()*100);y++){let key=x+'_'+y;if(keys.has(key))requests.push(getChunk(key))}let groups=await Promise.all(requests);if(seq!==generation||map.getZoom()<17)return;
   let features=new Map();for(const group of groups)for(const f of group)features.set(f.id,f);let labels=[];
   for(const f of features.values()){let lines=f.geometry.type==='LineString'?[f.geometry.coordinates]:f.geometry.coordinates;for(const line of lines){if(line.length<2)continue;let latlngs=line.map(c=>[c[1],c[0]]),lineBounds=L.latLngBounds(latlngs);if(!bounds.intersects(lineBounds))continue;let road=L.polyline(latlngs,{renderer,pane:'streets',className:'street-centerline',color:'#52606a',weight:3,opacity:.72,bubblingMouseEvents:false}).addTo(streetLayer);road.on('click',e=>{L.DomEvent.stopPropagation(e.originalEvent);L.popup({autoPan:false,closeOnClick:false,maxWidth:280}).setLatLng(e.latlng).setContent(streetPopup(f.name,e.latlng)).openOn(map)});
    let center=latlngs[Math.floor(latlngs.length/2)],point=map.latLngToContainerPoint(center);if(map.getZoom()>=18&&map.getBounds().contains(center)&&!labels.some(x=>Math.hypot(x.x-point.x,x.y-point.y)<90)){labels.push(point);L.marker(center,{pane:'street-labels',interactive:false,keyboard:false,icon:L.divIcon({className:'street-name-label',html:'<span>'+esc(f.name)+'</span>',iconSize:null})}).addTo(streetLabels)}
   }}
  }catch(error){console.warn('Could not load SAGIS streets:',error)}
 }
 map.on('moveend',()=>{clearTimeout(timer);timer=setTimeout(drawStreets,180)});drawStreets();
}
