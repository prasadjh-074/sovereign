import { useEffect, useState } from 'react'
import { Check, Clock3, Copy, Globe2, LockKeyhole, Plus, Radio, Users } from 'lucide-react'
import { api, identity } from './api'
import type { Catalog, Room, Rules, Send } from './types'
import { Btn, Empty, FlagMark, Label, Modal, PageTitle, Panel, credits, num } from './ui'

const scenarios = {
  quick:{label:'Quick game',seconds:120,turns:8},
  standard:{label:'Standard game',seconds:300,turns:18},
  campaign:{label:'Grand campaign',seconds:900,turns:0},
}
const initial:Rules={mode:'fiction',scenario:'quick',seconds:120,turns:8,seats:12,elections:true,conflict:false,training:false,event_probability:.48,voting:'majority',assembly_power:'binding',victory:['Prosperity','Diplomacy','Innovation','Sustainability','Human development','Resilience']}
type Saved={code:string;name:string;status:string;turn:number}

function RoomRules({rules,setRules,chooseWorld=false}:{rules:Rules;setRules:(rules:Rules)=>void;chooseWorld?:boolean}) {
  const change=<K extends keyof Rules>(k:K,v:Rules[K])=>setRules({...rules,[k]:v})
  return <div className="stack compact">
    <div className="two-col compact">
      {chooseWorld&&<label>World<select value={rules.mode} onChange={e=>change('mode',e.target.value as Rules['mode'])}><option value="fiction">Fictional world</option><option value="earth">Earth sandbox (fictional statistics)</option></select></label>}
      <label>Game mode<select value={rules.scenario} onChange={e=>{
        const scenario=e.target.value as Rules['scenario'], preset=scenarios[scenario]
        setRules({...rules,scenario,seconds:preset.seconds,turns:preset.turns})
      }}>{Object.entries(scenarios).map(([k,p])=><option value={k} key={k}>{p.label}</option>)}</select></label>
      <label>Seconds per turn <small>0 for manual</small><input type="number" min="0" max="3600" required value={rules.seconds} onChange={e=>change('seconds',e.target.valueAsNumber)}/></label>
      <label>Quarter limit <small>0 for ongoing play</small><input type="number" min="0" max="120" required value={rules.turns} onChange={e=>change('turns',e.target.valueAsNumber)}/></label>
      <label>Human seats<input type="number" min="2" max="12" required value={rules.seats} onChange={e=>change('seats',e.target.valueAsNumber)}/></label>
      <label>World event probability<input type="number" min="0" max="100" step="1" required value={Math.round(rules.event_probability*100)} onChange={e=>change('event_probability',e.target.valueAsNumber/100)}/></label>
      <label>Assembly vote threshold<select value={rules.voting} onChange={e=>change('voting',e.target.value as Rules['voting'])}><option value="majority">Simple majority</option><option value="supermajority">Two-thirds majority</option></select></label>
      <label>Assembly authority<select value={rules.assembly_power} onChange={e=>change('assembly_power',e.target.value as Rules['assembly_power'])}><option value="binding">Binding</option><option value="advisory">Advisory</option></select></label>
    </div>
    <div className="flow"><label className="checkbox"><input type="checkbox" checked={rules.elections} onChange={e=>change('elections',e.target.checked)}/> Elections</label>
      <label className="checkbox"><input type="checkbox" checked={rules.conflict} onChange={e=>change('conflict',e.target.checked)}/> Abstract conflict</label></div>
    <fieldset className="flow"><legend>Victory paths</legend>{initial.victory.map(v=><label className="checkbox" key={v}><input type="checkbox" checked={rules.victory.includes(v)} disabled={rules.victory.length===1&&rules.victory.includes(v)} onChange={e=>change('victory',e.target.checked?[...rules.victory,v]:rules.victory.filter(w=>w!==v))}/>{v}</label>)}</fieldset>
  </div>
}

export function JoinGame({onRoom,close,training}:{onRoom:(room:Room)=>void;close?:()=>void;training:()=>Promise<void>}) {
  const invite = new URLSearchParams(location.search).get('room')||''
  const [page,setPage]=useState<'create'|'join'|'saved'>(invite?'join':'create')
  const [name,setName]=useState('')
  const [roomName,setRoomName]=useState('')
  const [code,setCode]=useState(invite.toUpperCase())
  const [rules,setRules]=useState(initial)
  const [spectator,setSpectator]=useState(false)
  const [saved,setSaved]=useState<Saved[]>([])
  const [pending,setPending]=useState(false)
  const [error,setError]=useState('')
  useEffect(()=>{let here=true;void api<{name:string}>('/session').then(s=>{if(here)setName(s.name==='Commander'?'':s.name)}).catch(()=>{});return()=>{here=false}},[])
  const perform=async(action:()=>Promise<Room|void>)=>{
    setPending(true);setError('')
    try{const r=await action();if(r)onRoom(r)}catch(e){setError((e as Error).message)}finally{setPending(false)}
  }
  const changePage=(value:typeof page)=>{
    setPage(value);setError('')
    if(value==='saved')void perform(async()=>{await identity();setSaved(await api<Saved[]>('/rooms'))})
  }
  const content=<div className="padded stack">
    <div className="segments">{(['create','join','saved'] as const).map(p=><button key={p} aria-pressed={page===p} onClick={()=>changePage(p)}>{p==='create'?'Create room':p==='join'?'Join by code':'Saved games'}</button>)}</div>
    {error&&<div className="inline-note amber" role="alert">{error}</div>}
    {page==='saved'? <div className="stack compact">{saved.length?saved.map(s=><button key={s.code} className="choice" onClick={()=>void perform(()=>api<Room>('/rooms/'+s.code))}><span><b>{s.name}</b><small>{s.status} · Turn {s.turn}</small></span><span className="mono">{s.code}</span></button>):<Empty>{pending?'Loading saved games…':'No saved rooms for this browser session.'}</Empty>}</div>
      :<form className="stack" onSubmit={e=>{e.preventDefault();void perform(async()=>{
        await identity(name)
        if(page==='create')return api<Room>('/rooms',{name:roomName,config:rules})
        return api<Room>('/rooms/'+code+'/join',{spectator})
      })}}>
        <div className="two-col compact">
          <label>Display name<input required minLength={2} maxLength={40} value={name} placeholder="Your delegation name" onChange={e=>setName(e.target.value)}/></label>
          {page==='create'?<label>Room name<input required minLength={3} maxLength={50} value={roomName} placeholder="Your campaign name" onChange={e=>setRoomName(e.target.value)}/></label>
            :<label>Room code<input required pattern="[A-Z2-9]{6}" maxLength={6} aria-label="Room code" className="mono" value={code} placeholder="ABC234" onChange={e=>setCode(e.target.value.trim().toUpperCase())}/></label>}
        </div>
        {page==='create'?<RoomRules rules={rules} setRules={setRules} chooseWorld/>:<label className="checkbox"><input type="checkbox" checked={spectator} onChange={e=>setSpectator(e.target.checked)}/> Join as spectator</label>}
        <Btn className="primary" type="submit" disabled={pending}>{page==='create'?<Plus size={16}/>:<Users size={16}/>} {pending?'Connecting…':page==='create'?'Create private room':'Join room'}</Btn>
      </form>}
    {(!close||page==='saved')&&<Btn disabled={pending} onClick={()=>void perform(training)}><Globe2 size={16}/> Open training session</Btn>}
  </div>
  return close?<Modal wide title="Multiplayer" close={close}>{content}</Modal>:<main className="standalone-lobby"><Panel title="Multiplayer" aside={<LockKeyhole size={17}/>} >{content}</Panel></main>
}

export function Staging({room,catalog,send}:{room:Room;catalog:Catalog;send:Send}) {
  const [config,setConfig]=useState<Rules|null>(null)
  const [notice,setNotice]=useState('')
  const [filter,setFilter]=useState('')
  const seated=room.players.filter(p=>!p.spectator)
  const ready=seated.length>=2&&seated.every(p=>p.ready&&p.country)
  const claimed=new Set(seated.filter(p=>!p.me&&p.country).map(p=>p.country))
  const invite=()=>{const u=new URL(location.origin);u.searchParams.set('room',room.code);return u.href}
  const copy=async()=>{
    try{await navigator.clipboard.writeText(invite());setNotice('Invite link copied.')}
    catch{setNotice(invite())}
  }
  return <div className="stack room-staging">
    <PageTitle title={room.name} subtitle="Private multiplayer lobby" aside={<Btn onClick={()=>void copy()}><Copy size={17}/> Copy invite link</Btn>}/>
    {notice&&<div className="inline-note compact" role="status">{notice}</div>}
    <div className="lobby-grid">
      <Panel title="Select your country" aside={<input aria-label="Search countries" placeholder="Search countries" value={filter} onChange={e=>setFilter(e.target.value)}/>}>
        <div className="padded card-grid three">{room.countries.filter(c=>c.name.toLowerCase().includes(filter.toLowerCase())).map(c=><button className={'option-card nation-option '+(room.me.country===c.id?'selected-card':'')} disabled={claimed.has(c.id)||room.me.spectator} onClick={()=>void send('select',{country:c.id})} aria-pressed={room.me.country===c.id} key={c.id}>
          <div className="split"><FlagMark id={c.id} small/><span className="mono soft">{credits(c.gdp)}</span></div>
          <h3>{c.name}</h3><small>{c.specialty.map(k=>catalog.resources[k]?.name||k).join(' · ')}</small>
          <span className="mono soft">{claimed.has(c.id)?'Claimed':room.me.country===c.id?'Selected':num(c.population)+'M population'}</span>
        </button>)}</div>
      </Panel>
      <div className="stack">
        <Panel title="Room code" aside={<LockKeyhole size={15}/>}><div className="padded stack compact"><strong data-testid="room-code" className="room-code mono">{room.code}</strong><small>Share this code or the invite link with your friends.</small></div></Panel>
        <Panel title="Player roster" aside={<span className="mono soft">{seated.length}/{room.config.seats}</span>}><div className="padded stack compact">
          {room.players.map((p,i)=><div className="split roster-row" key={i}><span><b>{p.name}</b><small>{p.spectator?'Spectator':room.countries.find(x=>x.id===p.country)?.name||'Choosing nation'}{p.host?' · Host':''}</small></span><span className={'chip '+(p.ready?'green':'muted')}>{p.ready?<Check size={13}/>:null}{p.ready?'Ready':p.spectator?'Viewing':'Waiting'}</span></div>)}
          {!room.me.spectator&&<Btn disabled={!room.me.country} onClick={()=>void send('ready',{ready:!room.me.ready})}>{room.me.ready?'Mark not ready':'Mark ready'}</Btn>}
          {room.host&&<Btn className="primary" disabled={!ready} onClick={()=>void send('start')}><Radio size={16}/> Start game</Btn>}
        </div></Panel>
        <Panel title="Session rules"><div className="padded stack compact"><span className="chip"><Globe2 size={15}/>{scenarios[room.config.scenario].label}</span><span className="chip"><Clock3 size={15}/>{room.config.seconds?room.config.seconds+' seconds per turn':'Manual turn completion'}</span><small>{room.config.turns?room.config.turns+' quarters':'Persistent campaign'} · {room.config.mode==='earth'?'Earth sandbox':'Fictional world'}</small>{room.host&&<Btn onClick={()=>setConfig(room.config)}>Configure room</Btn>}</div></Panel>
      </div>
    </div>
    {config&&<Modal title="Configure room" close={()=>setConfig(null)} wide><form className="padded stack" onSubmit={async e=>{e.preventDefault();if(await send('configure',{...config}))setConfig(null)}}><RoomRules rules={config} setRules={setConfig}/><Btn className="primary">Save rules</Btn></form></Modal>}
  </div>
}
