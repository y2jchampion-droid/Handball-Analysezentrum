// Shortlist: gemerkte Spieler über alle Wettbewerbe (im Browser gespeichert, per Link übertragbar)
const KEY='7s-shortlist-v1';
let mem=null;
function read(){if(mem)return mem;try{mem=JSON.parse(localStorage.getItem(KEY)||'[]');if(!Array.isArray(mem))mem=[]}catch(e){mem=mem||[]}return mem}
function write(list){mem=list;try{localStorage.setItem(KEY,JSON.stringify(list))}catch(e){}window.dispatchEvent(new CustomEvent('shortlist-change'));refreshStars()}
export const slKey=(comp,id)=>comp+'|'+id;
export function list(){return read().slice()}
export function has(comp,id){return read().some(e=>e.comp===comp&&e.id===id)}
export function toggle(entry){const l=read();const i=l.findIndex(e=>e.comp===entry.comp&&e.id===entry.id);if(i>=0)l.splice(i,1);else l.unshift({...entry,added:new Date().toISOString().slice(0,10),note:''});write(l.slice());return i<0}
export function remove(comp,id){write(read().filter(e=>!(e.comp===comp&&e.id===id)))}
export function update(comp,id,patch){write(read().map(e=>e.comp===comp&&e.id===id?{...e,...patch}:e))}
export function move(comp,id,dir){const l=read().slice(),i=l.findIndex(e=>e.comp===comp&&e.id===id),j=i+dir;if(i<0||j<0||j>=l.length)return;[l[i],l[j]]=[l[j],l[i]];write(l)}
// Übertragen zwischen Geräten: Liste als Link
export function exportLink(){const data=read().map(e=>[e.comp,e.id,e.name,e.team||'',e.pos||'',e.note||'',e.added||'']);const b=btoa(unescape(encodeURIComponent(JSON.stringify(data)))).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');return location.origin+location.pathname.replace(/[^/]*$/,'')+'?league=scout#shortlist?import='+b}
export function importFrom(b64){try{const s=b64.replace(/-/g,'+').replace(/_/g,'/');const data=JSON.parse(decodeURIComponent(escape(atob(s+'==='.slice((s.length+3)%4)))));const l=read().slice();let n=0;
 for(const [comp,id,name,team,pos,note,added] of data){if(!comp||!id||l.some(e=>e.comp===comp&&e.id===id))continue;l.push({comp,id,name,team,pos,note,added});n++}write(l);return n}catch(e){return -1}}
// Stern-Schalter: <button data-sl-comp data-sl-id data-sl-name data-sl-team data-sl-pos>
export function starButton(e,cls='sl-star'){const a=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));const on=has(e.comp,e.id);
 return `<button type="button" class="${cls}${on?' on':''}" aria-pressed="${on}" title="${on?'Von der Shortlist entfernen':'Auf die Shortlist'}" data-sl-comp="${a(e.comp)}" data-sl-id="${a(e.id)}" data-sl-name="${a(e.name)}" data-sl-team="${a(e.team)}" data-sl-pos="${a(e.pos)}"><span aria-hidden="true">${on?'★':'☆'}</span><b>${on?'Auf der Shortlist':'Shortlist'}</b></button>`}
export function refreshStars(root=document){root.querySelectorAll('[data-sl-id]').forEach(b=>{const on=has(b.dataset.slComp,b.dataset.slId);if(b.classList.contains('on')===on&&b.getAttribute('aria-pressed')===String(on))return;b.classList.toggle('on',on);b.setAttribute('aria-pressed',on);b.title=on?'Von der Shortlist entfernen':'Auf die Shortlist';const s=b.querySelector('span');if(s)s.textContent=on?'★':'☆';const t=b.querySelector('b');if(t)t.textContent=on?'Auf der Shortlist':'Shortlist'})}
if(!window.__slBound){window.__slBound=true;
 document.addEventListener('click',ev=>{const b=ev.target.closest('[data-sl-id]');if(!b)return;ev.preventDefault();ev.stopPropagation();const d=b.dataset;const added=toggle({comp:d.slComp,id:d.slId,name:d.slName,team:d.slTeam,pos:d.slPos});
  let t=document.getElementById('sl-toast');if(!t){t=document.createElement('div');t.id='sl-toast';document.body.append(t)}t.innerHTML=added?`★ ${d.slName} auf der Shortlist · <a href="./?league=scout#shortlist">Ansehen</a>`:`${d.slName} von der Shortlist entfernt`;t.className='show';clearTimeout(t._h);t._h=setTimeout(()=>t.className='',2600)},true);
 window.addEventListener('storage',e=>{if(e.key===KEY){mem=null;refreshStars();window.dispatchEvent(new CustomEvent('shortlist-change'))}});
 const css=document.createElement('style');css.textContent=`.sl-star{display:inline-flex;align-items:center;gap:.35em;border:1px solid var(--line,#ddd);background:var(--card,#fff);color:inherit;border-radius:999px;padding:.35em .8em;font:inherit;font-size:.85rem;cursor:pointer;white-space:nowrap}.sl-star span{font-size:1.1em;line-height:1;color:#a47c12}.sl-star b{font-weight:600}.sl-star.on{background:#22c55e;border-color:#22c55e;color:#0a0a0a}.sl-star.on span{color:#0a0a0a}.sl-mini{border:0;background:none;cursor:pointer;font-size:1.2rem;line-height:1;color:#a47c12;padding:.1em .25em}.sl-mini b{display:none}.sl-mini.on{color:#16a34a}#sl-toast{position:fixed;left:50%;bottom:90px;transform:translate(-50%,20px);opacity:0;pointer-events:none;background:#0a0a0a;color:#fff;padding:.7em 1.1em;border-radius:12px;font-size:.9rem;z-index:9999;transition:.2s;box-shadow:0 8px 24px rgba(0,0,0,.25)}#sl-toast.show{opacity:1;transform:translate(-50%,0);pointer-events:auto}#sl-toast a{color:#22c55e;font-weight:600}`;document.head.append(css);
 new MutationObserver(()=>{clearTimeout(window.__slT);window.__slT=setTimeout(()=>refreshStars(),60)}).observe(document.documentElement,{childList:true,subtree:true})}
