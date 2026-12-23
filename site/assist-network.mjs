import {applyNetworkRoles} from './role-overrides.mjs';
import {TIERS} from './benchmarks.mjs';
let dataset;
export const goalKinds={wing:'Außen',fast:'Gegenstoß',pivot:'Kreis (Pivot)',nine:'9 Meter',six:'6 Meter',breakthrough:'Durchbruch',seven:'Siebenmeter',free:'Direkter Freiwurf',back:'Eigene Hälfte',unknown:'Unbekannt'};
const arrowWidth=count=>1.1 + 0.62*Math.min(14,count-1) + 1.1*Math.log1p(Math.max(0,count-15));
// Perzentilrang wie bei Spieler- und Teamwertung: 100*(kleiner + 0,5*gleich)/n
const pct=(sorted,v)=>{let lo=0,eq=0;for(const x of sorted){if(x<v)lo++;else if(x===v)eq++;}return sorted.length?100*(lo+.5*eq)/sorted.length:50};
const tierOf=p=>TIERS.find(t=>p>=t.min)||TIERS[TIERS.length-1];
const point={LW:[36,100],RW:[324,100],P:[180,108],LB:[50,168],CB:[180,204],RB:[310,168],G:[180,252],unknown:[55,252]};
const labels={LW:'LA',RW:'RA',P:'Kreis',LB:'RL',CB:'RM',RB:'RR',G:'TW',unknown:'Offen'};
const zone={wing_left:[36,30],wing_right:[324,30],six_meter_left:[100,56],six_meter_centre:[180,62],six_meter_right:[260,56],nine_meter_left:[96,132],nine_meter_centre:[180,150],nine_meter_right:[264,132],back_court:[110,236],unknown:[290,236]};
const zoneName={wing_left:'Außen links',wing_right:'Außen rechts',six_meter_left:'6 m links',six_meter_centre:'6 m Mitte',six_meter_right:'6 m rechts',nine_meter_left:'9 m links',nine_meter_centre:'9 m Mitte',nine_meter_right:'9 m rechts',back_court:'Eigene Hälfte',unknown:'Unbekannt'};
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const name=s=>s?.split(', ').reverse().join(' ')||'Unbekannt';
const option=(id,text,sel)=>`<option value="${esc(id)}" ${id===sel?'selected':''}>${esc(text)}</option>`;
class AssistNetwork extends HTMLElement{
 async connectedCallback(){
  this.textContent='Vorlagen werden geladen …';
  try{
   dataset??=fetch((new URLSearchParams(location.search).get('league')==='hbl2'?'data/hbl2/':'data/')+'assist-network.json?v=hbl-115').then(r=>{if(!r.ok)throw Error();return r.json()}).then(applyNetworkRoles).catch(e=>{dataset=null;throw e});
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
  const all=[...edges.values()];
  const base=this.baseline(targetZone,this.kind,!!this.game);
  const teamGames=this.game?1:Math.max(1,matches.length);
  const groupOf=e=>targetZone?e.b:(d.roles[e.a]||'unknown')+'>'+(d.roles[e.b]||'unknown');
  for(const e of all){
   e.rate=e.events.length/teamGames;
   const g=base.groups.get(groupOf(e));const pool=g&&g.length>=8?g:base.all;
   e.pool=pool.length;e.rank=1+pool.filter(v=>v>e.rate+1e-9).length;e.tier=tierOf(pct(pool,e.rate));e.same=pool===g;
  }
  if(this.min==null)this.min=(!player&&!this.game&&all.length>30)?2:1;
  const list=all.filter(e=>e.events.length>=this.min).sort((a,b)=>b.events.length-a.events.length||a.k.localeCompare(b.k));
  const hidden=all.length-list.length;
  const share=t=>({elite:'Top 10 %',above:'Top 10–35 %',average:'mittlere 30 %',below:'untere 10–35 %',poor:'untere 10 %'})[t.id]||'';
  const perGame=v=>v.toLocaleString('de-DE',{maximumFractionDigits:2});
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
   if(targetZone)nodes.set(end.join(),[end,zoneName[e.b]||e.b,1]);
   const dx=u-x,dy=v-y,len=Math.hypot(dx,dy);
   const group=lanes.get(start.join()+':'+end.join());
   const fraction=(group.indexOf(e)+1)/(group.length+1);
   const bend=group.length===1?13:4+68*fraction;
   const clamp=(v,min,max)=>Math.min(max,Math.max(min,v));
   let path,hx,hy,ex,ey;const w=arrowWidth(e.events.length),head=Math.min(15,Math.max(7,w*2)),c=e.tier.color;
   if(len){const nx=dx/len,ny=dy/len,sx=x+nx*13,sy=y+ny*13;ex=u-nx*14;ey=v-ny*14;const cx=clamp((x+u)/2-ny*bend,8,352),cy=clamp((y+v)/2+nx*bend,17,260);
    const tx=ex-cx,ty=ey-cy,tl=Math.hypot(tx,ty)||1;hx=tx/tl;hy=ty/tl;const bx=ex-hx*head*.8,by=ey-hy*head*.8;
    path=`M${sx},${sy} Q${cx},${cy} ${bx},${by}`;e.start=[sx,sy];}
   else {
    const span=15+26*fraction, h=22+24*fraction;ex=x+9;ey=y-5;hx=.45;hy=.89;
    path=`M${x-9},${y-5} Q${clamp(x-span,5,355)},${Math.max(17,y-h)} ${x},${Math.max(16,y-h)} T${ex-hx*head*.8},${ey-hy*head*.8}`;e.start=[x-9,y-5];
   }
   const px=-hy,py=hx,tip=`${ex},${ey} ${ex-hx*head+px*head*.55},${ey-hy*head+py*head*.55} ${ex-hx*head-px*head*.55},${ey-hy*head-py*head*.55}`;
   const op=selected?(selected===e?1:.12):.9;
   return `<g class="assist-link" data-link="${esc(e.k)}" opacity="${op}"><title>${esc(pair(e))} · ${e.events.length} Vorlage${e.events.length===1?'':'n'}${this.game?'':` (${perGame(e.rate)} pro Spiel)`} · Platz ${e.rank} von ${e.pool} ${e.same?'vergleichbaren ':''}Verbindungen der Liga · ${e.tier.label}</title><path d="${path}" fill="none" stroke="#fff" stroke-width="${w+2.2}" stroke-linecap="round" opacity=".85"/><path d="${path}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round"/><circle cx="${e.start[0]}" cy="${e.start[1]}" r="${Math.max(2.6,w*.75)}" fill="#fff" stroke="${c}" stroke-width="1.6"/><polygon points="${tip}" fill="${c}" stroke="#fff" stroke-width=".8" stroke-linejoin="round"/></g>`;
  });
  const ids=[...new Set(linked.flatMap(g=>[g.assist,g.scorer]))].sort((a,b)=>name(d.players[a]).localeCompare(name(d.players[b]),'de'));
  this.innerHTML=`<section class="assist-pane"><div class="assist-controls">${selectable?field('team','Verein',options(Object.entries(teams).sort((a,b)=>a[1].localeCompare(b[1])),team)):''}
  ${field('game','Zeitraum',option('','Alle '+matches.length+' Spiele',this.game)+options(matches.map(([id,m])=>[id,m.date.split('-').reverse().join('.')+' · '+teams[m.home===team?m.away:m.home]]),this.game))}
  ${!this.hasAttribute('player')?field('player','Spieler',option('','Gesamter Verein',player)+options(ids.map(id=>[id,name(d.players[id])]),player)):''}
  ${player?field('direction','Vorlagen',options([['out','Gegeben'],['in','Erhalten']],this.direction)):''}
  ${field('mode','Ansicht',options([['zones','Spieler → Abschlusszone'],['players','Spieler → Spieler']],this.mode))}
  ${field('min','Mindestens',options([['1','Alle Verbindungen'],['2','ab 2 Vorlagen'],['3','ab 3 Vorlagen'],['5','ab 5 Vorlagen']],String(this.min??1)))}
  ${field('kind','Trefferart',option('','Alle Trefferarten',this.kind)+options(Object.entries(goalKinds),this.kind))}</div>
  <p><strong>${events.length} Vorlagen</strong> · ${esc(teams[team])} · Daten bis ${esc(this.until())}</p>
  <svg viewBox="0 0 360 270" role="img" aria-label="Vorlagen auf dem schematischen Handballfeld">
  <rect x="1" y="12" width="358" height="256" rx="6" fill="#f1f1f1" stroke="#b7b7b7"/><path d="M152 12V4H208V12 M21 12Q40 129 180 129T339 12" fill="none" stroke="#a8a8a8"/>${list.map((e,i)=>[e,paths[i]]).filter(([e])=>e!==selected).reverse().map(([,p])=>p).join('')}${selected?paths[list.indexOf(selected)]:''}
  ${[...nodes.values()].map(([[x,y],s,z])=>{const w=Math.max(26,s.length*6.4+12);return `<g class="assist-node" pointer-events="none"><rect x="${x-w/2}" y="${y-9}" width="${w}" height="18" rx="${z?4:9}" fill="${z?'#e9f2ff':'#ffffff'}" fill-opacity=".95" stroke="${z?'#7d9cc8':'#acacac'}" ${z?'stroke-dasharray="3 2"':''}/><text x="${x}" y="${y+4}" text-anchor="middle" font-size="11" font-weight="600" fill="#202020">${esc(s)}</text></g>`}).join('')}</svg>
  <div class="assist-legend" aria-label="Farblegende">${TIERS.map(t=>`<span><i style="background:${t.color}"></i><b>${t.label}</b> ${share(t)}</span>`).join('')}</div>
  <p class="assist-meta"><b>So liest du die Karte:</b> ○ Kreis = Vorlagengeber (rundes Feld), ▶ Spitze = ${targetZone?'Abschlusszone (eckiges, gestricheltes Feld)':'Torschütze'}. Dicke = Anzahl Vorlagen. Farbe = Rang im Ligavergleich${this.game?' (je Spiel)':' (Vorlagen pro Spiel)'}${this.kind?' für diese Trefferart':''}: Jede Verbindung wird mit allen gleichartigen Verbindungen der anderen Spieler und Vereine verglichen, ${targetZone?'also mit allen Vorlagen in dieselbe Abschlusszone':'also mit derselben Positionskombination (z. B. RM → Kreis)'}. Die Grenzen verschieben sich mit jedem neuen Spiel. Stufen wie in der Spieler- und Teamwertung; Mauszeiger auf einem Pfeil zeigt den genauen Rang. Startpunkte sind schematische Kaderpositionen; der echte Passort fehlt in den Daten. ${list.length} Verbindungen sichtbar${hidden?`, ${hidden} seltene ausgeblendet`:''}.${selected?' Gewählte Verbindung hervorgehoben.':''}</p>
  ${field('selected','Verbindung und Spielszenen',option('','Alle Verbindungen',selected?.k||'')+options(list.map(e=>[e.k,pair(e)+' · '+e.events.length]),selected?.k))}
  ${selected?`<ol>${selected.events.slice().sort((a,b)=>d.game_coverage[a.game].date.localeCompare(d.game_coverage[b.game].date)).map(g=>{const m=d.game_coverage[g.game];return `<li>${m.date} · ${esc(teams[m.home===team?m.away:m.home])} · ${esc(g.clock||'–')} · ${esc(name(d.players[g.assist]))} → ${esc(name(d.players[g.scorer]))} · ${esc(zoneName[g.zone]||g.zone)}</li>`}).join('')}</ol>`:`<details><summary>Alle ${list.length} Verbindungen</summary><ol>${list.map(e=>`<li><button type="button" data-edge="${esc(e.k)}"><i class="assist-dot" style="background:${e.tier.color}"></i>${esc(pair(e))} · ${e.events.length} <small>${e.tier.label} · Platz ${e.rank}/${e.pool}</small></button></li>`).join('')}</ol></details>`}</section>`;
  this.querySelectorAll('select').forEach(s=>s.onchange=()=>{const key=s.dataset.field;this[key]=key==='min'?+s.value:s.value;if(key!=='selected')this.selected=null;if(key==='team'){this.player='';this.game='';this.min=null}if(key==='game'&&!this.hasAttribute('player'))this.player='';this.draw()});
  this.querySelectorAll('[data-edge], [data-link]').forEach(b=>b.onclick=()=>{this.selected=b.dataset.edge||b.dataset.link;this.draw()});
 }
 until(){const ds=Object.values(this.d.game_coverage).map(m=>m.date).sort();return (ds.at(-1)||'').split('-').reverse().join('.')}
 baseline(zones,kind,perGame){
  // Vergleichswerte der ganzen Liga: Vorlagen pro Spiel je Verbindung, gruppiert nach Zielzone bzw. Positionspaar
  const key=[zones,kind,perGame].join('|');this.cache??={};if(this.cache[key])return this.cache[key];
  const d=this.d,games=new Map;
  for(const m of Object.values(d.game_coverage))for(const t of [m.home,m.away])games.set(t,(games.get(t)||0)+1);
  const m=new Map;
  for(const g of d.goals){if(!g.assist||!g.scorer)continue;if(kind&&(g.kind||'unknown')!==kind)continue;
   const k=(perGame?g.game+'|':'')+g.team+'|'+g.assist+'|'+(zones?g.zone:g.scorer);
   const row=m.get(k)||{n:0,team:g.team,group:zones?g.zone:(d.roles[g.assist]||'unknown')+'>'+(d.roles[g.scorer]||'unknown')};row.n++;m.set(k,row)}
  const groups=new Map,all=[];
  for(const r of m.values()){const v=perGame?r.n:r.n/Math.max(1,games.get(r.team)||1);all.push(v);if(!groups.has(r.group))groups.set(r.group,[]);groups.get(r.group).push(v)}
  all.sort((a,b)=>a-b);for(const g of groups.values())g.sort((a,b)=>a-b);
  return this.cache[key]={all,groups};
 }
 constructor(){super();this.marker='assist-'+(++AssistNetwork.sequence)}
}
AssistNetwork.sequence=0;
customElements.define('assist-network',AssistNetwork);
