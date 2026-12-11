import Training from './Training'
import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react'
import { Activity, ArrowDownLeft, BarChart3, Bell, BookOpenText, Building2, Check, ChevronDown, CircleDollarSign, Clock3, Database, Fuel, Globe2, Handshake, Landmark, Layers3, LockKeyhole, MapPin, Microchip, Radio, Shield, Sparkles, Users, Vote, Wheat, X } from 'lucide-react'
import { api, freshTraining, getCatalog, key, loadRoom, remember, useLive } from './api'
import type { Catalog, History, Nation, Room, Send, Tab } from './types'
import { Btn, CommandError, Delta, Empty, FlagMark, Label, Modal, PageTitle, Panel, Spark, TextLink, credits, num, pct, quarter } from './ui'
import { JoinGame, Staging } from './Lobby'
import { Economy, Government, NationOverview, Research, Resources } from './National'
import { Assembly, Diplomacy } from './Diplomacy'

const WorldMap = lazy(()=>import('./WorldMap'))

const nav = [
  {label:'World Map',icon:Globe2}, {label:'Nation Overview',icon:Shield}, {label:'Economy',icon:BarChart3},
  {label:'Resources',icon:Layers3}, {label:'Trade',icon:ArrowDownLeft}, {label:'Diplomacy',icon:Handshake},
  {label:'Government',icon:Landmark}, {label:'Research',icon:Microchip},
  {label:'International Assembly',icon:Vote}, {label:'Global News',icon:BookOpenText},
] as const
const prompts=['Why is my inflation increasing?','What happens if I stop importing oil?','Which industries should I invest in?','What are the risks of this trade agreement?','How can I reduce national debt?']
type Overlay = 'lobby'|'advisor'|'report'|null

function Timer({room}:{room:Room}) {
  const [now,setNow]=useState(Date.now()/1000)
  useEffect(()=>{if(!room.deadline)return;const t=window.setInterval(()=>setNow(Date.now()/1000),1000);return()=>clearInterval(t)},[room.deadline])
  const left=Math.max(0,Math.ceil((room.deadline||0)-now))
  return <span className={'timer mono '+(room.deadline&&left<20?'amber':'')}><Clock3 size={15}/>{room.deadline?String(Math.floor(left/60)).padStart(2,'0')+':'+String(left%60).padStart(2,'0'):'Manual'}</span>
}
function Sidebar({room,tab,navigate,onAdvisor}:{room:Room;tab:Tab;navigate:(t:Tab)=>void;onAdvisor:()=>void}) {
  const n=room.nation
  return <aside className="sidebar">
    <div className="nation-identity">
      <FlagMark id={room.me.country||undefined}/><div><Label>{n?'YOUR DELEGATION':'SPECTATOR'}</Label><strong>{n?.name||'World observer'}</strong></div>
    </div>
    {n&&<div className="national-summary" role="group" aria-label="National statistics">
      <div title="Total economic output, in game credits."><span>GDP</span><b className="mono">{credits(n.gdp)}</b></div>
      <div title="Liquid funds available for policy, research and trade."><span>Treasury</span><b className="mono">{credits(n.treasury)}</b></div>
      <div title="Confidence in the current government."><span>Approval</span><b className="mono green">{pct(n.approval)}</b></div>
    </div>}
    <div className="sidebar-divider"/>
    <Label>Operations</Label>
    <nav aria-label="Game navigation">{nav.map(({label,icon:Icon})=><button key={label} className={tab===label?'active':''} aria-current={tab===label?'page':undefined} onClick={()=>navigate(label)}><Icon size={17} strokeWidth={1.65}/><span>{label}</span>{tab===label&&<i/>}</button>)}</nav>
    {n&&<button className="advisor-link" onClick={onAdvisor}><span className="advisor-icon"><Sparkles size={17}/></span><span><b>Strategic advisor</b><small>Private briefing</small></span><ChevronDown size={14}/></button>}
  </aside>
}

function Market({room,catalog,onMarket}:{room:Room;catalog:Catalog;onMarket:()=>void}) {
  const keyIcons={oil:Fuel,gas:Activity,chips:Microchip,food:Wheat}
  return <section className="market-strip">
    <div className="section-title"><div><Activity size={16}/><h2>Global Markets</h2></div><TextLink onClick={onMarket}>View exchange</TextLink></div>
    <div className="card-grid four">{Object.entries(keyIcons).map(([k,Icon])=><button className="panel market-card" key={k} onClick={onMarket}>
      <div className="split"><span><Icon size={15}/>{catalog.resources[k].name}</span><Delta value={room.changes[k]||0}/></div>
      <div className="quote mono">{num(room.prices[k],2)} <small>CR</small><span title="Price history"><Spark values={[catalog.resources[k].base,...room.history.slice(-12).map(h=>h.prices[k])]} size={27} color={(room.changes[k]||0)<0?'var(--amber)':'var(--green)'}/></span></div>
    </button>)}</div>
  </section>
}

function SupplySignal({n,catalog}:{n:Nation;catalog:Catalog}) {
  const oil=Object.entries(n.resources).sort((a,b)=>(a[1].stock/a[1].need)-(b[1].stock/b[1].need))[0]
  const coverage=oil[1].stock/oil[1].need
  return <div className="intel-alert"><span className="intel-glyph"><Activity size={16}/></span><div><b>{catalog.resources[oil[0]].name} reserve watch</b><p>{num(coverage)} quarters of domestic use at current demand.</p></div></div>
}

function Intel({room,catalog,navigate,onReport,onContact}:{room:Room;catalog:Catalog;navigate:(t:Tab)=>void;onReport:()=>void;onContact:(country:string)=>void}) {
  const proposals=room.treaties.filter(t=>t.status==='proposed'&&t.proposer!==room.me.country)
  const events=room.events.filter(e=>room.turn<=e.turn+e.duration+1).slice(-4).reverse()
  const recent=room.messages.filter(m=>m.sender!==room.me.country).slice(-3).reverse()
  return <aside className="intel">
    <Panel className="intel-panel intel-desk" title={<><Radio size={17}/> Diplomatic desk</>} aside={<span className="count mono">{proposals.length+recent.length}</span>}>
      {proposals.length||recent.length?<div className="intel-items">{proposals.slice(0,3).reverse().map(t=>{
        const c=room.countries.find(x=>x.id===t.proposer)
        return <button className="intel-item" key={t.id} onClick={()=>onContact(t.proposer)}><FlagMark id={t.proposer} small/><span><small>{c?.name}</small><b>{t.resource?catalog.resources[t.resource].name+' supply offer':t.type+' proposal'}</b><span className="intel-tag"><i/> Awaiting response</span></span></button>
      })}{recent.map(m=><button key={m.id} onClick={()=>onContact(m.sender)} className="intel-item"><FlagMark id={m.sender} small/><span><small>{room.countries.find(c=>c.id===m.sender)?.name}</small><b>{m.body.slice(0,85)}</b><span className="status-mini">Private dispatch</span></span></button>)}</div>:<Empty>No new diplomatic dispatches.</Empty>}
      <div className="intel-footer"><TextLink onClick={()=>navigate('Diplomacy')}>Open diplomacy</TextLink></div>
    </Panel>
    <Panel className="intel-panel intel-risks" title={<><Bell size={16}/> Risk monitor</>}>
      {room.nation&&<SupplySignal n={room.nation} catalog={catalog}/>}
      {events.length?events.slice(0,2).map(e=><div className="intel-alert" key={e.id}><span className="intel-glyph"><Activity size={16}/></span><div><b>{e.title}</b><p>{e.countries.length} affected regions · {e.duration} quarters</p></div></div>):!room.nation&&<Empty>No active world events.</Empty>}
      {room.nation&&<div className="intel-footer"><TextLink onClick={()=>navigate('Resources')}>Review resources</TextLink></div>}
    </Panel>
    <Panel className="intel-panel intel-brief" title={<><BookOpenText size={16}/> Quarter briefing</>}>
      <div className="briefing"><span className="chip"><i className="status-dot"/>{room.history.length?'RESULTS AVAILABLE':room.status==='finished'?'CAMPAIGN ENDED':'DECISIONS OPEN'}</span>
        <strong>{room.history.length?quarter(room.history.at(-1)!.turn)+' results':'Opening quarter'}</strong>
        <p>{room.history.length?'Review production, contracts and domestic changes.':'Review reserves and reach out to partners before committing.'}</p>
        <TextLink onClick={onReport}>{room.history.length?'Read turn report':'Review turn plan'}</TextLink>
      </div>
    </Panel>
  </aside>
}

function NewsPage({room,catalog}:{room:Room;catalog:Catalog}) {
  const [filter,setFilter]=useState('All')
  const filters=['All','Markets','Diplomacy','World','Assembly','Domestic']
  const items=room.news.filter(n=>filter==='All'||n.category===filter).slice().reverse()
  return <div className="stack"><PageTitle title="Sovereign Global News" subtitle="Events and headlines from this simulation" aside={<span className="chip"><Radio size={14}/> In-game coverage</span>}/>
    <div className="segments">{filters.map(x=><button key={x} onClick={()=>setFilter(x)} aria-pressed={filter===x}>{x}</button>)}</div>
    <div className="two-col"><Panel title="News desk"><div className="padded stack">{items.length?items.map((n,i)=><article className="news-entry" key={n.ref+i}><Label>{n.category} · {quarter(n.turn)}</Label><h3>{n.title}</h3><p>{n.body}</p>{n.analysis&&<p><b>Editorial analysis</b> · {n.analysis}</p>}<small className="mono">Event {n.ref}</small></article>):<Empty>No coverage in this category yet.</Empty>}</div></Panel>
    <Panel title="World events"><div className="padded stack">{room.events.length?room.events.slice().reverse().map(e=><article className="news-entry" key={e.id}><Label>{quarter(e.turn)} · {e.id}</Label><h3>{e.title}</h3><p>{e.cause}</p><small>{e.effect==='credit'?'Credit and investment':e.effect==='supply_gain'?catalog.resources[e.resource].name+' output boost':catalog.resources[e.resource].name+' output disruption'} · {num(e.severity*100,0)}% · {e.duration}Q</small>{e.context&&<p>{e.context}</p>}<small>{e.countries.map(x=>room.countries.find(c=>c.id===x)?.name).join(', ')}</small></article>):<Empty>No disruptions forecast. Event warnings appear one quarter ahead of impact.</Empty>}</div></Panel></div>
  </div>
}

function Advisor({room,close}:{room:Room;close:()=>void}) {
  const [question,setQuestion]=useState('')
  const [pending,setPending]=useState(false)
  const [answer,setAnswer]=useState<{observation:string;forecast:string}|null>(null)
  const [error,setError]=useState('')
  const ask=async(value:string)=>{
    setQuestion(value);setError('');setAnswer(null);setPending(true)
    try{setAnswer(await api('/rooms/'+room.code+'/advisor',{prompt:value}))}catch(e){setError((e as Error).message)}finally{setPending(false)}
  }
  return <Modal title="Strategic advisor" close={close} wide><div className="padded stack">
    <div className="inline-note"><LockKeyhole size={14}/> Private analysis for {room.nation?.name}</div>
    <form className="stack compact" onSubmit={e=>{e.preventDefault();void ask(question)}}><label>Question<textarea required minLength={2} maxLength={600} value={question} onChange={e=>setQuestion(e.target.value)} placeholder="Ask about your economy, resources or policies…"/></label><Btn className="primary" type="submit" disabled={pending}><Sparkles size={16}/> {pending?'Analyzing…':'Ask advisor'}</Btn></form>
    <div className="flow">{prompts.map(p=><Btn key={p} disabled={pending} onClick={()=>void ask(p)}>{p}</Btn>)}</div>
    {error&&<p className="amber" role="alert">{error}</p>}
    {answer&&<div className="stack compact" aria-live="polite"><div className="inline-note"><Label>Simulation observation</Label><p>{answer.observation}</p></div><div className="inline-note"><Label>Conditional forecast</Label><p>{answer.forecast}</p></div></div>}
  </div></Modal>
}

function TurnReport({room,catalog,close,onNavigate}:{room:Room;catalog:Catalog;close:()=>void;onNavigate:(t:Tab)=>void}) {
  const [timeline,setTimeline]=useState<History[]|null>(null)
  const [loading,setLoading]=useState(false)
  const [error,setError]=useState('')
  const planned=Object.entries(room.queue.investments||{})
  return <Modal title={room.status==='finished'?'Campaign results':'Quarter briefing'} close={close} wide><div className="padded stack">
    {room.winner.length>0&&<Panel title="Final standings"><div className="padded stack compact"><small>Scores are averaged across {room.config.victory.join(', ')}.</small>{room.winner.map((x,i)=><details key={x.country} className="standing"><summary><span>{i+1} · {room.countries.find(c=>c.id===x.country)?.name}</span><b className="mono">{num(x.score,2)}</b></summary><div className="lines">{Object.entries(x.scores).map(([label,score])=><div key={label}><span>{label}</span><b className="mono">{num(score,2)}</b></div>)}</div></details>)}</div></Panel>}
    {room.status==='active'&&<Panel title={'Pending decisions · '+quarter(room.turn)}><div className="padded lines">
      <div><span>Budget</span><b>{room.queue.budget||room.nation?.budget||'—'}</b></div>
      <div><span>Policy</span><b>{catalog.policies[room.queue.policy||'']?.name||'—'}</b></div>
      <div><span>Research</span><b>{catalog.research[room.queue.research||'']?.name||'—'}</b></div>
      {planned.map(([k,v])=><div key={k}><span>{catalog.resources[k].name} investment</span><b>{num(v)} credits</b></div>)}
    </div></Panel>}
    {room.nation?.report.length?<Panel title="Latest national results"><ul className="report-list">{room.nation.report.map((line,i)=><li key={i}>{line}</li>)}</ul></Panel>:<div className="inline-note">Your first national report will appear when the opening quarter resolves.</div>}
    <div className="flow"><Btn onClick={()=>{onNavigate('Economy');close()}}><BarChart3 size={16}/> Economic accounts</Btn><Btn onClick={async()=>{setLoading(true);setError('');try{setTimeline(await api('/rooms/'+room.code+'/history'))}catch(e){setError((e as Error).message)}finally{setLoading(false)}}} disabled={loading}>Load campaign timeline</Btn></div>
    {error&&<small className="amber" role="alert">{error}</small>}
    {timeline&&<Panel title="Campaign timeline"><div className="padded stack">{timeline.length?timeline.slice().reverse().map(h=><article className="news-entry" key={h.turn}><Label>{quarter(h.turn)}</Label><ul>{h.headlines.map((text,i)=><li key={i}>{text}</li>)}</ul></article>):<Empty>No completed turns.</Empty>}</div></Panel>}
  </div></Modal>
}

export default function App() {
  const [room,setRoom]=useState<Room|null>(null)
  const [catalog,setCatalog]=useState<Catalog|null>(null)
  const [booting,setBooting]=useState(true)
  const [bootError,setBootError]=useState('')
  const [tab,setTab]=useState<Tab>('World Map')
  const [selected,setSelected]=useState('N01')
  const [contact,setContact]=useState('')
  const [overlay,setOverlay]=useState<Overlay>(null)
  const [toast,setToast]=useState<{message:string;error:boolean}|null>(null)
  const [pending,setPending]=useState(false)
  const [showTraining,setShowTraining]=useState(true)
  const pendingRef=useRef(false)
  const applyRoom=useCallback((r:Room)=>setRoom(old=>old?.code===r.code&&old.version<r.version?r:old),[])
  const online=useLive(room?.code,applyRoom)
  const navigate=(t:Tab)=>{setTab(t);window.scrollTo(0,0)}
  const openRoom=(r:Room)=>{
    setShowTraining(localStorage.getItem('sovereign-dashboard:'+r.code)!=='full')
    setRoom(r);remember(r.code);setOverlay(null);setSelected(r.me.country||'N01');setContact('');navigate('World Map')
    if(location.search)history.replaceState(null,'',location.pathname)
  }
  const init=()=>{
    setBooting(true);setBootError('')
    Promise.all([getCatalog(),loadRoom()]).then(([c,r])=>{setCatalog(c);if(r)openRoom(r)}).catch(e=>setBootError(e.message)).finally(()=>setBooting(false))
  }
  useEffect(init,[])
  useEffect(()=>{if(!toast)return;const id=window.setTimeout(()=>setToast(null),toast.error?6500:3400);return()=>clearTimeout(id)},[toast])
  const send:Send=async(kind,body={})=>{
    if(!room||pendingRef.current)return false
    pendingRef.current=true;setPending(true);setToast(null)
    try{
      const updated=await api<Room>('/rooms/'+room.code+'/commands/'+kind,room.status==='lobby'?body:{turn:room.turn,...body},key())
      applyRoom(updated)
      if(updated.turn>room.turn||updated.status==='finished'){
        if(!guiding)setToast({message:'Quarter resolved. Your briefing is ready.',error:false})
      }else if(kind==='plan')setToast({message:'Turn plan updated.',error:false})
      else if(kind==='treaty')setToast({message:'Proposal delivered.',error:false})
      return true
    }catch(e){setToast({message:(e as Error).message,error:true});return false}
    finally{pendingRef.current=false;setPending(false)}
  }
  const mine=room?.me.country, committed=!!(mine&&room?.committed[mine])
  const canGuide=!!(room?.config.training&&room.nation&&room.status==='active'&&!committed)
  const guiding=canGuide&&showTraining
  const setGuide=(show:boolean)=>{
    if(!room)return
    localStorage.setItem('sovereign-dashboard:'+room.code,show?'guided':'full')
    setShowTraining(show)
    if(show)navigate('World Map')
    else window.scrollTo(0,0)
  }
  const startPractice=async()=>{
    if(pendingRef.current)return
    pendingRef.current=true;setPending(true);setToast(null)
    try{openRoom(await freshTraining())}
    catch(e){setToast({message:(e as Error).message,error:true})}
    finally{pendingRef.current=false;setPending(false)}
  }
  const locked=!mine||committed||room?.status!=='active'||pending
  const close=()=>{setOverlay(null);setToast(null)}
  const diplomacy=(c:string)=>{setContact(c);navigate('Diplomacy')}
  const recent=room?.news.at(-1)
  return <CommandError.Provider value={toast?.error?toast.message:null}>
    <header className="app-header">
      <button className="brand" onClick={()=>room?navigate('World Map'):void freshTraining().then(openRoom).catch(e=>setBootError(e.message))} aria-label="Sovereign world map">
        <img src="/mark.svg" alt="" width={38} height={38}/><span><b>SOVEREIGN</b><small>THE WORLD IS YOURS TO NEGOTIATE</small></span>
      </button>
      <div className="header-center">{room&&<>
        <span className="connection"><i className={'status-dot '+(!online?'offline':'')}/>{online?'Live session':'Reconnecting'}</span><span className="header-sep"/>
        <span className="header-turn" data-testid="turn-number"><Label>{room.status==='lobby'?'LOBBY':'TURN '+String(room.turn).padStart(2,'0')}</Label><strong>{room.status==='lobby'?room.code:quarter(room.turn)}</strong></span>
        {room.status==='active'&&<Timer room={room}/>}
      </>}</div>
      <div className="header-actions">
        {room&&<Btn className="header-secondary" aria-label="Multiplayer" onClick={()=>setOverlay('lobby')}><Users size={16}/> <span>Multiplayer</span></Btn>}
        {canGuide&&!guiding&&<Btn onClick={()=>setGuide(true)}>How to play</Btn>}
        {!guiding&&room&&room.status==='active'&&mine&&<Btn className={'commit '+(!committed?'primary':'')} disabled={pending} onClick={()=>void send(committed?'unlock':'commit')}>
          {committed?<LockKeyhole size={15}/>:<Check size={17}/>} {pending?'Submitting…':committed?'Unlock turn':'Commit turn'}
        </Btn>}
        {room?.status==='finished'&&<Btn className="primary" onClick={()=>setOverlay('report')}>Campaign results</Btn>}
      </div>
    </header>
    {booting&&<main className="splash"><img src="/mark.svg" alt="" width={54}/><h1>Sovereign</h1><p role="status">Opening the command terminal…</p></main>}
    {!booting&&bootError&&<main className="splash"><h1>Command terminal unavailable</h1><p role="alert">{bootError}</p><Btn className="primary" onClick={init}>Reconnect</Btn></main>}
    {!booting&&!bootError&&catalog&&!room&&<JoinGame onRoom={openRoom} training={async()=>openRoom(await freshTraining())}/>}
    {room&&catalog&& (room.status==='lobby'?<main className="lobby-layout"><Staging room={room} catalog={catalog} send={send}/></main>:guiding?<Training room={room} catalog={catalog} send={send} pending={pending} onDashboard={()=>setGuide(false)} onRestart={()=>void startPractice()}/>:<div className="game-shell">
      <Sidebar room={room} tab={tab} navigate={navigate} onAdvisor={()=>setOverlay('advisor')}/>
      <main className={'workspace '+(tab==='World Map'?'map-workspace':'')} id="main">
        {tab==='World Map'&&<>
          <header className="command-heading">
            <div className="command-copy">
              <div className="world-kicker"><span className="status-dot"/>{room.config.training?'Training campaign':room.config.scenario==='quick'?'Quick game':room.config.scenario==='standard'?'Standard game':'Grand campaign'}</div>
              <h1>World Command</h1>
              <p>{room.name} <span aria-hidden="true">/</span> {room.mode==='fiction'?'Fictional world':'Earth sandbox'}</p>
            </div>
            <img className="command-art" src="/meridian-globe.webp" alt="" width={576} height={384} decoding="async" fetchPriority="high"/>
            <Btn className="briefing-button" onClick={()=>setOverlay('report')}><BookOpenText size={16}/> Turn briefing</Btn>
          </header>
          <div className="command-grid"><div className="main-track"><Suspense fallback={<Panel title="World Atlas"><div className="map-wait" role="status">Loading game atlas…</div></Panel>}><WorldMap room={room} selected={selected} setSelected={setSelected} onDiplomacy={diplomacy}/></Suspense><Market room={room} catalog={catalog} onMarket={()=>navigate('Trade')}/></div>
            <Intel room={room} catalog={catalog} navigate={navigate} onReport={()=>setOverlay('report')} onContact={diplomacy}/></div>
        </>}
        {tab==='Nation Overview'&&<NationOverview room={room}/>}
        {tab==='Economy'&&<Economy room={room} send={send} locked={locked}/>}
        {tab==='Resources'&&<Resources room={room} catalog={catalog} send={send} locked={locked}/>}
        {(tab==='Trade'||tab==='Diplomacy')&&<Diplomacy key={tab+contact} room={room} catalog={catalog} locked={locked} send={send} trade={tab==='Trade'} contact={contact}/>}
        {tab==='Government'&&<Government room={room} catalog={catalog} locked={locked} send={send}/>}
        {tab==='Research'&&<Research room={room} catalog={catalog} locked={locked} send={send}/>}
        {tab==='International Assembly'&&<Assembly room={room} send={send} locked={locked}/>}
        {tab==='Global News'&&<NewsPage room={room} catalog={catalog}/>}
      </main>
      <footer className="ticker"><button onClick={()=>navigate('Global News')}><Radio size={15}/> <b>SOVEREIGN GLOBAL NEWS</b></button><span className="ticker-sep"/><button className="headline" onClick={()=>navigate('Global News')}>{recent?.title||'The global news desk is awaiting its first dispatch.'}</button><span className="ticker-end mono">SIMULATED NEWS</span></footer>
    </div>)}
    {room&&overlay==='lobby'&&<JoinGame onRoom={openRoom} close={close} training={async()=>openRoom(await freshTraining())}/>}
    {room?.nation&&overlay==='advisor'&&<Advisor room={room} close={close}/>}
    {room&&catalog&&overlay==='report'&&<TurnReport room={room} catalog={catalog} close={close} onNavigate={navigate}/>}
    {toast&&<div className={'toast '+(toast.error?'toast-error':'')} role={toast.error?'alert':'status'}><span>{toast.message}</span><Btn className="icon" aria-label="Dismiss notification" onClick={()=>setToast(null)}><X size={16}/></Btn></div>}
  </CommandError.Provider>
}
