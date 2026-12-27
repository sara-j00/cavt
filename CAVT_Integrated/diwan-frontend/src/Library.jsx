import React,{useState} from 'react';
import './Library.css';

import {FileText, Lines, Calendar, ClipboardList} from './icons';

function DocumentIcon({id}){
  const [Icon,tone]=id.endsWith('-COST')?[Lines,'green']:id.endsWith('-MIN')?[ClipboardList,'purple']:
    id.endsWith('-IN')?[Calendar,'orange']:[FileText,'red'];
  return <span className={'lib-file '+tone}><Icon size={20}/></span>
}

function Icon({name}){
  const paths={
    list:'M4 6h2m4 0h10M4 12h2m4 0h10M4 18h2m4 0h10',
    grid:'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z',
    find:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6',
    file:'M5 3h9l5 5v13H5zM14 3v6h5M9 13h6M9 17h4'
  };
  return <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]}/></svg>
}

export default function Library({docs,t,open,create,busy,hidden}){
  const [view,setView]=useState(()=>localStorage.getItem('diwan.view')==='grid'?'grid':'list');
  const [size,setSize]=useState(()=>Number(localStorage.getItem('diwan.size'))||12);
  const [query,search]=useState('');
  const [sort,order]=useState('id');
  const [page,setPage]=useState(1);
  const rows=docs.filter(d=>(d.id+' '+d.title).toLowerCase().includes(query.trim().toLowerCase()));
  if(sort!=='id') rows.sort((a,b)=>a.title.localeCompare(b.title,undefined,{numeric:true})*(sort==='asc'?1:-1));
  const pages=Math.max(1,Math.ceil(rows.length/size)), current=Math.min(page,pages), start=(current-1)*size;
  const move=(n,e)=>{setPage(n);e.currentTarget.closest('.workspace').scrollTop=0};
  const pager=<div className="lib-pages">
    <span aria-live="polite">{rows.length?start+1:0}–{Math.min(start+size,rows.length)} {t('of','من')} {rows.length}</span>
    {pages>1&&<div>
      <button disabled={current===1} onClick={e=>move(current-1,e)}>{t('Previous','السابق')}</button>
      {Array.from({length:pages},(_,i)=>i+1).map(n=>n===1||n===pages||Math.abs(current-n)<=1?
        <button key={n} aria-current={n===current?'page':undefined} onClick={e=>move(n,e)}>{n}</button>:
        Math.abs(current-n)===2?<span key={n}>…</span>:null)}
      <button disabled={current===pages} onClick={e=>move(current+1,e)}>{t('Next','التالي')}</button>
    </div>}
  </div>;
  return <section className="library" hidden={hidden}>
    <div className="lib-top"><h2>{t('Published documents','المستندات المنشورة')} <small>{docs.length}</small></h2>
      {create&&<button className="primary" onClick={create}>＋ {t('New document','مستند جديد')}</button>}
    </div>
    <div className="lib-bar">
      <label><Icon name="find"/><input type="search" placeholder={t('Find by title or ID','ابحث بالعنوان أو الرقم')} value={query} onChange={e=>{search(e.target.value);setPage(1)}}/></label>
      <select aria-label={t('Sort by','ترتيب حسب')} value={sort} onChange={e=>{order(e.target.value);setPage(1)}}>
        <option value="id">{t('Document ID','رقم المستند')}</option><option value="asc">{t('Title A–Z','العنوان تصاعدياً')}</option><option value="desc">{t('Title Z–A','العنوان تنازلياً')}</option>
      </select>
      <select aria-label={t('Per page','عدد النتائج')} value={size} onChange={e=>{setSize(+e.target.value);setPage(1);localStorage.setItem('diwan.size',e.target.value)}}>
        {[12,24,48].map(n=><option key={n} value={n}>{n} {t('per page','في الصفحة')}</option>)}
      </select>
      <div className="lib-modes">{['list','grid'].map((v,i)=>{
        const title=i?t('Medium icons','أيقونات متوسطة'):t('Detailed list','قائمة تفصيلية');
        return <button key={v} aria-label={title} title={title} aria-pressed={view===v} onClick={()=>{setView(v);localStorage.setItem('diwan.view',v)}}><Icon name={v}/></button>
      })}</div>
    </div>
    {pager}
    {!rows.length&&<div className="lib-empty">{t('No matching documents','لا توجد مستندات مطابقة')} {query&&<button onClick={()=>search('')}>{t('Clear search','مسح البحث')}</button>}</div>}
    <div className={'lib-results '+view}>
      {rows.slice(start,start+size).map(d=><button key={d.id} disabled={busy} onClick={()=>open(d.id)}>
        <DocumentIcon id={d.id}/>
        <strong><span dir="auto">{d.title}</span></strong><bdi>{d.id}</bdi><span className="lib-version">{d.version}</span>
      </button>)}
    </div>
    {pages>1&&pager}
  </section>
}
