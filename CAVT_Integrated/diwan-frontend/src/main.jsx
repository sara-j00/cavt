import Paged from './Paged';
import {Amman, Brand, Book} from './Artwork';
import QuickSearch,{matchesChat} from './QuickSearch';
import React, { useState, useEffect, useRef } from 'react';
import { createRoot } from 'react-dom/client';
import { MessageSquareText, ShieldCheck, LayoutDashboard, LogOut, Languages, Plus, Send, FileText, ChevronRight, Panel,Close,Arrow,Upload,EyeOff,Eye,Edit,Pin,Trash,Folder,Calendar, Copy, ThumbsUp, ThumbsDown, Search, LockKeyhole, UserRound, ClipboardList, Sparkles, AlertCircle, RefreshCw } from './icons';
import {askRag,api,login,signOut} from './api';
import Workspace from './Workspace';
import './workspace.css';
import './polish.css';
import './style.css';

const words = {
  en: { sign:'Sign in to Diwan',sub:'The CAVT knowledge workspace',user:'User ID',password:'Password',login:'Sign in',role:'Preview as',normal:'Normal user',manager:'Access manager',admin:'Admin',chat:'AI Chatbot',adminPanel:'Admin Dashboard',managerPanel:'Manager Dashboard',logout:'Sign out',new:'New conversation',history:'Conversations',start:'Your knowledge starts here.',startSub:'Ask about documents, policies, or training information. Diwan uses the RAG backend to find answers grounded in sources.',question:'Ask Diwan a question...',send:'Send',sources:'Sources',sourceNote:'Retrieved evidence snippets (not downloadable files)',view:'View evidence',download:'Download',copy:'Copy answer',like:'Helpful',dislike:'Not helpful',busy:'Searching knowledge...',error:'Could not get an answer',retry:'Try again',overview:'Overview',users:'Users',roles:'Roles',permissions:'Permissions',data:'Data sources',audit:'Audit logs',settings:'Settings',managed:'Managed data',grant:'Grant access',grants:'Active grants',requests:'Access requests',activity:'Access history',permanent:'Permanent',temporary:'Temporary',expiry:'Expires on',approve:'Approve',reject:'Reject',revoke:'Revoke',save:'Save grant',recipient:'Recipient',resource:'Resource',permission:'Permission',duration:'Duration',welcome:'Welcome to Diwan',switch:'Language',my:'My permissions',notifications:'Notifications',empty:'No conversations yet',search:'Search conversations',online:'Backend address',sourceCount:'Sources found',request:'Request access',upload:'Upload document', },
  ar: { sign:'تسجيل الدخول إلى Diwan',sub:'منصة المعرفة في كلية التدريب المهني المتقدم',user:'معرّف المستخدم',password:'كلمة المرور',login:'دخول',role:'عرض كـ',normal:'مستخدم عادي',manager:'مسؤول صلاحيات',admin:'مدير النظام',chat:'المساعد الذكي',adminPanel:'لوحة المدير',managerPanel:'لوحة مسؤول الصلاحيات',logout:'خروج',new:'محادثة جديدة',history:'المحادثات',start:'معرفتك تبدأ من هنا.',startSub:'اسأل عن المستندات والسياسات ومعلومات التدريب. يبحث Diwan باستخدام خادم RAG ويعرض الإجابات مع مصادرها.',question:'اسأل Diwan أي سؤال...',send:'إرسال',sources:'المصادر',sourceNote:'مقتطفات أدلة مسترجعة وليست ملفات قابلة للتنزيل',view:'عرض الدليل',download:'تنزيل',copy:'نسخ الإجابة',like:'مفيد',dislike:'غير مفيد',busy:'جاري البحث في المعرفة...',error:'تعذر الحصول على إجابة',retry:'حاول مجدداً',overview:'نظرة عامة',users:'المستخدمون',roles:'الأدوار',permissions:'الصلاحيات',data:'مصادر البيانات',audit:'سجل العمليات',settings:'الإعدادات',managed:'بياناتي المُدارة',grant:'منح صلاحية',grants:'الصلاحيات الممنوحة',requests:'طلبات الوصول',activity:'سجل الوصول',permanent:'دائمة',temporary:'مؤقتة',expiry:'تنتهي في',approve:'موافقة',reject:'رفض',revoke:'إلغاء',save:'حفظ المنح',recipient:'المستفيد',resource:'المورد',permission:'الصلاحية',duration:'المدة',welcome:'أهلاً بك في Diwan',switch:'اللغة',my:'صلاحياتي',notifications:'الإشعارات',empty:'لا توجد محادثات بعد',search:'بحث في المحادثات',online:'عنوان الخادم',sourceCount:'عدد المصادر',request:'طلب صلاحية',upload:'رفع مستند', }
};
const mkSession = () => globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random()}`;
const starter = () => ({ id:mkSession(), turns:[], title:'', pinned:false }); // chat-feature-update-v1
const Composer=React.forwardRef(function Composer({draft,empty,busy,t,ar,canWrite,go,send},ref){
 const field=useRef(null);
 const [question,setQuestion]=useState(()=>draft.current);
 React.useImperativeHandle(ref,()=>({setQuestion,focus:()=>field.current?.focus()}),[]);
 return <form onSubmit={send} className="composer">
     <textarea rows={empty?2:1} dir={question?"auto":ar?"rtl":"ltr"} ref={field} maxLength={2000} value={question}
       onChange={e=>{draft.current=e.target.value;setQuestion(e.target.value)}} placeholder={t.question} disabled={busy} aria-label={t.question}
       onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();e.currentTarget.form?.requestSubmit()}}}/>
     <div className="composer-tools">
       {canWrite&&<button type="button" className="upload-control" onClick={()=>go('upload')}><Upload size={16}/>{t.upload}</button>}
       <small>{question.length>1700?question.length+' / 2000':ar?'Enter للإرسال':'Enter to send'}</small>
       <button className="primary send-btn" disabled={busy||!question.trim()} aria-label={t.send} title={t.send}><Send size={21}/></button>
     </div>
   </form>;
});

function App(){
 const [lang,setLang]=useState(()=>localStorage.getItem('diwan.lang')==='ar'?'ar':'en'),[logged,setLogged]=useState(false),[page,setPage]=useState('chat');
 const [conversations,setConversations]=useState(()=>[starter()]),[current,setCurrent]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState(''),[filter,setFilter]=useState('');
 const [notice,setNotice]=useState('');
 const [me,setMe]=useState(null),[focus,setFocus]=useState(null);
 const ar=lang==='ar';
 const go=(p,f=null)=>{setDrawer(false);setPage(p);setFocus(f);if(page!==p&&p==='chat'&&!busy)selectChat(active,true)};
 const [editingQuestion,setEditingQuestion]=useState(null);
 const [loginId,setLoginId]=useState(''),[loginPassword,setLoginPassword]=useState('');
 const [showPassword,setShowPassword]=useState(false),[loginError,setLoginError]=useState('');
 const [signingIn,setSigningIn]=useState(false);
 const [welcomeAnimation,setWelcomeAnimation]=useState(false);
 useEffect(()=>{
   if(!welcomeAnimation)return;
   const timer=setTimeout(()=>setWelcomeAnimation(false),1500);
   return ()=>clearTimeout(timer);
 },[welcomeAnimation]);
 async function submitLogin(e){
   e.preventDefault();if(signingIn)return;setLoginError('');setSigningIn(true);
   try{
     const account=await login(loginId.trim(),loginPassword);
     if(!matchMedia('(prefers-reduced-motion: reduce)').matches){
       setMe(account);
       setWelcomeAnimation(true);
     }
     const saved=await api('/api/conversations');
     if(saved.length){setConversations(saved);setCurrent(saved[0].id)}
     setMe(account);setLoginPassword('');setLogged(true);
   }catch(err){setMe(null);setWelcomeAnimation(false);setLoginError(err.message)}finally{setSigningIn(false)}
 }
 const scrollRef=useRef(null),abortRef=useRef(null),t=words[lang];
 const activeId=current||conversations[0].id;const active=conversations.find(c=>c.id===activeId)||conversations[0];
 useEffect(()=>{localStorage.setItem('diwan.lang',lang);document.documentElement.lang=lang;document.documentElement.dir=lang==='ar'?'rtl':'ltr'},[lang]);
 useEffect(()=>{
   const pane=scrollRef.current;
   if(!pane)return;
   const last=pane.querySelector('.turn:last-child');
   const top=last?last.getBoundingClientRect().top-pane.getBoundingClientRect().top+pane.scrollTop-18:pane.scrollHeight;
   pane.scrollTo({top,behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});
 },[active.id,active.turns.length,active.turns.at(-1)?.status,page,logged,welcomeAnimation]);
 const toast=s=>{setNotice(s);setTimeout(()=>setNotice(''),3200)};
 const sequence=useRef(0);
 async function refreshChats(preferred=activeId,unsaved=null){
   const request=++sequence.current;
   const saved=await api('/api/conversations');
   if(request!==sequence.current)return;
   if(unsaved&&!unsaved.revision&&!saved.some(c=>c.id===unsaved.id)) saved.unshift(unsaved);
   if(!saved.length)saved.push(starter());
   setConversations(saved);
   setCurrent(saved.some(c=>c.id===preferred)?preferred:saved[0].id);
 }
 useEffect(()=>{
   if(!logged||busy||page!=='chat')return;
   function sync(){
     if(document.hidden||abortRef.current)return;
     refreshChats(activeId,active).catch(err=>setError(err.message));
   }
   window.addEventListener('focus',sync);
   const timer=setInterval(sync,30000);
   return ()=>{window.removeEventListener('focus',sync);clearInterval(timer)}
 },[logged,busy,page,activeId,active.revision]);
 async function runQuestion(q,index){
   if(!q||busy)return;
   const snapshot=conversations;
   ++sequence.current;
   setBusy(true);setError('');setQuestion('');setEditingQuestion(null);
   const abort=new AbortController();abortRef.current=abort;
   const pending={question:q,answer:null,sources:[],status:'loading'};
   setConversations(cs=>cs.map(c=>c.id===activeId?{...c,title:c.title||q.slice(0,60),
     turns:[...c.turns.slice(0,index??c.turns.length),pending]}:c));
   try{
     await askRag(q,active,abort.signal,index);
     await refreshChats();
   }catch(err){
     if(err.name!=='AbortError'){
       setConversations(snapshot);setQuestion(q);setError(err.message);
       try{await refreshChats(activeId,active)}catch{}
     }
   }finally{setBusy(false);abortRef.current=null}
 }
 const draft=useRef('');
 function setQuestion(value){
   draft.current=value;
   input.current?.setQuestion(value);
 }
 function send(e){e.preventDefault();runQuestion(draft.current.trim())}
 function newChat(){
   if(busy)return;
   ++sequence.current;
   const c=starter();
   setConversations(cs=>[c,...cs.filter(item=>item.revision)]);
   setCurrent(c.id);setQuestion('');setFilter('');setError('');setPage('chat');
 }
 async function selectChat(c,keepDraft=false){
   if(busy)return;
   setError('');if(!keepDraft)setQuestion('');setBusy(true);
   try{await refreshChats(c.id,c)}catch(err){setError(err.message)}finally{setBusy(false)}
 }
 async function saveChat(id,changes){
   if(busy)return;
   setBusy(true);setError('');++sequence.current;
   try{
     await api('/api/conversations/'+encodeURIComponent(id),changes?'PATCH':'DELETE',changes);
     await refreshChats(activeId,active);
     if(!changes&&activeId===id)setQuestion('');
   }catch(err){setError(err.message)}finally{setBusy(false)}
 }
 function renameChat(id){
   const c=conversations.find(x=>x.id===id);
   if(!c?.revision)return;
   const title=prompt(ar?'اسم المحادثة':'Rename conversation',c.title);
   if(title?.trim())saveChat(id,{title:title.trim().slice(0,80)});
 }
 function deleteChat(id){
   if(confirm(ar?'حذف المحادثة وجميع رسائلها؟':'Delete this conversation and all its messages?'))saveChat(id);
 }
 function pinChat(id){saveChat(id,{pinned:!conversations.find(c=>c.id===id).pinned})}
 function editQuestion(index){
   const turn=active.turns[index];
   if(turn?.status==='done'&&!busy)setEditingQuestion({index,text:turn.question});
 }
 function resendEdited(e){e.preventDefault();runQuestion(editingQuestion.text.trim(),editingQuestion.index)}
 async function logout(){
   abortRef.current?.abort();
   try{await signOut();location.reload()}catch(err){toast(err.message)}
 }
 async function feedback(vote){
   try{await api('/api/feedback?vote='+vote,'POST');toast(ar?'تم التسجيل':'Feedback recorded')}catch(e){toast(e.message)}
 }
 const iconButton=(Icon,label,click,extra='')=><button className={'icon-btn '+extra} onClick={click} aria-label={label} title={label}><Icon size={18}/></button>;
 const [drawer,setDrawer]=useState(false),[compact,collapse]=useState(false),[searching,search]=useState(false);
 const input=useRef(null), menu=useRef(null), closeMenu=useRef(null);
 const [mobile,setMobile]=useState(()=>matchMedia('(max-width: 880px)').matches);
 useEffect(()=>{
   const media=matchMedia('(max-width: 880px)');
   const change=()=>{setMobile(media.matches);setDrawer(false)};
   media.addEventListener('change',change);
   return ()=>media.removeEventListener('change',change)
 },[]);
 useEffect(()=>{
   if(!logged)return;
   function keys(e){
     if(e.key==='Escape'&&!searching){setDrawer(false);setEditingQuestion(null)}
     if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&!editingQuestion){
       e.preventDefault();search(v=>!v)
     }
   }
   window.addEventListener('keydown',keys);
   return ()=>window.removeEventListener('keydown',keys)
 },[logged,searching,editingQuestion]);
 useEffect(()=>{
   if(drawer){closeMenu.current?.focus();return ()=>menu.current?.focus()}
 },[drawer]);
 const history=React.useMemo(()=>conversations.filter(c=>(c.revision||c.turns.length)&&(!filter||matchesChat(c,filter)))
   .sort((a,b)=>Number(b.pinned)-Number(a.pinned)),[conversations,filter]);
 const language=<button type="button" className="lang" onClick={()=>setLang(ar?'en':'ar')}>
   <Languages size={18}/>{ar?'English':'العربية'}
 </button>;
 const dismiss=ar?'إغلاق':'Close';
 if(welcomeAnimation||(signingIn&&me))return <div className="login-welcome-screen" role="status" aria-live="polite">
   <div className="welcome-emblem" aria-hidden="true">✦</div>
   <h1>Diwan</h1>
   <p>{ar?'أهلاً بك في ديوان، بوابتك إلى المعرفة':'Welcome to Diwan, your gateway to knowledge'}</p>
   {logged&&<button className="skip-intro" autoFocus onClick={()=>setWelcomeAnimation(false)}>
     {ar?'تخطي':'Skip'} <Arrow size={15} className="forward"/>
   </button>}
 </div>;
 if(!logged)return <div className="login-layout">
   <section className="login-hero">
     <Brand/>
     <div className="hero-copy">
       <h1>{ar?<>المعرفة<br/>بين <em>يديك.</em></>:<>Knowledge<br/>within <em>reach.</em></>}</h1>
       <p>{ar?'استكشف مستندات الكلية واعثر على الإجابات من مصادرها.':'Explore CAVT documents and find answers you can trace back to the source.'}</p>
     </div>
     <Amman/>
   </section>
   <section className="login-panel">
     <div className="login-toolbar"><Brand/>{language}</div>
     <form className="login-form" onSubmit={submitLogin}>
       <div className="eyebrow">{ar?'مساحة عمل الكلية':'CAVT WORKSPACE'}</div>
       <h2>{t.sign}</h2>
       <p className="muted">{ar?'استخدم حساب الكلية للمتابعة.':'Use your CAVT account to continue.'}</p>
       <label htmlFor="uid">{t.user}</label>
       <div className="login-field"><UserRound size={20}/><input id="uid" required autoComplete="username" placeholder={ar?'أدخل معرّف المستخدم':'Enter your user ID'}
         value={loginId} onChange={e=>{setLoginId(e.target.value);setLoginError('')}}/></div>
       <label htmlFor="pwd">{t.password}</label>
       <div className="login-field"><LockKeyhole size={20}/><input id="pwd" required type={showPassword?'text':'password'} autoComplete="current-password"
         placeholder={ar?'أدخل كلمة المرور':'Enter your password'} value={loginPassword} onChange={e=>{setLoginPassword(e.target.value);setLoginError('')}}/>
         <button type="button" className="icon-btn" onClick={()=>setShowPassword(v=>!v)}
           aria-label={showPassword?(ar?'إخفاء كلمة المرور':'Hide password'):(ar?'إظهار كلمة المرور':'Show password')}>{showPassword?<EyeOff/>:<Eye/>}</button>
       </div>
       {loginError&&<div className="error-banner" role="alert"><AlertCircle/>{loginError}</div>}
       <button className="primary wide" disabled={signingIn}>{signingIn?<RefreshCw className="spin"/>:<>{t.login}<Arrow className="forward"/></>}</button>
     </form>
   </section>
 </div>;
  const canWrite=me.permissions.some(p=>p.permission==='documents.write');
 const nav=[
   {id:'chat',icon:MessageSquareText,label:t.chat},
   {id:'docs',icon:Folder,label:ar?'المستندات':'Documents'},
   ...(canWrite?[{id:'upload',icon:Upload,label:t.upload}]:[]),
   {id:'queue',icon:ClipboardList,label:ar?'المراجعات':'Reviews'},
   {id:'profile',icon:UserRound,label:ar?'الملف الشخصي':'My profile'},
   {id:'access',icon:ShieldCheck,label:ar?'الوصول':'Access'},
   ...(me.is_admin?[{id:'admin',icon:LayoutDashboard,label:t.adminPanel}]:[])
 ];

 const name=me.profile?.display_name||me.user_id;
 const empty=!active.turns.length;
 const openChat=c=>{setPage('chat');setDrawer(false);selectChat(c)};
 const prompts=[
   [ClipboardList,ar?'المتابعات':'Follow-ups',ar?'ما هي الطلبات التي تحتاج إلى متابعة؟':'Which items need follow-up?'],
   [FileText,ar?'الإجراءات':'Procedures',ar?'ما هي أحدث إجراءات شراء المعدات؟':'What is the latest approved procedure for buying equipment?'],
   [Calendar,ar?'المواعيد':'Deadlines',ar?'متى موعد الرد على LAB-001-001-IN؟':'When is the response to LAB-001-001-IN due?']
 ];
 const composer=<div className="composer-area">
   {error&&<div className="error-banner" role="alert"><AlertCircle/><span>{error}</span>{iconButton(Close,dismiss,()=>setError(''))}</div>}
   <Composer ref={input} draft={draft} empty={empty} busy={busy} t={t} ar={ar}
     canWrite={canWrite} go={go} send={send}/>
 </div>;
 const privacy=<div className="composer-note"><ShieldCheck size={15}/>{ar?'المصادر المصرح بها فقط. تحقق من الإجابة في المصدر.':'Authorized sources only. Verify answers against the original documents.'}</div>;
 const searchTitle=ar?'بحث في مساحة العمل':'Search workspace';
 const hiddenSidebar=mobile?!drawer:compact;
 return <div className="app-shell">
   {drawer&&<div className="shade" onClick={()=>setDrawer(false)}/>}
   <aside className="sidebar" hidden={hiddenSidebar}>
     <div className="side-top"><Brand/>{mobile&&<button ref={closeMenu} className="icon-btn" onClick={()=>setDrawer(false)} aria-label={dismiss}><Close/></button>}</div>
     <div className="side-scroll">
       <div className="nav-caption">{ar?'مساحة العمل':'Workspace'}</div>
       <nav>{nav.map(n=><button key={n.id} className={'nav-link '+(page===n.id?'active':'')} title={n.label}
         aria-current={page===n.id?'page':undefined} onClick={()=>go(n.id)}><n.icon size={19}/>{n.label}</button>)}</nav>
       <section className="chat-history">
         <button className="wide" disabled={busy} onClick={()=>{newChat();setDrawer(false);requestAnimationFrame(()=>input.current?.focus())}}><Plus/>{t.new}</button>
         <div className="nav-caption">{t.history}</div>
         <div className="search-box"><Search size={16}/><input type="search" value={filter} onChange={e=>setFilter(e.target.value)}
           placeholder={ar?'بحث في المحادثات والرسائل':'Search chats and messages'}/></div>
         {!history.length&&<p>{filter?(ar?'لا توجد نتائج':'No matching chats'):t.empty}</p>}
         <Paged ar={ar} size={6} key={filter+history.length} rows={history}>{c=>
           <div className={'history-row '+(page==='chat'&&c.id===activeId?'selected':'')} key={c.id}>
             <button className="history-item" title={c.title} disabled={busy} onClick={()=>openChat(c)}>
               {c.pinned?<Pin size={15} className="pin"/>:<MessageSquareText size={15}/>}<span dir="auto">{c.title||t.new}</span>
             </button>
             {c.revision>0&&<div className="history-actions">
               <button disabled={busy} title={c.pinned?(ar?'إلغاء التثبيت':'Unpin'):(ar?'تثبيت':'Pin')} onClick={()=>pinChat(c.id)}><Pin size={14}/></button>
               <button disabled={busy} title={ar?'إعادة التسمية':'Rename'} onClick={()=>renameChat(c.id)}><Edit size={14}/></button>
               <button disabled={busy} title={ar?'حذف':'Delete'} onClick={()=>deleteChat(c.id)}><Trash size={14}/></button>
             </div>}
           </div>}
         </Paged>
       </section>
     </div>
     <div className="sidebar-bottom">
       <div className="avatar">{name[0].toUpperCase()}</div><div className="identity"><strong>{name}</strong><small>{me.is_admin?(ar?'مسؤول':'Administrator'):(ar?'عضو':'Member')}</small></div>
       {iconButton(LogOut,t.logout,logout)}
     </div>
   </aside>
   <main className="main" {...(drawer?{inert:''}:{})}>
     <header className="header">
       <button className="icon-btn" ref={menu} aria-label={ar?'تبديل القائمة':'Toggle sidebar'} aria-expanded={!hiddenSidebar} onClick={()=>mobile?setDrawer(true):collapse(!compact)}><Panel size={20}/></button>
       <h2>{nav.find(n=>n.id===page)?.label||t.upload}</h2>
       <button className="quick" onClick={()=>search(true)} title={searchTitle} aria-label={searchTitle}><Search size={17}/><span>{ar?'بحث':'Search'}</span><kbd>Ctrl K</kbd></button>
       <span className="api-status"><i/>{me.cloud?(ar?'ذكاء سحابي':'Cloud AI'):(ar?'بحث محلي':'Local search')}</span>
       {language}
       {hiddenSidebar&&page==='chat'&&<button className="icon-btn" aria-label={t.new} disabled={busy} onClick={newChat}><Plus/></button>}
     </header>
     {page==='chat'?<section className={'chat-main '+(empty?'fresh':'')}>
       <div className="chat-scroll" ref={scrollRef}>
         {empty?<div className="welcome">
           <Book/>
           <h1>{ar?'مرحباً، ':'Hello, '}<span>{me.profile?.display_name?.trim().split(' ')[0]||name[0].toUpperCase()+name.slice(1)}</span></h1>
           <p>{ar?'ماذا تريد أن تعرف من مستنداتك اليوم؟':'What would you like to know about your documents?'}</p>
           {composer}
           <div className="prompts">{prompts.map(([Icon,title,q])=><button key={title} disabled={busy}
             onClick={()=>{setQuestion(q);input.current?.focus()}}>
             <span><i><Icon size={18}/></i>{title}<Arrow className="forward" size={16}/></span>{q}
           </button>)}</div>
           {privacy}
         </div>:<div className="turns"><Paged latest key={activeId+active.turns.length} rows={active.turns} ar={ar}>{(turn,i)=>turn.status==='hidden'?<p className="muted" key={i}>{ar?'تم إخفاء هذه الرسالة بسبب تغيّر صلاحيات الوصول.':'This exchange is hidden because access has changed.'}</p>:<div className="turn" key={i}>
              <div className="user-question-wrap">
              <div className="bubble user-bubble" dir="auto">{turn.question}</div>
              <button className="edit-question-btn" disabled={busy} onClick={()=>editQuestion(i)}><Edit size={13}/>{ar?'تعديل السؤال':'Edit question'}</button></div>
              <div className="ai-response">
              <div className="assistant-avatar small"><Sparkles size={16}/></div>
              <div className="ai-content">{turn.status==='loading'?<p className="thinking"><RefreshCw className="spin" size={17}/>{t.busy}</p>:turn.status==='error'?<p className="err"><AlertCircle size={16}/>{t.error}</p>:<>
              <div className={'reply-mode '+turn.mode}>{turn.mode==='clarify'?(ar?'اختر المختبر':'Choose a case'):turn.mode==='ai'?(ar?'إجابة مولدة بالذكاء الاصطناعي':'AI-generated answer'):turn.mode==='fallback'?(ar?'تعذّر توليد الإجابة · مقتطفات محلية':'AI request failed · Local extracts'):turn.sources.length&&!me.cloud?(ar?'بحث محلي · لتوليد إجابة شغّل Start-Diwan-Cloud.cmd':'Local search · For generated answers, launch Start-Diwan-Cloud.cmd'):(ar?'بحث محلي':'Local search')}</div>
              <div className="answer" dir="auto">{turn.answer}</div>{turn.mode==='clarify'?<div className="suggestions">{turn.sources.map((option,j)=>
              <button key={option.id} disabled={busy} onClick={()=>runQuestion(turn.question.replace(/(?:lab|المختبر|مختبر|المعمل|معمل)\s*(?:رقم\s*|no\.?\s*|[-#]\s*)?[0-9٠-٩۰-۹]{1,3}/i,option.source))}>{option.preview} <ChevronRight size={15}/></button>)}</div>:turn.sources.length>0&&<details open className="sources">
              <summary className="source-heading"><FileText size={17}/><b>{t.sources}</b><span className="source-count">{turn.sources.length}</span><ChevronRight size={15}/></summary><p className="muted tiny">{ar?'اضغط لفتح الإصدار':'Open the cited version'}</p>
              <div className="source-list"><Paged rows={turn.sources} size={4} ar={ar}>{(s,j)=>
              <button className="source-card" key={j} onClick={()=>go('docs',s)}><span className="doc-icon"><FileText size={19}/></span><span className="doc-meta"><b>{s.source}</b><small>{s.preview||t.view}</small></span><Eye size={17}/></button>}</Paged></div></details>}<div className="message-actions">{iconButton(Copy,t.copy,async()=>{try{await navigator.clipboard.writeText(turn.answer);toast(ar?'تم النسخ':'Answer copied')}catch{toast(ar?'تعذر النسخ':'Could not copy answer')}})}{iconButton(ThumbsUp,t.like,()=>feedback('helpful'))}{iconButton(ThumbsDown,t.dislike,()=>feedback('unhelpful'))}</div></>}</div></div></div>}</Paged></div>}
       </div>
       {!empty&&<div className="dock">{composer}{privacy}</div>}
     </section>:<Workspace key={page+(focus?.id||'')} page={page} focus={focus} go={go} me={me} setMe={setMe} lang={lang} toast={toast}/>}
   </main>
   {searching&&<QuickSearch ar={ar} nav={nav} chats={conversations} go={go} openChat={openChat} close={()=>search(false)} busy={busy}/>}

 {editingQuestion&&<div className="modal-backdrop" onClick={()=>setEditingQuestion(null)}><form className="modal" onSubmit={resendEdited} onClick={e=>e.stopPropagation()}><h2>{lang==='ar'?'تعديل السؤال':'Edit question'}</h2><textarea className="dialog-textarea" autoFocus value={editingQuestion.text} onChange={e=>setEditingQuestion(v=>({...v,text:e.target.value}))}/><div className="row"><button type="button" className="outline" onClick={()=>setEditingQuestion(null)}>{lang==='ar'?'إلغاء':'Cancel'}</button><button className="primary" disabled={!editingQuestion.text.trim()}>{lang==='ar'?'إعادة إرسال':'Resend'}</button></div><p className="muted tiny">{lang==='ar'?'تؤدي إعادة الإرسال إلى استبدال الإجابة وحذف جميع الرسائل اللاحقة في المحادثة.':'Resending replaces this answer and deletes all later messages in this chat.'}</p></form></div>}
 {notice&&<div className="toast" role="status">{notice}</div>}</div>;
}
createRoot(document.getElementById('root')).render(<App/>);
