import React,{useState} from 'react';

export default function Paged({rows,children,ar=false,size=8,latest=false}){
  const [index,jump]=useState(latest?null:0);
  const [limit,resize]=useState(size);
  const last=Math.max(0,Math.ceil(rows.length/limit)-1);
  const page=Math.min(index??last,last);
  const start=page*limit;
  const nav=<div className="steps" dir={ar?'rtl':'ltr'}>
    <span aria-live="polite">{start+1}–{Math.min(rows.length,start+limit)} / {rows.length}</span>
    <select aria-label={ar?'حجم الصفحة':'Page size'} value={limit} onChange={e=>{resize(+e.target.value);jump(0)}}>
      {[size,size*2,size*4].map(n=><option key={n}>{n}</option>)}
    </select>
    <button type="button" disabled={!page} aria-label={ar?'السابق':'Previous page'} onClick={()=>jump(page-1)}>‹</button>
    <select aria-label={ar?'الصفحة':'Page number'} value={page} onChange={e=>jump(+e.target.value)}>
      {Array.from({length:last+1},(_,i)=><option value={i} key={i}>{i+1}</option>)}
    </select>
    <button type="button" disabled={page===last} aria-label={ar?'التالي':'Next page'} onClick={()=>jump(latest&&page+1===last?null:page+1)}>›</button>
  </div>;
  return <>{rows.length>size&&nav}{rows.slice(start,start+limit).map((r,i)=>children(r,i+start))}</>
}
