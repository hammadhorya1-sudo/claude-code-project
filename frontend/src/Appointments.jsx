import {useEffect,useState} from 'react'
import {addDays,addMonth,api,dayKey,Doc,Empty,Field,fmt,Modal,STATUS,Tag,time,useApp,useLoad,weekStart} from './lib'

export function ApptForm({init={},close}){
  const {clinic,done}=useApp(),edit=init.id
  const [f,set]=useState({name:'',phone:'',service:'',minutes:clinic.default_minutes,notes:'',status:'new',day:init.start?.slice(0,10)||init.day||clinic.today,at:init.start?.slice(11)||'',...init})
  const [s,setS]=useState(null),[err,setErr]=useState(''),[busy,setB]=useState(false),[known,setK]=useState([])
  const up=(k,v)=>{set(o=>({...o,[k]:v}));setErr('')}
  useEffect(()=>{if(!f.day)return;let on=true;setS(null)
    api(`/slots?day=${f.day}&minutes=${f.minutes}${edit?`&exclude=${edit}`:''}`).then(d=>on&&setS(d)).catch(e=>on&&setErr(e.message));return()=>{on=false}},[f.day,f.minutes])
  useEffect(()=>{if(edit||f.name.trim().length<2)return setK([]);let on=true
    const t=setTimeout(()=>api('/patients?q='+encodeURIComponent(f.name)).then(d=>on&&setK(d.slice(0,4))).catch(()=>{}),250);return()=>{on=false;clearTimeout(t)}},[f.name])
  async function save(e){e.preventDefault();if(!f.at)return setErr('اختر ساعة الموعد.');setB(true)
    const start=`${f.day}T${f.at}`
    try{
      if(edit){const b={service:f.service,notes:f.notes};if(start!==init.start)b.start=start;if(+f.minutes!==init.minutes)b.minutes=+f.minutes;if(f.status!==init.status)b.status=f.status
        await api('/appointments/'+edit,'PATCH',b)}
      else await api('/appointments','POST',{name:f.name,phone:f.phone,service:f.service,start,minutes:+f.minutes,notes:f.notes,status:f.status})
      done(edit?'تم حفظ التعديل':`تم حجز الموعد: ${fmt(f.day)} الساعة ${time(f.at)}`);close()
    }catch(e){setErr(e.message);setB(false)}}
  const times=s?[...new Set([...s.slots,...(f.at?[f.at]:[])])].sort():[]
  const durs=[...new Set([30,40,+f.minutes])].sort((a,b)=>a-b)
  return <Modal title={edit?`موعد ${init.name}`:'موعد جديد'} close={close}><form onSubmit={save} className="grid gap-3">
    {edit?<p className="text-mute" dir="auto">{init.phone}</p>:<>
    <Field label="اسم المريض"><input required maxLength="200" autoFocus value={f.name} onChange={e=>up('name',e.target.value)}/></Field>
    {known.some(p=>p.name!==f.name||p.phone!==f.phone)&&<div className="flex flex-wrap gap-2">{known.map(p=><button type="button" key={p.id} className="chip" onClick={()=>set(o=>({...o,name:p.name,phone:p.phone}))}>{p.name}، <bdi>{p.phone}</bdi></button>)}</div>}
    <Field label="رقم الهاتف"><input required type="tel" dir="ltr" className="text-right" value={f.phone} onChange={e=>up('phone',e.target.value)}/></Field></>}
    <div className="grid grid-cols-2 gap-3">
      <Field label="الخدمة"><select required value={f.service} onChange={e=>up('service',e.target.value)}><option value="" disabled>اختر الخدمة</option>{[...new Set([...clinic.services.map(x=>x.name),f.service])].filter(Boolean).map(n=><option key={n}>{n}</option>)}</select></Field>
      <Field label="المدة"><select value={f.minutes} onChange={e=>up('minutes',e.target.value)}>{durs.map(m=><option key={m} value={m}>{m} دقيقة</option>)}</select></Field>
      <Field label="التاريخ"><input type="date" required min={edit?undefined:clinic.today} value={f.day} onChange={e=>set(o=>({...o,day:e.target.value,at:''}))}/></Field>
      <Field label="وقت محدد"><input type="time" value={f.at} onChange={e=>up('at',e.target.value)}/></Field></div>
    <div><p className="mb-1 font-medium">الأوقات المتاحة</p>{!s?<p className="text-mute">لحظة...</p>:s.closed?<p>العيادة مغلقة بهذا اليوم.</p>:!s.slots.length&&!f.at?<p>ما في وقت متاح بهذا اليوم.</p>:
      <div className="flex flex-wrap gap-2">{times.map(t=><button type="button" key={t} className="chip" aria-pressed={f.at===t} onClick={()=>up('at',t)}>{time(t)}</button>)}</div>}</div>
    <Field label="الحالة"><select value={f.status} onChange={e=>up('status',e.target.value)}>{Object.entries(STATUS).filter(([k])=>edit||['new','confirmed'].includes(k)).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></Field>
    <Field label="ملاحظات إدارية"><textarea rows="2" maxLength="4000" value={f.notes} onChange={e=>up('notes',e.target.value)}/></Field>
    {err&&<div role="alert" ref={e=>e?.scrollIntoView({block:'nearest'})} className="flex scroll-mb-16 items-center gap-3 rounded-3xl bg-soft px-4 pt-2"><Doc n="worried" className="h-20"/><p className="font-medium">{err}</p></div>}
    <button className="btn sticky bottom-0" disabled={busy}>{edit?'حفظ التعديل':'تثبيت الموعد'}</button></form></Modal>
}

export const Row=({a,open,date})=><button onClick={()=>open(a)} className="grid w-full grid-cols-[auto_1fr_auto] items-center gap-3 border-t border-line py-2.5 text-start first:border-0">
  <b className="w-16">{time(a.start)}</b><span className="min-w-0"><span className="block truncate font-medium">{a.name}</span><span className="block text-[15px] text-mute">{date&&fmt(a.start,{weekday:'short',day:'numeric',month:'numeric'})+'، '}{a.service}</span></span><Tag s={a.status}/></button>

export default function Appointments(){
  const {clinic,openAppt}=useApp(),[view,setV]=useState('week'),[d,setD]=useState(clinic.today),[q,setQ]=useState(''),[qq,setQQ]=useState('')
  useEffect(()=>{const t=setTimeout(()=>setQQ(q.trim()),250);return()=>clearTimeout(t)},[q])
  const m1=d.slice(0,8)+'01',from=view==='day'?d:view==='week'?weekStart(d):weekStart(m1)
  const n=view==='day'?1:view==='week'?7:Math.ceil((Math.round((new Date(addMonth(m1,1))-new Date(from))/864e5))/7)*7
  const [list]=useLoad(qq?'/appointments?q='+encodeURIComponent(qq):`/appointments?start=${from}&end=${addDays(from,n-1)}`)
  const days=Array.from({length:n},(_,i)=>addDays(from,i)),of=x=>(list||[]).filter(a=>a.start.startsWith(x)),shut=x=>clinic.closed_days.includes(dayKey(x))
  const go=k=>setD(view==='month'?addMonth(d,k):addDays(d,k*(view==='day'?1:7)))
  const title=view==='day'?fmt(d):view==='month'?fmt(d,{month:'long',year:'numeric'}):`${fmt(from,{day:'numeric',month:'long'})} – ${fmt(addDays(from,6),{day:'numeric',month:'long'})}`
  return <div className="grid gap-4"><div className="flex flex-wrap items-center justify-between gap-3"><h1>المواعيد</h1><button className="btn" onClick={()=>openAppt({day:d<clinic.today?clinic.today:d})}>موعد جديد</button></div>
    <div className="flex flex-wrap items-center gap-2"><div className="flex gap-1.5">{[['day','يوم'],['week','أسبوع'],['month','شهر']].map(([k,t])=><button key={k} className="chip" aria-pressed={view===k} onClick={()=>setV(k)}>{t}</button>)}</div>
      <input className="!w-auto grow sm:max-w-72" type="search" aria-label="بحث" placeholder="ابحث بالاسم أو الهاتف أو الخدمة" value={q} onChange={e=>setQ(e.target.value)}/></div>
    {!qq&&<div className="flex flex-wrap items-center gap-2"><button className="btn2" onClick={()=>go(-1)}>السابق</button><button className="btn2" onClick={()=>setD(clinic.today)}>اليوم</button><button className="btn2" onClick={()=>go(1)}>التالي</button><h2 className="ms-1">{title}</h2></div>}
    {!list?<p>لحظة...</p>:qq?<div className="box">{list.length?list.map(a=><Row key={a.id} a={a} open={openAppt} date/>):<Empty n="thinking">ما لقيت موعد بهذا البحث.</Empty>}</div>:
    view==='day'?<div className="box">{of(d).length?of(d).map(a=><Row key={a.id} a={a} open={openAppt}/>):<Empty>{shut(d)?'عطلة. العيادة مغلقة.':'ما في مواعيد بهذا اليوم.'}</Empty>}</div>:
    view==='week'?<div className="grid gap-2 lg:grid-cols-7">{days.map(x=><section key={x} className={'rounded-3xl p-3 '+(x===clinic.today?'bg-soft':'bg-card')}>
      <button className="mb-1 flex w-full items-baseline justify-between text-start font-bold" onClick={()=>{setD(x);setV('day')}}><span>{fmt(x,{weekday:'long'})}</span><span className="text-mute">{+x.slice(8)}</span></button>
      <div className="grid gap-1.5">{of(x).map(a=><button key={a.id} onClick={()=>openAppt(a)} className={'rounded-2xl bg-bg px-3 py-2 text-start '+(['cancelled','no_show'].includes(a.status)?'opacity-65':'')}><b>{time(a.start)}</b><span className="block truncate">{a.name}</span><span className="block text-[14px] text-mute">{a.service}</span><Tag s={a.status}/></button>)}
      {!of(x).length&&<p className="text-[15px] text-mute">{shut(x)?'عطلة':'لا مواعيد'}</p>}</div></section>)}</div>:
    <div className="grid grid-cols-7 gap-1">{days.slice(0,7).map(x=><b key={x} className="truncate text-center text-[14px]">{fmt(x,{weekday:'long'}).replace('ال','')}</b>)}{days.map(x=>{const c=of(x).filter(a=>!['cancelled','no_show'].includes(a.status)).length
      return <button key={x} aria-label={`${fmt(x)}، ${c} مواعيد`} onClick={()=>{setD(x);setV('day')}} className={`flex min-h-16 flex-col items-center gap-1 rounded-2xl p-1.5 lg:min-h-24 ${x===clinic.today?'bg-soft':'bg-card'} ${x.slice(0,7)!==d.slice(0,7)?'opacity-45':''}`}><span>{+x.slice(8)}</span>{c?<b className="rounded-full bg-pri px-2.5 text-onpri">{c}</b>:shut(x)&&<span className="text-[13px] text-mute">عطلة</span>}</button>})}</div>}
  </div>
}
