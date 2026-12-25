import React, { useState } from 'react';
import { Database, LockKeyhole } from './icons';

const PERMS = ['Read','Download'];
export const AR = { 'Add user':'إضافة مستخدم', 'Rename user':'تعديل مستخدم', 'Disable user':'تعطيل مستخدم', 'Enable user':'تفعيل مستخدم', 'Change role':'تغيير دور', Permanent:'دائمة', Temporary:'مؤقتة', Servers:'الخوادم', Network:'الشبكات', 'Finance / Budget (section)':'المالية / الميزانية (قسم)', Read:'قراءة', Download:'تنزيل', Manage:'إدارة', Pending:'معلّق', Approved:'مقبول', Rejected:'مرفوض', Grant:'منح', Revoke:'إلغاء', Edit:'تعديل', Approve:'موافقة', Reject:'رفض' };
const soon = 7 * 864e5;
export const status = g => g.duration !== 'Temporary' ? 'active' : new Date(g.expiry) <= Date.now() ? 'expired' : new Date(g.expiry) - Date.now() <= soon ? 'soon' : 'active';
export const STATUS = { off:['Suspended','موقوفة','#eeeff2','#666b75'], active:['Active','فعّالة','#edf7f1','#2f7049'], soon:['Expiring soon','قربت تنتهي','#fff4e0','#8a5a12'], expired:['Expired','منتهية','#fdecec','#a41420'] };

export default function ManagerDashboard({ lang, t, grants, setGrants, requests, setRequests, log, setLog, toast, users, resources, initialTab }) {
  const USERS = users.filter(u => u.active).map(u => u.name);
  const RESOURCES = resources.map(r => r.name);
  const ar = lang === 'ar';
  const L = (en, a) => ar ? a : en;
  const v = x => ar ? AR[x] || x : x;
  const when = x => new Date(x).toLocaleString(ar ? 'ar-JO' : 'en-GB', { dateStyle:'medium', timeStyle:'short' });
  const blank = { user:USERS[0], resource:RESOURCES[0], permission:'Read', duration:'Permanent', expiry:'' };
  const [tab, setTab] = useState(initialTab || 'managed');
  const [form, setForm] = useState(blank);
  const [dialog, setDialog] = useState(null); // { type:'approve'|'edit', index, data }
  const [search, setSearch] = useState('');
  const [resourceFilter, setResourceFilter] = useState('');
  const pending = requests.filter(r => r.status === 'Pending').length;

  const record = (action, x) => setLog(l => [{ actor:'mamon', action, user:x.user, resource:x.resource, at:Date.now() }, ...l]);
  // Returns an error message, or '' when the grant is valid.
  const check = (g, skip = -1) => {
    if (!USERS.includes(g.user)) return L('This user is disabled','هذا المستخدم معطّل');
    if (g.duration === 'Temporary' && !(new Date(g.expiry) > Date.now())) return L('Choose a future expiration date','اختر تاريخ انتهاء مستقبلياً');
    if (grants.some((x, i) => i !== skip && x.user === g.user && x.resource === g.resource && x.permission === g.permission && status(x) !== 'expired')) return L('This grant already exists','هذه الصلاحية ممنوحة مسبقاً');
    return '';
  };
  const clean = g => ({ ...g, expiry: g.duration === 'Temporary' ? g.expiry : '' });

  function submitGrant(e) {
    e.preventDefault();
    const error = check(form);
    if (error) return toast(error);
    setGrants(gs => [...gs, clean(form)]);
    record('Grant', form);
    setForm(blank);
    toast(L('Permission granted','تم منح الصلاحية'));
  }
  function submitDialog(e) {
    e.preventDefault();
    const { type, index, data } = dialog;
    const error = check(data, type === 'edit' ? index : -1);
    if (error) return toast(error);
    if (type === 'edit') {
      setGrants(gs => gs.map((g, i) => i === index ? clean(data) : g));
      record('Edit', data);
    } else {
      setGrants(gs => [...gs, clean(data)]);
      setRequests(rs => rs.map((r, i) => i === index ? { ...r, status:'Approved' } : r));
      record('Approve', data);
    }
    setDialog(null);
    toast(L('Saved','تم الحفظ'));
  }
  function revoke(index) {
    const g = grants[index];
    if (!window.confirm(L(`Revoke ${g.permission} on ${g.resource} from ${g.user}?`, `إلغاء صلاحية ${v(g.permission)} على ${v(g.resource)} من ${g.user}؟`))) return;
    setGrants(gs => gs.filter((_, i) => i !== index));
    record('Revoke', g);
    toast(L('Permission revoked','تم إلغاء الصلاحية'));
  }
  function reject(index) {
    const r = requests[index];
    if (!window.confirm(L(`Reject the request from ${r.user}?`, `رفض طلب ${r.user}؟`))) return;
    setRequests(rs => rs.map((x, i) => i === index ? { ...x, status:'Rejected' } : x));
    record('Reject', r);
  }

  const fields = (value, set, locked) => <div className="form-grid">
    {[['user', t.recipient, USERS], ['resource', t.resource, RESOURCES], ['permission', t.permission, PERMS]].map(([key, label, options]) =>
      <label key={key}>{label}<select disabled={locked && key !== 'permission'} value={value[key]} onChange={e => set({ ...value, [key]:e.target.value })}>{options.map(o => <option key={o} value={o}>{v(o)}</option>)}</select></label>)}
    <label>{t.duration}<select value={value.duration} onChange={e => set({ ...value, duration:e.target.value })}><option value="Permanent">{t.permanent}</option><option value="Temporary">{t.temporary}</option></select></label>
    {value.duration === 'Temporary' && <label>{t.expiry}<input required type="datetime-local" value={value.expiry} onChange={e => set({ ...value, expiry:e.target.value })}/></label>}
  </div>;
  const table = (heads, rows) => rows.length ? <div className="table-wrap"><table><thead><tr>{heads.map((h, i) => <th key={i}>{h}</th>)}</tr></thead><tbody>{rows.map((row, i) => <tr key={i}>{row.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody></table></div> : <p className="muted">{L('Nothing to show','لا يوجد ما يُعرض')}</p>;

  const shown = grants.map((g, i) => [g, i]).filter(([g]) => (!resourceFilter || g.resource === resourceFilter) && `${g.user} ${g.resource} ${v(g.resource)}`.toLowerCase().includes(search.toLowerCase()));

  return <div className="dashboard">
    <span className="eyebrow">CAVT / DIWAN</span><h1>{t.managerPanel}</h1>
    <div className="banner"><LockKeyhole size={18}/>{L('Demo data only. Changes are lost on refresh; real access control needs the backend.','بيانات تجريبية فقط. تضيع التغييرات عند تحديث الصفحة، والحماية الفعلية تحتاج الخادم.')}</div>
    <div className="tabs">{[['managed', t.managed], ['grant', t.grant], ['grants', t.grants], ['requests', pending ? `${t.requests} (${pending})` : t.requests], ['activity', t.activity]].map(([id, label]) =>
      <button key={id} className={tab === id ? 'active' : ''} onClick={() => { setTab(id); if (id === 'grants') setResourceFilter(''); }}>{label}</button>)}</div>

    {tab === 'managed' && <div className="stats">{RESOURCES.map(r => <button className="stat" key={r} style={{ textAlign:'start' }} onClick={() => { setResourceFilter(r); setSearch(''); setTab('grants'); }}>
      <Database size={21}/><h3>{v(r)}</h3><span className="pill">{L('Recipients','المستفيدون')}: {new Set(grants.filter(g => g.resource === r && USERS.includes(g.user) && status(g) !== 'expired').map(g => g.user)).size}</span></button>)}</div>}

    {tab === 'grant' && <form className="panel grant-form" onSubmit={submitGrant}><h3>{t.grant}</h3>{fields(form, setForm)}<button className="primary">{t.save}</button></form>}

    {tab === 'grants' && <div className="panel"><h3>{t.grants}{resourceFilter && ` · ${v(resourceFilter)}`}</h3>
      <div className="search-box"><input value={search} onChange={e => setSearch(e.target.value)} placeholder={L('Search by user or resource','ابحث بالمستخدم أو المورد')}/></div>
      {table([t.recipient, t.resource, t.permission, t.expiry, L('Status','الحالة'), L('Actions','الإجراءات')], shown.map(([g, i]) => {
        const [en, a, background, color] = STATUS[USERS.includes(g.user) ? status(g) : 'off'];
        return [g.user, v(g.resource), v(g.permission), g.duration === 'Temporary' ? when(g.expiry) : t.permanent,
          <span className="pill" style={{ background, color }}>{L(en, a)}</span>,
          <><button className="text-btn" onClick={() => setDialog({ type:'edit', index:i, data:{ ...g } })}>{L('Edit','تعديل')}</button><button className="text-btn" onClick={() => revoke(i)}>{t.revoke}</button></>];
      }))}</div>}

    {tab === 'requests' && <div className="panel"><h3>{t.requests}</h3>
      {table([t.recipient, t.resource, L('Reason','السبب'), L('Date','التاريخ'), L('Status','الحالة'), L('Actions','الإجراءات')], requests.map((r, i) =>
        [r.user, v(r.resource), ar ? r.reasonAr : r.reason, when(r.at), v(r.status), r.status === 'Pending' ? <>
          <button className="text-btn" onClick={() => setDialog({ type:'approve', index:i, data:{ ...blank, user:r.user, resource:r.resource } })}>{t.approve}</button>
          <button className="text-btn" onClick={() => reject(i)}>{t.reject}</button></> : '—']))}</div>}

    {tab === 'activity' && <div className="panel"><h3>{t.activity}</h3>
      {table([L('Action','العملية'), t.recipient, t.resource, L('Time','الوقت')], log.map(e => [v(e.action), e.user, v(e.resource), when(e.at)]))}</div>}

    {dialog && <div className="modal-backdrop" onClick={() => setDialog(null)}><form className="modal grant-form" role="dialog" aria-modal="true" onSubmit={submitDialog} onClick={e => e.stopPropagation()}>
      <h2>{dialog.type === 'edit' ? L('Edit permission','تعديل الصلاحية') : L('Approve request','الموافقة على الطلب')}</h2>
      {fields(dialog.data, data => setDialog({ ...dialog, data }), true)}
      <div className="row"><button type="button" className="outline" onClick={() => setDialog(null)}>{L('Cancel','إلغاء')}</button><button className="primary">{t.save}</button></div>
    </form></div>}
  </div>;
}
