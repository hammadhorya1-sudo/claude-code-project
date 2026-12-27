import {useEffect,useRef,useState} from 'react'
import {api,Confirm,Doc,Empty,Field,fmt,Modal,STATUS,time,useApp,useLoad} from './lib'

const TRY=['شو مواعيد اليوم؟','متى في وقت متاح بكرة؟','اكتب نصيحة قصيرة عن تنظيف الأسنان','ضيف مهمة: متابعة رسائل المرضى']
const when=s=>`${fmt(s)} الساعة ${time(s)}`

function Card({a,set}){
  const {fail,bump}=useApp(),d=a.data,[n,setN]=useState(d.name||''),[p,setP]=useState(d.phone||''),[busy,setB]=useState(false),[err,setE]=useState('')
  const act=k=>{setB(true);setE('');api(`/actions/${a.id}/${k}`,'POST',k==='confirm'?{name:n,phone:p}:undefined).then(c=>{set(c);bump()}).catch(e=>setE(e.message)).finally(()=>setB(false))}
  const make=a.kind==='create'
  return <form className="mt-2 grid gap-3 rounded-[24px] border-2 border-pri bg-bg p-4" onSubmit={e=>{e.preventDefault();act('confirm')}}>
    <div><b>{make?'موعد جديد':`تعديل موعد ${d.name}`}</b><p>{d.service}</p>{make?<p>{when(d.start)}، {d.minutes} دقيقة</p>:<>{d.new.start?<p>من {when(d.old)}<br/>إلى {when(d.new.start)}</p>:<p>{when(d.old)}</p>}{d.new.status&&<p>الحالة الجديدة: <b>{STATUS[d.new.status]}</b></p>}</>}</div>
    {a.state==='pending'?<>{make&&<div className="grid gap-2 sm:grid-cols-2"><Field label="اسم المريض"><input required maxLength="200" value={n} onChange={e=>setN(e.target.value)}/></Field><Field label="رقم الهاتف"><input required type="tel" dir="ltr" className="text-right" value={p} onChange={e=>setP(e.target.value)}/></Field></div>}
      {err&&<p role="alert" className="font-bold text-bad">{err}</p>}
      <div className="flex gap-2"><button className="btn grow" disabled={busy}>{make?'ثبّت الموعد':'أكّد التعديل'}</button><button type="button" className="btn2" disabled={busy} onClick={()=>act('dismiss')}>لا</button></div></>:
      <p className="font-bold text-pri">{a.state==='done'?(make?`تم الحجز باسم ${d.name}`:'تم التعديل'):'تم إلغاء الاقتراح'}</p>}</form>
}

export function Chat({first,clear,go}){
  const {fail,bump}=useApp(),[s]=useLoad('/ai'),[c,setC]=useState(null),[t,setT]=useState(''),[wait,setW]=useState(''),[err,setE]=useState(''),[old,setOld]=useState(false),live=useRef(0)
  const send=async x=>{x=x.trim();if(!x||wait)return;const n=++live.current;setW(x);setT('');setE('')
    try{const r=await api('/chat','POST',{text:x,chat:c?.id});if(n===live.current){setC(r);bump()}}catch(e){if(n===live.current){setE(e.message);setT(x)}}finally{if(n===live.current)setW('')}}
  const ran=useRef(false)
  useEffect(()=>{if(first&&!ran.current){ran.current=true;clear();send(first)}},[])
  useEffect(()=>()=>{live.current++},[])
  useEffect(()=>{if(c||wait||err)scrollTo(0,document.documentElement.scrollHeight)},[c,wait,err])
  const swap=x=>{live.current++;setW('');setE('');setC(x);setOld(false)}
  const m=c?.messages||[],lastId=m.at(-1)?.id
  return <div className="mx-auto flex min-h-[calc(100dvh-150px)] max-w-3xl flex-col gap-4">
    <div className="flex flex-wrap items-center gap-2"><h1 className="me-auto">المحادثة</h1><button className="btn2" onClick={()=>go('kb')}>قاعدة المعرفة</button><button className="btn2" onClick={()=>setOld(true)}>السابقة</button>{(c||wait)&&<button className="btn2" onClick={()=>swap(null)}>محادثة جديدة</button>}</div>
    {!m.length&&!wait&&<div className="my-auto grid justify-items-center rounded-[28px] bg-soft px-5 pt-6 text-center"><h2 className="!text-[26px]">تفضل دكتور، بسمعك</h2><p>بجاوب من معلومات العيادة، وبرتب المواعيد والمهام، وبكتب معك.</p>
      {s&&!s.ready?<div className="mt-3"><p className="font-bold">لتفعيل المحادثة ضيف مفتاح Gemini.</p><button className="btn mt-2" onClick={()=>go('settings')}>افتح الإعدادات</button></div>:<div className="mt-4 flex flex-wrap justify-center gap-2">{TRY.map(x=><button key={x} className="chip" onClick={()=>send(x)}>{x}</button>)}</div>}
      <Doc n="ready" className="breathe h-60 pt-4"/></div>}
    <div className="grid gap-4" aria-live="polite">{m.map(x=>x.role==='user'?<p key={x.id} className="max-w-[85%] justify-self-start rounded-[24px] bg-pri px-5 py-3 break-words whitespace-pre-wrap text-onpri">{x.text}</p>:
      <div key={x.id} className="flex max-w-full items-end gap-2 justify-self-end sm:max-w-[92%]"><div className="min-w-0"><div className="rounded-[24px] bg-card px-5 py-3 break-words whitespace-pre-wrap">{x.text}{x.sources.length>0&&<p className="mt-2 text-[15px] text-mute">المصدر: {x.sources.join('، ')}</p>}</div>{x.actions.map(a=><Card key={a.id+a.state} a={a} set={setC}/>)}</div><Doc n={x.face||'ready'} className={x.id===lastId?'h-28 sm:h-36':'h-16'}/></div>)}
      {wait&&<><p className="max-w-[85%] justify-self-start rounded-[24px] bg-pri px-5 py-3 break-words whitespace-pre-wrap text-onpri">{wait}</p><div className="flex items-end gap-2 justify-self-end"><p className="rounded-[24px] bg-card px-5 py-3">بفكر...</p><Doc n="thinking" className="breathe h-28 sm:h-36"/></div></>}
      {err&&<div role="alert" className="flex items-end gap-2 justify-self-end"><p className="rounded-[24px] bg-card px-5 py-3 font-bold">{err}</p><Doc n="worried" className="h-28"/></div>}</div>
    <form className="sticky bottom-24 mt-auto flex items-end gap-2 rounded-[28px] border border-line bg-bg p-2 shadow-lg" onSubmit={e=>{e.preventDefault();send(t)}}><textarea rows={Math.min(6,Math.max(1,t.split('\n').length))} aria-label="رسالتك" placeholder="اكتب رسالتك" maxLength="6000" className="!border-0 resize-none" value={t} onChange={e=>setT(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();send(t)}}}/><button className="btn" disabled={!t.trim()||!!wait}>إرسال</button></form>
    {old&&<Old close={()=>setOld(false)} open={id=>api('/chats/'+id).then(swap).catch(fail)} gone={id=>c?.id===id&&swap(null)}/>}</div>
}
function Old({close,open,gone}){
  const {fail,bump}=useApp(),[l]=useLoad('/chats')
  return <Modal title="المحادثات السابقة" close={close}>{!l?'لحظة...':l.length?l.map(x=><div key={x.id} className="flex items-center gap-2 border-t border-line first:border-0"><button className="min-w-0 grow py-3 text-start" onClick={()=>open(x.id)}><b className="block truncate">{x.title}</b><span className="text-[15px] text-mute">{when(x.updated)}</span></button><button className="min-h-11 px-3 text-mute" aria-label={'حذف '+x.title} onClick={()=>api('/chats/'+x.id,'DELETE').then(()=>{gone(x.id);bump()}).catch(fail)}>حذف</button></div>):<Empty>ما في محادثات سابقة.</Empty>}</Modal>
}

export function Knowledge({go}){
  const {done,fail}=useApp(),[k,setK]=useLoad('/kb'),[url,setU]=useState(''),[ed,setEd]=useState(null),[del,setDel]=useState(null),[busy,setB]=useState(''),f=useRef()
  const pending=k?.ai&&k.docs.some(d=>d.ready<d.parts)
  useEffect(()=>{if(!pending)return;let n=0;const t=setInterval(()=>{if(++n>20)clearInterval(t);api('/kb').then(setK).catch(()=>{})},3000);return()=>clearInterval(t)},[pending])
  if(!k)return null
  const files=async l=>{let ok=0;for(const x of l){setB(x.name);try{await api('/kb/file?name='+encodeURIComponent(x.name),'POST',x);ok++}catch(e){fail(new Error(`${x.name}: ${e.message}`));break}}setB('');f.current.value='';if(ok===l.length)done(ok>1?`تمت إضافة ${ok} ملفات`:'تمت إضافة الملف');else api('/kb').then(setK).catch(()=>{})}
  return <div className="grid gap-4"><div className="flex flex-wrap items-center gap-2"><h1 className="me-auto">قاعدة المعرفة</h1><button className="btn2" onClick={()=>go('chat')}>رجوع للمحادثة</button></div>
    <div className="grid items-start gap-4 lg:grid-cols-[1fr_1.4fr]"><section className="box grid gap-3"><div className="flex items-end gap-3"><Doc n="explaining" className="h-32"/><p className="self-center">اللي بتضيفه هون برجعله المساعد قبل ما يجاوب.</p></div>
      <input ref={f} type="file" multiple hidden id="up" aria-label="ملفات" accept=".pdf,.docx,.xlsx,.txt,.md,.csv,.png,.jpg,.jpeg,.webp" onChange={e=>e.target.files.length&&files([...e.target.files])}/><button className="btn" disabled={!!busy} onClick={()=>f.current.click()}>{busy?<bdi>بقرأ {busy}...</bdi>:'ارفع ملفات'}</button><p className="text-[15px] text-mute">PDF أو Word أو Excel أو نص أو صورة، حتى 15 ميجابايت. الصور والملفات الممسوحة بتنقرأ عبر Gemini.</p>
      <button className="btn2" onClick={()=>setEd({name:'',text:''})}>اكتب معلومة أو سؤال متكرر</button>
      <form className="flex gap-2" onSubmit={e=>{e.preventDefault();setB('الرابط');api('/kb/link','POST',{url}).then(()=>{setU('');done('تمت إضافة الصفحة')}).catch(fail).finally(()=>setB(''))}}><input required type="url" dir="ltr" aria-label="رابط صفحة" placeholder="https://" value={url} onChange={e=>setU(e.target.value)}/><button className="btn2" disabled={!!busy}>أضف</button></form>
      <p className="font-medium">لا ترفع ملفات أو صور المرضى هون.</p></section>
    <section className="box">{k.docs.length?k.docs.map(d=><div key={d.id} className="flex items-center gap-2 border-t border-line first:border-0"><button className="min-w-0 grow py-3 text-start" onClick={()=>api('/kb/'+d.id).then(setEd).catch(fail)}><b className="block truncate"><bdi>{d.name}</bdi></b><span className="text-[15px] text-mute">{fmt(d.created)}، {d.ready===d.parts?'جاهز':k.ai?'بنجهّز البحث بالمعنى':'البحث بالكلمات فقط لحد ما تضيف المفتاح'}</span></button><button className="min-h-11 px-3 text-mute" aria-label={'حذف '+d.name} onClick={()=>setDel(d)}>حذف</button></div>):<Empty>لسا ما في معلومات. الأسعار وساعات الدوام والعنوان معروفة من الإعدادات.</Empty>}</section></div>
    {ed&&<Modal title={ed.id?'تعديل المعلومة':'معلومة جديدة'} close={()=>setEd(null)}><form className="grid gap-3" onSubmit={e=>{e.preventDefault();api('/kb'+(ed.id?'/'+ed.id:''),ed.id?'PUT':'POST',{name:ed.name,text:ed.text}).then(()=>{setEd(null);done('تم حفظ المعلومة')}).catch(fail)}}>{ed.image&&<img src={`/api/kb/${ed.id}/image`} alt="" className="mx-auto max-h-48 rounded-2xl"/>}<Field label="العنوان أو السؤال"><input required maxLength="200" value={ed.name} onChange={e=>setEd({...ed,name:e.target.value})}/></Field><Field label="النص أو الجواب"><textarea required minLength="3" rows="9" value={ed.text} onChange={e=>setEd({...ed,text:e.target.value})}/></Field><button className="btn">حفظ</button></form></Modal>}
    {del&&<Confirm close={()=>setDel(null)} yes="احذف" text={`حذف «${del.name}» من قاعدة المعرفة؟`} run={()=>api('/kb/'+del.id,'DELETE').then(()=>{setDel(null);done('تم الحذف')}).catch(fail)}/>}</div>
}
