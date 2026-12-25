import React, { useState } from 'react';
import { AR, STATUS, status } from './ManagerDashboard';

const ME = 'mamon';
export default function AdminDashboard({ lang, t, users, setUsers, resources, grants, setGrants, requests, setRequests, log, setLog, openManager }) {
  const ar = lang === 'ar', L = (e, a) => ar ? a : e, v = x => ar ? AR[x] || x : x;
  const when = x => new Date(x).toLocaleString(ar ? 'ar-JO' : 'en-GB', { dateStyle:'medium', timeStyle:'short' });
  const [tab, setTab] = useState('overview');
  const [q, setQ] = useState('');
  const [nu, setNu] = useState(null); // new user form
  const blankUser = { name:'', empId:'', dept:'', newDept:'', access:{} };
  const depts = [...new Set(['IT', 'Finance', 'Training', ...users.map(u => u.dept).filter(Boolean)])];
  const [modal, setModal] = useState(null); // { user } | { resource }
  const [f, setF] = useState({ user:'', action:'', from:'' });
  const go = id => { setTab(id); setQ(''); };
  const has = s => s.toLowerCase().includes(q.toLowerCase());
  const record = (action, user, resource = '—') => setLog(l => [{ actor:ME, action, user, resource, at:Date.now() }, ...l]);
  const activeUser = n => users.some(u => u.name === n && u.active);
  const state = g => activeUser(g.user) ? status(g) : 'off';
  const pill = g => { const [e, a, background, color] = STATUS[state(g)]; return <span className="pill" style={{ background, color }}>{L(e, a)}</span>; };
  const roleName = r => ({ user:t.normal, manager:t.manager, admin:t.admin })[r];
  const pending = requests.filter(r => r.status === 'Pending');
  const expiring = grants.filter(g => state(g) === 'soon');
  const holders = r => [...new Set(grants.filter(g => g.resource === r && !['expired','off'].includes(state(g))).map(g => g.user))];

  const table = (heads, rows) => rows.length ? <div className="table-wrap"><table><thead><tr>{heads.map(h => <th key={h}>{h}</th>)}</tr></thead><tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody></table></div> : <p className="muted">{L('Nothing to show', 'لا يوجد ما يُعرض')}</p>;
  const search = <div className="search-box"><input value={q} onChange={e => setQ(e.target.value)} placeholder={L('Search', 'بحث')} /></div>;
  const link = (label, click) => <button className="text-btn" onClick={click}>{label}</button>;
  const logTable = list => table([L('By','المنفّذ'), L('Action','العملية'), t.recipient, t.resource, L('Time','الوقت')], list.map(e => [e.actor, v(e.action), e.user, v(e.resource), when(e.at)]));
  const grantTable = list => table([t.recipient, t.resource, t.permission, t.duration, t.expiry, L('Status','الحالة')], list.map(g => [g.user, v(g.resource), v(g.permission), v(g.duration), g.expiry ? when(g.expiry) : '—', pill(g)]));

  const validName = (n, old) => {
    if (!n) return false;
    if (users.some(u => u.name !== old && u.name.toLowerCase() === n.toLowerCase())) { window.alert(L('This name already exists', 'الاسم موجود مسبقاً')); return false; }
    return true;
  };
  const setAccess = (r, patch) => setNu(x => ({ ...x, access:{ ...x.access, [r]:{ Read:false, Download:false, expiry:'', ...x.access[r], ...patch } } }));
  function addUser(e) {
    e.preventDefault();
    const n = nu.name.trim().replace(/\s+/g, ' ');
    const empId = nu.empId.trim();
    const dept = (nu.dept === '__new' ? nu.newDept : nu.dept).trim();
    if (n.split(' ').length < 4) return window.alert(L('Enter the full four-part name', 'اكتب الاسم الرباعي كاملاً'));
    if (users.some(u => u.empId === empId)) return window.alert(L('This employee number already exists', 'الرقم الوظيفي مستخدم مسبقاً'));
    if (!dept || !validName(n)) return;
    const added = Object.entries(nu.access).flatMap(([resource, a]) => ['Read', 'Download'].filter(p => a[p]).map(permission =>
      ({ user:n, resource, permission, duration:a.expiry ? 'Temporary' : 'Permanent', expiry:a.expiry })));
    if (added.some(g => g.expiry && !(new Date(g.expiry) > Date.now()))) return window.alert(L('Choose a future expiration date', 'اختر تاريخ انتهاء مستقبلياً'));
    setUsers(us => [...us, { name:n, empId, dept, role:'user', active:true }]);
    setGrants(gs => [...gs, ...added]);
    record('Add user', n);
    added.forEach(g => record('Grant', n, g.resource));
    setNu(null);
  }
  function rename(old) {
    const n = window.prompt(L('New name', 'الاسم الجديد'), old)?.trim();
    if (n === old || !validName(n, old)) return;
    const swap = list => list.map(x => x.user === old ? { ...x, user:n } : x);
    setUsers(us => us.map(u => u.name === old ? { ...u, name:n } : u));
    setGrants(swap); setRequests(swap);
    record('Rename user', `${old} → ${n}`);
  }
  function toggle(u) {
    if (!window.confirm(u.active ? L(`Disable ${u.name}?`, `تعطيل ${u.name}؟`) : L(`Enable ${u.name}?`, `تفعيل ${u.name}؟`))) return;
    setUsers(us => us.map(x => x.name === u.name ? { ...x, active:!x.active } : x));
    record(u.active ? 'Disable user' : 'Enable user', u.name);
  }
  function setRole(u, role) {
    if (!window.confirm(L(`Make ${u.name}: ${roleName(role)}?`, `تغيير دور ${u.name} إلى ${roleName(role)}؟`))) return;
    setUsers(us => us.map(x => x.name === u.name ? { ...x, role } : x));
    record('Change role', u.name);
  }

  const shownLog = log.filter(e => (!f.user || e.user === f.user) && (!f.action || e.action === f.action) && (!f.from || e.at >= new Date(f.from + 'T00:00').getTime()));
  function exportCsv() {
    const cell = x => `"${String(x).replace(/^[=+\-@]/, "'$&").replace(/"/g, '""')}"`;
    const rows = [[L('By','المنفّذ'), L('Action','العملية'), t.recipient, t.resource, L('Time','الوقت')], ...shownLog.map(e => [e.actor, v(e.action), e.user, v(e.resource), when(e.at)])];
    const url = URL.createObjectURL(new Blob(['\ufeff' + rows.map(r => r.map(cell).join(',')).join('\r\n')], { type:'text/csv;charset=utf-8' }));
    Object.assign(document.createElement('a'), { href:url, download:'diwan-audit.csv' }).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  const select = (key, label, values) => <select aria-label={label} value={f[key]} onChange={e => setF({ ...f, [key]:e.target.value })}><option value="">{label}</option>{[...new Set(values)].map(x => <option key={x} value={x}>{v(x)}</option>)}</select>;

  const tabs = [['overview',t.overview], ['users',t.users], ['roles',t.roles], ['permissions',t.permissions], ['data',t.data], ['audit',t.audit]];
  return <div className="dashboard">
    <h1>{t.adminPanel}</h1>
    <div className="banner">{L('Demo data only. Changes are lost on refresh and are not enforced by a backend.', 'بيانات تجريبية فقط. التغييرات تضيع عند تحديث الصفحة ولا يفرضها الخادم.')}</div>
    <div className="tabs">{tabs.map(([id, label]) => <button key={id} className={tab === id ? 'active' : ''} onClick={() => go(id)}>{label}</button>)}</div>

    {tab === 'overview' && <>
      <div className="stats">{[['users',t.users,users.length], ['data',t.data,resources.length], ['requests',t.requests,pending.length]].map(([id, label, n]) =>
        <button className="stat" key={id} onClick={() => id === 'requests' ? openManager('requests') : go(id)}><span>{label}</span><strong>{n}</strong></button>)}</div>
      <div className="panel admin-gap"><h3>{L('Needs action', 'بحاجة لإجراء')}</h3>
        {!pending.length && !expiring.length && <p className="muted">{L('Nothing needs action', 'لا يوجد ما يحتاج إجراء')}</p>}
        {pending.map((r, i) => <p key={'r' + i}>{link(`${L('Pending request','طلب معلّق')}: ${r.user}، ${v(r.resource)}`, () => openManager('requests'))}</p>)}
        {expiring.map((g, i) => <p key={'g' + i}>{link(`${L('Expiring soon','قربت تنتهي')}: ${g.user}، ${v(g.resource)} (${when(g.expiry)})`, () => openManager('grants'))}</p>)}
      </div>
      <div className="panel admin-gap"><h3>{L('Last 5 actions', 'آخر 5 عمليات')}</h3>{logTable(log.slice(0, 5))}</div>
    </>}

    {tab !== 'overview' && <div className="panel">
      {['users','roles','permissions','data'].includes(tab) && search}
      {tab === 'users' && <>
        <div className="admin-bar"><button className="primary" onClick={() => setNu(blankUser)}>{L('Add user', 'إضافة مستخدم')}</button></div>
        {table([t.recipient, L('Employee no.','الرقم الوظيفي'), L('Department','القسم'), t.roles, L('Status','الحالة'), L('Actions','الإجراءات')], users.filter(u => has(`${u.name} ${u.empId || ''} ${u.dept || ''}`)).map(u =>
          [link(u.name, () => setModal({ user:u.name })), u.empId || '—', u.dept || '—', roleName(u.role), u.active ? L('Active','فعّال') : L('Disabled','معطّل'),
            u.name === ME ? L('Your account','حسابك') : <>{link(L('Edit','تعديل'), () => rename(u.name))}{link(u.active ? L('Disable','تعطيل') : L('Enable','تفعيل'), () => toggle(u))}</>]))}
      </>}
      {tab === 'roles' && <>
        <div className="stats admin-gap">{['user','manager','admin'].map(r => <div className="stat" key={r}><span>{roleName(r)}</span><strong>{users.filter(u => u.role === r).length}</strong></div>)}</div>
        {table([t.recipient, t.roles], users.filter(u => has(u.name)).map(u => [u.name,
          <select disabled={u.name === ME || !u.active} value={u.role} onChange={e => setRole(u, e.target.value)}>{['user','manager','admin'].map(r => <option key={r} value={r}>{roleName(r)}</option>)}</select>]))}
      </>}
      {tab === 'permissions' && grantTable(grants.filter(g => has(`${g.user} ${g.resource} ${v(g.resource)}`)))}
      {tab === 'data' && <>
        <button className="outline admin-gap" disabled title={t.uploadMsg}>{t.upload}</button>
        {table([t.resource, L('File type','نوع الملف'), L('Confidentiality','مستوى السرية'), L('Who has access','مين بيوصل')], resources.filter(r => has(`${r.name} ${v(r.name)}`)).map(r =>
          [v(r.name), r.type, r.level === 'public' ? L('Public','عام') : L('Restricted','مقيّد'), link(holders(r.name).length, () => setModal({ resource:r.name }))]))}
      </>}
      {tab === 'audit' && <>
        <div className="admin-bar">{select('user', t.recipient, log.map(e => e.user))}{select('action', L('Action','العملية'), log.map(e => e.action))}
          <input type="date" aria-label={L('From date','من تاريخ')} title={L('From date','من تاريخ')} value={f.from} onChange={e => setF({ ...f, from:e.target.value })} />
          <button className="outline" disabled={!shownLog.length} onClick={exportCsv}>{L('Export CSV','تصدير CSV')}</button></div>
        {logTable(shownLog)}
      </>}
    </div>}

    {nu && <div className="modal-backdrop"><form className="modal admin-modal grant-form" role="dialog" aria-modal="true" onSubmit={addUser}>
      <h2>{L('Add user', 'إضافة مستخدم')}</h2>
      <label>{L('Full name (four parts)', 'الاسم الرباعي')}<input required autoFocus maxLength={80} value={nu.name} onChange={e => setNu({ ...nu, name:e.target.value })} /></label>
      <label>{L('Employee number', 'الرقم الوظيفي')}<input required inputMode="numeric" pattern="[0-9]+" maxLength={12} value={nu.empId} onChange={e => setNu({ ...nu, empId:e.target.value })} /></label>
      <label>{L('Department', 'القسم')}<select required value={nu.dept} onChange={e => setNu({ ...nu, dept:e.target.value })}><option value="">{L('Choose', 'اختر')}</option>{depts.map(d => <option key={d} value={d}>{d}</option>)}<option value="__new">{L('+ New department', '+ قسم جديد')}</option></select></label>
      {nu.dept === '__new' && <label>{L('New department name', 'اسم القسم الجديد')}<input required maxLength={40} value={nu.newDept} onChange={e => setNu({ ...nu, newDept:e.target.value })} /></label>}
      <h3>{L('File access', 'صلاحيات الملفات')}</h3>
      {resources.map(r => { const a = nu.access[r.name] || {}; return <div className="access-row" key={r.name}>
        <b>{v(r.name)}</b>
        {['Read', 'Download'].map(p => <label key={p}><input type="checkbox" checked={!!a[p]} onChange={e => setAccess(r.name, { [p]:e.target.checked })} />{v(p)}</label>)}
        {(a.Read || a.Download) && <label>{L('Expires (optional)', 'تنتهي في (اختياري)')}<input type="datetime-local" value={a.expiry} onChange={e => setAccess(r.name, { expiry:e.target.value })} /></label>}
      </div>; })}
      <div className="row"><button type="button" className="outline" onClick={() => setNu(null)}>{L('Cancel', 'إلغاء')}</button><button className="primary">{L('Add user', 'إضافة مستخدم')}</button></div>
    </form></div>}

    {modal && <div className="modal-backdrop" onClick={() => setModal(null)}><section className="modal admin-modal" role="dialog" aria-modal="true" onClick={e => e.stopPropagation()}>
      <div className="row"><h2>{modal.user || v(modal.resource)}</h2><button className="icon-btn" onClick={() => setModal(null)}>×</button></div>
      {modal.user ? <>
        <p>{roleName(users.find(u => u.name === modal.user)?.role)}</p>
        <h3>{t.permissions}</h3>{grantTable(grants.filter(g => g.user === modal.user))}
        <h3>{t.requests}</h3>{table([t.resource, L('Status','الحالة'), L('Date','التاريخ')], requests.filter(r => r.user === modal.user).map(r => [v(r.resource), v(r.status), when(r.at)]))}
        <h3>{t.audit}</h3>{logTable(log.filter(e => e.user === modal.user || e.actor === modal.user))}
      </> : table([t.recipient], holders(modal.resource).map(n => [n]))}
    </section></div>}
  </div>;
}
