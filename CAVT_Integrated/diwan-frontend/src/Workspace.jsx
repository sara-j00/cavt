import {RefreshCw, Upload, Check} from './icons';
import Directory from './Directory';
import Paged from './Paged';
import Library from './Library';
import React,{useEffect,useState} from 'react';
import {api} from './api';

export default function Workspace({page,lang,me,setMe,go,focus,toast}){
  const t=(en,ar)=>lang==='ar'?ar:en;
  const [tab,switchTab]=useState('roles');
  const [data,set]=useState(),[error,fail]=useState(''),[busy,wait]=useState(false);
  const [selected,select]=useState(null),[versions,history]=useState([]);
  const [draft,edit]=useState({title:focus?.title||'',version:focus?.ordinal?'v'+focus.next:'v1',content:focus?.content||'',folder_id:''});
  const [role,change]=useState({name:'',permissions:[]});
  const [suggest,hint]=useState('');
  const doc=id=>'/documents/'+encodeURIComponent(id)+'/versions';
  const version=v=>doc(v.document_id)+'/'+v.id;
  const action=async fn=>{
    wait(true);fail('');
    try{await fn()}catch(e){fail(e.message);document.querySelector(".workspace")?.scrollTo(0,0)}finally{wait(false)}
  };
  async function refresh(){
    const paths={info:'/api/workspace'};
    if(page==='docs')paths.docs='/documents';
    if(page==='docs'||page==='queue')paths.reviews='/document-reviews';
    if(page==='access')paths.requests='/file-access/review';
    if(page==='admin') Object.assign(paths,{org:'/admin/directory',catalog:'/admin/catalog',roles:'/admin/roles',assignments:'/admin/assignments',events:'/admin/audit'});
    const all=await Promise.all(Object.entries(paths).map(async ([k,p])=>[k,await api(p)]));
    const result=Object.fromEntries(all);
    set(result);
    setMe(m=>({...m,...result.info}));
  }
  async function open(id,vid,label){
    const rows=await api(doc(id));
    const rev=vid?rows.find(v=>v.id===vid):label?rows.find(v=>v.version===label):rows.filter(v=>v.status==='approved').at(-1);
    if(!rev) throw Error('Version unavailable');
    select({...await api(version(rev)),next:Math.max(...rows.map(v=>v.ordinal))+1});history(rows);
  }
  useEffect(()=>{action(async()=>{await refresh();if(focus&&page==='docs')await open(focus.id,null,focus.version)})},[]);
  const mutate=(path,method='POST',body)=>action(async()=>{
    await api(path,method,body);select(null);await refresh();toast(t('Saved','تم الحفظ'))
  });
  const button=(text,fn)=><button type="button" className="outline" disabled={busy} onClick={fn}>{text}</button>;
  const decision=(path,publish=false)=><>{button(publish?t("Approve & publish","موافقة ونشر"):t('Approve','موافقة'),()=>mutate(path,'POST',{decision:'approve'}))}
    {button(t('Reject','رفض'),()=>mutate(path,'POST',{decision:'reject'}))}</>;
  const field=(key,title)=><label>{title}<input required maxLength={key==='title'?200:80} value={draft[key]} onChange={e=>edit({...draft,[key]:e.target.value})}/></label>;
  const writable=data?.info.permissions.filter(r=>r.permission==='documents.write').map(r=>r.folder_id)||[];
  const list=(rows,fn)=>rows.length?<Paged rows={rows} ar={lang==="ar"}>{(r,i)=><div className="entry" key={i}>{fn(r)}</div>}</Paged>:<p className="muted">{t('No items','لا توجد عناصر')}</p>;
  const names={
    'documents.read': t('View published files','عرض المنشورات'),
    'documents.write': t('Create documents','إنشاء المستندات'),
    'documents.edit': t('Edit through new versions','تعديل بإصدار جديد'),
    'documents.submit': t('Submit for review','إرسال للمراجعة'),
    'documents.review': t('Approve or reject','الموافقة أو الرفض'),
    'documents.publish': t('Publish reviewed versions','نشر الإصدارات المراجعة'),
    'roles.assign': t('Assign folder roles','تعيين أدوار المجلد')
  };
  const profileFields=[
    ['display_name',t('Display name','اسم العرض')],['email',t('Email','البريد الإلكتروني')],
    ['phone',t('Phone','الهاتف')],['department',t('Department label','وصف القسم')],['job_title',t('Job title','المسمى الوظيفي')]
  ];
  const url=a=>'/admin/assignments/'+[a.user_id,a.role_id,a.folder_id].map(encodeURIComponent).join('/');
  const submit=fn=>e=>{e.preventDefault();fn(Object.fromEntries(new FormData(e.target)))};
  const [dragging,drag]=useState(false),[filename,picked]=useState('');
  const upload=file=>{
    if(!file||busy)return;
    action(async()=>{
      const res=await api('/api/ingest?suffix='+encodeURIComponent(file.name.slice(file.name.lastIndexOf('.')).toLowerCase()),'POST',file);
      picked(file.name);hint(res.reason);
      edit({...draft,title:file.name,content:res.content,folder_id:res.folder||''});
    })
  };
  return <div className="workspace"><div className="desk">
    {error&&<p role="alert" className="error-banner">{error}</p>}
    {busy&&<p role="status">{t('Working…','جارٍ التحميل…')}</p>}
    {data&&<>
    <div className="desk-head">
      <button className="refresh" disabled={busy} onClick={()=>action(async()=>{select(null);await refresh()})}>
        <RefreshCw size={15} className={busy?'spin':''}/>{t('Refresh','تحديث')}
      </button>
    </div>
    {page==='docs'&&<Library docs={data.docs} t={t} hidden={!!selected} busy={busy}
      open={id=>action(()=>open(id))} create={writable.length?()=>go('upload'):null}/>}
    {page==='queue'&&!selected&&<>
      <h3>{t('Awaiting my review','بانتظار مراجعتي')}</h3>
      {list(data.reviews,r=><><span>{r.title} · {r.version}<small>{r.created_by}</small></span>{button(t('Review','مراجعة'),()=>action(()=>open(r.document_id,r.id)))}</>)}
      <h3>{t('Unpublished revisions','إصدارات غير منشورة')}</h3>
      {list(data.info.pending,r=><><span>{r.title} · {r.version}<small>{r.folder_id} · {r.status}</small></span>{button(t('Open','فتح'),()=>action(()=>open(r.document_id,r.id)))}</>)}
    </>}
    {selected&&page!=='upload'&&<article>
      {button(t('Back to list','رجوع'),()=>select(null))}
      <h2 dir="auto">{selected.title}</h2><small>{selected.document_id} · {selected.status}</small>
      <div className="tools"><Paged rows={versions} ar={lang==='ar'} latest>{v=><button className={v.id===selected.id?'primary':'outline'} key={v.id} onClick={()=>action(()=>open(v.document_id,v.id))}>{v.version} · {v.status}</button>}</Paged></div>
      <pre dir="auto">{selected.content}</pre>
      <div className="tools">
      <a download={selected.document_id+'.txt'} href={'data:text/plain;charset=utf-8,'+encodeURIComponent(selected.content)}>{t('Download text','تحميل النص')}</a>
      {selected.status==='draft'&&data.info.submittable.includes(selected.document_id)&&button(t('Submit for review','إرسال للمراجعة'),()=>mutate(version(selected)+'/submit'))}
      {data.reviews.some(v=>v.id===selected.id)&&selected.created_by!==me.user_id&&decision(version(selected)+'/decision',data.info.publishable.includes(selected.document_id))}
      {selected.status==='awaiting_publication'&&data.info.publishable.includes(selected.document_id)&&button(t('Publish','نشر'),()=>mutate(version(selected)+'/publish'))}
      {data.info.editable.includes(selected.document_id)&&button(t('New version','إصدار جديد'),()=>go('upload',selected))}
      </div>
    </article>}
    {page==='upload'&&<form onSubmit={submit(()=>action(async()=>{
      const {title,content,version:label,folder_id}=draft;
      await api(focus?doc(focus.document_id):'/documents','POST',{title,content,version:label,...(focus?{}:{folder_id})});
      toast(t('Draft saved','تم حفظ المسودة'));go('queue')
    }))}>
      <h2>{focus?t('New version','إصدار جديد'):t('Prepare a draft','إعداد مسودة')}</h2>
      {focus&&<p>{focus.title} · {focus.version}</p>}
      <p>{t('Import a file or paste text below. Check the text and folder before saving.','ارفع ملفاً أو الصق نصاً. راجع النص والمجلد قبل الحفظ.')}</p>
      {data.info.cloud&&<p>{t('Cloud extraction and filing enabled','الاستخراج والتصنيف السحابي مفعّلان')}</p>}
      <fieldset disabled={busy}>
      <label className={'dropzone '+(dragging?'dragging':'')}
        onDragOver={e=>{e.preventDefault();drag(true)}} onDragLeave={()=>drag(false)}
        onDrop={e=>{e.preventDefault();drag(false);upload(e.dataTransfer.files[0])}}>
        <input type="file" onChange={e=>{upload(e.target.files[0]);e.target.value=''}} accept={'.pdf,.docx,.xlsx,.txt,.md'+(data.info.cloud?',.png,.jpeg,.jpg':'')}/>
        {filename?<Check size={25}/>:<Upload size={25}/>}
        <strong>{filename||t('Drop a file here or click to browse','اسحب ملفاً هنا أو انقر لاختياره')}</strong>
        <small>PDF, DOCX, XLSX, TXT, MD{data.info.cloud?', PNG, JPG':''}</small>
      </label>
      {suggest&&<p>{suggest}</p>}
      {!focus&&<label>{t('Folder','المجلد')}<select required value={draft.folder_id} onChange={e=>edit({...draft,folder_id:e.target.value})}><option value="">—</option>{writable.map(f=><option key={f}>{f}</option>)}</select></label>}
      {field('title',t('Title','العنوان'))}{field('version',t('Version','الإصدار'))}
      <label>{t('Content','المحتوى')}<textarea dir="auto" required rows="10" value={draft.content} onChange={e=>edit({...draft,content:e.target.value})}/></label>
      <button className="primary">{t('Save draft','حفظ المسودة')}</button></fieldset>
    </form>}
    {page==='access'&&<>
      {data.info.delegation&&<form onSubmit={submit(a=>mutate('/api/delegate/'+encodeURIComponent(a.account)+'/'+a.choice,'PUT'))}>
        <h3>{t('Assign a folder role','تعيين دور لمجلد')}</h3>
        <p>{t('Only roles within your own permissions can be assigned.','يمكنك تعيين أدوار ضمن صلاحياتك فقط.')}</p>
        <div className="tools">
        <select aria-label={t('Account','الحساب')} required name="account">{data.info.delegation.users.map(u=><option key={u}>{u}</option>)}</select>
        <select aria-label={t('Role and folder','الدور والمجلد')} required name="choice">{data.info.delegation.choices.map(c=><option key={c.folder+c.role_id} value={c.role_id+'/'+encodeURIComponent(c.folder)}>{c.name} · {c.folder}</option>)}</select>
        <button className="primary" disabled={busy||!data.info.delegation.choices.length}>{t('Assign','تعيين')}</button></div>
      </form>}
      <h3>{t('My permissions','صلاحياتي')}</h3>
      {list(data.info.permissions,r=><>{r.folder_id} · {r.permission}</>)}
      <form onSubmit={submit(body=>mutate('/file-access/requests','POST',body))}>
        <label>{t('Document ID','رقم المستند')}<input required name="document_id" placeholder="payroll-v1"/></label>
        <button className="primary" disabled={busy}>{t('Request access','طلب وصول')}</button>
      </form>
      <h3>{t('My requests','طلباتي')}</h3>{list(data.info.requests,r=><>{r.document_id} · {r.status}</>)}
      <h3>{t('Requests I manage','الطلبات التي أديرها')}</h3>
      {list(data.requests,r=><><span>{r.title} · {r.requested_by}</span>{r.status==='pending'?decision('/file-access/requests/'+r.id+'/decision'):button(t('Revoke','إلغاء'),()=>mutate('/file-access/requests/'+r.id+'/grant','DELETE'))}</>)}
    </>}
    {page==='profile'&&<>
      <div className="profile-banner"><b>{(data.info.profile.display_name||me.user_id).slice(0,1).toUpperCase()}</b>
        <div><h2>{data.info.profile.display_name||me.user_id}</h2>
        {me.user_id} · {me.is_admin?t('Administrator','مدير النظام'):t('Member','عضو')}</div></div>
      <form key={JSON.stringify(data.info.profile)} onSubmit={submit(body=>mutate('/auth/profile','PUT',body))}>
        <h3>{t('Personal details','البيانات الشخصية')}</h3>
        <div className="fields">{profileFields.map(([key,label])=><label key={key}>{label}
          <input name={key} type={key==='email'?'email':key==='phone'?'tel':'text'} defaultValue={data.info.profile[key]||''} maxLength={key==='email'?160:key==='phone'?32:90}/>
        </label>)}</div>
        <p className="muted">{t('Your department and job title are for display only.','القسم والمسمى الوظيفي للعرض فقط.')}</p>
        <button className="primary" disabled={busy}>{t('Save profile','حفظ الملف الشخصي')}</button>
      </form>
      <h3>{t('Official departments','الأقسام الرسمية')}</h3>
      {list(data.info.departments||[],name=><span>{name}</span>)}
      <h3>{t('My roles' ,'أدواري')}</h3>{list(data.info.roles,r=><span>{r.name}<small>{r.folder_id}</small></span>)}
      <form onSubmit={submit(body=>action(async()=>{await api('/auth/password','PUT',body);location.reload()}))}>
        <h3>{t('Change password','تغيير كلمة المرور')}</h3><input required type="password" name="current_password" autoComplete="current-password" placeholder={t('Current password','كلمة المرور الحالية')}/>
        <input required type="password" minLength={15} name="new_password" autoComplete="new-password" placeholder={t('New password · 15+ characters','كلمة مرور جديدة · ١٥ حرفاً على الأقل')}/>
        <button className="outline">{t('Change and sign out','تغيير وتسجيل الخروج')}</button>
      </form>
    </>}
    {page==='admin'&&data.catalog&&<>
      <div className="org-nav" role="group" aria-label={t('Administration','الإدارة')}>
        {[
          ['roles',t('Roles','الأدوار')],['departments',t('Departments','الأقسام')],
          ['accounts',t('People','المستخدمون')],['assign',t('Folder access','وصول المجلدات')],
          ['files',t('Documents','المستندات')],['requests',t('Requests','الطلبات')],
          ['audit',t('Audit','التدقيق')]
        ].map(([key,label])=><button key={key} aria-pressed={tab===key} onClick={()=>{switchTab(key);fail('')}}>{label}</button>)}
      </div>
      <Directory key={tab} {...{tab,data,t,button,action,mutate,refresh,submit,list,me,busy,toast,names}}/>
      {tab==='roles'&&<>
      <h3>{t('Roles','الأدوار')}</h3>
      {list([...data.roles].reverse(),r=><><span>{r.name}<small>{r.permissions.map(p=>names[p]||p).join(' · ')}</small></span>{button(t('Edit','تعديل'),()=>{change(r);document.querySelector(".builder").scrollIntoView({block:"center"})})}
        {button(t('Delete','حذف'),()=>{if(confirm(t('Delete this role and all its assignments? ','حذف الدور وجميع تعييناته؟ ')+r.name)){
          if(role.id===r.id)change({name:'',permissions:[]});mutate('/admin/roles/'+r.id,'DELETE')
        }})}</>)}
      <form className="builder" onSubmit={submit(()=>action(async()=>{
        await api('/admin/roles'+(role.id?'/'+role.id:''),role.id?'PUT':'POST',{name:role.name,permissions:role.permissions});
        change({name:'',permissions:[]});await refresh();toast(t('Role saved','تم حفظ الدور'));
      }))}>
        <h3>{role.id?t('Edit role','تعديل الدور'):t('Build a role','إنشاء دور')}</h3>
        <input required maxLength={80} value={role.name} placeholder={t('Role name','اسم الدور')} onChange={e=>change({...role,name:e.target.value})}/>
        <p>{t('Combine permissions, then assign the role to a department, a member or a person in one folder. Review plus publish releases approved work immediately.','اجمع الصلاحيات ثم عيّن الدور لشخص ومجلد. الجمع بين المراجعة والنشر ينشر المستند فور الموافقة.')}</p>
        <div className="capabilities">{data.catalog.permissions.map(p=><label key={p}><input type="checkbox" checked={role.permissions.includes(p)} onChange={e=>change({...role,permissions:e.target.checked?[...role.permissions,p]:role.permissions.filter(x=>x!==p)})}/>{names[p]||p}</label>)}</div>
        <div className="tools"><button className="primary" disabled={busy}>{role.id?t('Update','تحديث'):t('Create role','إضافة دور')}</button>
        {role.id&&button(t('Cancel','إلغاء'),()=>change({name:'',permissions:[]}))}</div>
      </form>
      </>}
      {tab==='accounts'&&<>
      <h3>{t('Account rank' ,'مستوى الحساب')}</h3>
      <p className="muted">{t('Administrators can manage all accounts and roles. Changes sign the affected user out.','يدير المسؤول جميع الحسابات والأدوار. يؤدي تغيير المستوى إلى تسجيل خروج المستخدم.')}</p>
      {list(data.catalog.users,u=>{
        const admin=data.catalog.admins.includes(u);
        const label=admin?t('Make member','تعيين كعضو'):t('Make administrator','تعيين كمسؤول');
        return <><span>{u}<small>{admin?t('Administrator','مسؤول'):t('Member','عضو')}</small></span>
          {u!==me.user_id&&button(label,()=>{if(confirm(label+' · '+u+'?'))mutate('/admin/accounts/'+encodeURIComponent(u)+'/rank?level='+(admin?'member':'admin'),'PUT')})}</>
      })}
      </>}
      {tab==='assign'&&<>
      <p className="org-help">{t('A direct grant stays in place even after a person leaves a department. Use Departments for membership-based access.','تبقى المنح المباشرة حتى بعد مغادرة القسم. استخدم الأقسام للوصول المرتبط بالعضوية.')}</p>
      <h3>{t('Assignments' ,'تعيين الأدوار')}</h3>
      <form className="tools" onSubmit={submit(a=>mutate(url(a),'PUT'))}>
        <select name="user_id">{data.catalog.users.map(u=><option key={u}>{u}</option>)}</select>
        <select name="role_id">{data.roles.map(r=><option key={r.id} value={r.id}>{r.name}</option>)}</select>
        <select name="folder_id">{data.catalog.folders.map(f=><option key={f}>{f}</option>)}</select>
        <button className="primary">{t('Assign','تعيين')}</button>
      </form>
      {list(data.assignments,a=><><span>{a.user_id} · {data.roles.find(r=>r.id===a.role_id)?.name} · {a.folder_id}</span>{button(t('Remove','إزالة'),()=>mutate(url(a),'DELETE'))}</>)}
      </>}
      {tab==='audit'&&<>
      <h3>{t('Audit log' ,'سجل التدقيق')}</h3>{list(data.events,e=><span>{e.action} · {e.target}<small>{e.actor_id} · {e.occurred_at}</small></span>)}
      </>}
    </>}
    </>}
  </div></div>
}
