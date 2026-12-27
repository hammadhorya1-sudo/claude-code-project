import {createContext,useContext,useEffect,useRef,useState} from 'react'

export async function api(path,method='GET',body){
  let r
  const raw=body instanceof Blob
  try{r=await fetch('/api'+path,{method,headers:body&&!raw?{'Content-Type':'application/json'}:{},body:raw?body:body&&JSON.stringify(body)})}
  catch{throw new Error('التطبيق غير متصل. تأكد إنه نافذة التشغيل مفتوحة.')}
  const d=await r.json().catch(()=>({}))
  if(r.status===401&&!['/login','/pin'].includes(path))dispatchEvent(new Event('locked'))
  if(!r.ok)throw new Error(d.detail||'صار خطأ. جرّب مرة ثانية.')
  return d
}
export const Ctx=createContext()
export const useApp=()=>useContext(Ctx)

/* التواريخ نصوص YYYY-MM-DD، والحساب بتوقيت UTC حتى لا ينزاح اليوم */
const U=d=>new Date(d+'T00:00Z')
export const addDays=(d,n)=>new Date(+U(d)+n*864e5).toISOString().slice(0,10)
export const weekStart=d=>addDays(d,-((U(d).getUTCDay()+1)%7))
export const addMonth=(d,n)=>{const x=U(d.slice(0,8)+'01');x.setUTCMonth(x.getUTCMonth()+n);return x.toISOString().slice(0,10)}
export const fmt=(d,o={weekday:'long',day:'numeric',month:'long'})=>new Intl.DateTimeFormat('ar-u-nu-latn-ca-gregory',{...o,timeZone:'UTC'}).format(U(d.slice(0,10)))
export const dayKey=d=>['sunday','monday','tuesday','wednesday','thursday','friday','saturday'][U(d).getUTCDay()]
export const time=s=>{const [h,m]=s.slice(-5).split(':');return `${h%12||12}:${m}${h<12?' ص':''}`}
export const STATUS={new:'جديد',confirmed:'مؤكد',attended:'حضر المريض',no_show:'لم يحضر',cancelled:'ملغي',changed:'تم تغيير الموعد'}
export const Tag=({s})=><span className={'tag '+({new:'!bg-acc text-onacc',cancelled:'line-through opacity-80',no_show:'!bg-transparent border border-line'}[s]||'')}>{STATUS[s]}</span>

export const Doc=({n,alt='',className=''})=><img src={`/character/expressions/${n}.png`} alt={alt} className={className}/>
export const Empty=({n='calm',children})=><div className="grid justify-items-center gap-2 pt-4 text-center text-mute"><Doc n={n} className="h-36"/><p>{children}</p></div>

export function useLoad(path){
  const [d,set]=useState(null),{rev,fail}=useApp()
  useEffect(()=>{let on=true;api(path).then(x=>on&&set(x)).catch(fail);return()=>{on=false}},[path,rev])
  return [d,set]
}
export function Modal({title,close,children}){
  const r=useRef()
  useEffect(()=>{r.current.showModal()},[])
  return <dialog ref={r} aria-label={title} onCancel={e=>{e.preventDefault();close()}}>
    <div className="mb-3 flex items-center justify-between gap-3"><h2>{title}</h2><button className="btn2" type="button" onClick={close}>إغلاق</button></div>{children}</dialog>
}
export const Field=({label,children})=><label><span>{label}</span>{children}</label>
export function Confirm({text,yes,close,run}){
  return <Modal title="تأكيد" close={close}><div className="flex items-center gap-4"><Doc n="worried" className="h-28"/><p>{text}</p></div>
    <button className="btn mt-4 w-full !bg-bad !text-bg" onClick={run}>{yes}</button></Modal>
}
