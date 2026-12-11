import { useState } from 'react'
import { ArrowDownUp, Ban, Check, Globe2, Handshake, Megaphone, MessageSquare, Plus, Send as SendIcon, Vote as VoteIcon } from 'lucide-react'
import type { Catalog, Room, Send, Treaty } from './types'
import { api } from './api'
import { Btn, Delta, Empty, FlagMark, Label, Modal, PageTitle, Panel, Spark, num, quarter } from './ui'

const statusClass=(s:string)=>['active','completed','passed'].includes(s)?'green':['breached','rejected','failed'].includes(s)?'red':s==='proposed'||s==='open'?'amber':'muted'
const countryName=(room:Room,id:string)=>room.countries.find(c=>c.id===id)?.name||id
type TreatyDraft={partners:string[];type:string;resource:string;direction:'sell'|'buy';quantity:number;payment:number;duration:number;penalty:number;note:string;termination:string;technology:string;previous?:string}
const draftFor=(country:string,trade:boolean):TreatyDraft=>({partners:[country],type:trade?'Trade':'Economic alliance',resource:'oil',direction:'buy',quantity:10,payment:8,duration:3,penalty:2,note:'',termination:'Either party may give notice',technology:''})

export function Diplomacy({room,catalog,locked,send,trade,contact}:{room:Room;catalog:Catalog;locked:boolean;send:Send;trade:boolean;contact:string}) {
  const own=room.me.country
  const countries=room.countries.filter(c=>c.id!==own)
  const [partner,setPartner]=useState(contact&&contact!==own?contact:(countries[0]?.id||''))
  const [draft,setDraft]=useState<TreatyDraft|null>(null)
  const [channel,setChannel]=useState<string[]>([])
  const [message,setMessage]=useState('')
  const [restriction,setRestriction]=useState(false)
  const [restrictionKind,setRestrictionKind]=useState('sanctions')
  const [restrictionDuration,setRestrictionDuration]=useState(3)
  const [chart,setChart]=useState('')
  const [dealFilter,setDealFilter]=useState('All')
  const [responses,setResponses]=useState<Record<string,string>>({})
  const npcReaction=async(id:string)=>{
    setResponses(v=>({...v,[id]:'Consulting delegation…'}))
    try{const result=await api<{reply:string}>('/rooms/'+room.code+'/diplomatic-reply',{prompt:id});setResponses(v=>({...v,[id]:result.reply}))}
    catch(e){setResponses(v=>({...v,[id]:(e as Error).message}))}
  }
  const threads=room.messages.filter(m=>m.parties.length===channel.length+1&&channel.every(p=>m.parties.includes(p)))
  const treaties=room.treaties.filter(t=>(!trade||t.type==='Trade')&&(dealFilter==='All'||t.status===dealFilter))
  const counterpart=(t:Treaty)=>t.parties.filter(p=>p!==own).map(id=>countryName(room,id)).join(', ')
  const begin=(t?:Treaty)=>{
    if(!t){setDraft(draftFor(partner,trade));return}
    setDraft({partners:t.parties.filter(p=>p!==own),type:t.type,resource:t.resource||'oil',
              direction:t.seller===own?'sell':'buy',quantity:t.quantity,payment:t.payment,duration:t.duration,
              note:t.note,penalty:t.penalty,termination:t.termination,technology:t.technology||'',previous:t.id})
  }
  const change=<K extends keyof TreatyDraft>(k:K,v:TreatyDraft[K])=>setDraft(d=>d?{...d,[k]:v}:null)
  const submit=async()=>{
    if(!draft)return
    const monetary=['Trade','Loan','Financial aid','Investment','Technology license'].includes(draft.type)
    const ok=await send('treaty',{...draft,resource:draft.type==='Trade'?draft.resource:null,
      quantity:draft.type==='Trade'?draft.quantity:0,payment:monetary?draft.payment:0,
      duration:draft.type==='Technology license'?1:draft.duration,technology:draft.type==='Technology license'?draft.technology:null})
    if(ok)setDraft(null)
  }
  return <div className="stack">
    <PageTitle title={trade?'Trade':'Diplomacy'} subtitle={trade?'Commodity markets and settlement of trade contracts':'Private negotiations, treaties and economic statecraft'}
      aside={own&&<Btn className="primary" disabled={locked} onClick={()=>begin()}><Plus size={17}/>{trade?'Propose trade':'Propose treaty'}</Btn>}/>
    {own&&<Panel title="Delegation channels"><div className="padded form-flow"><label>Country<select aria-label="Diplomatic counterpart" value={partner} onChange={e=>setPartner(e.target.value)}>{countries.map(c=><option value={c.id} key={c.id}>{c.name}</option>)}</select></label>
      <Btn onClick={()=>setChannel([partner])}><MessageSquare size={16}/> Private channel</Btn>
      {!trade&&<Btn disabled={locked} onClick={()=>setRestriction(true)}><Ban size={16}/> Economic restrictions</Btn>}
    </div></Panel>}
    <Panel title={trade?'Trade contracts':'Treaty register'} aside={<select aria-label="Filter treaties" value={dealFilter} onChange={e=>setDealFilter(e.target.value)}>{['All','proposed','active','completed','rejected','breached','countered','cancelled','expired'].map(f=><option key={f}>{f}</option>)}</select>}>
      <div className="padded stack compact">{treaties.length? treaties.slice().reverse().map(t=><article className="treaty-card" key={t.id}>
        <div className="split"><div className="treaty-ident"><FlagMark id={t.parties.find(p=>p!==own)} small/><div><h3>{t.resource?catalog.resources[t.resource].name+' supply':t.type}</h3><small>{counterpart(t)} · {t.id}</small></div></div><span className={'chip '+statusClass(t.status)}>{t.status}</span></div>
        <p>{t.resource?countryName(room,t.seller)+' supplies '+num(t.quantity)+' units to '+countryName(room,t.buyer)+' for '+num(t.payment,2)+' credits per quarter.':t.payment?num(t.payment,2)+' credits · '+t.type+'.':t.type+' between '+t.parties.map(p=>countryName(room,p)).join(', ')+'.'} {t.note}</p>
        <div className="facts mono"><span>{t.duration}Q term</span><span>{t.remaining}Q remaining</span><span>{t.termination}</span><span>{t.penalty} credit breach penalty</span></div>
        {responses[t.id]&&<div className="inline-note" role="status">{responses[t.id]}</div>}
        <div className="flow">
          {t.status==='proposed'&&own&&t.proposer!==own&&!t.accepted.includes(own)&&<>
            <Btn className="primary" disabled={locked} onClick={()=>void send('decision',{treaty:t.id,decision:'accept'})}><Check size={15}/> Accept</Btn>
            <Btn disabled={locked} onClick={()=>begin(t)}><ArrowDownUp size={14}/> Counteroffer</Btn>
            <Btn disabled={locked} onClick={()=>void send('decision',{treaty:t.id,decision:'reject'})}>Reject</Btn>
          </>}
          {((t.status==='active'&&t.type!=='Loan')||(t.status==='proposed'&&t.proposer===own))&&<Btn disabled={locked} onClick={()=>void send('decision',{treaty:t.id,decision:'cancel'})}>{t.status==='active'&&t.termination==='Mutual consent only'?'Request cancellation':'Cancel treaty'}</Btn>}
          <Btn onClick={()=>setChannel(t.parties.filter(p=>p!==own))}><MessageSquare size={14}/> Discuss</Btn>
          {t.parties.length===2&&room.countries.some(c=>!c.controlled&&c.id!==own&&t.parties.includes(c.id))&&<Btn disabled={responses[t.id]==='Consulting delegation…'} onClick={()=>void npcReaction(t.id)}>Ask for reaction</Btn>}
        </div>
      </article>):<Empty>{own?'No agreements match this view.':'This register contains private treaties involving your delegation.'}</Empty>}</div>
    </Panel>
    {trade&&<Panel title="Global commodity exchange"><div className="table-scroll"><table><thead><tr><th>Commodity</th><th>Price (credits per 100 units)</th><th>Last change</th></tr></thead><tbody>{Object.entries(catalog.resources).map(([k,r])=><tr key={k}><th><button className="plain" onClick={()=>setChart(k)}>{r.name}</button></th><td>{num(room.prices[k],2)}</td><td><Delta value={room.changes[k]||0}/></td></tr>)}</tbody></table></div></Panel>}
    {!trade&&<Panel title="Active measures"><div className="padded lines">{room.restrictions.length?room.restrictions.map((r,i)=><div key={i}><span>{countryName(room,r.source)} → {countryName(room,r.target)}</span><b>{r.kind} · through turn {r.until}</b></div>):<Empty>No active sanctions or embargoes.</Empty>}</div></Panel>}
    {draft&&<Modal title={draft.previous?'Counteroffer':trade?'Propose trade':'Propose treaty'} close={()=>setDraft(null)} wide><form className="padded stack compact" onSubmit={e=>{e.preventDefault();void submit()}}>
      <div className="two-col compact">
        <label>Agreement type<select value={draft.type} onChange={e=>change('type',e.target.value)}>{catalog.treaties.map(x=><option key={x}>{x}</option>)}</select></label>
        <label>Primary counterpart<select required disabled={!!draft.previous} value={draft.partners[0]||''} onChange={e=>change('partners',[e.target.value,...draft.partners.slice(1).filter(p=>p!==e.target.value)])}>{countries.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        {!['Trade','Loan','Financial aid','Investment','Technology license'].includes(draft.type)&&!draft.previous&&<label className="span-all">Additional partners (optional)<select multiple aria-label="Additional partners" value={draft.partners.slice(1)} onChange={e=>change('partners',[draft.partners[0],...Array.from(e.target.selectedOptions,v=>v.value)])}>{countries.filter(c=>c.id!==draft.partners[0]).map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label>}
        <label>Term (quarters)<input type="number" min={draft.type==='Loan'?2:1} max={12} required disabled={draft.type==='Technology license'} value={draft.type==='Technology license'?1:draft.duration} onChange={e=>change('duration',e.target.valueAsNumber)}/></label>
        <label>Breach penalty (credits)<input type="number" min="0" max="50" step=".01" required value={draft.penalty} onChange={e=>change('penalty',e.target.valueAsNumber)}/></label>
        {draft.type==='Trade'&&<>
          <label>Resource<select value={draft.resource} onChange={e=>change('resource',e.target.value)}>{Object.entries(catalog.resources).map(([k,v])=><option key={k} value={k}>{v.name}</option>)}</select></label>
          <label>Direction<select value={draft.direction} onChange={e=>change('direction',e.target.value as 'buy'|'sell')}><option value="buy">Buy from counterpart</option><option value="sell">Sell to counterpart</option></select></label>
          <label>Quantity per quarter<input type="number" min=".01" max="300" step=".01" required value={draft.quantity} onChange={e=>change('quantity',e.target.valueAsNumber)}/></label>
        </>}
        {draft.type==='Technology license'&&<label>Completed technology<select required value={draft.technology} onChange={e=>change('technology',e.target.value)}><option value="">Select technology</option>{room.nation?.tech.map(k=><option key={k} value={k}>{catalog.research[k].name}</option>)}</select></label>}
        {['Trade','Loan','Financial aid','Investment','Technology license'].includes(draft.type)&&<label>{draft.type==='Loan'?'Loan principal':draft.type==='Technology license'?'License fee': 'Payment per quarter'} (credits)<input type="number" min={draft.type==='Trade'?0:.01} max="500" step=".01" required value={draft.payment} onChange={e=>change('payment',e.target.valueAsNumber)}/></label>}
        <label className="span-all">Termination<select value={draft.termination} onChange={e=>change('termination',e.target.value)}><option>Either party may give notice</option><option>Mutual consent only</option></select></label>
      </div>
      <label>Negotiation note<textarea maxLength={180} value={draft.note} onChange={e=>change('note',e.target.value)}/></label>
      <Btn className="primary" disabled={locked} type="submit"><Handshake size={17}/> Send proposal</Btn>
    </form></Modal>}
    {channel.length>0&&<Modal title={'Channel · '+channel.map(id=>countryName(room,id)).join(', ')} close={()=>setChannel([])} wide>
      <div className="padded stack">
        <Label>Private diplomatic correspondence</Label>
        <div className="messages">{threads.length?threads.map(m=><article className={m.sender===own?'own-message':''} key={m.id}><small>{countryName(room,m.sender)} · {quarter(m.turn)}</small><p>{m.body}</p></article>):<Empty>Start the conversation.</Empty>}</div>
        <form className="flow" onSubmit={async e=>{e.preventDefault();if(await send('message',{partners:channel,body:message}))setMessage('')}}><input className="grow" aria-label="Message" placeholder="Write a diplomatic message…" required maxLength={600} value={message} onChange={e=>setMessage(e.target.value)}/><Btn className="primary" type="submit" disabled={locked}><SendIcon size={15}/> Send</Btn></form>
      </div>
    </Modal>}
    {restriction&&<Modal title={'Economic measures · '+countryName(room,partner)} close={()=>setRestriction(false)}><form className="padded stack" onSubmit={async e=>{e.preventDefault();if(await send('restrict',{target:partner,kind:restrictionKind,duration:restrictionDuration}))setRestriction(false)}}>
      <label>Measure<select value={restrictionKind} onChange={e=>setRestrictionKind(e.target.value)}><option value="sanctions">Sanctions (trade surcharge)</option><option value="embargo">Embargo (blocks shipments)</option></select></label>
      <label>Duration (quarters)<input type="number" min="1" max="8" required value={restrictionDuration} onChange={e=>setRestrictionDuration(e.target.valueAsNumber)}/></label>
      <Btn className="primary" type="submit" disabled={locked}>Enact measure</Btn>
    </form></Modal>}
    {chart&&<Modal title={catalog.resources[chart].name+' · market history'} close={()=>setChart('')}><div className="padded chart-body"><strong>{num(room.prices[chart],2)}</strong><p>Credits per 100 units</p><Spark values={[catalog.resources[chart].base,...room.history.map(h=>h.prices[chart])]} size={130}/></div></Modal>}
  </div>
}

export function Assembly({room,locked,send}:{room:Room;locked:boolean;send:Send}) {
  const [open,setOpen]=useState(false)
  const [title,setTitle]=useState('')
  const [type,setType]=useState('Relief fund')
  const [target,setTarget]=useState(room.countries[0]?.id||'')
  const [text,setText]=useState('')
  const own=room.me.country
  const [debateId,setDebateId]=useState('')
  const [statement,setStatement]=useState('')
  const debating=room.resolutions.find(r=>r.id===debateId)
  return <div className="stack">
    <PageTitle title="International Assembly" subtitle="Deliberate, convene summits and vote on shared measures" aside={own&&<Btn className="primary" disabled={locked} onClick={()=>setOpen(true)}><Plus size={16}/> New resolution</Btn>}/>
    <Panel title="Institutional rules"><div className="padded flow"><span className="chip"><VoteIcon size={16}/> {room.config.voting==='majority'?'Simple majority':'Two-thirds majority'}</span><span className="chip"><Globe2 size={16}/> {room.config.assembly_power==='binding'?'Binding resolutions':'Advisory resolutions'}</span><span className="chip">{room.countries.length} delegations</span></div></Panel>
    <Panel title="Resolutions"><div className="padded stack compact">{room.resolutions.length?room.resolutions.slice().reverse().map(r=><article key={r.id} className="treaty-card">
      <div className="split"><div><Label>{r.type} · {r.id}</Label><h3>{r.title}</h3></div><span className={'chip '+statusClass(r.status)}>{r.status}</span></div>
      <p>{countryName(room,r.author)} introduced this measure for {countryName(room,r.target)}. {r.text}</p>
      <Btn onClick={()=>{setDebateId(r.id);setStatement('')}}><MessageSquare size={14}/> Debate ({r.debate?.length||0})</Btn>
      {r.tally&&<p className="mono">{r.tally.yes} in favor · {r.tally.no} against</p>}
      {r.status==='open'&&own&&<div className="flow">{['yes','no','abstain'].map(v=><Btn key={v} className={r.votes[own]===v?'primary':''} disabled={locked} onClick={()=>void send('vote',{resolution:r.id,position:v})}>{v==='yes'?'Vote yes':v==='no'?'Vote no':'Abstain'}</Btn>)}</div>}
    </article>):<Empty>The assembly has no resolutions this session.</Empty>}</div></Panel>
    {debating&&<Modal title={'Assembly debate · '+debating.title} close={()=>setDebateId('')}>
      <div className="padded stack">
        <div className="messages">{debating.debate?.length?debating.debate.map((entry,i)=><article key={i}><small>{countryName(room,entry.author)}</small><p>{entry.body}</p></article>):<Empty>No statements yet.</Empty>}</div>
        {own&&debating.status==='open'&&<form className="stack compact" onSubmit={async e=>{e.preventDefault();if(await send('debate',{resolution:debating.id,body:statement}))setStatement('')}}>
          <label>Statement<textarea required maxLength={600} value={statement} onChange={e=>setStatement(e.target.value)}/></label><Btn className="primary" disabled={locked}>Post statement</Btn>
        </form>}
      </div>
    </Modal>}
    {open&&<Modal title="Introduce a resolution"  close={()=>setOpen(false)}><form className="padded stack compact" onSubmit={async e=>{e.preventDefault();if(await send('resolution',{title,type,target,text})){setTitle('');setText('');setOpen(false)}}}>
      <label>Title<input required minLength={4} maxLength={90} value={title} onChange={e=>setTitle(e.target.value)}/></label>
      <label>Motion<select value={type} onChange={e=>setType(e.target.value)}><option>Relief fund</option><option>Trade restriction</option><option>Emergency summit</option></select></label>
      <label>Affected nation<select value={target} onChange={e=>setTarget(e.target.value)}>{room.countries.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
      <label>Statement<textarea maxLength={180} value={text} onChange={e=>setText(e.target.value)}/></label>
      <Btn className="primary" type="submit"><Megaphone size={16}/> Introduce motion</Btn>
    </form></Modal>}
  </div>
}
