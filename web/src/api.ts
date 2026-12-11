import { useEffect, useRef, useState } from 'react'
import type { Catalog, Room } from './types'

export class ApiError extends Error {
  constructor(public status:number, message:string) {super(message)}
}
export async function api<T>(path:string, data?:unknown, id?:string):Promise<T> {
  const response = await fetch('/api'+path, data === undefined ? undefined : {
    method:'POST', headers:{'Content-Type':'application/json', ...(id ? {'Idempotency-Key':id} : {})},
    body:JSON.stringify(data),
  })
  if (!response.ok) {
    const details = await response.json().catch(()=>null)
    const detail = details?.detail
    throw new ApiError(response.status, typeof detail==='string' ? detail : detail?.[0]?.msg || 'The game server could not complete this request.')
  }
  return response.json()
}

const roomKey = 'sovereign.room'
let configRequest:Promise<Catalog>|undefined
export function getCatalog() {
  configRequest ??= api<Catalog>('/catalog').catch(e=>{configRequest=undefined;throw e})
  return configRequest
}
export async function identity(name?:string) {
  if (name) return api<{name:string}>('/session',{name})
  try { return await api<{name:string}>('/session') }
  catch(e){ if (!(e instanceof ApiError) || e.status!==401) throw e; return api<{name:string}>('/session',{name:'Commander'}) }
}
export function key() {
  const words = crypto.getRandomValues(new Uint32Array(4))
  return Array.from(words,n=>n.toString(16).padStart(8,'0')).join('')
}
export function remember(code:string) {localStorage.setItem(roomKey,code)}
export async function freshTraining() {
  await identity()
  return api<Room>('/rooms',{name:'The Meridian Accord',seed:203204,config:{training:true,seconds:0,turns:0,scenario:'campaign'}})
}
export async function loadRoom():Promise<Room|null> {
  const url = new URL(location.href)
  if (url.searchParams.has('room') || url.searchParams.has('lobby')) return null
  const saved = localStorage.getItem(roomKey)
  if (saved) {
    try {
      await identity()
      return await api<Room>('/rooms/'+saved)
    } catch(e) {
      if (!(e instanceof ApiError) || ![401,404].includes(e.status)) throw e
      localStorage.removeItem(roomKey)
    }
  }
  return freshTraining()
}

export function useLive(code:string|undefined, onRoom:(room:Room)=>void) {
  const [online,setOnline]=useState(false)
  const latest=useRef(onRoom)
  latest.current=onRoom
  useEffect(()=>{
    if(!code) return
    let done=false, socket:WebSocket|undefined, retry:number|undefined
    const sync=()=>api<Room>('/rooms/'+code).then(room=>{if(!done) latest.current(room)}).catch(()=>{})
    const open=()=>{
      if(done) return
      socket = new WebSocket((location.protocol==='https:'?'wss:':'ws:')+'//'+location.host+'/api/rooms/'+code+'/live')
      socket.onopen=()=>{setOnline(true);void sync()}
      socket.onmessage=()=>void sync()
      socket.onclose=()=>{if(!done){setOnline(false);retry=window.setTimeout(open,1800)}}
    }
    open()
    const poll=window.setInterval(sync,6000)
    const resume=()=>{if(document.visibilityState==='visible') void sync()}
    document.addEventListener('visibilitychange',resume)
    return ()=>{done=true;socket?.close();clearInterval(poll);clearTimeout(retry);setOnline(false);document.removeEventListener('visibilitychange',resume)}
  },[code])
  return online
}
