import { useEffect, useMemo, useRef, useState } from 'react'
import type { FeatureCollection, Geometry, Position } from 'geojson'
import maplibregl from 'maplibre-gl'
import type { GeoJSONSource, Map as MapLibreMap } from 'maplibre-gl'
import { Crosshair, GitCompare, Globe2, Layers3, MapPin, Minus, Plus, Route, X } from 'lucide-react'
import type { Country, Room } from './types'
import { Btn, FlagMark, Label, credits, num, pct } from './ui'

type Layer = 'Political'|'Trade routes'|'Alliances'|'Resources'|'Influence'|'Instability'
const layers:Layer[]=['Political','Trade routes','Alliances','Resources','Influence','Instability']
const empty:FeatureCollection={type:'FeatureCollection',features:[]}
const fill=['#684635','#554b36','#77603d','#655036','#6b5b41','#72533b','#554e39','#696043','#58492f','#624833','#53523a','#775d3c','#665540','#69543a','#625039','#57533b','#72593d','#68533b','#645a3e','#514c36','#6d5e42','#735740','#65583b','#786246']
const mapInk = {
  water:'#211a15', grid:'#78604a', shadow:'#140d09', border:'#b39362',
  contour:'#eed3a0', route:'#ffd683', focus:'#ff9977', selected:'#784334', own:'#684131',
  state:'#68513a', inactive:'#473a30',
}
const layerKeys = {
  Resources: [{name:'Energy', color:'#89603e'}, {name:'Agriculture', color:'#57623a'}, {name:'Industry', color:'#65556a'}],
  Influence: [{name:'Limited', color:'#504335'}, {name:'Regional', color:'#796345'}, {name:'Global', color:'#8b7749'}],
  Instability: [{name:'Stable', color:'#575b3b'}, {name:'Elevated', color:'#7f6341'}, {name:'High risk', color:'#874738'}],
}
const grids:FeatureCollection={type:'FeatureCollection',features:[
  ...Array.from({length:19},(_,i)=>({type:'Feature' as const,properties:{},geometry:{type:'LineString' as const,coordinates:[[i*20-180,-72],[i*20-180,78]]}})),
  ...Array.from({length:9},(_,i)=>({type:'Feature' as const,properties:{},geometry:{type:'LineString' as const,coordinates:[[-179.9,i*16-64],[179.9,i*16-64]]}})),
]}
const merc=(y:number)=>180/Math.PI*Math.log(Math.tan(Math.PI/4+Math.max(-74,Math.min(75,y))*Math.PI/360))
const windowBounds:Record<Room['mode'],[[number,number],[number,number]]>={fiction:[[-161,-53],[159,70]],earth:[[-178,-56],[178,77]]}
const oceanLabels:Record<Room['mode'],{text:string;at:[number,number]}[]>={
 fiction:[{text:'THE MERIDIAN SEA',at:[-44,-20]},{text:'VESPER OCEAN',at:[68,-32]},{text:'SABLE REACH',at:[-128,-25]}],
 earth:[{text:'NORTH PACIFIC',at:[-140,18]},{text:'NORTH ATLANTIC',at:[-43,26]},{text:'INDIAN OCEAN',at:[75,-26]}],
}
function paint(c:Country|undefined,layer:Layer,selected:string,own:string|null) {
  if (!c) return mapInk.inactive
  if(layer==='Influence') return layerKeys.Influence[c.influence>64?2:c.influence>50?1:0].color
  if(layer==='Instability') return layerKeys.Instability[c.tension>24 || c.stability<53?2:c.stability<65?1:0].color
  if(layer==='Resources') {
    const energy=c.specialty.some(k=>['oil','gas','coal','electricity'].includes(k))
    const agriculture=c.specialty.some(k=>['food','water'].includes(k))
    return layerKeys.Resources[energy?0:agriculture?1:2].color
  }
  if (c.id===selected) return mapInk.selected
  return c.id===own?mapInk.own:fill[Number(c.id.slice(1))-1]??mapInk.state
}
function paths(geo:Geometry,project:(p:Position)=>number[]) {
  const line=(p:Position[],close=false)=>p.map((pt,i)=>(i?'L':'M')+project(pt).join(',')).join(' ')+(close?'Z':'')
  if(geo.type==='Polygon')return geo.coordinates.map(r=>line(r,true)).join(' ')
  if(geo.type==='MultiPolygon')return geo.coordinates.flatMap(poly=>poly.map(r=>line(r,true))).join(' ')
  if(geo.type==='LineString')return line(geo.coordinates)
  if(geo.type==='MultiLineString')return geo.coordinates.map(r=>line(r)).join(' ')
  return ''
}
function svgProject(mode:Room['mode'],zoom:number) {
  const [[left,bottom],[right,top]]=windowBounds[mode]
  const h=merc(top)-merc(bottom)
  const scale=Math.min(825/(right-left),380/h)*zoom
  return ([x,y]:Position)=>[450+(x-(left+right)/2)*scale,234-(merc(y)-(merc(top)+merc(bottom))/2)*scale]
}
function fallbackCoordinates(map:MapLibreMap,mode:Room['mode']) {
  map.fitBounds(windowBounds[mode],{padding:{top:26,bottom:27,left:32,right:32},duration:0})
}
function GeoMap({room,layer,selected,onSelect}:{room:Room;layer:Layer;selected:string;onSelect:(id:string)=>void}) {
  const [territories,setTerritories]=useState<FeatureCollection>(empty)
  const [contours,setContours]=useState<FeatureCollection>(empty)
  const [failure,setFailure]=useState(false)
  const [zoom,setZoom]=useState(1)
  const [loaded,setLoaded]=useState(false)
  const mapHost=useRef<HTMLDivElement>(null)
  const map=useRef<MapLibreMap|null>(null)
  const customView=useRef(false)
  const onSelectRef=useRef(onSelect)
  onSelectRef.current=onSelect
  const nations=useMemo(()=>new Map(room.countries.map(c=>[c.map_id,c])),[room.countries])
  useEffect(()=>{
    const ac=new AbortController()
    let fresh=true
    const get=(p:string)=>fetch('/'+p+'.geojson',{signal:ac.signal}).then(r=>{if(!r.ok)throw Error('Map data unavailable');return r.json()})
    Promise.all([get(room.mode), room.mode==='fiction'?get('contours'):Promise.resolve(empty)]).then(([a,b])=>{if(fresh){setTerritories(a);setContours(b)}}).catch(()=>{})
    return ()=>{fresh=false;ac.abort()}
  },[room.mode])
  const countries=useMemo<FeatureCollection>(()=>({type:'FeatureCollection',features:territories.features.map(f=>{
    const c=nations.get(String(f.id))
    return {...f,properties:{...f.properties,cid:c?.id||'',value:paint(c,layer,selected,room.me.country),focus:c?.id===selected}}
  })}),[territories,nations,layer,selected,room.me.country])
  const routes=useMemo<FeatureCollection>(()=>{
    const list=room.routes.filter(r=>layer==='Alliances'?r.type!=='Trade':r.type==='Trade')
    if(['Political','Trade routes'].includes(layer)){
      for(const t of room.treaties.filter(t=>t.status==='proposed'&&t.resource))list.push({type:'Proposal',parties:t.parties})
    }
    if(!['Political','Trade routes','Alliances'].includes(layer))return empty
    return {type:'FeatureCollection',features:list.flatMap(r=>r.parties.slice(1).flatMap(dest=>{
      const a=room.countries.find(c=>c.id===r.parties[0]), b=room.countries.find(c=>c.id===dest)
      if(!a||!b)return []
      const [x0,y0]=a.position,[x1,y1]=b.position
      return [{type:'Feature' as const,properties:{proposal:r.type==='Proposal'},geometry:{type:'LineString' as const,coordinates:Array.from({length:19},(_,i)=>{
        const t=i/18, end=x1-x0>180?x1-360:x0-x1>180?x1+360:x1
        return [x0+(end-x0)*t,y0+(y1-y0)*t+Math.sin(t*Math.PI)*Math.min(15,(Math.abs(end-x0)+Math.abs(y1-y0))*.15)]
      })}}]
    }))}
  },[room.routes,room.treaties,room.countries,layer])
  useEffect(()=>{
    const host=mapHost.current
    if(!host) return
    customView.current=false
    let m:MapLibreMap
    let ro:ResizeObserver|undefined
    let markers:maplibregl.Marker[]=[]
    try{
      m=new maplibregl.Map({container:host,style:{version:8,sources:{},layers:[
        {id:'ocean',type:'background',paint:{'background-color':mapInk.water}}]},center:[0,18],zoom:1,
        renderWorldCopies:false,attributionControl:false,dragRotate:false,pitchWithRotate:false,
        maxZoom:6, minZoom:-1,fadeDuration:0,canvasContextAttributes:{antialias:true},scrollZoom:false})
      map.current=m
    }catch{setFailure(true);return}
    m.on('load',()=>{
      m.addSource('grid',{type:'geojson',data:grids})
      m.addSource('nation',{type:'geojson',data:empty})
      m.addSource('relief',{type:'geojson',data:empty})
      m.addSource('route',{type:'geojson',data:empty})
      m.addLayer({id:'grid',type:'line',source:'grid',paint:{'line-color':mapInk.grid,'line-width':.65,'line-opacity':.48}})
      m.addLayer({id:'shadow',type:'line',source:'nation',paint:{'line-color':mapInk.shadow,'line-width':4,'line-opacity':.55}})
      m.addLayer({id:'countries',type:'fill',source:'nation',paint:{'fill-color':['get','value'],'fill-opacity':.96}})
      m.addLayer({id:'borders',type:'line',source:'nation',paint:{'line-color':mapInk.border,'line-width':.72,'line-opacity':.86}})
      m.addLayer({id:'contours',type:'line',source:'relief',paint:{'line-color':mapInk.contour,'line-width':.65,'line-opacity':.17}})
      m.addLayer({id:'route',type:'line',source:'route',paint:{'line-color':mapInk.route,'line-opacity':.70,'line-dasharray':[3,4],'line-width':1.35}})
      m.addLayer({id:'focus',type:'line',source:'nation',filter:['==',['get','focus'],true],
                  paint:{'line-color':mapInk.focus,'line-opacity':.88,'line-width':1.45}})
      m.on('click','countries',e=>{const id=e.features?.[0]?.properties.cid;if(id)onSelectRef.current(id)})
      m.on('mousemove','countries',e=>{m.getCanvas().style.cursor=e.features?.[0]?.properties.cid?'pointer':''})
      m.on('mouseleave','countries',()=>{m.getCanvas().style.cursor=''})
      m.on('movestart',event=>{if(event.originalEvent)customView.current=true})
      for(const c of room.countries){
        const el=document.createElement('button')
        el.type='button'
        el.setAttribute('aria-label','Select '+c.name)
        el.className='geo-label'
        el.dataset.nation=c.id
        el.innerHTML='<span></span><b></b>'
        el.querySelector('b')!.textContent=c.name
        el.addEventListener('click',()=>onSelectRef.current(c.id))
        markers.push(new maplibregl.Marker({element:el,anchor:'center'}).setLngLat(c.position).addTo(m))
      }
      oceanLabels[room.mode].forEach(({text,at})=>{
        const el=document.createElement('span');el.className='ocean-label';el.textContent=text;el.setAttribute('aria-hidden','true')
        markers.push(new maplibregl.Marker({element:el}).setLngLat(at).addTo(m))
      })
      ro=new ResizeObserver(()=>{
        m.resize()
        if(!customView.current)fallbackCoordinates(m,room.mode)
      })
      ro.observe(host)
      setLoaded(true)
    })
    const startup=window.setTimeout(()=>{if(!m.isStyleLoaded())setFailure(true)},3000)
    return ()=>{clearTimeout(startup);ro?.disconnect();markers.forEach(x=>x.remove());markers=[];m.remove();map.current=null;setLoaded(false)}
  },[room.mode,room.code])
  useEffect(()=>{
    if(!map.current||!loaded||failure) return
    for(const [id,data] of [['nation',countries],['relief',contours],['route',routes]] as const)
      map.current.getSource<GeoJSONSource>(id)?.setData(data)
    mapHost.current?.querySelectorAll<HTMLElement>('.geo-label').forEach(el=>{
      el.classList.toggle('selected',el.dataset.nation===selected)
      el.classList.toggle('own',el.dataset.nation===room.me.country)
    })
  },[countries,contours,routes,selected,room.me.country,loaded,failure])
  const project=svgProject(room.mode,zoom)
  const nav=(d:number)=>{
    if(map.current&&loaded&&!failure){
      customView.current=d!==0
      if(d===0)fallbackCoordinates(map.current,room.mode)
      else map.current.zoomTo(map.current.getZoom()+d,{duration:180})
    }
    else setZoom(v=>d===0?1:Math.min(4,Math.max(.65,v+d*.30)))
  }
  return <div className="geo-wrap">
    <div className={'map-canvas '+(failure?'hidden-map':'')} ref={mapHost} aria-label="Interactive geopolitical map"/>
    {(!loaded||failure) && <svg className="geo-fallback" viewBox="0 0 900 468" role="group" aria-label="Interactive geopolitical map">
      {grids.features.map((f,i)=><path key={i} d={paths(f.geometry,project)} fill="none" stroke={mapInk.grid} strokeOpacity=".62" strokeWidth=".55"/>)}
      {countries.features.map((f,i)=><path key={i} d={paths(f.geometry,project)} fill={f.properties?.value} fillRule="evenodd" stroke={f.properties?.focus?mapInk.focus:mapInk.border} strokeWidth={f.properties?.focus?1.25:.65} onClick={()=>f.properties?.cid&&onSelect(f.properties.cid)} className={f.properties?.cid?'clickable':''}/>)}
      {contours.features.map((f,i)=><path key={i} d={paths(f.geometry,project)} fill="none" stroke={mapInk.contour} strokeOpacity=".19" strokeWidth=".55" pointerEvents="none"/>)}
      {routes.features.map((f,i)=><path key={i} d={paths(f.geometry,project)} fill="none" stroke={mapInk.route} strokeDasharray="4 5" strokeWidth="1.2" pointerEvents="none"/>)}
      {oceanLabels[room.mode].map(({text,at})=>{const [x,y]=project(at);return <text key={text} x={x} y={y} textAnchor="middle" className="ocean-label">{text}</text>})}
      {room.countries.map(c=>{const [x,y]=project(c.position);return <g key={c.id} onClick={()=>onSelect(c.id)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();onSelect(c.id)}}} role="button" tabIndex={0} aria-label={'Select '+c.name} className={'geo-fallback-label '+(selected===c.id?'selected':'')}>
        <circle cx={x} cy={y} r={selected===c.id?4:2.1}/><text x={x} y={y+13} textAnchor="middle">{c.name}</text>
      </g>})}
    </svg>}
    <div className="map-compass"><span>N</span><Crosshair size={30} strokeWidth={1}/></div>
    <div className="map-controls">
      <Btn className="icon" aria-label="Zoom in" onClick={()=>nav(1)}><Plus size={17}/></Btn>
      <Btn className="icon" aria-label="Zoom out" onClick={()=>nav(-1)}><Minus size={17}/></Btn>
      <Btn className="icon reset" aria-label="Reset map view" onClick={()=>nav(0)}><Crosshair size={16}/></Btn>
    </div>
  </div>
}
export default function WorldMap({room,selected,setSelected,onDiplomacy}:{room:Room;selected:string;setSelected:(id:string)=>void;onDiplomacy:(id:string)=>void}) {
  const [layer,setLayer]=useState<Layer>('Political')
  const [inspect,setInspect]=useState(false)
  const [compare,setCompare]=useState(false)
  const c=room.countries.find(x=>x.id===selected)
  const n=room.nation
  const choose=(id:string)=>{setSelected(id);setInspect(true)}
  const legend=layer==='Instability'||layer==='Resources'||layer==='Influence'?layerKeys[layer]:null
  return <section className="panel map-panel" aria-label="World atlas">
    <div className="map-top"><div><Globe2 size={17}/><b>World Atlas</b></div><span className="status-mini"><i/>{room.countries.length} NATIONS</span></div>
    <div className="map-toolbar"><div className="map-layers"><Layers3 size={15}/>{layers.map(x=><button key={x} onClick={()=>setLayer(x)} aria-pressed={layer===x}>{x}</button>)}</div><Btn className={'icon '+(compare?'active':'')} title="Compare countries" aria-label="Compare countries" onClick={()=>{setCompare(v=>!v);setInspect(true)}}><GitCompare size={16}/></Btn></div>
    <div className="atlas"><GeoMap room={room} layer={layer} selected={selected} onSelect={choose}/>
      {inspect&&c&&<aside className="map-inspector"><div className="split"><FlagMark id={c.id} small/><b>{c.name}</b><Btn className="icon" aria-label="Close country details" onClick={()=>setInspect(false)}><X size={15}/></Btn></div>
        <p><MapPin size={12}/> {c.capital} · {c.controlled?'Human delegation':'AI delegation'}</p>
        <div className="compare-grid"><Label>Metric</Label><Label>{c.name}</Label>{compare&&n&&<Label>{n.name}</Label>}
          {[['GDP',credits(c.gdp),n?credits(n.gdp):''],['Stability',num(c.stability,0),n?num(n.stability,0):''],['Inflation',pct(c.inflation),n?pct(n.inflation):'']].map(([l,v,o])=><div className="contents" key={l}><span>{l}</span><b>{v}</b>{compare&&n&&<b>{o}</b>}</div>)}
        </div>
        {c.id!==room.me.country && room.me.country&&<Btn onClick={()=>onDiplomacy(c.id)}>Open diplomacy</Btn>}
      </aside>}
      <span className="map-coordinate">{room.mode==='earth'?'EARTH SANDBOX':'MERIDIAN SYSTEM'} <span> / </span> {room.mode==='earth'?'FICTIONAL STATISTICS':'FICTIONAL WORLD'}</span>
    </div>
    <div className="map-bottom"><div className="legend">{legend?legend.map(({name,color})=><span key={name}><i className="legend-swatch" style={{backgroundColor:color}}/>{name}</span>):<><span><i className="legend-swatch your"/>Your nation</span><span><i className="legend-swatch sovereign"/>Sovereign state</span><span><Route size={13}/>{layer==='Alliances'?'Treaty link':'Trade link'}</span></>}</div><select value={selected} aria-label="Inspect a country" onChange={e=>choose(e.target.value)}>{room.countries.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
  </section>
}
