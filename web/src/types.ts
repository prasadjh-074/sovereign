export interface Country {
  id: string; map_id: string; name: string; capital: string; position: [number,number];
  specialty: string[]; gdp: number; growth: number; population: number; stability: number;
  inflation: number; unemployment: number; debt: number; approval: number;
  influence: number; reputation: number; tension: number; controlled: boolean;
  scores: Record<string,number>
}
export interface Stock {
  stock: number; capacity: number; production: number; need: number; demand?: number; consumed: number;
  imports: number; exports: number; shortage: number; industrial_use: number; opening?: number
}
export interface Nation extends Country {
  treasury: number; industry: number; infrastructure: number; research: number; energy: number; food: number;
  defense: number; quality: number; inequality: number; trust: number; protest: number;
  capital_points: number; interest: number; currency: number; emissions: number; budget: string;
  resources: Record<string,Stock>; groups: Record<string,number>; policies: Record<string,Project>;
  tech: string[]; projects: Record<string,Project>; accounts: Record<string,number>; report: string[]
}
export interface Player { name: string; country: string|null; ready: boolean; spectator: boolean; host?: boolean; me?: boolean }
export interface Rules {
  mode:'fiction'|'earth'; scenario:'quick'|'standard'|'campaign'; seconds:number; turns:number;
  seats:number; elections:boolean; conflict:boolean; training:boolean; event_probability:number;
  voting:'majority'|'supermajority'; assembly_power:'binding'|'advisory'; victory:string[];
}
export interface Project {end:number; status:string}
export interface News {title:string; body:string; category:string; turn:number; ref:string; analysis?:string}
export interface WorldEvent {id:string; turn:number; title:string; cause:string; resource:string; countries:string[]; duration:number; severity:number; effect?:string; context?:string}
export interface History {turn:number; prices:Record<string,number>; countries:Record<string,Record<string,number>>; headlines:string[]}
export interface Treaty {
  id:string; proposer:string; parties:string[]; partners:string[]; seller:string; buyer:string; status:string;
  type:string; resource:string|null; quantity:number; payment:number; duration:number; remaining:number;
  direction:'buy'|'sell'; termination:string; penalty:number; technology:string|null; note:string;
  turn:number; accepted:string[]; previous?:string|null;
}
export interface Message {id:string; thread:string; parties:string[]; sender:string; body:string; turn:number}
export interface Resolution {id:string; title:string; type:string; text:string; author:string; target:string; turn:number; status:string; votes:Record<string,string>; tally?:{yes:number;no:number}; debate?:{author:string;body:string}[]}
export interface Room {
  code:string; name:string; version:number; host:boolean; mode:Rules['mode']; config:Rules;
  status:'lobby'|'active'|'finished'; turn:number; deadline:number|null;
  players:Player[]; me:Player; countries:Country[]; nation:Nation|null; committed:Record<string,boolean>;
  queue:{budget?:string;policy?:string;research?:string;investments?:Record<string,number>};
  prices:Record<string,number>; changes:Record<string,number>; events:WorldEvent[];
  news:News[]; routes:{parties:string[];type:string}[]; treaties:Treaty[]; messages:Message[];
  resolutions:Resolution[]; history:History[]; winner:{country:string; score:number; scores:Record<string,number>}[];
  restrictions:{source:string; target:string; kind:string; until:number}[]
}
export interface Catalog {
  resources:Record<string,{name:string;base:number}>;
  policies:Record<string,{name:string;category:string;cost:number;duration:number;requires:number;effects:Record<string,number>;groups:Record<string,number>;benefit:string;risk:string}>;
  research:Record<string,{name:string;cost:number;duration:number;skill:number;requires:string|null;effects:Record<string,number>}>;
  treaties:string[]; victory:string[]
}
export type Send = (command:string, body?:Record<string,unknown>)=>Promise<boolean>
export type Tab = 'World Map'|'Nation Overview'|'Economy'|'Resources'|'Trade'|'Diplomacy'|'Government'|'Research'|'International Assembly'|'Global News';
