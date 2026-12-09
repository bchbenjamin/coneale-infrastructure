// Dedicated Coneale admin ingress. No OAuth issuer, introspection or MCP proxy.
const ORIGIN='https://coneale.bchbenjamin.in';
// Call the Oracle tunnel origin directly. Routing this Worker back through the
// public relay re-enters the relay's path Worker and can fail with Cloudflare
// error 1033 instead of reaching the admin application.
const UPSTREAM='https://coneale-origin.bchbenjamin.in';
const ALLOWED_REDIRECT_ORIGINS=new Set([UPSTREAM,'https://relay-gcp.bchbenjamin.in']);
const GET=new Set(['/pi/auth/sessions','/pi/auth/connections']);
const POST=new Set(['/pi/auth/sessions/login','/pi/auth/sessions/change','/pi/auth/sessions/logout','/pi/auth/connections']);
const COOKIES=new Set(['__Host-hermes-grant-admin','__Host-hermes-grant-admin.sig','__Host-hermes-owner-csrf','__Host-hermes-owner-csrf.sig']);
function error(status){return new Response('Request unavailable',{status,headers:{'cache-control':'no-store','content-type':'text/plain;charset=utf-8'}});}
export async function handle(request,upstreamFetch=fetch){
  const url=new URL(request.url);
  if(url.origin!==ORIGIN)return error(404);
  if(/^\/pi\/auth\/connections\/callback\/coneale-admin-[a-z][a-z0-9-]{1,31}$/.test(url.pathname)){
    if(request.method!=='GET'||url.search.length>8192)return error(400);
    const params=url.searchParams;
    const keys=[...params.keys()];
    if(new Set(keys).size!==keys.length||keys.some(k=>!['code','state','error','iss','error_description','error_uri'].includes(k))||!params.get('state')||!!params.get('code')===!!params.get('error'))return error(400);
    const result=await upstreamFetch(UPSTREAM+url.pathname+url.search,{method:'GET',redirect:'manual',headers:{'accept':'text/plain'}});
    if(result.status!==200)return error(400);
    return new Response('Authorization received. Return to Coneale to review the connection.',{headers:{'content-type':'text/plain;charset=utf-8','cache-control':'no-store','referrer-policy':'no-referrer','x-frame-options':'DENY'}});
  }
  if(url.search){
    const tracking=new Set(['utm_source','utm_medium','utm_campaign','utm_term','utm_content','utm_id']);
    if(request.method!=='GET'||(url.pathname!=='/'&&!GET.has(url.pathname))||![...url.searchParams.keys()].every(key=>tracking.has(key)))return error(404);
    return new Response(null,{status:303,headers:{location:url.pathname,'cache-control':'no-store','referrer-policy':'no-referrer'}});
  }
  if(url.pathname==='/'&&request.method==='GET')return new Response(null,{status:303,headers:{location:'/pi/auth/connections','cache-control':'no-store'}});
  const isGet=request.method==='GET'&&GET.has(url.pathname);
  const isPost=request.method==='POST'&&POST.has(url.pathname);
  if(!isGet&&!isPost)return error(404);
  if(isPost&&(request.headers.get('origin')!==ORIGIN||!request.headers.get('content-type')?.startsWith('application/x-www-form-urlencoded')))return error(403);
  const headers=new Headers();
  const cookie=(request.headers.get('cookie')||'').split(';').map(s=>s.trim()).filter(s=>COOKIES.has(s.split('=')[0])).join('; ');
  if(cookie)headers.set('cookie',cookie);
  let body;
  if(isPost){
    const reader=request.body?.getReader();if(!reader)return error(400);
    let size=0;const parts=[];
    try{for(;;){const {done,value}=await reader.read();if(done)break;size+=value.byteLength;if(size>8192){await reader.cancel();return error(413);}parts.push(value);}}
    finally{reader.releaseLock();}
    body=new Uint8Array(size);let pos=0;for(const p of parts){body.set(p,pos);pos+=p.byteLength;}
    headers.set('origin',ORIGIN);headers.set('content-type',request.headers.get('content-type'));
  }
  const response=await upstreamFetch(UPSTREAM+url.pathname,{method:request.method,headers,body,redirect:'manual'});
  const out=new Headers();
  for(const key of ['content-type','content-security-policy','x-content-type-options','x-frame-options','referrer-policy'])if(response.headers.has(key))out.set(key,response.headers.get(key));
  out.set('cache-control','no-store');out.set('x-frame-options','DENY');out.set('referrer-policy','same-origin');
  const location=response.headers.get('location');
  if(location){
    const target=new URL(location,UPSTREAM);
    if(!ALLOWED_REDIRECT_ORIGINS.has(target.origin)||!GET.has(target.pathname)||target.search||target.hash)return error(502);
    out.set('location',target.pathname);
  }
  const cookies=typeof response.headers.getAll==='function'?response.headers.getAll('Set-Cookie'):response.headers.getSetCookie?.();
  if(response.headers.has('set-cookie')&&!cookies)return error(502);
  for(const line of cookies||[]){
    const name=line.split('=')[0];
    if(COOKIES.has(name)&&!/(?:^|;)\s*domain\s*=/i.test(line))out.append('set-cookie',line);
  }
  return new Response(response.body,{status:response.status,headers:out});
}
export default {fetch:request=>handle(request)};
