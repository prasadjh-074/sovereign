import { useState } from 'react'
import { Activity, BarChart3, Building2, CircleDollarSign, FlaskConical, Landmark, Plus, Search, Shield, Users, Zap } from 'lucide-react'
import { api } from './api'
import type { Catalog, Room, Send } from './types'
import { Btn, Delta, Empty, FlagMark, Label, Modal, PageTitle, Panel, Spark, clean, credits, num, pct, quarter } from './ui'

const economicMetrics = [
  {key:'gdp',label:'Gross domestic product',unit:credits,description:'Consumption, investment, government spending and net exports.',icon:BarChart3},
  {key:'inflation',label:'Inflation',unit:pct,description:'Rate of consumer price change.',icon:Activity},
  {key:'unemployment',label:'Unemployment',unit:pct,description:'Share of the workforce seeking work.',icon:Users},
  {key:'debt',label:'National debt',unit:credits,description:'Outstanding government obligations.',icon:Landmark},
  {key:'approval',label:'Public approval',unit:pct,description:'Confidence in the current government.',icon:Shield},
] as const
const indexes = [
  ['stability','Political stability'],['industry','Industrial capacity'],['infrastructure','Infrastructure'],
  ['research','Research capacity'],['energy','Energy security'],['food','Food security'],['influence','Diplomatic influence'],
  ['defense','Defensive readiness'],['quality','Quality of life'],['inequality','Inequality'],['trust','Trust in government'],['protest','Protest intensity'],
] as const

export function NationOverview({room}:{room:Room}) {
  const c=room.nation
  if(!c)return <Empty>Spectating. Private national briefings are available to their delegations.</Empty>
  return <div className="stack">
    <PageTitle title="Nation Overview" subtitle={c.name+' · '+c.capital} aside={<FlagMark id={c.id}/>}/>
    <div className="card-grid five">{economicMetrics.map(m=><Panel key={m.key} className="stat-card"><m.icon size={17}/><Label>{m.label}</Label><strong title={m.description}>{m.unit(c[m.key])}</strong></Panel>)}</div>
    <div className="two-col"><Panel title="National indicators"><div className="padded indicators">
      {indexes.map(([k,label])=><div className="indicator" key={k} title={label+' is a simulation index from 0 to 100.'}><span>{label}</span><meter value={c[k]} max={100}/><b className="mono">{num(c[k],0)}</b></div>)}
    </div></Panel><div className="stack"><Panel title="Demographics"><div className="padded lines"><div><span>Population</span><b>{num(c.population)}M</b></div><div><span>Political capital</span><b>{num(c.capital_points,0)} / 100</b></div><div><span>Diplomatic credibility</span><b>{num(c.reputation,0)} / 100</b></div></div></Panel>
    <Panel title="Victory standing"><div className="padded indicators">{Object.entries(room.countries.find(x=>x.id===c.id)?.scores||{}).map(([label,value])=><div className="indicator" key={label}><span>{label}</span><meter value={value} max={100}/><b className="mono">{num(value,0)}</b></div>)}</div></Panel></div></div>
  </div>
}

export function Economy({room,send,locked}:{room:Room;send:Send;locked:boolean}) {
  const c=room.nation
  const [metric,setMetric]=useState<(typeof economicMetrics)[number]['key']>('gdp')
  if(!c)return <Empty>Private economic accounts are visible to their delegation.</Empty>
  const chosen=economicMetrics.find(m=>m.key===metric)!
  const history=room.history.map(h=>h.countries[c.id][metric])
  const budgetNotes={balanced:'Use standard spending and tax rates.',stimulus:'Increase expenditure and reduce taxes to support growth.',austerity:'Cut expenditure and raise taxes to reduce borrowing.'}
  const active=room.queue.budget||c.budget
  return <div className="stack">
    <PageTitle title="Economy" subtitle="Quarterly output, prices and public finances"/>
    <div className="card-grid five">{economicMetrics.map(m=><button className={'panel stat-card '+(metric===m.key?'selected-card':'')} key={m.key} onClick={()=>setMetric(m.key)} aria-pressed={metric===m.key} title={m.description}><m.icon size={17}/><Label>{m.label}</Label><strong>{m.unit(c[m.key])}</strong></button>)}</div>
    <div className="two-col">
      <Panel title={chosen.label} aside={<span className="mono muted">{quarter(room.turn)}</span>}><div className="padded chart-body">
        <strong>{chosen.unit(c[metric])}</strong><p>{chosen.description}</p>
        <Spark values={history.length?history:[c[metric]]} size={145}/>
        <div className="split muted mono">{history.length>1?<><span>{quarter(room.history[0].turn)}</span><span>{quarter(room.history.at(-1)!.turn)}</span></>:<span>{history.length?'First completed quarter':'Opening baseline'}</span>}</div>
      </div></Panel>
      <Panel title="Fiscal stance"><div className="padded stack compact">
        {Object.entries(budgetNotes).map(([key,note])=><button disabled={locked} onClick={()=>void send('plan',{category:'budget',value:key})} className={'choice '+(active===key?'chosen':'')} key={key}><span><b>{key}</b><small>{note}</small></span><i/></button>)}
        {room.queue.budget&&<Btn disabled={locked} onClick={()=>void send('plan',{category:'budget',value:null})}>Remove queued budget</Btn>}
      </div></Panel>
    </div>
    <div className="two-col">
      <Panel title="National accounts"><div className="padded lines">{[['Household consumption','consumption'],['Investment','investment'],['Government expenditure','government'],['Net exports','net_exports']].map(([label,key])=><div key={key}><span>{label}</span><b className="mono">{c.accounts[key]===undefined?'—':num(c.accounts[key],2)}</b></div>)}</div></Panel>
      <Panel title="Public finances"><div className="padded lines">{[['Treasury',c.treasury],['Tax receipts',c.accounts.revenue],['Expenditure',c.accounts.expenditure],['Interest payments',c.accounts.interest],['Budget balance',c.accounts.balance],['Currency index',c.currency]].map(([label,value])=><div key={label}><span>{label}</span><b className="mono">{typeof value==='number'?num(value,2):'—'}</b></div>)}</div></Panel>
    </div>
  </div>
}

export function Resources({room,catalog,locked,send}:{room:Room;catalog:Catalog;locked:boolean;send:Send}) {
  const [filter,setFilter]=useState('')
  const [picked,setPicked]=useState('')
  const [amount,setAmount]=useState(12)
  const c=room.nation
  const sorted=Object.keys(catalog.resources).filter(k=>catalog.resources[k].name.toLowerCase().includes(filter.toLowerCase()))
  return <div className="stack">
    <PageTitle title="Resources" subtitle="Reserves, production capacity and supply dependencies"/>
    <Panel title={c?'National inventory':'Global market'} aside={<label className="inline-search"><Search size={15}/><input aria-label="Find resource" placeholder="Find resource" value={filter} onChange={e=>setFilter(e.target.value)}/></label>}>
      <div className="table-scroll"><table><thead><tr><th>Resource</th>{c&&<><th title="Stored units after the last completed turn.">Reserves</th><th>Output / Capacity</th><th>Use</th><th>Imports / Exports</th><th>Demand gap</th></>}<th>Market price</th>{c&&<th>Investment</th>}</tr></thead><tbody>
        {sorted.map(k=>{const r=c?.resources[k], planned=room.queue.investments?.[k];return <tr key={k}><th><button className="plain" onClick={()=>{setPicked(k);setAmount(planned||12)}}>{catalog.resources[k].name}</button></th>
          {r&&<><td>{num(r.stock)}</td><td>{num(r.production)} / {num(r.capacity)}</td><td>{num(r.consumed+r.industrial_use)}</td><td>{num(r.imports)} / {num(r.exports)}</td><td className={r.shortage?'amber':'muted'}>{pct(r.shortage)}</td></>}
          <td>{num(room.prices[k],2)} <Delta value={room.changes[k]||0}/></td>{r&&<td><Btn disabled={locked} aria-label={'Invest in '+catalog.resources[k].name} onClick={()=>{setPicked(k);setAmount(planned||12)}}>{planned?num(planned)+' queued':<><Plus size={13}/> Invest</>}</Btn></td>}
        </tr>})}
      </tbody></table></div>{!sorted.length&&<Empty>No resources match your search.</Empty>}
    </Panel>
    {picked&&<Modal title={catalog.resources[picked].name} close={()=>setPicked('')}>
      <div className="padded stack"><div className="split"><Label>Market price</Label><strong className="mono">{num(room.prices[picked],2)} credits</strong></div>
        <Spark values={[catalog.resources[picked].base,...room.history.map(h=>h.prices[picked])]} size={95}/>
        {c&&<form className="stack compact" onSubmit={async e=>{e.preventDefault();if(await send('plan',{category:'investment',value:picked,amount}))setPicked('')}}>
          <label>Capital investment (credits)<input type="number" min="1" max={Math.min(100,Math.floor(c.treasury))} step="1" value={amount} onChange={e=>setAmount(e.target.valueAsNumber)} required/></label>
          <small>Each credit adds 0.53 units of quarterly capacity, subject to available production inputs.</small>
          <div className="flow"><Btn className="primary" disabled={locked} type="submit"><Building2 size={15}/> Queue investment</Btn>{room.queue.investments?.[picked]&&<Btn type="button" disabled={locked} onClick={async()=>{if(await send('plan',{category:'investment',value:picked,amount:0}))setPicked('')}}>Remove</Btn>}</div>
        </form>}
      </div>
    </Modal>}
  </div>
}

export function Government({room,catalog,locked,send}:{room:Room;catalog:Catalog;locked:boolean;send:Send}) {
  const c=room.nation
  const [proposal,setProposal]=useState('')
  const [draft,setDraft]=useState<{template:string;summary:string}|null>(null)
  const [pending,setPending]=useState(false)
  const [error,setError]=useState('')
  if(!c)return <Empty>Spectating. Government policy belongs to the controlling delegation.</Empty>
  return <div className="stack">
    <PageTitle title="Government" subtitle="Legislation and domestic constituencies"/>
    <div className="two-col">
      <Panel title="Stakeholder satisfaction"><div className="padded indicators">{Object.entries(c.groups).map(([label,value])=><div className="indicator" key={label}><span>{label}</span><meter value={value} max={100}/><b className="mono">{num(value,0)}</b></div>)}</div></Panel>
      <Panel title="Draft custom legislation"><form className="padded stack compact" onSubmit={async e=>{
        e.preventDefault();setPending(true);setError('');setDraft(null)
        try{setDraft(await api('/rooms/'+room.code+'/legislation',{prompt:proposal}))}catch(e){setError((e as Error).message)}finally{setPending(false)}
      }}>
        <label>Policy proposal<textarea maxLength={600} minLength={2} placeholder="Expand domestic semiconductor manufacturing…" value={proposal} onChange={e=>setProposal(e.target.value)} required/></label>
        <Btn type="submit" disabled={pending}>{pending?'Drafting…':'Draft proposal'}</Btn>
        {error&&<small role="alert" className="amber">{error}</small>}
        {draft&&catalog.policies[draft.template]&&<div className="inline-note"><b>{catalog.policies[draft.template].name}</b><p>{draft.summary}</p><Btn className="primary" type="button" disabled={locked||!!c.policies[draft.template]} onClick={()=>void send('plan',{category:'policy',value:draft.template})}>Queue this policy</Btn></div>}
      </form></Panel>
    </div>
    <Panel title="Policy catalog" aside={room.queue.policy&&<Btn disabled={locked} onClick={()=>void send('plan',{category:'policy',value:null})}>Remove queued policy</Btn>}>
      <div className="padded card-grid three">{Object.entries(catalog.policies).map(([k,p])=><article className="option-card" key={k}>
        <Label>{p.category}</Label><h3>{p.name}</h3><p>{p.benefit}. {p.risk}</p>
        <div className="facts mono"><span><CircleDollarSign size={13}/>{p.cost} credits</span><span>{p.duration}Q</span></div>
        <small title="Direct changes on implementation">{Object.entries(p.effects).map(([n,v])=>clean(n)+' '+(v>0?'+':'')+v).join(' · ')}</small>
        <small title="Changes in stakeholder satisfaction">{Object.entries(p.groups).map(([i,v])=>Object.keys(c.groups)[Number(i)]+' '+(v>0?'+':'')+v).join(' · ')}</small>
        {p.requires>0&&<small>Requires research capacity {p.requires}</small>}
        <Btn className={room.queue.policy===k?'primary':''} disabled={locked||!!c.policies[k]||room.queue.policy===k||c.research<p.requires} onClick={()=>void send('plan',{category:'policy',value:k})}>{c.policies[k]?.status|| (room.queue.policy===k?'Queued':'Queue policy')}</Btn>
      </article>)}</div>
    </Panel>
  </div>
}

export function Research({room,catalog,locked,send}:{room:Room;catalog:Catalog;locked:boolean;send:Send}) {
  const c=room.nation
  if(!c)return <Empty>Spectating. National research portfolios are private.</Empty>
  return <div className="stack"><PageTitle title="Research" subtitle="Fund technology and strengthen production chains" aside={<span className="chip"><FlaskConical size={15}/> Capacity {num(c.research,0)}</span>}/>
    <Panel title="Technology tree" aside={room.queue.research&&<Btn disabled={locked} onClick={()=>void send('plan',{category:'research',value:null})}>Remove queued research</Btn>}>
      <div className="padded card-grid three">{Object.entries(catalog.research).map(([k,t])=>{
        const done=c.tech.includes(k), planned=room.queue.research===k, project=c.projects[k]
        const available=c.research>=t.skill&&(!t.requires||c.tech.includes(t.requires))
        return <article key={k} className="option-card"><Zap size={19} className={done?'green':'muted'}/><h3>{t.name}</h3>
          <p>{Object.entries(t.effects).map(([n,v])=>clean(n)+' '+(v>0?'+':'')+v).join(' · ')}</p>
          <div className="facts mono"><span>{t.cost} credits</span><span>{t.duration}Q</span></div>
          <small>Capacity {t.skill}{t.requires?' · '+catalog.research[t.requires].name:''}</small>
          <Btn className={planned?'primary':''} disabled={locked||done||planned||!!project||!available} onClick={()=>void send('plan',{category:'research',value:k})}>{done?'Completed':project?'Due turn '+project.end:planned?'Queued':available?'Fund research':'Prerequisites unmet'}</Btn>
        </article>
      })}</div>
    </Panel>
  </div>
}
