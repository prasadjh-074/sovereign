import { createContext, useContext, useEffect, useId, useRef } from 'react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'
import { ChevronRight, Flag, Minus, TrendingDown, TrendingUp, X } from 'lucide-react'

export const num=(x:number, digits=1)=>new Intl.NumberFormat('en',{maximumFractionDigits:digits,minimumFractionDigits:digits}).format(x)
export const credits=(x:number)=>x>=1000?num(x/1000,2)+'T':num(x,1)+'B'
export const pct=(x:number)=>num(x,1)+'%'
export const quarter=(turn:number)=>'Q'+((turn-1)%4+1)+' '+(2032+Math.floor((turn-1)/4))
export const clean=(value:string)=>value.replaceAll('_',' ').replaceAll(':',' · ')
export function Delta({value, inverse=false}:{value:number;inverse?:boolean}) {
  const Icon=value>0?TrendingUp:value<0?TrendingDown:Minus
  return <span className={'delta mono '+(value===0?'muted':((value>0)!==inverse?'green':'amber'))}><Icon size={13}/>{value>0?'+':''}{num(value,1)}%</span>
}
export function Btn({className='',...props}:ButtonHTMLAttributes<HTMLButtonElement>) {return <button className={'btn '+className} {...props}/>}
export function Label({children}:{children:ReactNode}) {return <span className="label">{children}</span>}
export function Empty({children}:{children:ReactNode}) {return <div className="empty">{children}</div>}
export function Panel({title,aside,children,className=''}:{title?:ReactNode;aside?:ReactNode;children:ReactNode;className?:string}) {return <section className={'panel '+className}>{title && <div className="panel-head"><h2>{title}</h2>{aside}</div>}{children}</section>}
export function PageTitle({title,subtitle,aside}:{title:string;subtitle?:ReactNode;aside?:ReactNode}) {return <div className="page-title"><div><h1>{title}</h1>{subtitle && <p>{subtitle}</p>}</div>{aside}</div>}
export const CommandError = createContext<string | null>(null)
export function Modal({title,children,close,wide=false}:{title:string;children:ReactNode;close:()=>void;wide?:boolean}) {
  const ref=useRef<HTMLDialogElement>(null)
  const error=useContext(CommandError)
  const id=useId()
  useEffect(()=>{const el=ref.current;if(el&&!el.open)el.showModal();return()=>{if(el?.open)el.close()}},[])
  return <dialog ref={ref} aria-labelledby={id} className={wide?'wide':''} onCancel={e=>{e.preventDefault();close()}} onClick={e=>{if(e.target===e.currentTarget)close()}}>
    <div className="dialog-head"><h2 id={id}>{title}</h2><Btn className="icon" aria-label="Close" onClick={close}><X size={18}/></Btn></div>
    {error&&<div className="dialog-error" role="alert">{error}</div>}{children}
  </dialog>
}
export function Spark({values,color='var(--green)',size=52}:{values:number[];color?:string;size?:number}) {
  const id=useId().replaceAll(':','')
  const nums=values.length===1?[values[0],values[0]]:values
  if(!nums.length) return null
  const base=Math.min(...nums), range=Math.max(1,Math.max(...nums)-base)
  const points=nums.map((v,i)=>[i/(nums.length-1)*160,34-(v-base)/range*29])
  const path=points.map(p=>p.join(',')).join(' ')
  return <svg width="100%" height={size} viewBox="0 0 160 38" preserveAspectRatio="none" role="img" aria-label={'Trend from '+num(nums[0])+' to '+num(nums[nums.length-1])}>
    <defs><linearGradient id={id} x2="0" y2="1"><stop stopColor={color} stopOpacity=".28"/><stop offset="1" stopColor={color} stopOpacity=".01"/></linearGradient></defs>
    <polygon points={'0,38 '+path+' 160,38'} fill={'url(#'+id+')'}/>
    <polyline points={path} vectorEffect="non-scaling-stroke" strokeWidth="1.45" stroke={color} fill="none"/>
  </svg>
}
export function FlagMark({id,small=false}:{id?:string;small?:boolean}) {
  if(!id) return <span className={'flag '+(small?'small':'')}><Flag size={16}/></span>
  const i=Number(id.slice(1))||1
  const colors=['#e9bb72','#fa7b60','#a6c298','#cfa8ae','#dec485','#8fb8b0']
  return <span aria-hidden="true" className={'flag '+(small?'small':'')} style={{color:colors[(i-1)%colors.length]}}>
    <svg viewBox="0 0 40 27" fill="none"><path d="M0 27L32 0H40L8 27Z" fill="currentColor" opacity=".23"/><path d="M20 5l7 8-7 8-7-8z" stroke="currentColor" strokeWidth="1.2"/><path d="M20 9l3.4 4-3.4 4-3.4-4z" fill="currentColor"/></svg>
  </span>
}
export function TextLink({children,onClick}:{children:ReactNode;onClick:()=>void}) {return <button className="text-link" onClick={onClick}>{children}<ChevronRight size={14}/></button>}
