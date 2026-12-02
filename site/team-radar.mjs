import {midrank} from './benchmarks.mjs';

const groups = {
  'Teamprofil': ['goals','conceded','shootPct','assists','savePct','errors'],
  'Torarten': ['wingGoals','pivotGoals','nineGoals','breakthroughGoals','fastGoals','sevenGoals'],
  'Wurfquoten': ['shootPct','wingPct','pivotPct','ninePct','breakthroughPct','fastPct','sevenPct'],
  'Abwehr & Disziplin': ['savePct','blocks','steals','suspensions','yellow','red'],
  'Spielsteuerung': ['timeoutPct','attackSeconds','directTurnoverGoals','errors','hpi','crunch']
};
const metrics = {
  goals:['Tore','Tore'], conceded:['Gegentore','Gegentore',-1], assists:['Assists','Assists'],
  fastGoals:['Gegenstoßtore','Gegenstoß'], sevenGoals:['Siebenmetertore','7 m'],
  wingGoals:['Außentore','Außen'], pivotGoals:['Kreistore','Kreis'], nineGoals:['Neunmetertore','9 m'],
  shootPct:['Wurfquote gesamt','Gesamt'], wingPct:['Wurfquote Außen','Außen'], pivotPct:['Wurfquote Kreis','Kreis'],
  ninePct:['Wurfquote aus 9 m','9 m'], fastPct:['Wurfquote Gegenstoß','Gegenstoß'], sevenPct:['Siebenmeterquote','7 m'],
  breakthroughGoals:['Tore nach Durchbrüchen','Durchbruch'], breakthroughPct:['Wurfquote nach Durchbrüchen','Durchbruch'],
  savePct:['Paradenquote','Paraden'], blocks:['Blocks','Blocks'], steals:['Steals','Steals'],
  timeoutPct:['Torerfolg nach eigener Auszeit','Auszeit'], timeoutGoals:['Tore nach eigener Auszeit je Spiel','Auszeittore'], hpi:['Ø HPI','Ø HPI'], crunch:['Ø Crunchtime','Crunchtime'],
  attackSeconds:['Ø Angriffsdauer (geschätzt)','Angriffsdauer',-1], errors:['Technische Fehler','Fehler',-1],
  directTurnoverGoals:['Direkte Gegentore nach eigenem Ballverlust','Direkte Gegentore',-1],
  suspensions:['Zeitstrafen','Zeitstrafen',-1], yellow:['Gelbe Karten','Gelb',-1], red:['Rote Karten','Rot',-1]
};
const weights = {
  shootPct:20, assists:5, conceded:15, savePct:10, steals:5, blocks:5,
  errors:15, suspensions:5, hpi:10, crunch:5, timeoutGoals:5
};
const german = new Intl.NumberFormat('de-DE',{maximumFractionDigits:1});
const fmt = value => Number.isFinite(value) ? german.format(value) : '–';
const escape = value => String(value ?? '').replace(/[<>&"']/g,c=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;',"'":'&#39;'}[c]));
const unit = key => key.endsWith('Pct') ? ' %' : key==='attackSeconds' ? ' s' : ['hpi','crunch'].includes(key) ? ' Pkt.' : ' / Spiel';
const raw = (value,key) => Number.isFinite(value) ? fmt(value)+unit(key) : 'k. A.';
function metricValue(team,key) {
  if (key === 'timeoutGoals') {
    return team.games > 0 && team.timeout?.known > 0 ? team.timeout.goals / team.games : null;
  }
  return team.metrics[key];
}
function ranked(team,key,clubs) {
  const peers = clubs.map(club => metricValue(club,key)).filter(Number.isFinite);
  return peers.length > 1 ? midrank(metricValue(team,key),peers,metrics[key][2] ?? 1) : null;
}
export function leaguePlacement(team,key,clubs) {
  const value = metricValue(team,key);
  if (!Number.isFinite(value)) return null;
  const recorded = clubs.map(club=>metricValue(club,key)).filter(Number.isFinite);
  const direction = metrics[key][2] ?? 1;
  const tolerance = 1e-9 * Math.max(1,Math.abs(value));
  const ahead = recorded.filter(peer=>(peer-value)*direction>tolerance).length;
  return {place:ahead+1,total:recorded.length};
}
const placeText = result => result ? `${result.place}. von ${result.total}` : '–';
export const teamScoreMetrics = Object.entries(weights).map(([key,weight]) => ({key,weight,label:metrics[key][0]}));
export function teamPerformance(team,clubs,keys=Object.keys(weights)) {
  const parts = keys.map(key => ({key,weight:weights[key],rank:ranked(team,key,clubs)}));
  const totalWeight = parts.reduce((sum,p)=>sum+p.weight,0);
  return {parts, score:totalWeight && parts.every(p=>Number.isFinite(p.rank))
    ? 50+parts.reduce((sum,p)=>sum+p.weight*p.rank,0)/(2*totalWeight) : null};
}
function radar(keys,values,placements) {
  const point = (index,radius) => {
    const angle = (index/keys.length-.25)*2*Math.PI;
    return [200+radius*Math.cos(angle),131+radius*Math.sin(angle)];
  };
  const points = (radius) => keys.map((_,i)=>point(i,radius).join(',')).join(' ');
  const dots = values.map((value,i)=>Number.isFinite(value)?point(i,.92*value):null);
  const ring = [25,50,75,100].map(n=>`<polygon points="${points(.92*n)}" fill="none" stroke="${n===50?'#758882':'#dce5df'}" ${n===50?'stroke-dasharray="4 3"':''}/>`).join('');
  const axes = keys.map((key,i)=>{
    const [x,y] = point(i,92), [lx,ly]=point(i,104), align=lx<190?'end':lx>210?'start':'middle';
    return `<line x1="200" y1="131" x2="${x}" y2="${y}" stroke="#dce5df"/><text x="${lx}" y="${ly}" text-anchor="${align}" dominant-baseline="middle" fill="#25473b" font-size="12">${metrics[key][1]}<tspan x="${lx}" dy="13" font-size="10">${placeText(placements[i])}</tspan></text>`;
  }).join('');
  const shape = dots.every(Boolean) ? `<polygon points="${dots.map(p=>p.join(',')).join(' ')}" fill="#227453" fill-opacity=".15" stroke="#227453" stroke-width="2.5"/>` :
    dots.map((p,i)=>{const q=dots[(i+1)%dots.length]; return p&&q?`<line x1="${p[0]}" y1="${p[1]}" x2="${q[0]}" y2="${q[1]}" stroke="#227453" stroke-width="2.5"/>`:''}).join('');
  const markers=dots.map(p=>p?`<circle cx="${p[0]}" cy="${p[1]}" r="3.5" fill="#176845"/>`:'').join('');
  return `<svg viewBox="0 0 400 260" aria-hidden="true">${ring}${axes}${shape}${markers}</svg>`;
}
const options = (entries,selected) => entries.map(([k,v])=>`<option value="${escape(k)}" ${k===selected?'selected':''}>${escape(v)}</option>`).join('');
const counts = (name,value) => `<div><span>${name}</span><strong>${fmt(value)}</strong></div>`;
const styles = `
:host{display:block;color:#193b30;font:inherit;--line:#dce6df}
*{box-sizing:border-box}h2,h3,h4,p,figure{margin:0} h2{font-size:1.3rem} h3{font-size:1rem} h4{font-size:.9rem}
section{background:#fff;border:1px solid var(--line);border-radius:14px;padding:clamp(12px,2vw,24px);margin:12px 0}
.top,.filters,.columns,.score,.numbers>div,.bars li{display:flex;gap:12px;align-items:center}
.top{justify-content:space-between;flex-wrap:wrap}.filters{flex-wrap:wrap;align-items:end}
label{display:grid;gap:4px;font-size:.76rem;font-weight:650}
select{font:inherit;font-size:1rem;color:inherit;max-width:100%;background:#fff;border:1px solid #a9bdb2;border-radius:7px;padding:8px}
p,figcaption,.hint{color:#53695e;font-size:.85rem;line-height:1.55}
.columns{align-items:center;flex-wrap:wrap;margin-top:12px}.columns>*{flex:1 1 270px;min-width:0}figure{padding:4px;text-align:center} svg{width:100%;display:block;max-height:300px}table{width:100%;border-collapse:collapse;font-size:.83rem;color:#213e32}td,th{text-align:right;padding:7px 4px;border-bottom:1px solid var(--line);font-variant-numeric:tabular-nums}td:first-child,th:first-child{text-align:left}
thead{color:#53695e} .down{color:#526a5c;font-size:.8rem}summary{cursor:pointer;font-weight:650;font-size:.9rem;padding:6px 0}details{margin-top:10px}details>p{margin:5px 0}a{color:#285d4d}.score{gap:18px}.score b{font-size:2rem;letter-spacing:-.05em}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(220px,100%),1fr));gap:18px;margin:14px 0}.numbers>div{justify-content:space-between;border-bottom:1px solid var(--line);font-size:.82rem;padding:6px 0}.bars{padding:0;margin:8px 0;list-style:none}.bars li{font-size:.77rem;gap:6px}.bars i{display:block;flex:1;background:#edf2ee;height:6px;border-radius:3px;overflow:hidden}.bars b{display:block;background:#347b57;height:100%}.bars span{width:63px}.bars strong{min-width:25px;text-align:right}.method{max-width:66ch}button{font:inherit;cursor:pointer} .duel{margin:8px 0;table-layout:fixed}.duel th:first-child,.duel td:first-child{width:40%;overflow-wrap:anywhere}.duel th{overflow-wrap:anywhere}.duel td,.duel th{vertical-align:top}@media(max-width:430px){.score{align-items:flex-start}section{padding:12px}td,th{font-size:.78rem}.filters>*{max-width:100%}}
`;
let request;
class TeamRadar extends HTMLElement {
  static observedAttributes=['team'];
  constructor() {
    super();
    this.attachShadow({mode:'open'});
    this.group='Teamprofil';
    this.shadowRoot.addEventListener('change',event=>{
      const field=event.target.dataset.field;
      if(!['club','group','keeper'].includes(field))return;
      this[field]=event.target.value;
      if(field==='club')this.keeper='';
      this.draw();
    });
  }
  attributeChangedCallback(){if(this.data&&this.isConnected)this.selectClub()}
  async connectedCallback(){
    this.shadowRoot.textContent='Teamprofil wird geladen …';
    try{
      request ??= fetch('/data/timeline-stats.json?v=hbl-115').then(r=>{if(!r.ok)throw Error();return r.json()}).catch(e=>{request=null;throw e});
      this.data=await request;
      if(this.isConnected)this.selectClub();
    }catch{
      this.shadowRoot.innerHTML='<p>Das Teamprofil konnte nicht geladen werden.</p><button type="button">Erneut laden</button>';
      this.shadowRoot.querySelector('button').onclick=()=>this.connectedCallback();
    }
  }
  selectClub(){
    const scope=this.getAttribute('team'),d=this.data;
    this.club=scope ? d.teamMap?.[scope] || scope : this.club || (d.teams['sr:competitor:5447']?'sr:competitor:5447':Object.keys(d.teams)[0]);
    this.keeper='';
    this.draw();
  }
  draw(){
    const d=this.data, team=d.teams[this.club];
    if(!team){this.shadowRoot.textContent='Für dieses Team liegen keine zugeordneten Spielberichte vor.';return}
    const clubs=Object.values(d.teams), keys=groups[this.group];
    const ranks=keys.map(key=>ranked(team,key,clubs)), perf=teamPerformance(team,clubs);
    const choices=Object.entries(d.teams).map(([id,t])=>[id,t.name]).sort((a,b)=>a[1].localeCompare(b[1],'de'));
    const placements=keys.map(key=>leaguePlacement(team,key,clubs));
    const statRows=keys.map((key,i)=>`<tr><th scope="row">${metrics[key][0]} ${metrics[key][2]===-1?'<span class="down" aria-label="niedriger ist besser">↓</span>':''}</th><td>${raw(team.metrics[key],key)}</td><td>${placeText(placements[i])}</td></tr>`).join('');
    const phases=team.phaseGoals || [], peak=Math.max(1,...phases);
    const bars=phases.map((v,i)=>`<li><span>${i*10}–${(i+1)*10} Min.</span><i><b style="width:${Math.max(0,100*v/peak)}%"></b></i><strong>${fmt(v)}</strong></li>`).join('');
    const timeout=team.timeout||{}, post=team.postSave||{}, attack=team.attack||{};
    const view=this.getAttribute('view');
    const show=section=>!view||view===section?'':'hidden';
    const drivers=perf.parts.filter(part=>Number.isFinite(part.rank)).map(part=>({...part,impact:part.weight*(part.rank-50)/200}));
    const impactList=(title,items)=>`<div><h4>${title}</h4><ul>${items.slice(0,3).map(part=>`<li>${metrics[part.key][0]} · ${part.impact>0?'+':''}${fmt(part.impact)} Pkt.</li>`).join('')||'<li>Kein Beitrag in dieser Richtung.</li>'}</ul></div>`;
    this.shadowRoot.innerHTML=`<style>${styles}</style><section ${show('radar')}><div class="top"><div><h2>Team-Radar</h2><p>${escape(team.name)} · ${fmt(team.games)} Spielberichte</p></div><div class="filters">${this.hasAttribute('team')?'':`<label>Verein<select data-field="club">${options(choices,this.club)}</select></label>`}<label>Kennzahlen<select data-field="group">${options(Object.keys(groups).map(x=>[x,x]),this.group)}</select></label></div></div>
      <div class="columns"><figure>${radar(keys,ranks,placements)}<figcaption>Außen liegen die besseren Ligawerte. Die gestrichelte Linie zeigt die Mitte des Ligavergleichs.</figcaption></figure>
      <div><table><thead><tr><th>Kennzahl</th><th>Teamwert</th><th>Ligaplatz</th></tr></thead><tbody>${statRows}</tbody></table><p>↓ Kleinere Werte sind günstiger. Fehlende Werte bleiben offen.</p></div></div>
      <details><summary>Bezugsgrößen und Datenstand</summary><p class="method">${this.method()}</p></details></section>
      <section ${show('score')}><div class="score"><b>${fmt(perf.score)}</b><div><h3>Team-Score · ${escape(team.name)}</h3><p>Eigener Index auf einer Skala von 50 bis 100. Ein mittleres Ligaprofil ergibt 75 Punkte.</p></div></div>
      ${Number.isFinite(perf.score)?`<div class="grid">${impactList('Hebt den Score',drivers.filter(p=>p.impact>0).sort((a,b)=>b.impact-a.impact))}${impactList('Drückt den Score',drivers.filter(p=>p.impact<0).sort((a,b)=>a.impact-b.impact))}</div>`:''}
      <details><summary>Gewichte und Berechnung</summary><p class="method">Der Index verbindet positive und negative Aktionen nach dem Grundgedanken des HPI. Für jedes Merkmal erhält das Team einen Perzentilrang unter den Vereinen mit Daten. Gleichstände teilen sich einen Rang. Der Teamwert entspricht 50 plus der Hälfte des gewichteten Perzentilmittels. Alle elf Kennzahlen müssen vorliegen. Tore nach eigener Auszeit gehen als Durchschnitt je erfasstem Spiel ein.</p><table><thead><tr><th>Bestandteil</th><th>Gewicht</th><th>Ligaplatz</th></tr></thead><tbody>${perf.parts.map(p=>`<tr><th scope="row">${metrics[p.key][0]} ${metrics[p.key][2]===-1?'↓':''}</th><td>${p.weight} %</td><td>${placeText(leaguePlacement(team,p.key,clubs))}</td></tr>`).join('')}</tbody></table><p><a href="https://www.opel-hbl.de/de/more/content/77606" target="_blank" rel="noopener noreferrer">HBL-Hintergrund zur Bewertung von Spielaktionen</a></p></details></section>
      <section ${show('phases')}><h3>Angriffsphasen</h3><div class="grid"><div><h4>Tore nach Spielzeit</h4><ul class="bars">${bars}</ul></div><div><h4>Nach eigener Auszeit</h4><div class="numbers">${counts('Torerfolge',timeout.goals)}${counts('Auswertbare Auszeiten',timeout.known)}${counts('Ausgang offen',timeout.unknown)}</div><p>${raw(team.metrics.timeoutPct,'timeoutPct')} Torerfolg in auswertbaren Situationen.</p></div><div><h4>Nach eigener Parade</h4><div class="numbers">${counts('Nächstes Tor selbst erzielt',post.goalsFor)}${counts('Nächstes Tor kassiert',post.goalsAgainst)}${counts('Ausgang offen',post.unresolved)}</div></div><div><h4>Ø Angriffsdauer</h4><div class="numbers">${counts('Sekunden',team.metrics.attackSeconds)}${counts('Messbare Angriffe',attack.count)}</div></div></div>
      ${this.duels(team)}</section>`;
  }
  method(){
    return 'Die Teamwerte stammen aus den zugeordneten Spielberichten sowie dem HBL-Datenbestand. Ereignishäufigkeiten sind je Spiel angegeben. Quoten verwenden die zuordenbaren Versuche. Für die Durchbruchquote zählen die als Durchbruch markierten Würfe der erfassten Spielberichte. Die Angriffsdauer ist aus Zeitabständen zwischen Ereignissen geschätzt. HPI und Crunchtime verwenden die verfügbaren Spielerwerte. Der Ligaplatz berücksichtigt je Kennzahl die Teams mit einem verfügbaren Wert. Bei Gleichstand teilen sich Teams den Platz.';
  }
  duels(team){
    const name=id=>{const p=this.data.players?.[id];return (typeof p==='string'?p:p?.name) || id};
    const keepers=Object.entries(team.duels||{}).map(([id,shooters])=>[id,name(id),shooters]).sort((a,b)=>a[1].localeCompare(b[1],'de'));
    if(!keepers.length)return '<h4>Torwartduelle</h4><p>Es liegen keine zugeordneten Duelle vor.</p>';
    const [id,,shooters]=keepers.find(([id])=>id===this.keeper)||keepers[0];
    const rows=Object.entries(shooters).map(([id,s])=>({...s,name:name(id)})).sort((a,b)=>b.saves-a.saves || b.goals-a.goals || a.name.localeCompare(b.name,'de'));
    return `<details ${this.keeper?'open':''}><summary>Torwartduelle nach Anzahl der Paraden</summary><label>Torhüter<select data-field="keeper">${options(keepers,id)}</select></label><table class="duel"><thead><tr><th>Werfer</th><th>Paraden</th><th>Gegentore</th><th>Quote</th></tr></thead><tbody>${rows.map(s=>`<tr><th scope="row">${escape(s.name)}</th><td>${fmt(s.saves)}</td><td>${fmt(s.goals)}</td><td>${raw(s.saves+s.goals ? 100*s.saves/(s.saves+s.goals):null,'savePct')}</td></tr>`).join('')}</tbody></table><p>Die Quote bezieht sich auf die diesem Werfer und Torhüter zugeordneten Tore und Paraden.</p></details>`;
  }
}
if(!customElements.get('team-radar'))customElements.define('team-radar',TeamRadar);
