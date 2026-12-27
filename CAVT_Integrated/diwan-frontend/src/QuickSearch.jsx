import React, {useEffect, useRef, useState} from 'react'
import {api} from './api'
import {Close, FileText, MessageSquareText, Search, Arrow} from './icons'

export const matchesChat=(chat,q)=>[chat.title,...chat.turns.flatMap(t=>[t.question,t.answer])]
  .some(value=>value?.toLowerCase().includes(q.trim().toLowerCase()))

export default function QuickSearch({ar,nav,chats,go,openChat,close,busy}){
  const dialog=useRef(null)
  const [query,type]=useState(''), [index,select]=useState(0)
  const [docs,setDocs]=useState(null), [error,fail]=useState('')
  useEffect(()=>{
    const node=dialog.current
    node.showModal()
    api('/documents').then(setDocs).catch(e=>{setDocs([]);fail(e.message)})
    return ()=>node.close()
  },[])
  const q=query.trim().toLowerCase()
  const matching=(docs||[]).filter(d=>(d.id+' '+d.title).toLowerCase().includes(q))
  const files=matching.map(d=>({icon:FileText,label:d.title,note:d.id,action:()=>go('docs',d)}))
  const results=[
    ...files.filter(f=>f.note.toLowerCase()===q),
    ...nav.filter(n=>n.label.toLowerCase().includes(q)).map(n=>({...n,action:()=>go(n.id)})),
    ...(!busy&&docs?chats.filter(c=>c.revision&&matchesChat(c,q)).slice(0,5).map(c=>({
      icon:MessageSquareText,label:c.title,note:ar?'محادثة':'Chat',action:()=>openChat(c)
    })):[]),
    ...files.filter(f=>f.note.toLowerCase()!==q).slice(0,12)
  ]
  const active=Math.max(0,Math.min(index,results.length-1))
  function run(item){if(item){close();item.action()}}
  function key(e){
    if(e.key==='Enter'){e.preventDefault();run(results[active])}
    if(!results.length||!['ArrowUp','ArrowDown'].includes(e.key))return
    e.preventDefault()
    const next=(active+(e.key==='ArrowUp'?-1:1)+results.length)%results.length
    select(next)
    dialog.current.querySelectorAll('.hit')[next]?.scrollIntoView({block:'nearest'})
  }
  const label=ar?'بحث في مساحة العمل':'Search workspace'
  return <dialog ref={dialog} className="palette" aria-label={label} onCancel={close}
    onClick={e=>{if(e.target===dialog.current)close()}}>
    <div>
      <div className="find-row"><Search size={21}/>
        <input autoFocus aria-label={label} placeholder={ar?'صفحات ومحادثات ومستندات…':'Pages, chats and documents…'}
          onKeyDown={key} value={query} onChange={e=>{type(e.target.value);select(0);dialog.current.querySelector('.hits').scrollTop=0}}/>
        <button className="icon-btn" aria-label={ar?'إغلاق':'Close'} onClick={close}><Close/></button>
      </div>
      <div className="hits">
        {error&&<p role="alert">{error}</p>}
        {!docs&&<p role="status">{ar?'جارٍ البحث…':'Searching…'}</p>}
        {docs&&!results.length&&<p>{ar?'لا توجد نتائج':'No matches found'}</p>}
        {results.map((item,i)=><button key={i} className={'hit '+(active===i?'highlight':'')}
          onClick={()=>run(item)} onFocus={()=>select(i)}>
          <item.icon/><span dir="auto">{item.label}</span><small>{item.note}</small><Arrow className="forward" size={15}/>
        </button>)}
      </div>
    </div>
  </dialog>
}

