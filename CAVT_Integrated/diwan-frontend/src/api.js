let token = '';
export const backendUrl = location.origin;
export async function api(path, method='GET', data, signal) {
  const headers = token ? {Authorization:'Bearer '+token} : {};
  const file=data instanceof File;
  if(data && !file) headers['Content-Type']='application/json';
  const res=await fetch(path,{method,headers,body:file?data:JSON.stringify(data),signal});
  if(res.status===204) return;
  const result=await res.json().catch(()=>({}));
  if(!res.ok){
    if(res.status===401 && token && headers.Authorization==='Bearer '+token && path!='/auth/password'){
      token='';
      location.reload();
    }
    throw new Error(result.detail || 'Request failed ('+res.status+')');
  }
  return result;
}
export async function login(user_id,password){
  token=(await api('/auth/login','POST',{user_id,password})).access_token;
  const [account,workspace]=await Promise.all([api('/auth/me'),api('/api/workspace')]);
  return {...account,...workspace};
}
export async function signOut(){
  await api('/auth/session','DELETE');
  token='';
}
export function askRag(question,chat,signal,editIndex){
  return api('/api/chat','POST',{
    question, sessionId:chat.id, revision:chat.revision||0, editIndex
  },signal);
}
