import {applyNetworkRoles} from './role-overrides.mjs';
let dataset;
export const goalKinds={wing:'Außen',fast:'Gegenstoß',pivot:'Kreis (Pivot)',nine:'9 Meter',six:'6 Meter',breakthrough:'Durchbruch',seven:'Siebenmeter',free:'Direkter Freiwurf',back:'Eigene Hälfte',unknown:'Unbekannt'};
const arrowWidth=count=>0.48 + 0.56*Math.min(16,count-1) + 1.2*Math.log1p(Math.max(0,count-17));
const point={LW:[30,44],RW:[330,44],P:[180,82],LB:[56,150],CB:[180,183],RB:[304,150],G:[180,246],unknown:[55,246]};
const labels={LW:'LA',RW:'RA',P:'Kreis',LB:'RL',CB:'RM',RB:'RR',G:'TW',unknown:'Offen'};
const zone={wing_left:[25,35],wing_right:[335,35],six_meter_left:[97,65],six_meter_centre:[180,80],six_meter_right:[263,65],nine_meter_left:[65,147],nine_meter_centre:[180,165],nine_meter_right:[295,147],back_court:[130,226],unknown:[50,230]};
const zoneName={wing_left:'Außen links',wing_right:'Außen rechts',six_meter_left:'6 m links',six_meter_centre:'6 m Mitte',six_meter_right:'6 m rechts',nine_meter_left:'9 m links',nine_meter_centre:'9 m Mitte',nine_meter_right:'9 m rechts',back_court:'Eigene Hälfte',unknown:'Unbekannt'};
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const name=s=>s?.split(', ').reverse().join(' ')||'Unbekannt';
const option=(id,text,sel)=>`<option value="${esc(id)}" ${id===sel?'selected':''}>${esc(text)}</option>`;
class AssistNetwork extends HTMLElement{
 async connectedCallback(){
  this.textContent='Vorlagen werden geladen …';
  try{
   dataset??=fetch('/data/assist-network.json?v=hbl-115').then(r=>{if(!r.ok)throw Error();return r.json()}).then(applyNetworkRoles).catch(e=>{dataset=null;throw e});
   this.d=await dataset;
   if(!this.isConnected)return;
   const d=this.d;
   this.player=d.playerMap[this.getAttribute('player')]||'';
   if(this.hasAttribute('player')&&!this.player){this.textContent='Für diesen Spieler liegen keine zugeordneten Torereignisse vor.';return}
   this.team=d.teamMap[this.getAttribute('team')]||d.goals.find(g=>this.player&&(g.assist===this.player||g.scorer===this.player))?.team||'sr:competitor:5447';
   this.mode='zones';this.game='';this.kind='';this.direction='out';this.selected=null;this.draw();
  }catch{this.textContent='Vorlagendaten konnten nicht geladen werden.'}
 }
 draw(){
  const d=this.d,team=this.team,teams=d.teams,player=this.player;
  const matches=Object.entries(d.game_coverage).filter(([,m])=>m.home===team||m.away===team).sort((a,b)=>b[1].date.localeCompare(a[1].date));
  const goals=d.goals.filter(g=>g.team===team&&(!this.game||g.game===this.game));
  const linked=goals.filter(g=>g.assist&&g.scorer);
  const events=linked.filter(g=>(!this.kind || (g.kind||'unknown')===this.kind) && (!player||(this.direction==='in'?g.scorer:g.assist)===player));
  const edges=new Map();
  const targetZone=this.mode==='zones';
  for(const g of events){
   const a=g.assist;
   const b=targetZone?g.zone:g.scorer;
   const k=a+'|'+b;
   if(!edges.has(k))edges.set(k,{k,a,b,events:[]});edges.get(k).events.push(g);
  }
  const list=[...edges.values()].sort((a,b)=>b.events.length-a.events.length||a.k.localeCompare(b.k));
  const selected=list.find(e=>e.k===this.selected);

  const label=id=>labels[id]||zoneName[id]||name(d.players[id]);
  const pair=e=>label(e.a)+' → '+label(e.b);
  const field=(key,caption,items)=>`<label>${caption}<select data-field="${key}">${items}</select></label>`;
  const options=(pairs,sel)=>pairs.map(([k,v])=>option(k,v,sel)).join('');
  const selectable=!this.getAttribute('team')&&!this.hasAttribute('player');
  const src=key=>point[d.roles[key]||key]||point.unknown;
  const nodes=new Map(Object.entries(point).filter(([k])=>k!=='unknown').map(([k,p])=>[p.join(),[p,labels[k]]]));
  // Separate connections that share the same two schematic positions.
  const lanes=new Map();
  for(const edge of list){
   const end=targetZone?(zone[edge.b]||zone.unknown):src(edge.b);
   const key=src(edge.a).join()+':'+end.join();
   if(!lanes.has(key))lanes.set(key,[]);
   lanes.get(key).push(edge);
  }
  const paths=list.map(e=>{
   const start=src(e.a),end=targetZone?(zone[e.b]||zone.unknown):src(e.b);
   const [x,y]=start,[u,v]=end;
   if(targetZone)nodes.set(end.join(),[end,zoneName[e.b]||e.b]);
   const dx=u-x,dy=v-y,len=Math.hypot(dx,dy);
   const group=lanes.get(start.join()+':'+end.join());
   const fraction=(group.indexOf(e)+1)/(group.length+1);
   const bend=group.length===1?13:4+68*fraction;
   const clamp=(v,min,max)=>Math.min(max,Math.max(min,v));
   let path;
   if(len){const nx=dx/len,ny=dy/len;path=`M${x+nx*12},${y+ny*12} Q${clamp((x+u)/2-ny*bend,8,352)},${clamp((y+v)/2+nx*bend,17,260)} ${u-nx*15},${v-ny*15}`;}
   else {
    const span=15+26*fraction, h=22+24*fraction;
    path=`M${x-9},${y-5} Q${clamp(x-span,5,355)},${Math.max(17,y-h)} ${x},${Math.max(16,y-h)} T${x+9},${y-5}`;
   }
   return `<path data-link="${esc(e.k)}" d="${path}" marker-end="url(#${this.marker}-${e.events.length<=2?3:e.events.length<=6?5:9})" fill="none" stroke="#227262" opacity="${selected?(selected===e?1:.15):.67}" stroke-width="${arrowWidth(e.events.length)}"><title>${esc(pair(e))} · ${e.events.length}</title></path>`;
  });
  const ids=[...new Set(linked.flatMap(g=>[g.assist,g.scorer]))].sort((a,b)=>name(d.players[a]).localeCompare(name(d.players[b]),'de'));
  this.innerHTML=`<section class="assist-pane"><div class="assist-controls">${selectable?field('team','Verein',options(Object.entries(teams).sort((a,b)=>a[1].localeCompare(b[1])),team)):''}
  ${field('game','Zeitraum',option('','Alle '+matches.length+' Spiele',this.game)+options(matches.map(([id,m])=>[id,m.date.split('-').reverse().join('.')+' · '+teams[m.home===team?m.away:m.home]]),this.game))}
  ${!this.hasAttribute('player')?field('player','Spieler',option('','Gesamter Verein',player)+options(ids.map(id=>[id,name(d.players[id])]),player)):''}
  ${player?field('direction','Vorlagen',options([['out','Gegeben'],['in','Erhalten']],this.direction)):''}
  ${field('mode','Ansicht',options([['zones','Spieler → Abschlusszone'],['players','Spieler → Spieler']],this.mode))}
  ${field('kind','Trefferart',option('','Alle Trefferarten',this.kind)+options(Object.entries(goalKinds),this.kind))}</div>
  <p><strong>${events.length} Vorlagen</strong> · ${esc(teams[team])} · Daten bis 21.11.2026</p>
  <svg viewBox="0 0 360 270" role="img" aria-label="Vorlagen auf dem schematischen Handballfeld"><defs> ${[3,5,9].map(size=>`<marker id="${this.marker}-${size}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="${size}" markerHeight="${size}" markerUnits="userSpaceOnUse" orient="auto"><path d="M0 0L10 5L0 10z" fill="#227262"/></marker>`).join('')}</defs>
  <rect x="1" y="12" width="358" height="256" rx="6" fill="#edf5ef" stroke="#acc2b7"/><path d="M152 12V4H208V12 M21 12Q40 129 180 129T339 12" fill="none" stroke="#99b8a8"/>${paths.filter((_,i)=>list[i]!==selected).join('')}${selected?paths[list.indexOf(selected)]:''}
  ${[...nodes.values()].map(([[x,y],s])=>`<text x="${x}" y="${y+4}" text-anchor="middle" font-size="12" stroke="#edf5ef" stroke-width="4" paint-order="stroke" fill="#173e36">${esc(s)}</text>`).join('')}</svg>
  <p class="assist-meta">Pfeilstärke nach Vorlagenzahl. Die Startpunkte zeigen schematische Kaderpositionen. Der tatsächliche Passort fehlt im Export. ${list.length} Verbindungen im Feld.${selected?' Gewählte Verbindung hervorgehoben.':''}</p>
  ${field('selected','Verbindung und Spielszenen',option('','Alle Verbindungen',selected?.k||'')+options(list.map(e=>[e.k,pair(e)+' · '+e.events.length]),selected?.k))}
  ${selected?`<ol>${selected.events.slice().sort((a,b)=>d.game_coverage[a.game].date.localeCompare(d.game_coverage[b.game].date)).map(g=>{const m=d.game_coverage[g.game];return `<li>${m.date} · ${esc(teams[m.home===team?m.away:m.home])} · ${esc(g.clock||'–')} · ${esc(name(d.players[g.assist]))} → ${esc(name(d.players[g.scorer]))} · ${esc(zoneName[g.zone]||g.zone)}</li>`}).join('')}</ol>`:`<details><summary>Alle ${list.length} Verbindungen</summary><ol>${list.map(e=>`<li><button type="button" data-edge="${esc(e.k)}">${esc(pair(e))} · ${e.events.length}</button></li>`).join('')}</ol></details>`}</section>`;
  this.querySelectorAll('select').forEach(s=>s.onchange=()=>{const key=s.dataset.field;this[key]=s.value;if(key!=='selected')this.selected=null;if(key==='team'){this.player='';this.game=''}if(key==='game'&&!this.hasAttribute('player'))this.player='';this.draw()});
  this.querySelectorAll('[data-edge], [data-link]').forEach(b=>b.onclick=()=>{this.selected=b.dataset.edge||b.dataset.link;this.draw()});
 }
 constructor(){super();this.marker='assist-'+(++AssistNetwork.sequence)}
}
AssistNetwork.sequence=0;
customElements.define('assist-network',AssistNetwork);
