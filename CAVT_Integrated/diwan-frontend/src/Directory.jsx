import React,{useState} from 'react'
import {api} from './api'
import './directory.css'

export default function Directory({tab,data,t,button,action,mutate,refresh,submit,list,me,busy,toast,names}){
  const {org,catalog,roles}=data
  const [department,pick]=useState('')
  const [person,inspect]=useState('')
  const [query,search]=useState('')
  const [folder,filter]=useState('')
  const [marked,mark]=useState([])
  const [file,manage]=useState('')
  const dept=org.departments.find(d=>d.id===department)||org.departments[0]
  const account=person||catalog.users[0]
  const group=rows=>rows.filter(x=>x.dept===dept?.id)
  const members=group(org.members).map(x=>x.user_id)
  const options=rows=>rows.map(x=><option value={x.id??x} key={x.id??x}>{x.name??x}</option>)
  const roleName=id=>roles.find(r=>r.id===id)?.name
  const remove=t('Remove','إزالة')
  const add=t('Add','إضافة')
  const save=t('Save','حفظ')
  const userLabel=t('Account','الحساب')
  const roleLabel=t('Role','الدور')
  const folderLabel=t('Folder','المجلد')
  const field=(name,label,rows)=><label>{label}<select name={name} required><option value="">—</option>{options(rows)}</select></label>
  const base='/admin/departments/'+dept?.id
  const link=(kind,values,enabled=true)=>{
    const path=base+'/links/'+kind+'?'+new URLSearchParams({...values,enabled})
    const warning=t('Removing a member also removes their personal roles in this department. Continue?','سيتم حذف أدوار العضو الخاصة بهذا القسم أيضاً. متابعة؟')
    if(!enabled&&kind==='members'&&!confirm(warning))return
    if(kind==='folders'&&!confirm(t('Change department access for every document in this folder? Direct grants remain.','تغيير وصول القسم لكل مستندات المجلد؟ ستبقى الصلاحيات المباشرة.')))return
    mutate(path,'PUT')
  }
  const unlink=(kind,values)=>button(remove,()=>link(kind,values,false))
  const inline=(kind,fields)=><form className="org-inline" onSubmit={submit(values=>link(kind,values))}>
    {fields}<button className="primary" disabled={busy}>{add}</button></form>
  const form=(url,body,method='POST',after=()=>{})=>action(async()=>{
    const value=await api(url,method,body)
    await refresh();after(value);toast(t('Saved','تم الحفظ'))
  })

  if(tab==='departments')return <>
    <h3>{t('Departments','الأقسام')}</h3>
    <form className="org-inline" onSubmit={submit(body=>form('/admin/departments',body,'POST',d=>pick(d.id)))}>
      <label>{t('New department','قسم جديد')}<input required name="name" maxLength="80" placeholder={t('Department name','اسم القسم')}/></label>
      <button disabled={busy} className="primary">{t('Create department','إنشاء قسم')}</button>
    </form>
    {!dept?<p className="org-help">{t('Create a department, add people and link folders. Then choose which roles they receive.','أنشئ قسماً وأضف الأعضاء والمجلدات ثم حدد الأدوار.')}</p>:
    <section className="org-dept" key={dept.id}>
      <div className="org-inline">
        <label>{t('Managing','إدارة القسم')}<select value={dept.id} onChange={e=>pick(e.target.value)}>{options(org.departments)}</select></label>
        {button(t('Rename','تغيير الاسم'),()=>{const name=prompt(t('Department name','اسم القسم'),dept.name);if(name?.trim())mutate(base,'PUT',{name})})}
        {button(t('Delete department','حذف القسم'),()=>{if(confirm(t('Delete this department and its inherited access? Folders, files, accounts and direct grants stay.','حذف القسم وصلاحياته الموروثة؟ ستبقى المجلدات والملفات والحسابات والمنح المباشرة.')))mutate(base,'DELETE')})}
      </div>
      <div className="org-stats">{[[members.length,t('Members','الأعضاء')],[group(org.folders).length,t('Folders','المجلدات')],[group(org.shared).length,t('Shared roles','أدوار مشتركة')]].map(([v,k])=><div key={k}><b>{v}</b>{k}</div>)}</div>
      <h3>{t('Members','الأعضاء')}</h3>
      {inline('members',field('user_id',userLabel,catalog.users.filter(u=>!members.includes(u))))}
      {list(members,u=><><span>{u}</span>{unlink('members',{user_id:u})}</>)}
      <h3>{t('Department folders','مجلدات القسم')}</h3>
      <p className="org-help">{t('Each folder belongs to at most one department. Linking it applies department roles to existing and future files.','يمكن ربط المجلد بقسم واحد. تطبّق الأدوار على الملفات الحالية والجديدة.')}</p>
      {inline('folders',field('folder',t('Link existing folder','ربط مجلد موجود'),catalog.folders.filter(f=>!org.folders.some(x=>x.folder_id===f))))}
      <form className="org-inline" onSubmit={submit(body=>form('/admin/folders?dept='+dept.id,body))}>
        <label>{t('New folder','مجلد جديد')}<input name="name" maxLength="80" required placeholder={t('Folder name','اسم المجلد')}/></label>
        <button disabled={busy} className="primary">{t('Create folder','إنشاء مجلد')}</button>
      </form>
      {list(group(org.folders),r=><><span>{r.folder_id}<small>{org.files.filter(f=>f.folder_id===r.folder_id).length} {t('documents','مستندات')}</small></span>{unlink('folders',{folder:r.folder_id})}</>)}
      <h3>{t('Roles for every member','أدوار لكل الأعضاء')}</h3>
      <p className="org-help">{t('Applies to every linked folder, including folders added later.','تنطبق على كل مجلد مرتبط الآن أو لاحقاً.')}</p>
      {inline('shared',field('role',roleLabel,roles.filter(r=>!group(org.shared).some(a=>a.role_id===r.id))))}
      {list(group(org.shared),r=><><span>{roleName(r.role_id)}</span>{unlink('shared',{role:r.role_id})}</>)}
      <h3>{t('Extra roles for one member','أدوار إضافية لعضو واحد')}</h3>
      {inline('personal',<>{field('user_id',userLabel,members)}{field('role',roleLabel,roles)}</>)}
      {list(group(org.personal),r=><><span>{r.user_id} · {roleName(r.role_id)}</span>{unlink('personal',{user_id:r.user_id,role:r.role_id})}</>)}
    </section>}
  </>

  if(tab==='accounts'){
    const groups=org.members.filter(m=>m.user_id===account).map(m=>org.departments.find(d=>d.id===m.dept)?.name)
    return <>
      <h3>{t('Create an account','إنشاء حساب')}</h3>
      <form className="org-inline" onSubmit={e=>{e.preventDefault();const formEl=e.currentTarget
        const body=Object.fromEntries(new FormData(formEl))
        form('/admin/accounts',body,'POST',()=>{formEl.reset();inspect(body.user_id)})}}>
        <label>{t('User ID','معرّف المستخدم')}<input required name="user_id" pattern="[A-Za-z0-9_\-][A-Za-z0-9_.\-]*" maxLength="64" autoComplete="off"/></label>
        <label>{t('Initial password · 15+ characters','كلمة المرور · ١٥ حرفاً على الأقل')}<input name="password" required type="password" minLength="15" maxLength="256" autoComplete="new-password"/></label>
        <button className="primary" disabled={busy}>{t('Create account','إنشاء حساب')}</button>
      </form>
      <h3>{t('Effective access','الصلاحيات الفعلية')}</h3>
      <div className="org-inline"><label>{userLabel}<select value={account} onChange={e=>inspect(e.target.value)}>{options(catalog.users)}</select></label>
        <p>{groups.join(' · ')||t('No department','لا يوجد قسم')}</p></div>
      <p className="org-help">{t('Roles add together. Restricted files still require individual grants.','تُجمع صلاحيات الأدوار. تظل الملفات المقيدة بحاجة إلى منح فردية.')}</p>
      {list(org.effective.filter(a=>a.user_id===account),a=>{
        const direct=data.assignments.some(x=>x.user_id===account&&x.folder_id===a.folder_id&&x.role_id===a.role_id)
        const d=org.folders.find(x=>x.folder_id===a.folder_id)?.dept
        const inherited=org.members.some(m=>m.dept===d&&m.user_id===account)&&
          (org.shared.some(r=>r.dept===d&&r.role_id===a.role_id)||org.personal.some(r=>r.dept===d&&r.role_id===a.role_id&&r.user_id===account))
        return <span>{a.folder_id} · {roleName(a.role_id)} · {[direct&&t('Direct','مباشر'),inherited&&t('Department','القسم')].filter(Boolean).join(' + ')}
          <small>{roles.find(r=>r.id===a.role_id)?.permissions.map(p=>names[p]||p).join(' · ')}</small></span>
      })}
      <h3>{t('Individual file access','منح الملفات الفردية')}</h3>
      {list(org.requests.filter(x=>x.requested_by===account&&x.status==='approved'),r=><span>{r.document_id}</span>)}
    </>
  }

  if(tab==='files'){
    const matches=org.files.filter(f=>(!folder||f.folder_id===folder)&&(f.id+' '+(f.title||'')).toLowerCase().includes(query.toLowerCase().trim()))
    const doc=org.files.find(f=>f.id===file)
    const owners=org.owners.filter(o=>o.document_id===file).map(o=>o.user_id)
    return <>
      <h3>{t('File placement & restrictions','توزيع الملفات والقيود')}</h3>
      <p className="org-help">{t('Moving a document changes folder permissions for all its versions. Individual file grants stay in place.','نقل المستند يغيّر صلاحيات المجلد لكل إصداراته. تبقى المنح الفردية.')}</p>
      <div className="org-inline">
        <label>{t('Find a document','بحث عن مستند')}<input type="search" placeholder={t('Title or ID','العنوان أو الرقم')} value={query} onChange={e=>{search(e.target.value);mark([])}}/></label>
        <label>{folderLabel}<select value={folder} onChange={e=>{filter(e.target.value);mark([])}}><option value="">{t('All folders','كل المجلدات')}</option>{options(catalog.folders)}</select></label>
        {button(marked.length?t('Clear selection','إلغاء التحديد'):t('Select matches','تحديد النتائج'),()=>mark(marked.length?[]:matches.map(f=>f.id)))}
      </div>
      {marked.length>0&&<form className="org-inline" onSubmit={submit(({folder})=>{
        if(confirm(t('Move all selected documents to ','نقل كل المستندات المحددة إلى ')+folder+'?'))form('/admin/documents/move',{folder,ids:marked},'PUT',()=>mark([]))
      })}>{field('folder',t('Destination','الوجهة'),catalog.folders)}
        <button className="primary" disabled={busy}>{t('Move','نقل')} ({marked.length})</button></form>}
      {doc&&<div key={file} className="org-policy">
        <div className="row"><b>{file}</b>{button(t('Close','إغلاق'),()=>manage(''))}</div>
        <form key={file+owners.join('|')+doc.restricted} onSubmit={e=>{
          e.preventDefault();const f=new FormData(e.currentTarget)
          const restricted=f.has('restricted')
          if(doc.restricted&&!restricted&&!confirm(t('Restore access for all authorized folder readers?','إتاحة الملف لكل قراء المجلد المصرح لهم؟')))return
          mutate('/admin/documents/policy','PUT',{document_id:file,restricted,owners:f.getAll('owners')})
        }}>
          <label><input name="restricted" type="checkbox" defaultChecked={doc.restricted}/> {t('Restrict to individual grants','تقييد الوصول بمنح فردية')}</label>
          <label>{t('Approval owners · hold Ctrl for multiple','مسؤولو الموافقة · Ctrl لتحديد عدة أعضاء')}<select name="owners" multiple defaultValue={owners}>{options(catalog.users)}</select></label>
          <button className="primary" disabled={busy}>{save}</button>
        </form>
        <form className="org-inline" onSubmit={submit(a=>mutate('/admin/file-grants','POST',{...a,document_id:file}))}>
          {field('user_id',userLabel,catalog.users.filter(u=>u!==me.user_id))}
          <button disabled={busy} className="primary">{t('Grant file access','منح وصول للملف')}</button>
        </form>
      </div>}
      <div key={query+'|'+folder}>{list(matches,f=><><input type="checkbox" aria-label={f.id} checked={marked.includes(f.id)} onChange={e=>mark(e.target.checked?[...marked,f.id]:marked.filter(id=>id!==f.id))}/>
        <span>{f.title||t('Restricted document','مستند مقيّد')}<small>{f.id} · {f.folder_id} · {f.published?t('Published','منشور'):t('Unpublished','غير منشور')}</small></span>
        {button(t('Manage','إدارة'),()=>{manage(f.id);document.querySelector('.workspace').scrollTop=0})}</>)}</div>
    </>
  }
  if(tab==='requests')return <>
    <h3>{t('File requests and active grants','طلبات الملفات والمنح السارية')}</h3>
    {list(org.requests,r=>{
      const decide=choice=>mutate('/admin/requests/'+r.id+'?decision='+choice,'PUT')
      return <><span>{r.document_id}<small>{r.requested_by} · {r.status}</small></span>
        {r.status==='approved'?button(t('Revoke','إلغاء'),()=>decide('revoke')):r.requested_by===me.user_id?t('Needs another admin','بحاجة لمسؤول آخر'):<>
          {button(t('Approve','موافقة'),()=>decide('approve'))}{button(t('Reject','رفض'),()=>decide('reject'))}</>}</>
    })}
  </>
  return null
}
