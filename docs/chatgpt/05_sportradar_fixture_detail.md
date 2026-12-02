# Historische Spielberichte und Halbzeiten

Datenstand: veröffentlichter Projektstand f4d3bab vom 02.12.2026 (1. HBL, 124 Timelines).

Eingabe ist die HBL/Synergy-Spiel-UUID. Beispiel aus 2018/19: https://embed-api.eui.connect.sportradar.com/v1/embed/248/fixture_detail?fixtureId=4b542951-395b-11ef-8175-b34af1083d1d . Für die zweite Liga nutzt der Halbzeitimport Kanal 254. Der aktuelle Import liest data.periodData; die Archivansicht lädt zunächst vorhandene kompakte Berichte und bei Bedarf die Embed-Antwort. Die Wurfzonen des aktuellen Timeline-Imports stammen aus den Ereignissen in Datei 03. Dieser Embed-Verbraucher erzeugt keine Koordinaten für eine Wurfkarte.

### lib/hbl/halves.mjs

```javascript
export function validHalves(p,home,away){return !!p&&[p.home1,p.away1,p.home2,p.away2].every(v=>Number.isInteger(v)&&v>=0)&&p.home1+p.home2===home&&p.away1+p.away2===away}
export function extractHalves(data,match){const ps=data?.periodData||[],p1=ps.find(p=>p.periodId===1&&p.ended&&!p.isOvertime&&!p.isShootout),p2=ps.find(p=>p.periodId===2&&p.ended&&!p.isOvertime&&!p.isShootout);const p={home1:p1?.teamScore?.[match.homeId],away1:p1?.teamScore?.[match.awayId],home2:p2?.teamScore?.[match.homeId],away2:p2?.teamScore?.[match.awayId]};return validHalves(p,match.heimtore,match.auswaertstore)?p:null}

```

### public/history-match.mjs

```javascript
const esc=v=>String(v??'–').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const uuid=/^[0-9a-f-]{36}$/i;
const endpoint='https://embed-api.eui.connect.sportradar.com/v1/embed/248/fixture_detail';
export function historicMatchDetails(match){
  const score=esc(match.heimtore)+':'+esc(match.gasttore);
  if(!uuid.test(match.spiel_id))return score;
  return '<button type="button" class="btn light small" data-archive-match="'+match.spiel_id+'" aria-label="'+esc(match.heim+' gegen '+match.gast+', Spielbericht')+'">'+score+'</button>';
}

export function compactStatistics(d){
  const teams=d.fixture.competitors, home=teams.find(t=>t.isHome),away=teams.find(t=>!t.isHome);
  const halves=(d.periodData||[]).filter(p=>p.ended).map(p=>[p.labels?.shortLabel||p.periodId,p.teamScore?.[home.entityId],p.teamScore?.[away.entityId]]);
  const groups=[];
  for(const side of ['home','away']){
    const buckets=new Map();
    for(const mode of ['base','advanced']){
      for(const g of d.statistics?.data?.[mode]?.[side]?.persons||[]){
        if(!buckets.has(g.label))buckets.set(g.label,{headers:new Map(),rows:new Map()});
        const {headers,rows}=buckets.get(g.label);
        for(const h of g.headers||[]){
          if(!['bib','name','handballPerformanceIndex'].includes(h.key))headers.set(h.key,h.code||h.name);
        }
        for(const r of g.rows||[]){
          if(!r.personId||!r.personName)continue;
          const row=rows.get(r.personId)||{name:r.personName,bib:r.bib,stats:{}};
          Object.assign(row.stats,r.statistics);rows.set(r.personId,row);
        }
      }
    }
    for(const [label,bucket] of buckets){
      const rows=[...bucket.rows.values()];
      const entries=[...bucket.headers].filter(([key])=>rows.some(r=>r.stats[key]!=null));
      groups.push({side,label,headers:entries.map(([,v])=>v),rows:rows.map(r=>[r.bib,r.name,...entries.map(([key])=>r.stats[key]??null)])});
    }
  }
  return {id:d.fixture.fixtureId,teams:[home.name,away.name],scores:[home.score,away.score],halves,groups};
}

export function compactEvents(d){
  const teams=d.fixture.competitors,home=teams.find(t=>t.isHome),away=teams.find(t=>!t.isHome);
  return (d.periodData||[]).flatMap(p=>(p.events||[]).map(e=>{
    const m=/^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$/.exec(e.clock);
    const time=m?(Number(p.elapsedMinutesBeforePeriod||0)+Number(m[1]||0)*60+Number(m[2]||0))+':'+String(m[3]||0).padStart(2,'0'):null;
    const h=e.scores?.[home.entityId],a=e.scores?.[away.entityId];
    return [time,e.entityId===home.entityId?0:e.entityId===away.entityId?1:null,e.name,e.desc,Number.isFinite(h)&&Number.isFinite(a)?h+':'+a:null];
  }));
}
function table(headers,rows){
  return '<div class="table-scroll"><table><thead><tr>'+headers.map(h=>'<th>'+esc(h)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(v=>'<td>'+esc(v)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
}
async function json(url){
  const res=await fetch(url,{signal:AbortSignal.timeout(20000)});
  if(!res.ok)throw Error(String(res.status));
  return res.json();
}
const requests=new Map();
function report(id){
  if(!requests.has(id))requests.set(id,(async()=>{
    try {
      const local=await json('/data/history-matches/'+id+'.json');
      if(local.id===id)return local;
    } catch {}
    const raw=(await json(endpoint+'?fixtureId='+id)).data;
    if(raw.fixture.fixtureId!==id)throw Error('Spielkennung');
    return compactStatistics(raw);
  })().catch(err=>{requests.delete(id);throw err;}));
  return requests.get(id);
}
const closeButton='<button type="button" class="btn light" data-close>Schließen</button>';
async function openReport(button){
  const id=button.dataset.archiveMatch;
  if(!uuid.test(id))return;
  const dialog=document.createElement('dialog');
  dialog.className='radar-dialog';
  dialog.setAttribute('aria-label','Historischer Spielbericht');
  dialog.innerHTML=closeButton+'<p>Spielbericht wird geladen …</p>';
  dialog.onclick=e=>{if(e.target.closest('[data-close]')||e.target===dialog)dialog.close();};
  dialog.onclose=()=>{dialog.remove();button.focus({preventScroll:true});};
  document.body.append(dialog);dialog.showModal();
  try {
    const d=await report(id);
    if(!dialog.open)return;
    const groups=d.groups.filter(g=>g.rows.length);
    const content=groups.map(g=>'<h3>'+esc(d.teams[g.side==='home'?0:1])+' · '+esc(g.label)+'</h3>'+table(['Nr.','Spieler',...g.headers],g.rows)).join('');
    dialog.innerHTML='<div class="radar-modal-bar"><strong>Spielbericht</strong>'+closeButton+'</div><section class="profile-section"><h2>'+esc(d.teams.join(' – '))+'</h2><p>Endstand '+esc(d.scores.join(':'))+'</p>'+d.halves.filter(h=>h[1]!=null&&h[2]!=null).map(h=>'<span>'+esc(h[0])+' '+esc(h[1])+':'+esc(h[2])+'</span>').join(' · ')+'<details><summary>Spielverlauf</summary><div data-events></div></details>'+ (content||'<p>Für dieses Spiel liegen keine Spielerstatistiken vor.</p>')+'</section>';
    const details=dialog.querySelector('details'),target=dialog.querySelector('[data-events]');
    details.ontoggle=async()=>{
      if(!details.open||target.dataset.loaded)return;
      target.dataset.loaded='1';target.textContent='Spielverlauf wird geladen …';
      try{
        const events=d.events??compactEvents((await json(endpoint+'?fixtureId='+id+'&sub=pbp')).data);
        target.innerHTML=events.length?table(['Zeit','Team','Spieler','Ereignis','Stand'],events.map(([time,side,name,desc,score])=>[time,d.teams[side],name,desc,score])):'<p>Keine Spielereignisse überliefert.</p>';
      }catch{target.textContent='Der Spielverlauf konnte nicht geladen werden. Zum erneuten Laden schließen und wieder öffnen.';delete target.dataset.loaded;}
    };
  } catch {dialog.innerHTML=closeButton+'<p>Der Spielbericht konnte nicht geladen werden.</p>';}
}
if(typeof document!=='undefined')document.addEventListener('click',event=>{
  const button=event.target.closest?.('[data-archive-match]');
  if(button)openReport(button);
});

```
