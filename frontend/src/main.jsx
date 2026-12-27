import {useCallback,useEffect,useRef,useState} from 'react'
import {createRoot} from 'react-dom/client'
import '@fontsource/tajawal/400.css';import '@fontsource/tajawal/500.css';import '@fontsource/tajawal/700.css'
import './index.css'
import {api,Ctx,Doc,time} from './lib'
import Appointments,{ApptForm} from './Appointments'
import {Chat,Knowledge} from './Chat'
import {Home,Patients,Settings,Tasks} from './Pages'

const I={chat:'M4 5h16v11H10l-5 4v-4H4z',home:'M3 11 12 4l9 7v9h-6v-6H9v6H3z',appts:'M4 6h16v14H4zM4 10h16M8 3v4M16 3v4',patients:'M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21c0-4 3-7 7-7s7 3 7 7M16 4a4 4 0 0 1 0 7M18 14c3 1 4 4 4 7',tasks:'m4 6 2 2 3-4M4 16l2 2 3-4M12 7h8M12 17h8',settings:'M4 7h10M18 7h2M4 17h2M10 17h10M16 5v4M8 15v4'}
const NAV=[['home','الرئيسية'],['chat','المحادثة'],['appts','المواعيد'],['patients','المرضى'],['tasks','المهام'],['settings','الإعدادات']]

function Pin({first,ok}){
  const [p,setP]=useState(''),[p2,set2]=useState(''),[err,setE]=useState(''),[busy,setB]=useState(false)
  const go=async e=>{e.preventDefault();if(first&&p!==p2)return setE('الرمزان غير متطابقين.');setB(true);try{await api(first?'/setup':'/login','POST',{pin:p});ok()}catch(e){setE(e.message);setP('');set2('');setB(false)}}
  return <main className="grid min-h-full place-items-center p-4"><form onSubmit={go} className="w-full max-w-md overflow-hidden rounded-[28px] bg-soft text-center"><div className="px-6 pt-7"><h1>{first?'أهلًا دكتور زيدان':'أهلًا من جديد'}</h1><p>{first?'اختر رمزًا من 4 إلى 8 أرقام لحماية بيانات المرضى.':'أدخل رمز الدخول.'}</p>
    <div className="mx-auto mt-4 grid max-w-64 gap-3"><input autoFocus required type="password" inputMode="numeric" autoComplete={first?'new-password':'current-password'} aria-label="الرمز" placeholder="الرمز" className="text-center" value={p} onChange={e=>{setP(e.target.value);setE('')}}/>{first&&<input required type="password" inputMode="numeric" autoComplete="new-password" aria-label="أعد كتابة الرمز" placeholder="أعد كتابة الرمز" className="text-center" value={p2} onChange={e=>set2(e.target.value)}/>}<button className="btn" disabled={busy}>{first?'ابدأ':'دخول'}</button></div><p role="alert" className="mt-2 min-h-7 font-bold text-bad">{err}</p></div>
    <Doc n={err?'worried':'welcoming'} className="mx-auto h-60"/></form></main>
}

function App(){
  const [st,setSt]=useState(null),[clinic,setClinic]=useState(null),[page,setPage]=useState('home'),[ask,setAsk]=useState(''),[rev,setRev]=useState(0),[toast,setToast]=useState(null),[form,setForm]=useState(null),[rem,setRem]=useState([]),[hid,setHid]=useState(()=>new Set())
  const [dark,setD]=useState(()=>{try{const v=localStorage.dark;return v?v==='1':matchMedia('(prefers-color-scheme:dark)').matches}catch{return false}})
  const told=useRef(new Set()),timer=useRef()
  const say=(n,t)=>{clearTimeout(timer.current);setToast({n,t});timer.current=setTimeout(()=>setToast(null),4500)}
  const fail=useCallback(e=>say('worried',e.message),[]),bump=useCallback(()=>setRev(r=>r+1),[]),done=useCallback(t=>{say('happy',t);setRev(r=>r+1)},[])
  const load=()=>api('/state').then(async s=>{if(s.authed)setClinic(await api('/clinic'));setSt(s)}).catch(e=>setSt({error:e.message}))
  useEffect(()=>{load();const f=()=>{setSt({configured:true,authed:false});setForm(null)};addEventListener('locked',f);return()=>removeEventListener('locked',f)},[])
  useEffect(()=>{document.documentElement.classList.toggle('dark',dark);try{localStorage.dark=dark?'1':'0'}catch{}},[dark])
  const authed=st?.authed
  useEffect(()=>{if(!authed)return
    const check=()=>api('/dashboard').then(d=>{setRem(d.remind);const day=d.now.slice(0,10);setClinic(c=>{if(c.today!==day){setRev(r=>r+1);return{...c,today:day}}return c})
      d.remind.forEach(a=>{const k=a.id+a.start;if(!told.current.has(k)){told.current.add(k);if('Notification' in window&&Notification.permission==='granted')new Notification('موعد قريب',{body:`${a.name}، الساعة ${time(a.start)}`,icon:'/icon-192.png'})}})}).catch(()=>{})
    check();const t=setInterval(check,60000);return()=>clearInterval(t)},[authed,rev])
  if(!st)return null
  if(st.error)return <main className="grid h-full place-content-center justify-items-center gap-3 p-4 text-center"><Doc n="worried" className="h-52"/><p>{st.error}</p><button className="btn" onClick={load}>إعادة المحاولة</button></main>
  if(!authed)return <Pin first={!st.configured} ok={load}/>
  const lock=()=>api('/logout','POST').then(()=>setSt({configured:true,authed:false})).catch(fail),show=rem.filter(a=>!hid.has(a.id+a.start))
  return <Ctx.Provider value={{clinic,setClinic,rev,bump,done,fail,openAppt:setForm}}>
    <main className="mx-auto max-w-[1320px] px-4 pt-5 pb-32">{show.map(a=><div key={a.id} role="status" className="mb-3 flex items-center gap-3 rounded-[28px] bg-chrome px-5 pt-2 text-onchrome"><Doc n="encouraging" className="h-20"/><p className="grow font-bold">موعد قريب: {a.name}، الساعة {time(a.start)}، {a.service}</p><button className="mb-2 min-h-11 rounded-2xl px-3" onClick={()=>setHid(h=>new Set(h).add(a.id+a.start))}>تمام</button></div>)}
      {page==='home'?<Home go={setPage} ask={t=>{setAsk(t);setPage('chat')}}/>:page==='chat'?<Chat first={ask} clear={()=>setAsk('')} go={setPage}/>:page==='kb'?<Knowledge go={setPage}/>:page==='appts'?<Appointments/>:page==='patients'?<Patients/>:page==='tasks'?<Tasks/>:<Settings dark={dark} setDark={setD} lock={lock} go={setPage}/>}</main>
    <nav aria-label="الأقسام" className="fixed inset-x-3 bottom-3 z-10 mx-auto flex max-w-3xl gap-0.5 sm:gap-1 rounded-[30px] bg-chrome p-1.5 text-onchrome shadow-lg">{NAV.map(([k,t])=><button key={k} aria-current={page===k||page==='kb'&&k==='settings'?'page':undefined} onClick={()=>{setPage(k);scrollTo(0,0)}} className="flex min-h-13 flex-1 flex-col items-center justify-center rounded-3xl text-[13px] font-medium aria-[current=page]:bg-onchrome aria-[current=page]:font-bold aria-[current=page]:text-chrome sm:flex-row sm:gap-2 sm:text-base"><svg viewBox="0 0 24 24" className="size-5.5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" strokeLinecap="round" aria-hidden="true"><path d={I[k]}/></svg>{t}</button>)}</nav>
    {form&&<ApptForm key={form.id||'new'} init={form} close={()=>setForm(null)}/>}
    <div role="status" popover="manual" ref={e=>{if(e){try{toast?(e.hidePopover(),e.showPopover()):e.hidePopover()}catch{}}}} className="fixed inset-x-3 top-3 bottom-auto mx-auto w-fit max-w-lg rounded-[28px] border border-line bg-bg px-5 pt-2 text-ink shadow-xl">{toast&&<div className="flex items-center gap-3"><Doc n={toast.n} className="h-20"/><p className="pb-2 font-bold">{toast.t}</p></div>}</div>
  </Ctx.Provider>
}
createRoot(document.getElementById('root')).render(<App/>)
