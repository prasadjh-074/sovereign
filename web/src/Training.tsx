import { ArrowRight, Droplet, Wallet } from 'lucide-react'
import type { Catalog, Room, Send } from './types'
import { Btn, num } from './ui'

export default function Training({room,catalog,send,pending,onDashboard,onRestart}:{room:Room;catalog:Catalog;send:Send;pending:boolean;onDashboard:()=>void;onRestart:()=>void}) {
  const nation=room.nation!
  const oil=nation.resources.oil
  const completed=room.history.length>0
  const incomingOil=room.treaties.filter(t=>t.buyer===nation.id&&t.resource==='oil')
  const signed=incomingOil.some(t=>t.status==='active')
  const offer=!signed?incomingOil.find(t=>t.status==='proposed'&&t.proposer!==nation.id&&!t.accepted.includes(nation.id)):undefined
  const supplier=offer&&room.countries.find(c=>c.id===offer.seller)?.name
  const spendable=offer&&nation.treasury>=offer.payment
  const barrels=num(oil.stock,1)
  const heading=completed?'See what changed':offer?'Secure an oil supply':signed?'End your first turn':'Run your first turn'
  return <main className="training-screen" id="main">
    <header className="training-header">
      <div>
        <span className="world-kicker">Learn by playing</span>
        <h1>Lead {nation.name}</h1>
        <p>You run a country. Your first goal is to keep it supplied with oil.</p>
      </div>
      <Btn onClick={onDashboard}>Open full dashboard</Btn>
    </header>

    <ol className="training-steps" aria-label="Lesson steps">
      {['Make a deal','End the turn','See the result'].map((step,i)=><li key={step} aria-current={i===(completed?2:offer?0:1)?'step':undefined}><span>{i+1}</span>{step}</li>)}
    </ol>

    <section className="training-task" aria-labelledby="training-task-title">
      <h2 id="training-task-title" aria-live="polite">{heading}</h2>
      {completed&&<p role="status">{oil.imports>0
        ?<>Your country received <strong>{num(oil.imports,1)} oil units</strong> from trade last turn. You now have <strong>{barrels} oil units in reserve</strong> after domestic use.</>
        :<>Your country received no oil shipments last turn. You now have <strong>{barrels} oil units in reserve</strong> after domestic use.</>}</p>}
      {offer&&<>
        {!completed&&<p>Your country uses more oil than it produces. Buying oil from a neighbor helps cover the gap.</p>}
        <div className="training-deal">
          <strong>{supplier??'A trading partner'} offers {num(offer.quantity,1)} units of {catalog.resources.oil.name.toLowerCase()} per turn</strong>
          <span>{num(offer.payment,2)} credits per turn · {offer.duration} {offer.duration===1?'turn':'turns'}</span>
        </div>
      </>}
      {!completed&&!offer&&<p>{signed?'You agreed to buy oil. End the turn to process shipments, production, and spending, then see the result.':'Ending the turn processes production and spending. You’ll see how much oil your country has left.'}</p>}
      <div className="training-actions">
        {offer&&spendable?<><Btn className="primary" disabled={pending} onClick={()=>void send('decision',{treaty:offer.id,decision:'accept'})}>Accept oil deal <ArrowRight size={16}/></Btn><Btn disabled={pending} onClick={()=>void send('commit')}>End turn without a deal</Btn></>
        :<Btn className="primary" disabled={pending} onClick={()=>void send('commit')}>End turn <ArrowRight size={16}/></Btn>}
      </div>
      {offer&&!spendable&&<p>You need more money to take this offer.</p>}
      {!completed&&offer&&<small>Accepting the deal signs it. Ending the turn is what makes shipments happen.</small>}
      {completed&&!offer&&<small>Open the full dashboard when you’re ready to explore trade, the map, and your economy.</small>}
    </section>

    <div className="training-stats" aria-label="Your country at a glance">
      <div><Droplet size={20} aria-hidden="true"/><span>Oil in reserve<strong>{barrels} units</strong></span></div>
      <div><Wallet size={20} aria-hidden="true"/><span>Money available<strong>{num(nation.treasury,1)} credits</strong></span></div>
    </div>
    {completed&&<Btn className="training-restart" disabled={pending} onClick={onRestart}>Start a new practice game</Btn>}
  </main>
}
