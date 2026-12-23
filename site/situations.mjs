const esc = v => String(v ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
const pct = (n,d) => d ? (100*n/d).toLocaleString('de-DE',{maximumFractionDigits:1})+' %' : '–';
const types={penalty:'Siebenmeter',breakthrough:'Durchbruch',pivot:'Kreis',fast_break:'Gegenstoß',direct_free_throw:'Direkter Freiwurf',unknown:'Ohne Abschlussart'};
let pending;
class Situations extends HTMLElement {
  async connectedCallback(){
    this.textContent='Wurfszenen werden geladen …';
    this.state={from:'55',to:'60',margin:'1',kind:'field',opponent:'',role:'shooter',duel:'',page:0};
    try {
      pending??=fetch((new URLSearchParams(location.search).get('league')==='hbl2'?'data/hbl2/':'data/')+'situations.json').then(r=>{if(!r.ok)throw Error();return r.json()}).catch(e=>{pending=null;throw e});
      this.data=await pending;
      if(this.isConnected)this.draw();
    } catch {this.textContent='Wurfszenen konnten nicht geladen werden.'}
    this.onchange=e=>{const k=e.target.name;if(k){this.state[k]=e.target.value;this.state.page=0;this.draw()}};
    this.onclick=e=>{const b=e.target.closest('[data-page]');if(b){this.state.page+=Number(b.dataset.page);this.draw()}};
  }
  draw(){
    const {shots,games,names}=this.data,s=this.state, team=this.getAttribute('team'), player=this.getAttribute('player');
    const personal=this.hasAttribute('player'), league=!this.hasAttribute('team');
    const keeper=this.hasAttribute('keeper')||(league&&s.role==='keeper');
    const teams=new Map(games.flatMap(g=>[[g[3],g[1]],[g[4],g[2]]]));
    const select=(key,label,options)=>'<label>'+label+'<select name="'+key+'">'+options.map(([v,l])=>'<option value="'+esc(v)+'" '+(String(v)===s[key]?'selected':'')+'>'+esc(l)+'</option>').join('')+'</select></label>';
    const times=Array.from({length:61},(_,i)=>[i,String(i).padStart(2,'0')+':00']);
    const choices=[['','Alle Abschlüsse'],['field','Ohne Siebenmeter'],...Object.entries(types)];
    const duelPool=personal?[...new Set(shots.filter(x=>keeper?x[7]===player:x[6]===player).map(x=>keeper?x[6]:x[7]).filter(Boolean))].sort((a,b)=>names[a].localeCompare(names[b],'de')):[];
    const controls=(league?select('role','Auswertung',[['shooter','Werfer'],['keeper','Torhüter']]):'')+select('from','Von',times)+select('to','Bis',times)+select('margin','Spielstand vor dem Wurf',[['','Jeder Spielstand'],['1','Max. ein Tor Abstand'],['equal','Gleichstand'],['behind','Rückstand'],['ahead','Führung']])+select('kind','Abschlussart',choices)+select('opponent','Gegner',[['','Alle Gegner'],...[...teams].filter(([id])=>id!==team).sort((a,b)=>a[1].localeCompare(b[1],'de'))])+(personal?select('duel',keeper?'Werfer':'Torhüter',[['','Alle'],...duelPool.map(id=>[id,names[id]])]):'');
    let teamShots=0,other=0,otherWins=0,wins=0;
    const selected=[],covered=new Set(), leaders=new Map();
    for(const [game,id,time,home,h,a,who,goalie,type,outcome] of shots){
      const g=games[game],attack=g[home?3:4],defend=g[home?4:3];
      if((!league&&(keeper?defend:attack)!==team) || (s.opponent&&(keeper?attack:defend)!==s.opponent))continue;
      covered.add(game);
      if(keeper && !['Parade','Tor'].includes(outcome))continue;
      if(s.kind==='field'?type==='penalty':s.kind&&type!==s.kind)continue;
      const delta=(home?1:-1)*(keeper?-1:1)*(h-a);
      const inScore= !s.margin || (s.margin==='1'?Math.abs(delta)<=1:s.margin==='equal'?delta===0:s.margin==='behind'?delta<0:delta>0);
      const inside=time>=60*Number(s.from)&&time<=60*Number(s.to)&&inScore;
      if(s.duel && (keeper?who:goalie)!==s.duel)continue;
      if(inside)teamShots++;
      if(personal && (keeper?goalie:who)!==player)continue;
      const win=outcome===(keeper?'Parade':'Tor');
      if(!inside){other++;otherWins+=Number(win);continue}
      const actor=keeper?goalie:who;
      if(actor){const row=leaders.get(actor)||{wins:0,shots:0,games:new Set()};row.shots++;row.wins+=Number(win);row.games.add(game);leaders.set(actor,row);}
      wins+=Number(win);selected.push({g,id,time,h,a,who,type,outcome});
    }
    const ranking=(league||!personal)?'<details><summary>'+ (keeper?'Torhüter':'Werfer')+' nach Anzahl der Versuche</summary><div class="table-scroll"><table><thead><tr><th>Spieler</th><th>'+ (keeper?'Paraden':'Treffer')+'/Versuche</th><th>Quote</th><th>Spiele</th></tr></thead><tbody>'+[...leaders].sort((a,b)=>b[1].shots-a[1].shots||b[1].wins-a[1].wins).map(([id,r])=>'<tr><td>'+esc(names[id])+'</td><td>'+r.wins+'/'+r.shots+'</td><td>'+pct(r.wins,r.shots)+'</td><td>'+r.games.size+'</td></tr>').join('')+'</tbody></table></div></details>':'';
    const size=40, page=s.page, slice=selected.slice(page*size,(page+1)*size);
    const scenes=slice.map(x=>'<tr><td><a href="#reports?game='+encodeURIComponent(x.g[0])+'&amp;event='+encodeURIComponent(x.id)+'">'+Math.floor(x.time/60)+':'+String(x.time%60).padStart(2,'0')+' · '+esc(x.g[1])+' – '+esc(x.g[2])+'</a></td><td>'+x.h+':'+x.a+'</td><td>'+esc(names[x.who]||'Unbekannt')+'</td><td>'+esc(types[x.type]||x.type)+'</td><td>'+esc(x.outcome)+'</td></tr>').join('');
    if((personal&&!player)||(!league&&!team)){this.innerHTML='<p>Für dieses Profil fehlt die Ereigniszuordnung.</p>';return;}
    this.innerHTML='<section class="profile-section"><h2>Situationsfilter</h2><div class="filters">'+controls+'</div>'+
      (Number(s.from)>Number(s.to)?'<p>Der Beginn muss vor dem Ende liegen.</p>':
      '<p><strong>'+wins+'/'+selected.length+' '+(keeper?'Paraden':'Treffer')+' · '+pct(wins,selected.length)+'</strong>'+ (personal&&!keeper?' · Anteil an den Teamwürfen '+selected.length+'/'+teamShots+' ('+pct(selected.length,teamShots)+')':'')+'</p><p>Übriges Spiel bei gleicher Gegner- und Abschlussauswahl: '+otherWins+'/'+other+' ('+pct(otherWins,other)+').</p><p>'+new Set(selected.map(x=>x.g[0])).size+' Spiele mit passenden Szenen · '+covered.size+' erfasste Spiele. Spielstände in der Liste in Heim–Gast-Reihenfolge.</p>'+
      ranking+(scenes?'<div class="table-scroll"><table><thead><tr><th>Szene im Spielbericht</th><th>Vor Wurf</th><th>Werfer</th><th>Abschluss</th><th>Ergebnis</th></tr></thead><tbody>'+scenes+'</tbody></table></div>':'<p>Keine zugeordneten Würfe in dieser Auswahl.</p>')+
      (page?'<button class="btn light" data-page="-1">Zurück</button>':'')+((page+1)*size<selected.length?'<button class="btn light" data-page="1">Weitere Szenen</button>':''))+'</section>';
  }
}
customElements.define('shot-situations',Situations);

class EventSequences extends HTMLElement {
  async connectedCallback(){
    try{
      pending??=fetch((new URLSearchParams(location.search).get('league')==='hbl2'?'data/hbl2/':'data/')+'situations.json').then(r=>{if(!r.ok)throw Error();return r.json()}).catch(e=>{pending=null;throw e});
      const data=await pending;
      const render=(type)=>{
        const team=this.getAttribute('team');
        const rows=data.sequences.filter(r=>(!team||r[1]===team)&&(type==='fault'?r[2].startsWith('technical_'):r[2]===type));
        const forTeam=type!=='fault', hits=rows.filter(r=>r[5]===forTeam);
        this.innerHTML='<section class="profile-section"><h2>Die nächsten zehn Sekunden</h2><label>Auslöser <select><option value="fault">Ballverlust durch technischen Fehler</option><option value="shot_saved">Eigene Parade</option><option value="timeout">Eigene Auszeit</option></select></label><p>'+hits.length+'/'+rows.length+' Ereignisse mit '+(forTeam?'eigenem Tor':'Gegentor')+' als nächstem Treffer innerhalb von zehn Sekunden ('+pct(hits.length,rows.length)+'). '+new Set(rows.map(r=>r[0])).size+' Spiele. Nur vollständig beobachtbare Zeitfenster innerhalb einer Halbzeit.</p><details><summary>Treffer im Spielbericht</summary><ul>'+hits.map(r=>{const g=data.games[r[0]];return '<li><a href="#reports?game='+encodeURIComponent(g[0])+'&amp;event='+encodeURIComponent(r[6])+'">'+esc(g[1])+' – '+esc(g[2])+' · Auslöser '+Math.floor(r[4]/60)+':'+String(r[4]%60).padStart(2,'0')+'</a></li>'}).join('')+'</ul></details></section>';
        this.querySelector('select').value=type;
      };
      if(this.isConnected){render('fault');this.onchange=e=>render(e.target.value)}
    }catch{this.textContent='Ereignisfolgen konnten nicht geladen werden.'}
  }
}
customElements.define('event-sequences',EventSequences);
