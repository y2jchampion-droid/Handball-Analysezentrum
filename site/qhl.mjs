import {clubStyle} from './club-colors.mjs';
import {renderMobileNavigation} from './mobile-navigation.mjs';

const sections = [['overview','Überblick'], ['matches','Spielplan & Ergebnisse'], ['standings','Tabelle'], ['players','Feldspieler'], ['keepers','Torhüter']];
const $ = selector => document.querySelector(selector);
const date = new Intl.DateTimeFormat('de-CH', {timeZone:'Europe/Zurich', day:'2-digit', month:'2-digit', year:'numeric'});
const time = new Intl.DateTimeFormat('de-CH', {timeZone:'Europe/Zurich', hour:'2-digit', minute:'2-digit'});
const esc = value => String(value).replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
const table = (headers, rows) => '<div class="card"><div class="table-scroll"><table><thead><tr>'+headers.map(h=>'<th>'+h+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(v=>'<td>'+(v?.html ?? esc(v))+'</td>').join('')+'</tr>').join('')+'</tbody></table></div></div>';

let reports;
const htmlCell = html => ({html});
function teamCell(team) {
  return htmlCell(`<a href="#team/${team.id}"><img width="28" height="28" style="object-fit:contain;vertical-align:middle" alt="" src="/assets/qhl/team-${team.id}.webp"> ${esc(team.name)}</a>`);
}
function playerCell(key) {
  const p=reports.players[key];
  const photo=p.photo ? `<img loading="lazy" width="32" height="40" style="object-fit:contain;vertical-align:middle" src="/assets/qhl/p-${key}.webp" alt=""> ` : '';
  return htmlCell(`<a href="#player/${key}">${photo}${esc(p.name)}</a>`);
}
const ratio=(a,b)=>b ? (100*a/b).toLocaleString('de-DE',{maximumFractionDigits:1})+' %' : '–';
function statTable(rows,keeper) {
  const keys=keeper?['saves','faced','savedSeven','facedSeven']:['goals','shots','seven','sevenShots'];
  const headings=keeper?['Paraden / Würfe','Fangquote','7 m gehalten / Würfe']:['Tore / Würfe','Wurfquote','7 m Tore / Würfe'];
  return table(['Spieler','Verein',...headings,'TF','2 Min.'],rows.map(r=>{
    const [a,b,c,d]=keys.map(k=>r[k]);
    const t=Object.values(reports.teams).find(t=>t.id===reports.players[r.key].team);
    return [playerCell(r.key),teamCell(t),a+'/'+b,ratio(a,b),c+'/'+d,r.errors,r.penalties];
  }));
}
function totals(lines) {
  const byPlayer=new Map();
  for (const {key,...stats} of lines) {
    if (!byPlayer.has(key)) byPlayer.set(key,{key});
    const row=byPlayer.get(key);
    for (const [k,v] of Object.entries(stats)) row[k]=(row[k]||0)+v;
  }
  return [...byPlayer.values()];
}
function rankings(lines,keeper) {
  const key=keeper?'saves':'goals';
  const rows=totals(lines).filter(r=>keeper?reports.players[r.key].keeper:!reports.players[r.key].keeper||r.shots>0);
  return statTable(rows.sort((a,b)=>b[key]-a[key]||reports.players[a.key].name.localeCompare(reports.players[b.key].name)),keeper);
}
function profile(key,games) {
  const p=reports.players[key];
  const history=games.flatMap(g=>{
    const row=reports.matches[g.id]?.lines.find(r=>r.key===key);
    return row?[{g,row}]:[];
  });
  const portrait=p.photo?`<img width="120" height="150" alt="${esc(p.name)}" src="/assets/qhl/p-${key}.webp">`:'';
  return portrait+statTable(totals(history.map(x=>x.row)),p.keeper)+
    '<h2>Spielverlauf der Saison</h2>'+table(['Datum','Begegnung','Tore / Würfe',...(p.keeper?['Paraden / Würfe']:[]),'TF','2 Min.'],history.reverse().map(({g,row:r})=>
    [date.format(new Date(g.date)),htmlCell(`<a href="#match/${esc(g.id)}">${esc(g.home)} – ${esc(g.away)}</a>`),r.goals+'/'+r.shots,...(p.keeper?[r.saves+'/'+r.faced]:[]),r.errors,r.penalties]));
}

function fixtures(games) {
  return table(['Termin','Spieltag','Heim','Gast','Endstand','Halbzeit'], games.map(g => {
    const start = new Date(g.date);
    return [date.format(start)+' '+time.format(start),g.round,teamCell(reports.teams[g.home]),teamCell(reports.teams[g.away]),g.score ? htmlCell(`<a href="#match/${esc(g.id)}">${g.score.join(':')}</a>`) : 'Offen',g.half?.join(':') ?? '–'];
  }));
}

function standings(games) {
  const teams = new Map();
  for (const g of games) {
    for (const [i,name] of [g.home,g.away].entries()) {
      if (!teams.has(name)) teams.set(name,{name,played:0,points:0,scored:0,against:0});
      if (!g.score) continue;
      const team = teams.get(name), goals = g.score[i], against = g.score[1-i];
      team.played++; team.scored+=goals; team.against+=against;
      team.points += goals>against ? 2 : Number(goals===against);
    }
  }
  const rows = [...teams.values()].sort((a,b)=>b.points-a.points || (b.scored-b.against)-(a.scored-a.against) || b.scored-a.scored || a.name.localeCompare(b.name));
  return table(['Verein','Spiele','Tore','Differenz','Punkte'],rows.map(t=>[teamCell(reports.teams[t.name]),t.played,t.scored+':'+t.against,t.scored-t.against,t.points]));
}

export async function startQHL() {
  const title='Quickline Handball League';
  $('#league-switch').value='qhl';
  for (const id of ['#league-label','#league-crumb']) $(id).textContent=title;
  document.title=title+' · Saison 2026/27';
  $('#original-export').hidden=true;
  $('#refresh-data').hidden=true;
  $('footer').textContent='Spielplan: Sportradar · Spielerstatistiken und Bilder: Schweizerischer Handball-Verband';
  try {
    const response=await fetch('/data/qhl/season.json');
    if (!response.ok) throw Error();
    const data=await response.json(), games=data.games.sort((a,b)=>a.date.localeCompare(b.date));
    const responseStats=await fetch('/data/qhl/players.json');
    if (!responseStats.ok) throw Error();
    reports=await responseStats.json();
    const lines=Object.values(reports.matches).flatMap(m=>m.lines);
    const closed=games.filter(g=>g.score), upcoming=games.filter(g=>!g.score);
    $('#sidebar-date').textContent=date.format(new Date(data.updated));
    $('.snapshot').textContent='Datenstand · '+$('#sidebar-date').textContent;
    function draw() {
      const [route,key]=location.hash.slice(1).split('/');
      const detail=route==='player' ? reports.players[key] : null;
      const match=route==='match' ? games.find(g=>g.id===key && reports.matches[key]) : null;
      const team=route==='team' ? Object.values(reports.teams).find(t=>String(t.id)===key) : null;
      const [id,label]=team ? ['standings',team.name] : detail ? [detail.keeper?'keepers':'players',detail.name] : match ? ['matches',match.home+' – '+match.away] : sections.find(([id])=>location.hash==='#'+id) || sections[0];
      $('#crumb').textContent=label;
      $('#nav').innerHTML=sections.map(([key,name])=>`<a href="#${key}" class="${key===id?'active':''}">${name}</a>`).join('');
      renderMobileNavigation($('#quick-nav'),sections,id);
      let content;
      if(team) {
        const roster=lines.filter(r=>reports.players[r.key].team===team.id);
        content='<h2>Spiele</h2>'+fixtures(games.filter(g=>reports.teams[g.home].id===team.id||reports.teams[g.away].id===team.id))+'<h2>Feldspieler</h2>'+rankings(roster,false)+'<h2>Torhüter</h2>'+rankings(roster,true);
      }
      else if(detail) content=profile(key,games);
      else if(match) {
        const m=reports.matches[key];
        content=fixtures([match])+'<h2>Feldspieler</h2>'+rankings(m.lines,false)+'<h2>Torhüter</h2>'+rankings(m.lines,true)+`<p><a href="https://www.handball.ch/de/matchcenter/spiele/${m.shv}">Offizieller SHV-Spielbericht</a></p>`;
      }
      else if(id==='players'||id==='keepers') content=rankings(lines,id==='keepers');
      else if (id==='standings') content='<p>Aus den importierten Ergebnissen berechnet. Sortierung nach Punkten, Tordifferenz und erzielten Toren.</p>'+standings(games);
      else if (id==='matches') content=fixtures(games);
      else content=`<p>${new Set(games.flatMap(g=>[g.home,g.away])).size} Vereine · ${closed.length} abgeschlossene Spiele · ${upcoming.length} angesetzte Spiele</p><h2>Letzte Ergebnisse</h2>${fixtures(closed.slice(-5).reverse())}<h2>Nächste Spiele</h2>${fixtures(upcoming.slice(0,5))}`;
      $('#main').innerHTML=`<div class="page-head"><div><div class="eyebrow">SCHWEIZ · SAISON 2026/27</div><h1>${id==='overview'?title:esc(label)}</h1></div></div>${content}`;
      const profileTeam=team || (detail && Object.values(reports.teams).find(t=>t.id===detail.team));
      if(profileTeam) $('#main').innerHTML=`<section class="club-profile" style="${clubStyle(profileTeam.name)}">${$('#main').innerHTML}</section>`;
    }
    window.addEventListener('hashchange',draw);
    draw();
  } catch { $('#main').textContent='Die Schweizer Saisondaten konnten nicht geladen werden.'; }
}
