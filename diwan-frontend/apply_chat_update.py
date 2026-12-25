from pathlib import Path
import sys
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path.cwd()
js=root/'src'/'main.jsx'; css=root/'src'/'style.css'
if not js.exists() or not css.exists(): raise SystemExit('Run inside diwan-frontend or pass its folder as argument.')
s=js.read_text(encoding='utf-8')
if 'chat-feature-update-v1' in s: raise SystemExit('Update already applied.')
def replace(old,new):
 global s
 if old not in s: raise SystemExit('Could not match original component. Use the Diwan_CAVT_RAG_Integrated version. Missing: '+old[:90])
 s=s.replace(old,new,1)
# Data model, conversation list operations
replace("const starter = () => ({ id:mkSession(), turns:[], title:'' });", "const starter = () => ({ id:mkSession(), turns:[], title:'', pinned:false }); // chat-feature-update-v1")
replace(" const [selectedSource,setSelectedSource]=useState(null);", """ const [selectedSource,setSelectedSource]=useState(null);
 const [showNotifications,setShowNotifications]=useState(false);
 const [chatNotifications,setChatNotifications]=useState([]);
 const [editingQuestion,setEditingQuestion]=useState(null);
 const [sourceAction,setSourceAction]=useState('');
 const [showRequest,setShowRequest]=useState(false);
 const [requestReason,setRequestReason]=useState('');
 const [showUpload,setShowUpload]=useState(false);
 const [uploadFile,setUploadFile]=useState(null);""")
replace(" function logout(){", """ function renameChat(id){const c=conversations.find(x=>x.id===id);if(!c)return;const title=prompt(lang==='ar'?'اسم المحادثة الجديد':'Rename conversation',c.title||'New conversation');if(title?.trim())setConversations(cs=>cs.map(x=>x.id===id?{...x,title:title.trim().slice(0,80)}:x));}
 function deleteChat(id){if(!confirm(lang==='ar'?'هل تريد حذف المحادثة؟':'Delete this conversation?'))return;const remaining=conversations.filter(c=>c.id!==id);if(remaining.length){setConversations(remaining);if(activeId===id)setCurrent(remaining[0].id);}else{const c=starter();setConversations([c]);setCurrent(c.id);}setError('');}
 function pinChat(id){setConversations(cs=>cs.map(c=>c.id===id?{...c,pinned:!c.pinned}:c));}
 function editQuestion(index){const turn=active.turns[index];if(!turn||busy)return;setEditingQuestion({index,text:turn.question});}
 async function resendEdited(e){e.preventDefault();const q=editingQuestion?.text.trim();if(!q||busy)return;
 // Branch the conversation at the edited question to avoid displaying stale later answers.
 const id=activeId, previous=active.turns.slice(0,editingQuestion.index);
 setConversations(cs=>cs.map(c=>c.id===id?{...c,turns:[...previous,{question:q,answer:null,sources:[],status:'loading'}]}:c));
 setEditingQuestion(null);setError('');setBusy(true);const abort=new AbortController();abortRef.current=abort;
 // A fresh session avoids carrying context from the discarded branch in server memory.
 const freshSession=mkSession();
 setConversations(cs=>cs.map(c=>c.id===id?{...c,backendSession:freshSession}:c));
 try{const result=await askRag(q,freshSession,abort.signal);setConversations(cs=>cs.map(c=>c.id===id?{...c,turns:c.turns.map((turn,i)=>i===previous.length?{...turn,answer:result.answer,sources:result.sources,status:'done'}:turn)}:c));}
 catch(err){if(err.name!=='AbortError'){setError(err.message);setConversations(cs=>cs.map(c=>c.id===id?{...c,turns:c.turns.map((turn,i)=>i===previous.length?{...turn,status:'error'}:turn)}:c));}}
 finally{setBusy(false);abortRef.current=null;}
 }
 function logout(){""")
replace("const result=await askRag(q,id,abort.signal);", "const result=await askRag(q,active.backendSession||id,abort.signal);")
# New conversation list actions
replace("conversations.filter(c=>c.title.toLowerCase().includes(filter.toLowerCase())).map(c=>", "conversations.filter(c=>c.title.toLowerCase().includes(filter.toLowerCase())).sort((a,b)=>Number(b.pinned)-Number(a.pinned)).map(c=>")
replace("<span>{c.title||t.new}</span></button>", """<span>{c.pinned?'📌 ':''}{c.title||t.new}</span></button><div className="history-actions"><button title={lang==='ar'?'تثبيت':'Pin'} onClick={()=>pinChat(c.id)}>📌</button><button title={lang==='ar'?'إعادة تسمية':'Rename'} onClick={()=>renameChat(c.id)}>✎</button><button title={lang==='ar'?'حذف':'Delete'} onClick={()=>deleteChat(c.id)}>×</button></div>""")
# The above creates siblings inside map and needs a Fragment wrapper.
replace(".map(c=><button className={'history-item '", ".map(c=><React.Fragment key={c.id}><button className={'history-item '")
replace("</button></div>)}</div><div className=\"history-footer\">", "</button></div></React.Fragment>)}</div><div className=\"history-footer\">")
# Larger, visible composer; elevated on new chat
replace('className="composer-area"','className={"composer-area "+(active.turns.length===0?"composer-new":"")}')
replace('<input value={question} onChange={e=>setQuestion(e.target.value)} placeholder={t.question} disabled={busy} aria-label={t.question}/>','<textarea rows={2} value={question} onChange={e=>setQuestion(e.target.value)} placeholder={t.question} disabled={busy} aria-label={t.question} onKeyDown={e=>{if(e.key===\'Enter\'&&!e.shiftKey){e.preventDefault();e.currentTarget.form?.requestSubmit()}}}/>')
# Editing question and dialog
replace('<div className="bubble user-bubble">{turn.question}</div>', '''<div className="user-question-wrap"><div className="bubble user-bubble">{turn.question}</div><button className="edit-question-btn" disabled={busy} onClick={()=>editQuestion(i)}>{lang==='ar'?'✎ تعديل السؤال':'✎ Edit question'}</button></div>''')
# Header actions and new panels
replace("{iconButton(Bell,t.notifications,()=>toast(t.notLive))}","{iconButton(Bell,t.notifications,()=>setShowNotifications(v=>!v))}")
replace("{iconButton(UserRound,t.my,()=>toast(t.notLive))}","{iconButton(UserRound,t.my,()=>toast(t.notLive))}")
replace('<div className="chat-top"><div className="assistant-avatar">','<div className="chat-top"><div className="assistant-avatar">')
replace('<span className="chip">CAVT</span></div><div className="chat-scroll"', '''<button className="upload-control" onClick={()=>setShowUpload(true)}>{lang==='ar'?'📎 رفع مستند':'📎 Upload document'}</button><span className="chip">CAVT</span></div><div className="chat-scroll"''')
replace("{selectedSource&&<div className=\"modal-backdrop\"", """{showNotifications&&<div className="modal-backdrop" onClick={()=>setShowNotifications(false)}><section className="modal" onClick={e=>e.stopPropagation()} role="dialog" aria-modal="true"><div className="row"><h2>{t.notifications}</h2><button className="icon-btn" onClick={()=>setShowNotifications(false)}>×</button></div><p className="muted">{lang==='ar'?'الإشعارات الفعلية تحتاج API من الخادم. ستظهر هنا الموافقات والرفض وانتهاء الصلاحيات.':'Live notifications need a backend API. Access approvals, denials, and expirations will appear here.'}</p>{chatNotifications.map((n,i)=><p key={i} className="notification-item">{n}</p>)}</section></div>}
 {editingQuestion&&<div className="modal-backdrop" onClick={()=>setEditingQuestion(null)}><form className="modal" onSubmit={resendEdited} onClick={e=>e.stopPropagation()}><h2>{lang==='ar'?'تعديل السؤال':'Edit question'}</h2><textarea className="dialog-textarea" autoFocus value={editingQuestion.text} onChange={e=>setEditingQuestion(v=>({...v,text:e.target.value}))}/><div className="row"><button type="button" className="outline" onClick={()=>setEditingQuestion(null)}>{lang==='ar'?'إلغاء':'Cancel'}</button><button className="primary" disabled={!editingQuestion.text.trim()}>{lang==='ar'?'إعادة إرسال':'Resend'}</button></div><p className="muted tiny">{lang==='ar'?'ستتم إزالة الإجابات اللاحقة وإعادة السؤال بجلسة جديدة.':'Later answers will be removed and the edited question will use a fresh backend session.'}</p></form></div>}
 {showUpload&&<div className="modal-backdrop" onClick={()=>setShowUpload(false)}><section className="modal" onClick={e=>e.stopPropagation()}><div className="row"><h2>{t.upload}</h2><button className="icon-btn" onClick={()=>setShowUpload(false)}>×</button></div><p className="muted">{t.uploadMsg}</p><input type="file" accept=".pdf,.md" disabled title={t.uploadMsg}/><p className="muted tiny">{lang==='ar'?'سيُفعّل الرفع فقط بعد إضافة صلاحيات الرفع على الخادم.':'Upload is disabled until server-side upload permissions are implemented.'}</p></section></div>}
 {selectedSource&&<div className="modal-backdrop\"""")
# fix accidental quote from replacement above if present
s=s.replace('className="modal-backdrop""','className="modal-backdrop"')
# Source dialog clearly represents snippet and not actual file

# access request UI placeholder
replace("<p className=\"muted tiny\">{t.downloadNote}</p></section></div>", """<p className="muted tiny">{t.downloadNote}</p><button className="outline" onClick={()=>{setSelectedSource(null);setShowRequest(true)}}>{t.request}</button></section></div>""")
replace("{notice&&<div className=\"toast\"", """{showRequest&&<div className="modal-backdrop" onClick={()=>setShowRequest(false)}><section className="modal" onClick={e=>e.stopPropagation()}><h2>{t.request}</h2><p className="muted">{t.requestMsg}</p><textarea className="dialog-textarea" placeholder={lang==='ar'?'سبب الطلب':'Reason for access'} value={requestReason} onChange={e=>setRequestReason(e.target.value)}/><div className="row"><button className="outline" onClick={()=>setShowRequest(false)}>{lang==='ar'?'إغلاق':'Close'}</button><button className="primary" disabled title={t.requestMsg}>{lang==='ar'?'إرسال الطلب':'Submit request'}</button></div></section></div>}{notice&&<div className="toast""")
# avoid malformed syntax
s=s.replace('className="toast""','className="toast"')
js.write_text(s,encoding='utf-8')
css.write_text(css.read_text(encoding='utf-8')+'''\n/* Chatbot review updates */
.history-actions{display:flex;justify-content:flex-end;gap:4px;padding:0 8px 8px;margin-top:-4px}
.history-actions button{border:0;background:#fff;color:#8e929a;border-radius:7px;padding:5px 9px;font-size:14px}
.history-actions button:hover{background:#fbeaec;color:#a91722}
.composer-area{background:#fff;position:relative;z-index:1}
.composer-area.composer-new{border-top:2px solid #e9c0c4;background:#fff8f9;box-shadow:0 -8px 35px #ad172111}
.composer{align-items:flex-end;border:2px solid #d7d9df;box-shadow:0 8px 28px #24293015}
.composer:focus-within{border-color:#ad1721;box-shadow:0 0 0 4px #ad172113}
.composer textarea{border:0;outline:0;resize:vertical;min-height:62px;max-height:160px;flex:1;min-width:0;padding:13px 11px;font:inherit;font-size:15px;background:transparent;color:#252830}
.composer textarea::placeholder{color:#777b84}
.user-question-wrap{display:flex;flex-direction:column;align-items:flex-end;gap:5px}
.edit-question-btn{border:0;background:transparent;color:#8c9098;font-size:12px;padding:5px 9px}
.edit-question-btn:hover{color:#a71721}
.upload-control{border:1px solid #e5c9cc;border-radius:9px;color:#a71721;background:#fff;padding:9px;font-size:12px}
.dialog-textarea{display:block;width:100%;min-height:125px;resize:vertical;border:1px solid #dcdfe5;border-radius:11px;padding:14px;margin:18px 0;font:inherit;line-height:1.6}
.notification-item{background:#f7f8fa;border:1px solid #e6e8ed;border-radius:9px;padding:11px}
@media(max-width:740px){.chat-top{flex-wrap:wrap}.upload-control{font-size:11px}.composer textarea{min-height:55px}}
''',encoding='utf-8')
print('Chatbot UI updated. Run npm.cmd run dev.')
