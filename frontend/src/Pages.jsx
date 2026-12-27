import {useEffect,useState} from 'react'
import {addDays,api,Confirm,Doc,Empty,Field,fmt,Modal,time,useApp,useLoad} from './lib'
import {Row} from './Appointments'

export function Home({go,ask}){
  const [t,setT]=useState('')
  const {openAppt,clinic}=useApp(),[d]=useLoad('/dashboard')
  if(!d)return null
  const next=d.upcoming[0],Stat=({n,t,to})=><button className="box text-start" onClick={()=>go(to)}><b className="block text-[40px] leading-none text-pri">{n}</b>{t}</button>
  const face=d.closed?'calm':next&&d.upcoming.some(a=>a.status==='new')?'encouraging':d.today?'ready':'welcoming'
  const line=d.closed?'اليوم عطلة. ارتاح دكتور.':d.today?`عندك ${d.today===1?'موعد واحد':d.today===2?'موعدين':d.today+(d.today<11?' مواعيد':' موعدًا')} اليوم.`:'ما في مواعيد محجوزة اليوم.'
  return <div className="grid gap-4 lg:min-h-[calc(100dvh-150px)] lg:grid-cols-[1fr_1.3fr_1fr]">
    <section className="order-2 grid content-center gap-3 lg:order-none"><div className="grid grid-cols-2 gap-3 lg:grid-cols-1"><Stat n={d.today} t="مواعيد اليوم" to="appts"/><Stat n={d.week} t="مواعيد هذا الأسبوع" to="appts"/><Stat n={d.tasks} t="مهام غير منجزة" to="tasks"/><Stat n={d.cancelled} t="ملغاة هذا الأسبوع" to="appts"/></div></section>
    <section className="flex flex-col items-center rounded-[28px] bg-soft px-5 pt-7 text-center"><h1 className="!text-[32px]">أهلًا دكتور، شو نعمل اليوم؟</h1><p className="mt-1">{line}</p>
      <form className="mt-4 flex w-full max-w-md gap-2" onSubmit={e=>{e.preventDefault();ask(t.trim())}}><input aria-label="اسأل المساعد" placeholder="اسأل أو اطلب أي إشي" maxLength="6000" value={t} onChange={e=>setT(e.target.value)}/><button className="btn shrink-0 whitespace-nowrap">احكي معي</button></form>
      <div className="mt-3 flex flex-wrap justify-center gap-2"><button className="chip" onClick={()=>openAppt({})}>أضف موعدًا</button><button className="chip" onClick={()=>go('tasks')}>أضف مهمة</button></div>
      <Doc n={face} alt="شخصية الدكتور زيدان" className="breathe mt-auto h-60 pt-4 lg:h-[min(380px,44dvh)]"/></section>
    <section className="grid content-center gap-3"><div className="box"><h2 className="mb-1">المواعيد القادمة</h2>{d.upcoming.length?d.upcoming.map(a=><Row key={a.id} a={a} open={openAppt} date={!a.start.startsWith(clinic.today)}/>):<p className="text-mute">ما في مواعيد قادمة.</p>}</div>
      {!d.closed&&<div className="box"><h2 className="mb-2">متاح اليوم</h2><div className="flex flex-wrap gap-2">{d.free.length?d.free.map(t=><button key={t} className="chip" onClick={()=>openAppt({day:clinic.today,at:t})}>{time(t)}</button>):<p className="text-mute">ما في أوقات متاحة.</p>}</div></div>}</section></div>
}

export function Patients(){
  const [q,setQ]=useState(''),[qq,setQQ]=useState(''),[id,setId]=useState(null)
  useEffect(()=>{const t=setTimeout(()=>setQQ(q),250);return()=>clearTimeout(t)},[q])
  const [list]=useLoad('/patients?q='+encodeURIComponent(qq))
  return <div className="grid gap-4"><h1>المرضى</h1><input type="search" aria-label="بحث" placeholder="ابحث بالاسم أو رقم الهاتف" value={q} onChange={e=>setQ(e.target.value)}/>
    <div className="box">{!list?'لحظة...':list.length?list.map(p=><button key={p.id} onClick={()=>setId(p.id)} className="flex w-full flex-wrap items-center justify-between gap-x-4 border-t border-line py-3 text-start first:border-0"><span><b className="block">{p.name}</b><bdi className="text-mute">{p.phone}</bdi></span><span className="text-[15px]">{p.next?`القادم: ${fmt(p.next,{weekday:'long',day:'numeric',month:'numeric'})} ${time(p.next)}`:'ما في موعد قادم'}</span></button>):<Empty n={qq?'thinking':'calm'}>{qq?'ما لقيت مريض بهذا البحث.':'المريض بينضاف تلقائيًا مع أول موعد.'}</Empty>}</div>
    {id&&<Patient key={id} id={id} close={()=>setId(null)}/>}</div>
}
function Patient({id,close}){
  const {done,fail,openAppt,bump}=useApp(),[p,setP]=useLoad('/patients/'+id),[f,setF]=useState(null),[log,setL]=useState(''),[del,setDel]=useState(false)
  useEffect(()=>{p&&setF(o=>o||{name:p.name,phone:p.phone,notes:p.notes})},[p])
  if(!p||!f)return null
  if(del)return <Confirm close={()=>setDel(false)} yes="احذف نهائيًا" text={`حذف ${p.name} مع كل مواعيده (${p.appointments.length}) وسجل تواصله؟ النسخ الاحتياطية القديمة بتضل فيها بياناته.`} run={()=>api('/patients/'+id,'DELETE').then(()=>{done('تم حذف المريض');close()}).catch(fail)}/>
  return <Modal title={p.name} close={close}><form className="grid gap-3" onSubmit={e=>{e.preventDefault();api('/patients/'+id,'PATCH',f).then(()=>done('تم الحفظ')).catch(fail)}}>
    <div className="grid grid-cols-2 gap-3"><Field label="الاسم"><input required value={f.name} onChange={e=>setF({...f,name:e.target.value})}/></Field><Field label="الهاتف"><input required type="tel" dir="ltr" className="text-right" value={f.phone} onChange={e=>setF({...f,phone:e.target.value})}/></Field></div>
    <Field label="ملاحظات إدارية"><textarea rows="2" value={f.notes} onChange={e=>setF({...f,notes:e.target.value})}/></Field>
    <div className="flex flex-wrap gap-2"><button className="btn">حفظ</button><button type="button" className="btn2" onClick={()=>{close();openAppt({name:p.name,phone:p.phone})}}>موعد جديد</button><button type="button" className="btn2 ms-auto !text-bad" onClick={()=>setDel(true)}>حذف</button></div></form>
    <h2 className="mt-5">المواعيد</h2>{p.appointments.length?p.appointments.map(a=><Row key={a.id} a={a} date open={a=>{close();openAppt(a)}}/>):<p className="text-mute">ما في مواعيد.</p>}
    <h2 className="mt-5 mb-2">سجل التواصل</h2><form className="flex gap-2" onSubmit={e=>{e.preventDefault();api(`/patients/${id}/log`,'POST',{text:log}).then(d=>{setP(d);setL('');bump()}).catch(fail)}}><input required maxLength="200" aria-label="إضافة تواصل" placeholder="مثلًا: اتصلنا لتأكيد الموعد" value={log} onChange={e=>setL(e.target.value)}/><button className="btn2">أضف</button></form>
    {p.log.map(l=><p key={l.id} className="border-b border-line py-2">{l.text}<span className="block text-[14px] text-mute">{fmt(l.at)} {time(l.at)}</span></p>)}</Modal>
}

export function Tasks(){
  const {clinic,fail,bump}=useApp(),[t,setT]=useLoad('/tasks'),[n,setN]=useLoad('/notes'),[title,setTi]=useState(''),[due,setDue]=useState(''),[body,setB]=useState(''),[ed,setEd]=useState(null)
  if(!t||!n)return null
  const add=e=>{e.preventDefault();api('/tasks','POST',{title,due:due||null}).then(d=>{setT(d);setTi('');setDue('')}).catch(fail)}
  const saveNote=e=>{e.preventDefault();(ed?api('/notes/'+ed,'PUT',{body}):api('/notes','POST',{body})).then(d=>{setN(d);setB('');setEd(null)}).catch(fail)}
  const allDone=t.length>0&&t.every(x=>x.done)
  return <div className="grid items-start gap-4 lg:grid-cols-2"><section className="grid gap-3"><h1>المهام</h1>
    <form onSubmit={add} className="flex flex-wrap gap-2"><input className="!w-auto grow" required maxLength="200" aria-label="مهمة جديدة" placeholder="مثلًا: الرد على رسائل المرضى" value={title} onChange={e=>setTi(e.target.value)}/><input className="!w-auto" type="date" aria-label="تاريخ الإنجاز" value={due} onChange={e=>setDue(e.target.value)}/><button className="btn">أضف</button></form>
    <div className="box">{allDone&&<div className="flex items-end gap-3"><Doc n="excited" className="h-28"/><p className="self-center font-bold">خلصت كل المهام. يعطيك العافية دكتور!</p></div>}{!t.length&&<Empty>ما في مهام. ضيف أول مهمة.</Empty>}
      {t.map(x=><div key={x.id} className="flex items-center gap-3 border-t border-line py-1.5 first:border-0"><label className="flex min-h-11 grow items-center gap-3"><input type="checkbox" className="!min-h-0 !w-6 shrink-0 accent-pri h-6" checked={!!x.done} onChange={()=>api('/tasks/'+x.id,'PATCH',{done:!x.done}).then(setT).catch(fail)}/><span className={'!mb-0 '+(x.done?'text-mute line-through':'')}>{x.title}{x.due&&<span className={'block text-[14px] '+(!x.done&&x.due<clinic.today?'font-bold text-bad':'text-mute')}>{!x.done&&x.due<clinic.today?'متأخرة: ':''}{x.due===clinic.today?'اليوم':fmt(x.due)}</span>}</span></label><button className="min-h-11 px-2 text-mute" aria-label={'حذف '+x.title} onClick={()=>api('/tasks/'+x.id,'DELETE').then(bump).catch(fail)}>حذف</button></div>)}</div></section>
  <section className="grid gap-3"><h1>الملاحظات</h1><form onSubmit={saveNote} className="grid gap-2"><textarea required rows="3" maxLength="4000" aria-label="ملاحظة" placeholder="اكتب ملاحظة" value={body} onChange={e=>setB(e.target.value)}/><div className="flex gap-2"><button className="btn">{ed?'حفظ التعديل':'حفظ الملاحظة'}</button>{ed&&<button type="button" className="btn2" onClick={()=>{setEd(null);setB('')}}>إلغاء</button>}</div></form>
    {n.map(x=><article key={x.id} className="box"><p className="break-words whitespace-pre-wrap">{x.body}</p><div className="mt-1 flex items-center justify-between text-[15px] text-mute"><span>{fmt(x.updated)}</span><span><button className="min-h-11 px-3" onClick={()=>{setEd(x.id);setB(x.body)}}>تعديل</button><button className="min-h-11 px-3" onClick={()=>api('/notes/'+x.id,'DELETE').then(bump).catch(fail)}>حذف</button></span></div></article>)}</section></div>
}

const DAYS=[['saturday','السبت'],['sunday','الأحد'],['monday','الاثنين'],['tuesday','الثلاثاء'],['wednesday','الأربعاء'],['thursday','الخميس'],['friday','الجمعة']]
export function Settings({dark,setDark,lock,go}){
  const {clinic,setClinic,done,fail}=useApp(),[f,setF]=useState(clinic),[pin,setPin]=useState({old:'',pin:''}),[s,setS]=useState({name:'',price:'',unit:''}),[del,setDel]=useState(null)
  const up=(k,v)=>setF({...f,[k]:v}),T=(k,l,p={})=><Field label={l}><input value={f[k]} onChange={e=>up(k,p.type==='number'?+e.target.value:e.target.value)} {...p}/></Field>
  const refresh=m=>api('/clinic').then(c=>{setClinic(c);done(m)}).catch(fail)
  return <div className="grid items-start gap-4 lg:grid-cols-2"><h1 className="lg:col-span-2">الإعدادات</h1>
    <form className="box grid gap-3" onSubmit={e=>{e.preventDefault();api('/clinic','PUT',f).then(c=>{setClinic(c);setF(c);done('تم حفظ معلومات العيادة')}).catch(fail)}}><h2>معلومات العيادة</h2>
      {T('name','الاسم',{required:true})}{T('address','العنوان',{required:true})}<div className="grid gap-3 sm:grid-cols-2">{T('phone','الهاتف',{required:true,dir:'ltr',className:'text-right'})}{T('instagram','إنستغرام',{dir:'ltr'})}
      <Field label="بداية الدوام"><input type="time" required value={f.hours.open} onChange={e=>up('hours',{...f.hours,open:e.target.value})}/></Field><Field label="نهاية الدوام"><input type="time" required value={f.hours.close} onChange={e=>up('hours',{...f.hours,close:e.target.value})}/></Field>
      {T('default_minutes','مدة الموعد (دقيقة)',{type:'number',min:10,max:240})}{T('chairs','عدد الكراسي',{type:'number',min:1,max:20})}{T('remind_minutes','التنبيه قبل الموعد (دقيقة)',{type:'number',min:0,max:1440})}</div>
      <div><p className="mb-1 font-medium">أيام العطلة</p><div className="flex flex-wrap gap-2">{DAYS.map(([k,t])=>{const on=f.closed_days.includes(k);return <button type="button" key={k} className="chip" aria-pressed={on} onClick={()=>up('closed_days',on?f.closed_days.filter(x=>x!==k):[...f.closed_days,k])}>{t}</button>})}</div></div><button className="btn">حفظ</button></form>
    <div className="grid gap-4"><AiBox go={go}/><section className="box"><h2 className="mb-2">الخدمات والأسعار (شيكل)</h2>{clinic.services.map(x=><Service key={x.id+x.name+x.price+x.unit} x={x} save={v=>api('/services/'+x.id,'PUT',v).then(()=>refresh('تم حفظ الخدمة')).catch(fail)} del={()=>setDel(x)}/>)}
      <form className="mt-3 grid grid-cols-[1fr_96px] gap-2" onSubmit={e=>{e.preventDefault();api('/services','POST',{...s,price:+s.price}).then(()=>{setS({name:'',price:'',unit:''});refresh('تمت إضافة الخدمة')}).catch(fail)}}><input required aria-label="اسم الخدمة الجديدة" placeholder="خدمة جديدة" value={s.name} onChange={e=>setS({...s,name:e.target.value})}/><input required type="number" min="1" step="any" aria-label="السعر" placeholder="السعر" value={s.price} onChange={e=>setS({...s,price:e.target.value})}/><button className="btn2 col-span-2">أضف الخدمة</button></form></section>
      <section className="box grid gap-3"><h2>المظهر والحماية</h2><div className="flex flex-wrap gap-2"><button className="chip" aria-pressed={!dark} onClick={()=>setDark(false)}>فاتح</button><button className="chip" aria-pressed={dark} onClick={()=>setDark(true)}>داكن</button><button className="btn2 ms-auto" onClick={lock}>قفل التطبيق</button></div>
      {'Notification' in window&&Notification.permission==='default'&&<button className="btn2" onClick={()=>Notification.requestPermission().then(r=>done(r==='granted'?'تم تفعيل إشعارات المتصفح':'الإشعارات غير مفعّلة'))}>تفعيل إشعارات المواعيد</button>}
      <form className="grid gap-2 sm:grid-cols-2" onSubmit={e=>{e.preventDefault();api('/pin','POST',pin).then(()=>{setPin({old:'',pin:''});done('تم تغيير الرمز')}).catch(fail)}}><Field label="الرمز الحالي"><input required type="password" inputMode="numeric" autoComplete="current-password" value={pin.old} onChange={e=>setPin({...pin,old:e.target.value})}/></Field><Field label="الرمز الجديد"><input required type="password" inputMode="numeric" autoComplete="new-password" value={pin.pin} onChange={e=>setPin({...pin,pin:e.target.value})}/></Field><button className="btn2 sm:col-span-2">تغيير الرمز</button></form>
      <button className="btn2" onClick={()=>api('/backup','POST').then(d=>done('تم حفظ نسخة احتياطية: '+d.file)).catch(fail)}>نسخة احتياطية الآن</button><p className="text-[15px] text-mute">بنحفظ نسخة تلقائيًا كل يوم عند تشغيل التطبيق، في مجلد backups.</p></section></div>
    {del&&<Confirm close={()=>setDel(null)} yes="احذف الخدمة" text={`حذف «${del.name}» من القائمة؟ المواعيد السابقة ما بتتأثر.`} run={()=>api('/services/'+del.id,'DELETE').then(()=>{setDel(null);refresh('تم حذف الخدمة')}).catch(fail)}/>}</div>
}
function AiBox({go}){
  const {done,fail}=useApp(),[s,setS]=useLoad('/ai'),[key,setKey]=useState(''),[list,setList]=useState(null),[busy,setB]=useState(false)
  useEffect(()=>{if(s?.ready)api('/ai/models').then(setList).catch(()=>{})},[s?.ready])
  if(!s)return null
  const save=(b,m)=>{setB(true);api('/ai','PUT',b).then(d=>{setS(d);setKey('');done(m)}).catch(fail).finally(()=>setB(false))}
  return <section className="box grid gap-3"><h2>الذكاء الاصطناعي</h2><p>{s.ready?'مفتاح Gemini محفوظ والمحادثة مفعّلة.':'المحادثة بحاجة لمفتاح Gemini من aistudio.google.com/apikey.'}</p>
    <form className="flex gap-2" onSubmit={e=>{e.preventDefault();save({key:key.trim()},'المفتاح شغال وتم حفظه')}}><input required type="password" autoComplete="off" dir="ltr" aria-label="مفتاح Gemini" placeholder={s.ready?'مفتاح جديد':'المفتاح'} value={key} onChange={e=>setKey(e.target.value)}/><button className="btn" disabled={busy}>{busy?'لحظة...':'حفظ'}</button></form>
    {s.ready&&<><Field label="النموذج"><select dir="ltr" disabled={busy||!list} value={s.model} onChange={e=>save({model:e.target.value},'تم تغيير النموذج')}>{[...new Set([s.model,...(list||[])])].map(m=><option key={m}>{m}</option>)}</select></Field><button className="btn2 !text-bad" onClick={()=>save({key:''},'تم حذف المفتاح')}>حذف المفتاح</button></>}
    <p className="text-[15px] text-mute">المفتاح بينحفظ على هذا الجهاز فقط. بنحجب أسماء المرضى المسجلين وأرقام الهواتف قبل الإرسال لـ Google، بس الاسم الجديد اللي بتكتبه بنص عادي ممكن ما ينكشف. الأفضل حساب مدفوع.</p>
    <button className="btn2" onClick={()=>go('kb')}>قاعدة المعرفة</button></section>
}
function Service({x,save,del}){
  const [v,setV]=useState({name:x.name,price:x.price,unit:x.unit}),dirty=v.name!==x.name||+v.price!==x.price||v.unit!==x.unit
  return <form className="grid grid-cols-[1fr_84px_auto] items-center gap-2 py-1" onSubmit={e=>{e.preventDefault();save({...v,price:+v.price})}}><input required aria-label="الخدمة" value={v.name} onChange={e=>setV({...v,name:e.target.value})}/><input required type="number" min="1" step="any" aria-label={'سعر '+x.name} value={v.price} onChange={e=>setV({...v,price:e.target.value})}/>{dirty?<button className="btn !px-3">حفظ</button>:<button type="button" className="min-h-11 px-2 text-mute" onClick={del} aria-label={'حذف '+x.name}>حذف</button>}{x.unit&&<span className="col-span-3 -mt-1 text-[14px] text-mute">{x.unit}</span>}</form>
}
