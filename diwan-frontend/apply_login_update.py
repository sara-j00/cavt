from pathlib import Path
import sys

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
main = root / 'src' / 'main.jsx'
css = root / 'src' / 'style.css'
if not main.is_file() or not css.is_file():
    raise SystemExit('Run from diwan-frontend or pass its path: python apply_login_update.py path/to/diwan-frontend')
s = main.read_text(encoding='utf-8')
if 'login-welcome-screen' in s:
    raise SystemExit('Login update is already installed.')

# Add demo login state; this is not backend authentication.
needle = " const [selectedSource,setSelectedSource]=useState(null),[draftRole,setDraftRole]=useState('user');"
replacement = """ const [selectedSource,setSelectedSource]=useState(null);
 const [loginId,setLoginId]=useState(''),[loginPassword,setLoginPassword]=useState('');
 const [showPassword,setShowPassword]=useState(false),[loginError,setLoginError]=useState('');
 const [welcomeAnimation,setWelcomeAnimation]=useState(false);
 const loginTimer=useRef(null);
 const submitDemoLogin=e=>{
   e.preventDefault();
   setLoginError('');
   if(loginId.trim()!=='mamon'||loginPassword!=='1234'){
     setLoginError(lang==='ar'?'معرّف المستخدم أو كلمة المرور غير صحيحة. جرّب بيانات العرض التجريبي.':'Incorrect user ID or password. Use the demo credentials shown below.');
     return;
   }
   setWelcomeAnimation(true);
   loginTimer.current=setTimeout(()=>{setRole('user');setLogged(true);setWelcomeAnimation(false)},1600);
 };
 useEffect(()=>()=>clearTimeout(loginTimer.current),[]);"""
assert needle in s, 'Cannot find login state in this version.'
s=s.replace(needle,replacement,1)
needle=" if(!logged)return <div className=\"login-layout\">"
replacement=""" if(!logged&&welcomeAnimation)return <div className="login-welcome-screen" role="status" aria-live="polite"><div className="welcome-emblem">✦</div><h1>Diwan</h1><p>{lang==='ar'?'أهلاً بك في ديوان، بوابتك إلى المعرفة':'Welcome to Diwan, your gateway to knowledge'}</p></div>;
 if(!logged)return <div className="login-layout">"""
assert needle in s
s=s.replace(needle,replacement,1)
s=s.replace('onSubmit={e=>{e.preventDefault();setRole(draftRole);setLogged(true)}}','onSubmit={submitDemoLogin}',1)
s=s.replace('<input required autoComplete="username" placeholder="e.g. ahmad"/>','<input required autoComplete="username" placeholder="mamon" value={loginId} onChange={e=>{setLoginId(e.target.value);setLoginError(\'\')}}/>',1)
s=s.replace('<input required type="password" autoComplete="current-password" placeholder="••••••••"/>', '''<div className="password-field"><input required type={showPassword?'text':'password'} autoComplete="current-password" placeholder="••••••••" value={loginPassword} onChange={e=>{setLoginPassword(e.target.value);setLoginError('')}}/><button type="button" className="password-eye" onClick={()=>setShowPassword(v=>!v)} aria-label={showPassword?(lang==='ar'?'إخفاء كلمة المرور':'Hide password'):(lang==='ar'?'إظهار كلمة المرور':'Show password')} title={showPassword?'Hide password':'Show password'}>{showPassword?'◉':'◎'}</button></div>''',1)
role='<label>{t.role}<select value={draftRole} onChange={e=>setDraftRole(e.target.value)}><option value="user">{t.normal}</option><option value="manager">{t.manager}</option><option value="admin">{t.admin}</option></select></label>'
assert role in s, 'Cannot locate demo role selector.'
s=s.replace(role,'',1)
needle='<button className="primary wide">{t.login}<ChevronRight size={18}/></button>'
assert needle in s
s=s.replace(needle,'''{loginError&&<div className="login-error" role="alert"><AlertCircle size={18}/>{loginError}</div>}<button className="primary wide">{t.login}<ChevronRight size={18}/></button><p className="demo-credentials">{lang==='ar'?'بيانات التجربة:':'Demo credentials:'} <b>mamon</b> / <b>1234</b></p>''',1)
# Explain prototype login accurately.
s=s.replace('{t.demo}</span></div></form>',"{lang==='ar'?'تسجيل الدخول تجريبي فقط. سيتم ربط التحقق الفعلي بالـ Backend لاحقاً.':'Demo sign-in only. Real authentication requires the backend login API.'}</span></div></form>",1)
main.write_text(s,encoding='utf-8')
css.write_text(css.read_text(encoding='utf-8')+'''\n/* Login review updates */
.password-field{position:relative;display:flex;align-items:center}
.password-field input{padding-inline-end:53px}
.password-eye{position:absolute;inset-inline-end:7px;top:50%;transform:translateY(-50%);border:0;background:transparent;color:#9d1d26;border-radius:8px;width:40px;height:40px;font-size:24px}
.password-eye:hover{background:#fbeaec}
.login-error{display:flex;align-items:center;gap:9px;color:#a41420;background:#fff0f0;border:1px solid #f2c5c8;padding:12px;border-radius:10px;margin:14px 0;font-size:13px;line-height:1.5}
.login-error svg{flex-shrink:0}
.demo-credentials{font-size:12px;text-align:center;color:#797e86;margin:14px 0}
.login-welcome-screen{min-height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;background:radial-gradient(circle at 50% 40%,#b92330,#65121a 75%);color:white;text-align:center;padding:24px;overflow:hidden}
.login-welcome-screen h1{font-size:clamp(50px,10vw,90px);letter-spacing:-2px;margin:18px 0 4px;animation:welcome-rise .8s ease-out both}
.login-welcome-screen p{color:#ffe5e6;font-size:clamp(15px,2vw,21px);animation:welcome-rise .9s .18s ease-out both}
.welcome-emblem{width:110px;height:110px;border:2px solid #ffffff77;border-radius:30px;display:grid;place-items:center;font-size:60px;background:#ffffff16;animation:welcome-pop 1.2s ease-in-out both;box-shadow:0 0 60px #ffb2ba44}
@keyframes welcome-pop{0%{opacity:0;transform:scale(.55) rotate(-20deg)}65%{opacity:1;transform:scale(1.12) rotate(5deg)}100%{transform:scale(1) rotate(0)}}
@keyframes welcome-rise{from{opacity:0;transform:translateY(22px)}to{opacity:1;transform:translateY(0)}}
@media(prefers-reduced-motion:reduce){.welcome-emblem,.login-welcome-screen h1,.login-welcome-screen p{animation:none}}
''',encoding='utf-8')
print('Updated src/main.jsx and src/style.css successfully.')
