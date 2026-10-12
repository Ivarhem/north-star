import * as views from './views.js';
const screen=document.querySelector('#screen'),login=document.querySelector('#login');
let requestNumber=0;
const listPositions=new Map();
document.addEventListener?.("click",e=>{
  const link=e.target.closest?.("a[href]");
  if(!link?.getAttribute("href")?.startsWith("#evidence/"))return;
  const state={y:globalThis.scrollY||0,open:[...screen.querySelectorAll(".recommendation-detail[open]")].map(d=>d.closest("[data-record]").dataset.record)};
  listPositions.set(location.hash,state);
  const from=new URLSearchParams(link.getAttribute("href").split('?')[1]||'').get('from');
  if(from)listPositions.set('#'+from,state);
});
function restoreListPosition(){
  const state=listPositions.get(location.hash);
  if(!state)return;
  screen.querySelectorAll?.(".recommendation-card").forEach(card=>{if(state.open.includes(card.dataset.record))card.querySelector("details").open=true;});
  if(typeof requestAnimationFrame==="function")requestAnimationFrame(()=>globalThis.scrollTo?.(0,state.y));
}

async function get(path) {const response=await fetch('api/'+path,{cache:'no-store',credentials:'same-origin'});if(response.status===401){login.hidden=false;screen.hidden=true;document.querySelector('#logout').hidden=true;throw new Error('auth');}if(!response.ok)throw new Error('read');login.hidden=true;screen.hidden=false;document.querySelector('#logout').hidden=false;return response.json();}
async function render() {const token=++requestNumber;const [route,query='']=(location.hash.slice(1)||'overview').split('?');const params=new URLSearchParams(query), view=route.split('/')[0];document.querySelectorAll('nav a').forEach(a=>{if(a.dataset.view===view)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');});screen.setAttribute('aria-busy','true');try{let html;if(route.startsWith('history/'))html=views.history(await get(route+(query?'?'+query:'')));else if(route.startsWith('evidence/'))html=views.detail(await get('evidence/'+encodeURIComponent(decodeURIComponent(route.slice(9)))),params.get('from')||'overview');else if(view==='performance'||view==='operations')html=views[view](await get(view));else{const data=await get('overview');html=view==='evidence'?views.browse(data,Object.fromEntries(params)):views.overview(data);}if(token!==requestNumber)return;screen.innerHTML=html;restoreListPosition();document.querySelector('#filters')?.addEventListener('submit',e=>{e.preventDefault();location.hash='evidence?'+new URLSearchParams(new FormData(e.target));});}catch(error){if(token===requestNumber&&error.message!=='auth')screen.innerHTML='<h1>자료를 확인할 수 없어</h1><p class="notice">조회 요청이 실패했어. 정상 0건을 뜻하지 않아. 잠시 후 다시 시도해.</p>';}finally{if(token===requestNumber)screen.setAttribute('aria-busy','false');}}
document.querySelector('#login-form').addEventListener('submit',async e=>{e.preventDefault();const button=e.target.querySelector('button');button.disabled=true;try{const r=await fetch('api/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.fromEntries(new FormData(e.target)))});if(!r.ok)throw Error();e.target.reset();await render();}catch{document.querySelector('#login-message').textContent='로그인 정보를 확인해 줘.';}finally{button.disabled=false;}});
document.querySelector('#logout').addEventListener('click',async()=>{await fetch('api/auth/logout',{method:'POST'});await render();});
addEventListener('hashchange',()=>{render();document.querySelector('#content').focus();});render();
