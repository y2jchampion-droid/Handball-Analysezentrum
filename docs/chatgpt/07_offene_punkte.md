# Weitere Datenregeln und Zuordnungen

Datenstand: veröffentlichter Projektstand f4d3bab vom 02.12.2026 (1. HBL, 124 Timelines).

Die Kaderkorrektur wird bei der Anzeige auf Team und Spieler angewendet. teamMap und playerMap verknüpfen die UUIDs der HBL mit Sportradar. Die Zuordnung wird vom Timeline-Builder aus vorhandenen Maps übernommen und über dc_id/sr_id im HPI-Datensatz ergänzt. Ein Ursprung jeder einzelnen Zuordnung ist nicht protokolliert. Die folgenden Originalmodule enthalten die Importprüfungen, Rollen, Auswahllogik und Wurf-/Passableitungen.

## Prüfprotokoll des HBL-Basisexports

```json
[
  {
    "pruefung": "Saison-Spielplan",
    "status": "OK",
    "details": "306 Spiele; erwartet 18*17=306."
  },
  {
    "pruefung": "Saison-Teams",
    "status": "OK",
    "details": "18 Teams"
  },
  {
    "pruefung": "Endergebnisse",
    "status": "OK",
    "details": "Alle bestätigten Spiele mit zwei Ergebnissen."
  },
  {
    "pruefung": "Kader ohne Namensressource",
    "status": "HINWEIS",
    "details": "[\"9e783de3-6131-11f0-bc1e-dd4a3ddf6eaf\"]"
  },
  {
    "pruefung": "Tracking-Abdeckung",
    "status": "HINWEIS",
    "details": "Nur öffentlich ausgelieferte Saison-/Spieltagsmetriken sowie sechs Top-5-Listen. Keine vollständigen KINEXON-Rohpositions-, Pass-, Sprint- oder Wurfgeschwindigkeitsdaten aller Spieler/Spiele verfügbar."
  },
  {
    "pruefung": "Live-Snapshot",
    "status": "HINWEIS",
    "details": "Abrufe erfolgten während laufender Spiele. Quellzeiten je Antwort sind gespeichert. Saison-, Dashboard-, Spieltags- und HPI-Werte können durch Live-Aktualisierung/Caches voneinander abweichen."
  },
  {
    "pruefung": "HPI-Skalen",
    "status": "HINWEIS",
    "details": "handballPerformanceIndex im Statistik-Dashboard und index.avg des HPI-Dashboards separat gespeichert; nicht addieren oder gleichsetzen."
  },
  {
    "pruefung": "Abweichende Saison-Quellwerte",
    "status": "HINWEIS",
    "details": "20 Abweichungen. Details in quellenvergleich.csv; Originalstände bleiben getrennt."
  }
]
```

### public/role-overrides.mjs

```javascript
// Redaktionelle Kaderrollen für die HBL-Saison 2026/27.
const overrides = [
  { player: 'fe9fc8c6-3954-11ef-b8d2-0d6c0b831129', team: 'fea93a14-3952-11ef-a7e0-af5c55c3771d', position: 'LB' }
];

export function applyRosterRoles(data) {
  for (const override of overrides) {
    for (const row of data.roster) {
      if (row.player === override.player && row.team === override.team) row.position = override.position;
    }
  }
}

export function applyNetworkRoles(data) {
  for (const override of overrides) {
    const player = data.playerMap[override.player];
    if (player) data.roles[player] = override.position;
  }
  return data;
}

```

### lib/hbl/importer.mjs

```javascript
import {activeRound,reusableRound,completeRound} from './round-cache.mjs';
import {retryableStatus,retryDecision,canResume} from './update-retry.mjs';
import {extractHalves,validHalves} from './halves.mjs';
import {leagueConfig} from './leagues.mjs';
import {refreshPredictions} from './live-predictions.mjs';
export const SID='c4a3125f-79f2-11f1-9a19-5f7c8c2ed877',HPI=260,COMP='4c445e5c-3956-11ef-9d0e-b74f5c057367';
const ROOT='https://www.opel-hbl.de',HP='https://hpi.handball-bundesliga.de/api',id=x=>String(x||'').split(':').at(-1),num=x=>x===null||x===undefined||x===''?null:Number.isFinite(+x)?+x:null;
export function decodeNuxt(html){const match=html.match(/id="__NUXT_DATA__">([\s\S]*?)<\/script>/);if(!match)throw Error('HBL-Seitendaten fehlen.');const a=JSON.parse(match[1]),cache=new Map;function de(i){if(i<0)return null;if(cache.has(i))return cache.get(i);const v=a[i];if(v&&typeof v==='object'){if(Array.isArray(v)&&typeof v[0]==='string'&&['Reactive','ShallowReactive','Ref','ShallowRef'].includes(v[0]))return de(v[1]);const o=Array.isArray(v)?[]:{};cache.set(i,o);for(const [k,j]of Object.entries(v))o[k]=Number.isInteger(j)?de(j):j;return o}return v}return de(0)}
export function reduceStats(x){if(!Array.isArray(x.data)||!x.data.length)throw Error('Leerer HBL-Statistikdatensatz.');if(x.links?.next)throw Error('HBL-Datensatz ist paginiert; Update abgebrochen statt unvollständig zu speichern.');return x.data.filter(x=>x.statistics).map(x=>({team:id(x.entity?.id),player:id(x.person?.id)||null,stats:x.statistics}))}
export function ingestResources(D,raw){const res=raw.includes?.resources||{},pm=new Map(D.players.map(p=>[p.id,p])),tm=new Map(D.teams.map(t=>[t.id,t]));for(const p of Object.values(res.persons||{})){const images=p.images||[],image=images.find(i=>i.imageType==='PERSON_HEAD')||images.find(i=>i.imageType==='PERSON_WAIST'),old=pm.get(p.personId)||{};pm.set(p.personId,{...old,id:p.personId,name:p.nameFullLocal||p.nameFullLatin||old.name,nationality:p.nationality,dob:p.dob,heightCm:num(p.additionalDetails?.height),weightKg:num(p.additionalDetails?.weight),bioSourceAt:new Date().toISOString(),image:image?.url||old.image||null})}for(const t of Object.values(res.entities||{})){const old=tm.get(t.entityId)||{},logo=(t.images||[]).find(i=>i.imageType==='LOGO');tm.set(t.entityId,{...old,id:t.entityId,name:t.nameFullLocal||old.name,code:t.codeLocal||old.code,logo:logo?.url||old.logo})}D.players=[...pm.values()].sort((a,b)=>a.name.localeCompare(b.name,'de'));D.teams=[...tm.values()].filter(t=>D.teams.some(s=>s.id===t.id)).sort((a,b)=>a.name.localeCompare(b.name,'de'))}
export function convertFixtures(raw,teams,expected=306){if(!Array.isArray(raw.data)||raw.data.length!==expected||raw.links?.next)throw Error('Spielplan unvollständig.');const tm=new Map(teams.map(t=>[t.id,t.name])),venues=raw.includes?.resources?.venues||{};return raw.data.map(f=>{const h=f.competitors?.find(c=>c.isHome),a=f.competitors?.find(c=>!c.isHome);if(!h||!a)throw Error('Spiel ohne vollständige Paarung.');return {spiel_id:f.fixtureId,spieltag:+f.roundNumber,anwurf_utc:f.startTimeUTC||null,status:f.status,heimteam:tm.get(h.entityId)||'Team',auswaertsteam:tm.get(a.entityId)||'Team',heimtore:num(h.score),auswaertstore:num(a.score),zuschauer:f.attendance??null,halle:venues[f.venue?.id]?.nameLocal||null,homeId:h.entityId,awayId:a.entityId}}).sort((a,b)=>(a.anwurf_utc||'').localeCompare(b.anwurf_utc||''))}
function strip(s){return s.replace(/<[^>]*>/g,' ').replace(/&nbsp;/g,' ').replace(/&amp;/g,'&').replace(/&#39;/g,"'").replace(/&quot;/g,'"').replace(/\s+/g,' ').trim()}
export function trackingRows(page,typ,url){const strings=new Set;function walk(x){if(typeof x==='string'&&x.includes('<table'))strings.add(x);else if(x&&typeof x==='object')Object.values(x).forEach(walk)}walk(page.data);const out=[];for(const s of strings)for(const match of s.matchAll(/<table[\s\S]*?<\/table>/g)){const before=strip(s.slice(0,match.index)).toLowerCase(),metric=before.includes('distanz')||before.includes('laufstrecke')?'Laufdistanz (MAXIMUM PRO SPIEL)':before.includes('schnell')||before.includes('geschwindigkeit')&&!before.includes('wurf')?'Geschwindigkeit (MAXIMUM)':'Härteste Tor',unit=metric.startsWith('Lauf')?'km':'km/h';for(const tr of match[0].matchAll(/<tr[\s\S]*?<\/tr>/g)){const cells=[...tr[0].matchAll(/<t[dh][^>]*>([\s\S]*?)<\/t[dh]>/g)].map(m=>strip(m[1]));const rank=parseInt(cells[0]);if(!(rank>=1&&rank<=5)||cells.length<3)continue;const href=tr[0].match(/href="([^"]+)"/),uuid=href?.[1].match(/[0-9a-f]{8}-[0-9a-f-]{27,}/i)?.[0]||null,value=num(cells.at(-1).replace(/[^\d,.-]/g,'').replace(',','.'));if(value===null)continue;out.push({typ,metrik:metric,rang:rank,name_quelle:cells[1],person_oder_team_id:uuid,wert:value,einheit:unit,quelle:url,id_quelle:uuid})}}return out}
export function buildImporter({bucket,seed,seedModel,fetcher=fetch,league='hbl'}){
 const config=leagueConfig(league),SID=config.season,HPI=config.hpi,COMP=config.competition;
 async function storage(operation,key){for(let attempt=0;attempt<3;attempt++)try{return await operation()}catch(e){if(!/10001|10043|internal error|timeout|temporar|429|503|502|cloudflarestatus/i.test(e.message))throw e;e.retryable=true;e.requestKey='storage:'+key;if(attempt===2)throw e;await new Promise(r=>setTimeout(r,700*(attempt+1)))}}
 const get=async key=>{const o=await storage(()=>bucket.get(key),key);return o?o.json():null},put=async(key,v)=>storage(()=>bucket.put(key,JSON.stringify(v),{httpMetadata:{contentType:'application/json'}}),key),baseMain=async()=>{const pointer=await get('current.json');return pointer?await get(`versions/${pointer.version}/main.json`):structuredClone(seed)};
 async function request(url,job,text=false){let r;try{r=await fetcher(url,{headers:{Accept:text?'text/html':'application/json'},signal:AbortSignal.timeout(25000)});if(!r.ok){const e=Error(`HBL-Abruf fehlgeschlagen (${r.status}): ${new URL(url).pathname}`);e.retryable=retryableStatus(r.status);e.requestKey=url;throw e}const value=text?await r.text():await r.json();job.sources.push({quelle_id:job.sources.length+1,datei:new URL(url).pathname,url,abruf_utc:new Date().toISOString(),quellzeit_utc:null});if(job.retry?.key===url)delete job.retry;return value}catch(e){if(e.requestKey)throw e;const err=Error('Abruf '+new URL(url).hostname+new URL(url).pathname+': '+e.message);err.retryable=true;err.requestKey=url;throw err}}
 const api=(path,params={})=>ROOT+'/api/synergy/'+path+'?'+new URLSearchParams({seasonId:SID,...params});
 async function start(){const prior=await get('update-state.json');if(prior?.status==='failed'&&/10001|10043|internal error|cloudflarestatus/i.test(prior.error||''))prior.retryable=true;if(prior?.cachePolicy===2&&canResume(prior)){prior.status='running';prior.retryable=false;delete prior.error;delete prior.retry;prior.updatedAt=new Date().toISOString();await put('update-state.json',prior);return prior}if(prior?.status==='done'&&Date.now()-Date.parse(prior.updatedAt)<60000)return {...prior,cached:true};const job={schema:2,cachePolicy:2,id:crypto.randomUUID(),step:0,status:'running',label:'Saison und Spielplan',startedAt:new Date().toISOString(),updatedAt:new Date().toISOString(),sources:[],roundTasks:[],progress:0};await put('update-state.json',job);return job}
 async function step(jobId,expected){const job=await get('update-state.json');if(!job||job.id!==jobId)throw Error('Update nicht gefunden.');if(job.status!=='running'||job.step!==expected)return job;if(job.retry?.notBefore>Date.now())return job;const prefix=`versions/${job.id}/`;
 try{
 if(job.step===0){const D=await baseMain(),previousMatches=D.matches,previousVersion=D.meta?.version,previousSources=D.sources||[],seasons=await request(ROOT+'/api/synergy/seasons?'+new URLSearchParams({competitionId:COMP}),job);if(!seasons.some(s=>s.seasonId===SID))throw Error('Die gewählte Saison ist auf der HBL nicht mehr verfügbar.');const roster=await request(api('season/roster',{offset:'0'}),job);if(!roster.data?.length||roster.links?.next)throw Error('Kaderdaten unvollständig.');D.roster=roster.data.map(r=>({team:r.entityId,player:r.personId,position:r.position,bib:r.bib}));ingestResources(D,await request(api('season/teams-in-season'),job));const fixtures=await request(api('season/fixtures'),job);const priorHalves=new Map([...seed.matches,...D.matches].filter(m=>m.halves).map(m=>[m.spiel_id,m.halves]));D.matches=convertFixtures(fixtures,D.teams,config.games).map(m=>{const p=priorHalves.get(m.spiel_id);return validHalves(p,m.heimtore,m.auswaertstore)?{...m,halves:p}:m});const rounds=await request(api('season/rounds'),job),tournament=await request(HP+'/tournament/'+config.tournament,job),hs=tournament.data?.seasons?.find(s=>s.id===HPI);if(!hs)throw Error('HPI-Saison fehlt.');job.allRoundTasks=rounds.data.filter(r=>D.matches.some(m=>m.spieltag===+r.roundNumber&&['CONFIRMED','IN_PROGRESS'].includes(m.status))).map(r=>({round:+r.roundNumber,code:r.roundCode,hpi:hs.matchdays.find(d=>d.number===+r.roundNumber)?.id})).sort((a,b)=>a.round-b.round);job.currentRound=activeRound(D.matches);job.reusedRounds=[];for(const t of job.allRoundTasks){if(t.round!==job.currentRound&&previousVersion&&reusableRound(t.round,previousMatches,D.matches)){const cached=await get(`versions/${previousVersion}/round-${t.round}.json`);if(completeRound(cached)){await put(prefix+`round-${t.round}.json`,cached);job.reusedRounds.push(t.round)}}}job.roundTasks=job.allRoundTasks.filter(t=>!job.reusedRounds.includes(t.round));job.previousSources=job.reusedRounds.length?previousSources:[];if(job.roundTasks.some(r=>!r.hpi))throw Error('HPI-Spieltagszuordnung fehlt.');D.rounds=job.allRoundTasks.map(r=>r.round);D.meta={...D.meta,league:league,leagueName:config.name,version:job.id,abruf_utc:job.startedAt};D.hpiTrends={};D.sources=[];await put(prefix+'main.json',D);job.total=job.roundTasks.length+5;job.label='Feldspieler, Torhüter und Teamstatistiken';}
 else if(job.step===1){const D=await get(prefix+'main.json');job.seasonParts??=[];const parts=[['field','player-overview','fieldplayer'],['keeper','player-overview','goalkeeper'],['team','team-overview',null]],part=parts.find(([key])=>!job.seasonParts.includes(key));if(part){const [key,path,type]=part;job.label={field:'Feldspieler',keeper:'Torhüter',team:'Teamstatistiken'}[key]+' · Saison';const raw=await request(api('season-statistic/'+path,type?{statisticType:type}:{}),job);D[key]=reduceStats(raw);ingestResources(D,raw);await put(prefix+'main.json',D);job.seasonParts.push(key);return checkpoint(job)}if(league==='hbl2'){job.bioTeams??=[];const teamId=D.teams.map(t=>t.id).find(id=>!job.bioTeams.includes(id));if(teamId){job.label='Spieler-Steckbriefe · '+(job.bioTeams.length+1)+'/'+D.teams.length;ingestResources(D,await request(api('team/season-roster',{teamId}),job));await put(prefix+'main.json',D);job.bioTeams.push(teamId);return checkpoint(job)}}if(D.teams.length!==config.teams||D.field.length<200||D.keeper.length<200||D.team.length!==config.teams)throw Error('Vollständigkeitsprüfung fehlgeschlagen.');job.label='HPI und Crunchtime';}
 else if(job.step===2){const D=await get(prefix+'main.json');D.hpi=(await request(HP+'/index/season/'+HPI,job)).data;for(const p of D.hpi||[]){const person=D.players.find(x=>x.id===p.dc_id);if(person&&p.image)person.image=p.image}D.crunch=(await request(HP+'/crunchtime/season/'+HPI,job)).data;if(!Array.isArray(D.hpi)||D.hpi.length<150||!Array.isArray(D.crunch)||!D.crunch.length)throw Error('HPI oder Crunchtime unvollständig.');await put(prefix+'main.json',D);job.label='Tracking-Toplisten';}
 else if(job.step===3){if(!config.tracking){const D=await get(prefix+'main.json');D.tracking=[];D.trackingNote='Die HBL veröffentlicht für die 2. Bundesliga keine Tracking-Toplisten. Nicht gelieferte Messwerte bleiben leer.';await put(prefix+'main.json',D);job.label=`Spieltagsdaten · ${job.reusedRounds?.length||0} übernommen, ${job.roundTasks.length} zu aktualisieren`;}else{const D=await get(prefix+'main.json'),tracking=[];for(const [typ,path]of [['Spieler','einzelspieler'],['Team','vereinsdaten']]){const url=ROOT+'/de/hbl/statistiken/tracking-daten/'+path,page=decodeNuxt(await request(url,job,true));tracking.push(...trackingRows(page,typ,url))}if(tracking.length<20)throw Error('Tracking-Toplisten nicht vollständig lesbar.');D.tracking=tracking;await put(prefix+'main.json',D);job.label=`Spieltagsdaten · ${job.reusedRounds?.length||0} übernommen, ${job.roundTasks.length} zu aktualisieren`;}}
 else if(job.step<4+job.roundTasks.length){const t=job.roundTasks[job.step-4],file=prefix+`round-${t.round}.partial.json`,round=await get(file)||{},parts=[['field','player-overview','fieldplayer'],['keeper','player-overview','goalkeeper'],['team','team-overview',null],['hpi'],['best7']],part=parts.find(([key])=>!(key in round));if(part){const [key,path,type]=part;job.label=`Spieltag ${t.round} · `+({field:'Feldspieler',keeper:'Torhüter',team:'Teamstatistiken',hpi:'HPI',best7:'HBL-Auswahl'}[key]);if(path)round[key]=reduceStats(await request(api('season-statistic/'+path,{roundCode:t.code,...(type?{statisticType:type}:{})}),job));else {const raw=await request(key==='hpi'?`${HP}/index/season/${HPI}/matchday/${t.hpi}`:`${HP}/team-of-matchday/season/${HPI}/matchday/${t.hpi}`,job);if(key==='hpi'&&!Array.isArray(raw.data))throw Error('HPI-Spieltagsdaten ungültig.');round[key]=raw.data}await put(file,round);return checkpoint(job)}const D=await get(prefix+'main.json');job.halfAttempts??=[];const m=D.matches.find(m=>m.spieltag===t.round&&m.status==='CONFIRMED'&&!validHalves(m.halves,m.heimtore,m.auswaertstore)&&!job.halfAttempts.includes(m.spiel_id));if(m){job.label=`Spieltag ${t.round} · Halbzeitstände`;const raw=await request(`https://embed-api.eui.connect.sportradar.com/v1/embed/${league==='hbl2'?254:248}/fixture_detail?fixtureId=${m.spiel_id}`,job),p=extractHalves(raw.data,m);if(p)m.halves=p;job.halfAttempts.push(m.spiel_id);await put(prefix+'main.json',D);return checkpoint(job)}await put(prefix+`round-${t.round}.json`,round);job.label=`Spieltag ${t.round} `+(job.reusedRounds?.includes(t.round)?'aus gespeichertem Stand übernommen':'geladen');}
 else{const D=await get(prefix+'main.json'),rounds={};for(const t of job.allRoundTasks||job.roundTasks){const r=await get(prefix+`round-${t.round}.json`);if(!r)throw Error('Spieltagsdaten fehlen.');rounds[t.round]=r;for(const p of r.hpi)(D.hpiTrends[p.dc_id]??=[]).push([t.round,p.index?.avg??null])}D.sources=[...(job.previousSources||[]),...job.sources].filter((s,i,a)=>a.findIndex(x=>x.url===s.url&&x.abruf_utc===s.abruf_utc)===i).map((s,i)=>({...s,quelle_id:i+1}));D.meta.reusedRounds=job.reusedRounds||[];const playerRows=[...D.field,...D.keeper];D.meta.hasMinutes=playerRows.some(p=>p.stats.timeOnPlayingField!==null&&p.stats.timeOnPlayingField!==undefined);D.meta.hasTracking=playerRows.some(p=>p.stats.distanceTotal!==null&&p.stats.distanceTotal!==undefined||p.stats.speedMax!==null&&p.stats.speedMax!==undefined);D.meta.abruf_utc=new Date().toISOString();D.meta.version=job.id;D.counts={teams:D.teams.length,players:D.players.length,roster:D.roster.length,matches:D.matches.length,finished:D.matches.filter(m=>m.status==='CONFIRMED').length,aktualisiert:D.meta.abruf_utc};D.checks=[{pruefung:'Letzter vollständiger HBL-Abruf',status:'OK',details:`${D.matches.length} Spiele, ${D.roster.length} Kaderzeilen, ${(job.allRoundTasks||job.roundTasks).length} Spieltage, davon ${job.reusedRounds?.length||0} unverändert übernommen; Abrufe nacheinander, kein atomarer HBL-Live-Snapshot.`}];if(D.meta.hasMinutes===false)D.checks.push({pruefung:'Keine Spieler-Minuten und Tracking-Messwerte',status:'HINWEIS',details:'Diese Liga liefert keine Spielzeiten. Mengenvergleiche und Radars pro Einsatz ab drei Saison-Einsätzen; keine Pro-60-Berechnung.'});if(seedModel){const predictions=refreshPredictions(D,rounds,seedModel);await put(prefix+'predictions.json',predictions);}await put(prefix+'main.json',D);await put('current.json',{version:job.id,updatedAt:D.meta.abruf_utc});job.status='done';job.label='Datenstand vollständig aktualisiert';}
 job.step++;job.updatedAt=new Date().toISOString();await put('update-state.json',job);return job;
 }catch(e){job.error=e.message;job.updatedAt=new Date().toISOString();if(e.retryable){job.retry=retryDecision(job.retry,e);job.retryable=true;if(!job.retry.exhausted){job.status='running';job.label=(job.label||'HBL-Abruf').replace(/ · Wiederholung.*$/,'')+` · Wiederholung ${job.retry.attempts}/3`;await put('update-state.json',job);return job}}job.status='failed';job.label=job.retryable?'HBL vorübergehend nicht erreichbar – Update kann fortgesetzt werden':'Update fehlgeschlagen – letzter vollständiger Stand bleibt erhalten';await put('update-state.json',job);return job}}
 async function checkpoint(job){job.progress=(job.progress||0)+1;job.updatedAt=new Date().toISOString();delete job.error;job.retryable=false;await put('update-state.json',job);return job}

 return {start,step,get,baseMain};
}

```

### model/stage_match_reports.py

```python
"""Stage a match-report update from raw Sportradar Timeline JSON files."""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
from shutil import copy2
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from build_timeline_stats import DATA, build, goal_type


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n")


def stage(inputs, target, date, expected_ids):
    reports = DATA / "match-reports"
    network = json.loads((DATA / "assist-network.json").read_text())
    index = {row["id"]: row for row in json.loads((reports / "index.json").read_text())}
    additions = {}
    for path in inputs:
        report = json.loads(path.read_text())
        event = report["sport_event"]
        event_id = event["id"]
        context = event["sport_event_context"]
        status = report["sport_event_status"]
        totals = report["statistics"]["totals"]["competitors"]
        local_date = datetime.fromisoformat(event["start_time"]).astimezone(ZoneInfo("Europe/Berlin")).date().isoformat()
        if (event_id not in expected_ids or local_date != date
                or context["competition"]["id"] != "sr:competition:149"
                or context["season"]["id"] != "sr:season:143352"
                or status["status"] != "closed" or not report["timeline"]
                or {t["qualifier"] for t in totals} != {"home", "away"}):
            raise ValueError(f"{path.name}: Spiel, Datum, Endstatus oder Berichtsdaten stimmen nicht.")
        if event_id in additions:
            raise ValueError(f"Doppelter Export: {event_id}")
        additions[event_id] = report
    if additions.keys() != expected_ids:
        raise ValueError(f"Fehlende Berichte: {sorted(expected_ids - additions.keys())}")

    target.mkdir(parents=True)
    out_reports = target / "match-reports"
    out_reports.mkdir()
    for path in reports.glob("[0-9]*.json"):
        copy2(path, out_reports / path.name)
    network["goals"] = [goal for goal in network["goals"] if goal["game"] not in additions]
    for game_id, report in additions.items():
        event, status = report["sport_event"], report["sport_event_status"]
        teams = {t["qualifier"]: t for t in event["competitors"]}
        official = [status["home_score"], status["away_score"]]
        index[game_id] = dict(id=game_id, date=event["start_time"], home=teams["home"]["name"],
                              away=teams["away"]["name"], round=event["sport_event_context"]["round"]["number"], score=official)
        counts = Counter()
        linked = 0
        for action in report["timeline"]:
            if action["type"] != "score_change":
                continue
            side = action["competitor"]
            counts[side] += 1
            scorer = action.get("scorer") or {}
            assists = action.get("assists") or []
            assist = next((actor for actor in assists if actor.get("type") == "primary"), assists[0] if assists else {})
            for player in (scorer, assist):
                if player.get("id") and player.get("name"):
                    network["players"].setdefault(player["id"], player["name"])
            linked += int(bool(assist.get("id") and scorer.get("id")))
            network["goals"].append(dict(game=game_id, event=action["id"], team=teams[side]["id"],
                                         clock=action.get("match_clock"), scorer=scorer.get("id"),
                                         assist=assist.get("id"), zone=action.get("zone") or "unknown", kind=goal_type(action)))
        network["game_coverage"][game_id] = dict(date=date, home=teams["home"]["id"], away=teams["away"]["id"],
                                                official_score=official, timeline_score=[counts["home"], counts["away"]], linked_goals=linked)
        save(out_reports / (game_id.rsplit(":", 1)[1] + ".json"), report)

    network["games"] = sorted(set(network["games"]) | additions.keys())
    for section, key in (("player_to_player", "scorer"), ("player_to_zone", "zone")):
        counts = Counter((g["team"], g["assist"], g[key]) for g in network["goals"] if g["assist"] and g["scorer"])
        network[section] = [dict(team=team, assist=assist, count=count, **{key: endpoint})
                            for (team, assist, endpoint), count in counts.most_common()]
    save(target / "assist-network.json", network)
    copy2(DATA / "main.json", target / "main.json")
    save(out_reports / "index.json", sorted(index.values(), key=lambda row: (row["date"], row["id"]), reverse=True))
    with ZipFile(target / "reports.zip", "w") as archive:
        for path in out_reports.glob("[0-9]*.json"):
            archive.write(path, path.name)
    stats = build(target / "reports.zip", target)
    save(target / "timeline-stats.json", stats)
    print(f"{len(additions)} Timeline-Dateien geprüft, {stats['games']} Spiele im vorbereiteten Datenbestand.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", required=True)
    parser.add_argument("--ids", required=True, help="Kommagetrennte numerische Sportradar-IDs")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("inputs", nargs="+", type=Path)
    args = parser.parse_args()
    stage(args.inputs, args.out, args.date, {"sr:sport_event:" + value for value in args.ids.split(",")})

```

### scripts/build-situations.py

```python
"""Build a compact shot index from the published HBL match reports."""
import json
from pathlib import Path

data = Path(__file__).resolve().parents[1] / 'public/data'
reports = data / 'match-reports'
games, shots, sequences, names = [], [], [], {}
outcomes = {'score_change': 'Tor', 'shot_saved': 'Parade', 'shot_off_target': 'Vorbei', 'shot_blocked': 'Block', 'seven_m_missed': '7 m vergeben'}
for match in json.loads((reports / 'index.json').read_text()):
    raw = json.loads((reports / (match['id'].split(':')[-1] + '.json')).read_text())
    sides = {t['qualifier']: t['id'] for t in raw['sport_event']['competitors']}
    score = [0, 0]
    rows = []
    triggers = []
    goals = []
    valid = True
    for order, event in enumerate(raw['timeline']):
        kind = event['type']
        clock = event.get('match_clock', '')
        if ':' in clock and event.get('competitor') in sides:
            m, sec = map(int, clock.split(':'))
            time = 60*m+sec
            if kind in ('technical_ball_fault','technical_rule_fault','timeout','shot_saved'):
                side = event['competitor']
                if kind == 'shot_saved':
                    side = 'home' if side == 'away' else 'away'
                triggers.append((time, order, side, kind, str(event['id'])))
            if kind == 'score_change':
                goals.append((time, order, event['competitor'], str(event['id'])))
        if kind not in outcomes:
            continue
        side = event['competitor']
        home = side == 'home'
        pre = score.copy()
        if kind == 'score_change':
            score[0 if home else 1] += 1
            valid &= score == [event['home_score'], event['away_score']]
        clock = event.get('match_clock', '')
        if ':' not in clock:
            continue
        minute, second = map(int, clock.split(':'))
        players = event.get('players', [])
        keeper = next((p for p in players if p.get('type') in ('goalkeeper', 'saved')), {})
        shooter = event.get('scorer') or event.get('player') or {}
        for p in [keeper, shooter]:
            if p.get('id'):
                names[p['id']] = ' '.join(reversed(p['name'].split(', ')))
        penalty = kind == 'seven_m_missed' or event.get('method') == 'penalty'
        outcome = 'Parade' if any(p.get('type') == 'saved' for p in players) else outcomes[kind]
        rows.append([len(games), str(event['id']), minute*60+second, int(home), *pre,
                     shooter.get('id'), keeper.get('id'), 'penalty' if penalty else event.get('shot_type') or 'unknown', outcome])
    if valid and score == match['score']:
        for time, order, side, kind, event_id in triggers:
            if time % 1800 > 1790 or time in (1800,3600):
                continue
            after = next((goal for goal in goals if goal[1] > order and time <= goal[0] <= time+10), None)
            sequences.append([len(games),sides[side],kind,event_id,time,
                              None if after is None else after[2]==side,
                              None if after is None else after[3]])
        games.append([match['id'], match['home'], match['away'], sides['home'], sides['away']])
        shots.extend(rows)
result = {'games':games, 'shots':shots, 'names':names, 'sequences':sequences}
(data/'situations.json').write_text(json.dumps(result,ensure_ascii=False,separators=(',',':')))
print(len(games), 'Spielberichte,', len(shots), 'Würfe')

```

### public/benchmarks.mjs

```javascript
/** Position-specific descriptive benchmarks, not an overall player-quality model. */
export const TIERS=[{id:'elite',label:'Elite',color:'#2563b9',min:90},{id:'above',label:'Überdurchschnittlich',color:'#24744b',min:65},{id:'average',label:'Durchschnitt',color:'#a47c12',min:35},{id:'below',label:'Unterdurchschnittlich',color:'#b7631c',min:10},{id:'poor',label:'Schlecht',color:'#b33743',min:0}];
export const POSITIONS=['LW','LB','CB','RB','RW','P','G'];
export const POLICY={minGames:3,minMinutes:120,minRoundMinutes:15,minKeeperRoundMinutes:20,minPeers:12,ratePrior:20,thresholds:[10,35,65,90]};
const numeric=v=>typeof v==='number'&&Number.isFinite(v);
// Explicit addition avoids parsing malformed time strings or treating missing values as zero.
export function seconds(v){if(numeric(v))return v;const m=typeof v==='string'&&v.match(/^PT(?:(\d+(?:\.\d+)?)H)?(?:(\d+(?:\.\d+)?)M)?(?:(\d+(?:\.\d+)?)S)?$/);return m?m.slice(1).reduce((n,x,i)=>n+(+x||0)*[3600,60,1][i],0):null}
export function mean(xs){return xs.length?xs.reduce((a,b)=>a+b,0)/xs.length:null}
export function quantile(xs,p){if(!xs.length)return null;const a=[...xs].sort((a,b)=>a-b),i=(a.length-1)*p,l=Math.floor(i);return a[l]+(a[Math.min(l+1,a.length-1)]-a[l])*(i-l)}
export function midrank(value,peers,direction=1){if(!peers.length||!numeric(value))return null;const tol=1e-9*Math.max(1,Math.abs(value));let lower=0,tied=0;for(const p of peers){const diff=(value-p)*direction;if(Math.abs(value-p)<=tol)tied++;else if(diff>0)lower++}return 100*(lower+.5*tied)/peers.length}
export function tierFor(p){if(!numeric(p))return null;return TIERS.find(t=>p>=t.min)||TIERS.at(-1)}
export function normalizePosition(p){const names={'Goalkeeper':'G','Left Wing':'LW','Left Back':'LB','Centre Back':'CB','Center Back':'CB','Right Back':'RB','Right Wing':'RW','Pivot':'P','Line Player':'P'};return POSITIONS.includes(p)?p:(names[p]||null)}
const durationKeys=new Set(['timeOnPlayingField','timeBallPossession']);
const neutral=new Set(['games','shots','distanceTotal','timeOnPlayingField','timeBallPossession','timePlayedPerMatch','handballPerformanceIndex']);
const negative=new Set(['technicalFaults','twoMinuteSuspensions','yellowCards','redCards','blueCards']);
export function definition(metric,scope='field'){
 if(scope.startsWith('hpi-'))return {direction:['avg','last'].includes(metric)?1:null,kind:'plain',unit:metric==='matchdays'?'Spiele':'HPI',label:metric==='avg'?'Ø HPI':metric==='last'?'Letzter HPI':metric==='max'?'Bester HPI':'Spieltage',note:metric==='max'?'Saisonmaximum, keine verlässliche Gesamtnote; viele gleiche Höchstwerte.':metric==='last'?'Letzte Einzelspielleistung; die zugrunde liegenden Spieltage können verschieden sein.':metric==='avg'?'Normalisierter HPI im Positionsvergleich.':'Einsatz-/Stichprobenumfang, keine Leistungsnote.'};
 if(scope==='crunch')return {direction:metric==='avg'?1:null,kind:'plain',unit:metric==='index_matchdays'||metric==='matchdays'?'Spiele':'Punkte',label:metric==='avg'?'Ø Crunchtime':'Crunchtime-Kontext',note:metric==='avg'?'Mindestens drei gewertete Crunchtime-Spiele.':'Umfangs-/Summenwert, keine eigenständige Leistungsnote.'};
 let direction=neutral.has(metric)?null:negative.has(metric)||metric.includes('GoalsAgainst')?-1:1;
 if(metric==='timePlayedPerMatch')return {direction:null,kind:'invalid',unit:'',note:'Das Quellfeld enthält unplausible Nullen. Stattdessen ISO-Spielzeit verwenden.'};
 if(metric==='handballPerformanceIndex')return {direction:null,kind:'invalid',unit:'',note:'Andere HPI-Rohskala. Für Leistung den normalisierten HPI verwenden.'};
 if(metric.includes('Accuracy'))return {direction:1,kind:'rate',unit:'%',minAttempts:metric.includes('SevenMetre')||metric.startsWith('sevenMetre')?10:metric.startsWith('goalKeeper')?metric==='goalKeeperSaveAccuracy'?50:20:metric==='shootingAccuracy'||metric==='fieldShootingAccuracy'?30:15,note:'Quote nach 20 zusätzlichen Vergleichsversuchen zum Positionsmittel geglättet. Bewertung nur mit ausreichender tatsächlicher Versuchszahl.'};
 if(metric==='speedMax')return {direction:1,kind:'plain',unit:'Quelleneinheit',note:'Physischer Höchstwert im Positionsvergleich, keine Gesamtspielernote. Mehr Einsatzzeit bedeutet mehr Messgelegenheiten.'};
 if(metric==='goalKeeperShotsPerGoalsAgainst')return {direction:1,kind:'plain',unit:'Würfe/Gegentor',note:'Mehr Würfe je Gegentor sind günstiger.'};
 if(metric==='games')return {direction:null,kind:'plain',unit:'Spiele',note:'Einsatzanzahl/Stichprobengröße, keine Leistungsnote.'};
 if(durationKeys.has(metric))return {direction:null,kind:'duration',unit:'min',note:'Spielzeit/Ballbesitz sind Einsatz- oder Rollenmerkmale. Mehr ist nicht automatisch besser.'};
 return {direction,kind:'count',unit:metric==='distanceTotal'?'Quelleneinheit':'',note:metric==='distanceTotal'?'Laufumfang ist Belastung und Rollenprofil, kein eindeutiger Leistungsmaßstab.':metric==='shots'?'Wurfvolumen ist nicht automatisch Wurfeffizienz; Quote und Tore separat betrachten.':direction===-1?'Weniger ist bei dieser Kennzahl günstiger.':'Mehr ist bei dieser Einzelkennzahl günstiger. Kein Gesamturteil über die Person.'};
}
export function attempts(stats,metric){if(metric==='shootingAccuracy')return numeric(stats.shots)&&stats.shots>=0?stats.shots:null;if(metric==='goalKeeperSaveAccuracy'&&numeric(stats.goalKeeperShotsSaved)&&numeric(stats.goalKeeperGoalsAgainst))return stats.goalKeeperShotsSaved+stats.goalKeeperGoalsAgainst;
 const p=stats[metric];let success;if(metric.startsWith('goalKeeper'))success=stats[metric.replace('SaveAccuracy','ShotsSaved')];else success=stats[metric.replace('ShootingAccuracy','GoalsScored')];if(!numeric(p)||p<=0||p>100||!numeric(success)||success<0)return null;return success/(p/100)}
export function createBenchmarks(D){
 const roster=new Map(D.roster.map(x=>[x.team+'|'+x.player,x]));const cache=new Map;
 function position(row){return normalizePosition(row.position)||normalizePosition(roster.get(row.team+'|'+row.player)?.position)}
 function basisFor(metric,scope,basis){const def=definition(metric,scope);if(scope==='team')return def.kind==='count'||def.kind==='duration'?'game':'raw';if(def.kind==='duration'&&metric==='timeOnPlayingField')return 'game';return ['count','duration'].includes(def.kind)?basis:'raw'}
 function comparable(row,metric,{scope='field',basis='game'}={}){const def=definition(metric,scope),s=row.stats||{},raw=s[metric],b=basisFor(metric,scope,basis);if(def.kind==='invalid')return {raw,value:null,unit:'',reason:def.note};let v=def.kind==='duration'?seconds(raw):raw;
  if(!numeric(v))return {raw,value:null,unit:def.unit,reason:'Kein gültiger Wert vorhanden.'};if(def.kind==='rate'&&(v<0||v>100))return {raw,value:null,unit:def.unit,reason:'Ungültiger Prozentwert.'};if(def.kind==='duration')v/=60;
  let unit=def.unit;if(b==='game'){if(!numeric(s.games)||s.games<=0)return {raw,value:null,unit,reason:'Keine gültige Einsatzanzahl.'};v/=s.games;unit=(def.kind==='duration'?'min':def.unit?def.unit:'')+'/Spiel'}
  if(b==='minute'){const min=seconds(s.timeOnPlayingField);if(!numeric(min)||min<=0)return {raw,value:null,unit,reason:'Spielzeit nicht verfügbar.'};v*=3600/min;unit=(def.kind==='duration'?'min':def.unit?def.unit:'')+'/60 Min.'}
  return {raw,value:v,unit,attempts:def.kind==='rate'?attempts(s,metric):null,reason:null};
 }
 function eligible(row,metric,{scope='field',round=false,basis='game'}={}){const def=definition(metric,scope),s=row.stats||{};if(scope.startsWith('hpi-'))return (s.matchdays||0)>=(round?1:POLICY.minGames)?null:'Weniger als drei HPI-Spiele.';if(scope==='crunch')return (s.index_matchdays||0)>=3?null:'Weniger als drei gewertete Crunchtime-Spiele.';
  if(scope==='team'){if((s.games||0)<(round?1:POLICY.minGames))return 'Weniger als drei Teamspiele.'}
  else{if(!position(row))return 'Position nicht zuverlässig zugeordnet.';const min=(seconds(s.timeOnPlayingField)||0)/60;if(round){const gate=position(row)==='G'?POLICY.minKeeperRoundMinutes:POLICY.minRoundMinutes;if(D.meta?.hasMinutes===false&&(s.games||0)<1)return 'Kein Einsatz in diesem Spieltag.';if(D.meta?.hasMinutes!==false&&min<gate)return `Einzelspiel mit weniger als ${gate} Minuten.`}else if((s.games||0)<POLICY.minGames||(D.meta?.hasMinutes!==false&&min<POLICY.minMinutes))return 'Mindestens drei Spiele und 120 Minuten erforderlich.'}
  if(def.kind==='rate'){const a=attempts(s,metric);if(a===null)return 'Versuchszahl aus der Quelle nicht zuverlässig ableitbar.';const minimum=round?Math.min(def.minAttempts,5):def.minAttempts;if(a+1e-5<minimum)return `Nur ${Math.round(a)} Versuche; mindestens ${minimum} erforderlich.`}
  return null;
 }
 function sourceRows(scope){if(scope==='team')return D.team.map(r=>({...r,position:'TEAM'}));if(scope.startsWith('hpi-')){const key=scope.slice(4);return D.hpi.map(p=>({player:p.dc_id,team:p.team.dc_id,position:normalizePosition(p.position),stats:p[key]||{}}))}if(scope==='crunch')return D.crunch.map(p=>({player:p.dc_id,team:p.team.dc_id,position:normalizePosition(p.position),stats:p.crunchtime||{}}));return D[scope==='keeper'?'keeper':'field'].filter(r=>scope==='keeper'?position(r)==='G':true).map(r=>({...r,position:position(r)}))}
 function reference(metric,{scope='field',position:pos,basis='game'}={}){pos=scope==='team'?'TEAM':normalizePosition(pos);let key=[scope,pos,metric,basis].join('|');if(cache.has(key))return cache.get(key);const def=definition(metric,scope);const rows=sourceRows(scope).filter(r=>scope==='team'||position(r)===pos);let values=[];let excluded=0;
  for(const row of rows){const c=comparable(row,metric,{scope,basis});if(c.value===null||eligible(row,metric,{scope,basis})){excluded++;continue}values.push({...c,row})}
  const totalAttempts=values.reduce((n,c)=>n+(c.attempts||0),0),pooled=def.kind==='rate'&&totalAttempts>0?values.reduce((n,c)=>n+c.value/100*c.attempts,0)/totalAttempts:null;
  for(const c of values)c.effective=def.kind==='rate'?100*((c.value/100*c.attempts)+POLICY.ratePrior*pooled)/(c.attempts+POLICY.ratePrior):c.value;
  const scores=values.map(c=>c.effective),ref={scope,position:pos,metric,basis,unit:values[0]?.unit||def.unit,n:values.length,excluded,total:rows.length,mean:mean(values.map(c=>c.value)),median:quantile(values.map(c=>c.value),.5),pooled:pooled===null?null:pooled*100,effectiveMean:mean(scores),scores,quantiles:[.1,.35,.65,.9].map(p=>quantile(scores,p)),values,definition:def};cache.set(key,ref);return ref;
 }
 function assess(row,metric,{scope='field',basis='game',round=false}={}){const def=definition(metric,scope),c=comparable(row,metric,{scope,basis}),pos=scope==='team'?'TEAM':position(row),ref=reference(metric,{scope,basis,position:pos});let reason=c.reason||eligible(row,metric,{scope,round,basis});let delta=c.value===null||ref.mean===null?null:c.value-ref.mean,relative=delta===null||Math.abs(ref.mean)<1e-12?null:delta/Math.abs(ref.mean)*100;
  let effective=c.value;if(def.kind==='rate'&&numeric(c.attempts)&&numeric(ref.pooled))effective=100*((c.value/100*c.attempts)+POLICY.ratePrior*ref.pooled/100)/(c.attempts+POLICY.ratePrior);
  if(!reason&&ref.n<POLICY.minPeers)reason=`Nur ${ref.n} geeignete Vergleichswerte; mindestens ${POLICY.minPeers} erforderlich.`;
  const descriptive=def.direction===null;if(!reason&&descriptive)reason=def.note;const percentile=effective===null||!ref.scores.length?null:midrank(effective,ref.scores,def.direction||1);const tier=!reason&&!descriptive?tierFor(percentile):null;
  return {...c,scope,position:pos,definition:def,reference:ref,delta,relative,effective,percentile,tier,reason,descriptive,round};
 }
 return {position,comparable,eligible,sourceRows,reference,assess,definition,basisFor,clear:()=>cache.clear()};
}

```

### public/player-radar.mjs

```javascript
import {breakthroughCounts,breakthroughPercentage} from './breakthrough-stats.mjs';
import {guideHTML,openExplanationDialog} from './metric-guide.mjs';
import {createBenchmarks,seconds,midrank,tierFor,TIERS,POLICY} from './benchmarks.mjs';
export const COMMON=['totalGoals','hpiAvg','crunchAvg','goalsScored','shootingAccuracy','assists','technicalFaults','twoMinuteSuspensions','yellowCards','redCards'];
export function radarMetrics(position, hasTimeline = false, hasBreakthroughs = false) {
 const performance = ['hpiAvg', 'crunchAvg'];
 const scoring = ['totalGoals', 'goalsScored', 'shootingAccuracy'];
 const field = ['fieldGoalsScored', 'fieldShootingAccuracy'];
 const seven = ['sevenMetreGoalsScored', 'sevenMetreShootingAccuracy'];
 const discipline = ['twoMinuteSuspensions', 'yellowCards', 'redCards'];
 if (position === 'G') {
  const saves = ['goalKeeperShotsSaved', 'goalKeeperSaveAccuracy',
   'goalKeeperFieldShotsSaved', 'goalKeeperFieldSaveAccuracy',
   'goalKeeperWingShotsSaved', 'goalKeeperWingSaveAccuracy',
   'goalKeeperPivotShotsSaved', 'goalKeeperPivotSaveAccuracy',
   'goalKeeperNineMetreShotsSaved', 'goalKeeperNineMetreSaveAccuracy',
   'goalKeeperSevenMetreShotsSaved', 'goalKeeperSevenMetreSaveAccuracy'];
  return [...performance, ...saves, ...scoring, 'assists', 'technicalFaults', ...discipline];
 }
 const positionShots = {
  LW: ['wingGoalsScored', 'wingShootingAccuracy'],
  P: ['pivotGoalsScored', 'pivotShootingAccuracy'],
  LB: ['nineMetreGoalsScored', 'nineMetreShootingAccuracy', 'backCourtGoalsScored', 'backCourtShootingAccuracy']
 };
 const shotMetrics = positionShots[{RW:'LW', CB:'LB', RB:'LB'}[position] || position];
 return [
  ...performance, ...scoring,
  ...(shotMetrics ? [...field, ...shotMetrics] : []),
  ...(hasBreakthroughs ? ['breakthroughShots', 'breakthroughPct'] : []),
  ...(shotMetrics ? ['fastBreakGoalsScored'] : []),
  ...(shotMetrics ? seven : []), ...(hasTimeline ? ['penaltiesWon'] : []),
  'assists', ...(shotMetrics ? ['steals', 'blocks'] : []),
  'technicalFaults', ...(hasTimeline ? ['directTurnoverGoals'] : []), ...discipline
 ];
}
/** Radar eligibility deliberately depends only on valid values, known position and >=120 actual minutes. No shot-count or match-count gates. */
export function createRadarModel(D){
 const B=createBenchmarks(D),cache=new Map,gameBasis=D.meta?.hasMinutes===false,eligible=r=>gameBasis?(r.stats?.games||0)>=3:(seconds(r.stats?.timeOnPlayingField)||0)>=POLICY.minMinutes*60;
 const timelineMetrics={penaltiesWon:{kind:'plain',unit:'pro erfasstem Spiel',direction:1},directTurnoverGoals:{kind:'plain',unit:'pro erfasstem Spiel',direction:-1}};
 const breakthroughMetrics={
  breakthroughShots:{kind:'plain',unit:'pro erfasstem Spiel',direction:1},
  breakthroughPct:{kind:'rate',unit:'%',direction:1}
 };
 const metrics=position=>radarMetrics(position,Boolean(D.timeline?.players),Boolean(D.timeline?.breakthroughs));
 const special={...timelineMetrics,...breakthroughMetrics,totalGoals:{kind:'plain',unit:'Tore gesamt',direction:1},hpiAvg:{kind:'plain',unit:'HPI',direction:1},crunchAvg:{kind:'plain',unit:'Punkte',direction:1}};
 const hpi=new Map(D.hpi.map(p=>[p.team.dc_id+'|'+p.dc_id,p.index?.avg])),crunch=new Map(D.crunch.map(p=>[p.team.dc_id+'|'+p.dc_id,p.crunchtime?.avg]));
 function rows(metric,scope){
  return B.sourceRows(scope).map(row=>{
   if(!special[metric])return row;
   let value;
   if(breakthroughMetrics[metric]){
    const counts=breakthroughCounts(D.timeline,row.team,row.player);
    value=metric==='breakthroughPct'?breakthroughPercentage(counts):counts?.games?counts.attempts/counts.games:null;
   }else if(timelineMetrics[metric]){
    const record=D.timeline?.players[D.timeline.playerMap[row.player]];
    value=record?.games?record[metric]/record.games:null;
   }else{
    const key=row.team+'|'+row.player;
    value=metric==='totalGoals'?row.stats.goalsScored:metric==='hpiAvg'?hpi.get(key):crunch.get(key);
   }
   return {...row,stats:{...row.stats,[metric]:value}};
  });
 }
 function comparable(row,metric,scope){if(!special[metric])return B.comparable(row,metric,{scope,basis:gameBasis?'game':'minute'});const value=row.stats[metric];return {raw:value,value:Number.isFinite(value)?value:null,unit:special[metric].unit,reason:Number.isFinite(value)?null:'Kein gültiger Wert vorhanden.'}}
 function reference(metric,scope,pos){const key=[metric,scope,pos].join('|');if(cache.has(key))return cache.get(key);const values=rows(metric,scope).filter(r=>B.position(r)===pos&&eligible(r)).map(r=>comparable(r,metric,scope).value).filter(v=>Number.isFinite(v));const mean=values.length?values.reduce((s,v)=>s+v,0)/values.length:null,sd=values.length>1?Math.sqrt(values.reduce((s,v)=>s+(v-mean)**2,0)/(values.length-1)):0;const ref={n:values.length,values,mean,sd};cache.set(key,ref);return ref}
 function assess(info,metric){const scope=metric.startsWith('goalKeeper')?'keeper':'field',row=rows(metric,scope).find(r=>r.player===info.player&&r.team===info.team)||{...info,stats:{}},position=B.position({...row,position:info.position}),c=comparable(row,metric,scope),def=special[metric]||B.definition(metric,scope),ref=reference(metric,scope,position),minutes=(seconds(row.stats?.timeOnPlayingField)||0)/60;
 let reason=c.reason||(!eligible(row)&&!(info.showShortAppearance&&minutes>0)?(gameBasis?'Weniger als drei Einsätze.':`Nur ${Math.round(minutes)} Minuten; mindestens ${POLICY.minMinutes} erforderlich.`):!position?'Position unbekannt.':!ref.n?'Keine gültigen Positionsvergleichswerte.':null);const percentile=reason?null:midrank(c.value,ref.values,def.direction||1);return {...c,metric,scope,position,minutes,definition:def,reference:ref,percentile,tier:reason?null:tierFor(percentile),reason};}
 return {assess,metrics,reference,player:info=>metrics(info.position).map(k=>assess(info,k))};
}
const BREAKTHROUGH_GUIDES={
 breakthroughShots:'Anzahl der als Durchbruch markierten Würfe je erfasstem Spiel für diesen Verein. Der Vergleich zeigt das Wurfvolumen.',
 breakthroughPct:'Tore geteilt durch die als Durchbruch markierten Würfe. Ohne erfassten Durchbruchwurf bleibt die Quote leer.'
};
const NAMES={breakthroughShots:['Durchbruchwürfe','pro Spiel'],breakthroughPct:['Durchbruch-','wurfquote'],penaltiesWon:['7 m herausgeholt','pro Spiel ↑'],directTurnoverGoals:['Ballverlust → Gegentor','pro Spiel ↓'],totalGoals:['Tore gesamt','Saison'],hpiAvg:['Ø HPI'],crunchAvg:['Ø Crunchtime'],goalsScored:['Tore /60'],shootingAccuracy:['Wurfquote'],assists:['Assists'],technicalFaults:['Technische','Fehler ↓'],twoMinuteSuspensions:['Zeitstrafen ↓'],yellowCards:['Gelbe Karten ↓'],redCards:['Rote Karten ↓'],sevenMetreGoalsScored:['7m-Tore'],sevenMetreShootingAccuracy:['7m-Wurfquote'],wingGoalsScored:['Außentore'],wingShootingAccuracy:['Außen-','wurfquote'],fieldGoalsScored:['Feldwurftore'],fieldShootingAccuracy:['Feldwurfquote'],fastBreakGoalsScored:['Tempogegenstoß-','tore'],steals:['Steals'],blocks:['Blocks'],nineMetreGoalsScored:['9m-Tore'],nineMetreShootingAccuracy:['9m-Wurfquote'],backCourtGoalsScored:['Rückraumtore'],backCourtShootingAccuracy:['Rückraum-','wurfquote'],pivotGoalsScored:['Kreistore'],pivotShootingAccuracy:['Kreiswurfquote'],goalKeeperShotsSaved:['Paraden'],goalKeeperSaveAccuracy:['Paradenquote'],goalKeeperSevenMetreShotsSaved:['7m-Paraden'],goalKeeperSevenMetreSaveAccuracy:['7m-Paraden-','quote'],goalKeeperNineMetreShotsSaved:['9m-Paraden'],goalKeeperNineMetreSaveAccuracy:['9m-Paraden-','quote'],goalKeeperWingShotsSaved:['Außenparaden'],goalKeeperWingSaveAccuracy:['Außenparaden-','quote'],goalKeeperPivotShotsSaved:['Kreisparaden'],goalKeeperPivotSaveAccuracy:['Kreisparaden-','quote'],goalKeeperFieldShotsSaved:['Feldwurfparaden'],goalKeeperFieldSaveAccuracy:['Feldwurfparaden-','quote']};
const RADIAL_LABELS={
 breakthroughShots:['Durchbruch-','würfe / Spiel'],
 penaltiesWon:['7 m','herausgeholt','pro Spiel ↑'],
 directTurnoverGoals:['Ballverlust','→ Gegentor','pro Spiel ↓'],
 totalGoals:['Tore gesamt','Saison'],
 crunchAvg:['Ø Crunch-','time'],
 twoMinuteSuspensions:['Zeitstrafen','↓'],
 yellowCards:['Gelbe','Karten ↓'],
 redCards:['Rote','Karten ↓'],
 sevenMetreShootingAccuracy:['7 m','Wurfquote'],
 fieldGoalsScored:['Feldwurf-','tore'],
 fieldShootingAccuracy:['Feldwurf-','quote'],
 fastBreakGoalsScored:['Tempo-','gegenstoß-','tore'],
 nineMetreShootingAccuracy:['9 m','Wurfquote'],
 backCourtGoalsScored:['Rückraum-','tore'],
 pivotShootingAccuracy:['Kreiswurf-','quote'],
 goalKeeperSaveAccuracy:['Paraden-','quote'],
 goalKeeperSevenMetreShotsSaved:['7 m','Paraden'],
 goalKeeperSevenMetreSaveAccuracy:['7 m','Paraden-','quote'],
 goalKeeperNineMetreShotsSaved:['9 m','Paraden'],
 goalKeeperNineMetreSaveAccuracy:['9 m','Paraden-','quote'],
 goalKeeperWingShotsSaved:['Außen-','paraden'],
 goalKeeperWingSaveAccuracy:['Außen-','paradenquote'],
 goalKeeperPivotShotsSaved:['Kreis-','paraden'],
 goalKeeperPivotSaveAccuracy:['Kreis-','paradenquote'],
 goalKeeperFieldShotsSaved:['Feldwurf-','paraden'],
 goalKeeperFieldSaveAccuracy:['Feldwurf-','paradenquote']
};
const E=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=v=>v==null?'–':new Intl.NumberFormat('de-DE',{maximumFractionDigits:2}).format(v);
const pt=(r,a)=>[600+r*Math.cos(a),660+r*Math.sin(a)],xy=p=>p.map(n=>n.toFixed(2)).join(' ');
const arc=(r,a,b)=>`M ${xy(pt(r,a))} A ${r} ${r} 0 ${b-a>Math.PI?1:0} 1 ${xy(pt(r,b))}`;
const wedge=(r0,r1,a,b)=>`M ${xy(pt(r0,a))} L ${xy(pt(r1,a))} A ${r1} ${r1} 0 0 1 ${xy(pt(r1,b))} L ${xy(pt(r0,b))} A ${r0} ${r0} 0 0 0 ${xy(pt(r0,a))} Z`;
export function radarSVG(data){const {name,teamName,positionLabel,minutes,assessments,logo,updatedAt,gameBasis=false,games,leagueName='Opel HBL'}=data,n=assessments.length,step=Math.PI*2/(n+1),start=-Math.PI/2+step,inner=165,rad=p=>inner+255*p/100,valid=assessments.filter(a=>a.tier).length;
 let svg=`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 ${data.compact?1180:1330}" role="img" aria-label="${E(name)}: Positionsradar, ${valid} von ${n} Kennzahlen bewertbar"><rect width="1200" height="1330" fill="#ffffff"/><g font-family="Arial, Helvetica, sans-serif" fill="#34443d"><text x="600" y="48" text-anchor="middle" font-size="31" font-weight="700">${E(name)}</text><text x="600" y="82" text-anchor="middle" font-size="21">${E(teamName)} · ${E(positionLabel)} · ${fmt(minutes)} Minuten</text><text x="600" y="118" text-anchor="middle" font-size="25" font-weight="700">${E(data.season||'2026/27')} · Positionsränge &amp; Leistungswerte</text><text x="600" y="148" text-anchor="middle" font-size="18">Mengen /60 Min. · Quoten % · Saisonwerte &amp; Indizes separat · ${valid}/${n} Kennzahlen bewertbar · Vergleichsgruppe ≥ 120 Minuten</text>`;
 for(let p=0;p<=100;p+=20)svg+=`<path d="${arc(rad(p),start-step*.4,start+(n-1)*step+step*.4)}" fill="none" stroke="#c5c7c6" stroke-width="1.6"/><text x="600" y="${660-rad(p)+6}" text-anchor="middle" font-size="18">${p}</text>`;
 assessments.forEach((a,i)=>{const angle=start+i*step,beg=angle-step*.43,end=angle+step*.43,color=a.tier?.color||'#89918e',available=!!a.tier,r=rad(available?a.percentile:0),labels=NAMES[a.metric]||[a.metric],ref=a.reference;
 svg+=`<g ${data.guideId?`class="radar-axis" role="button" tabindex="0" data-radar-guide="${E(data.guideId)}" data-radar-metric="${E(a.metric)}" aria-label="${E(labels.join(' '))} erklären"`:""}><title>${E(labels.join(' ')+': '+fmt(a.value)+(' '+a.unit)+' · '+(available?a.tier.label+' · P'+fmt(a.percentile):a.reason)+' · Positionsmittel '+fmt(ref.mean)+' · n='+ref.n)}</title>`;
 if(available){svg+=`<path d="${wedge(inner,Math.max(inner+.5,r),beg,end)}" fill="${color}" fill-opacity=".20" stroke="${color}" stroke-width="2"/>`;for(const [v,c] of [[ref.mean,'#282b29'],[ref.mean-.5*ref.sd,color],[ref.mean+.5*ref.sd,color]]){const p=midrank(v,ref.values,a.definition.direction||1);svg+=`<path d="${arc(rad(p),angle-step*.24,angle+step*.24)}" fill="none" stroke="${c}" stroke-width="3" stroke-dasharray="3 5"/>`}}else svg+=`<path d="${arc(inner+12,beg,end)}" fill="none" stroke="#b6bcb8" stroke-width="3" stroke-dasharray="4 5"/>`;
 const lines=RADIAL_LABELS[a.metric]||labels;
 const labelPoint=pt(488,angle),rotation=angle*180/Math.PI+90,flip=rotation>90&&rotation<270?180:0;
 const maxLineWidth=Math.min(110,Math.floor(2*447*Math.tan(step*.43)));
 svg+=`<text class="radar-label" transform="translate(${xy(labelPoint)}) rotate(${rotation+flip})" text-anchor="middle" fill="${color}" font-size="19" font-weight="600">${lines.map((line,j)=>{
  const width=line.length>=10?`textLength="${maxLineWidth}" lengthAdjust="spacingAndGlyphs"`:'';
  return `<tspan x="0" dy="${j?21:-(lines.length-1)*10.5}" ${width}>${E(line)}</tspan>`;
 }).join('')}</text>`;
 const bp=pt(available?Math.max(inner+26,r-18):inner+34,angle),value=available?fmt(a.value)+(a.definition.kind==='rate'?'%':''):'–',w=Math.max(48,value.length*12+18);svg+=`<rect x="${bp[0]-w/2}" y="${bp[1]-15}" width="${w}" height="30" rx="5" fill="${available?color:'#e3e6e3'}" stroke="#fcfaf6"/><text x="${bp[0]}" y="${bp[1]+7}" fill="${available?'#fff':'#63706a'}" text-anchor="middle" font-size="20">${E(value)}</text></g>`;
 });
 if(logo)svg+=`<image href="${E(logo)}" x="515" y="575" width="170" height="170" preserveAspectRatio="xMidYMid meet"/>`;
 svg+=`<text x="600" y="780" text-anchor="middle" font-size="16">Vergleich je genauer Position</text><text x="600" y="804" text-anchor="middle" font-size="15">${E(positionLabel)}</text><text x="54" y="1190" font-size="18">Balken = günstiger Perzentilrang · Mengen /60 Min. · Quoten % · Tore gesamt = Saison</text><text x="54" y="1218" font-size="17">↓ Weniger ist besser · Schwarz: Positionsmittel · Farbig gepunktet: ± 0,5 Standardabweichungen</text><text x="54" y="1246" font-size="17">Ø HPI und Ø Crunchtime auf Originalskala · Mindestens 120 Minuten · Keine Mindestversuche.</text><text x="54" y="1274" font-size="17">Grau = Minuten fehlen, Position unbekannt oder Wert fehlt. Quelle: Opel HBL · Stand ${new Date(updatedAt||'2026-11-14').toLocaleDateString('de-DE')}</text>`;
 TIERS.forEach((t,i)=>{const x=54+i*225;svg+=`<circle cx="${x+5}" cy="1301" r="5" fill="${t.color}"/><text x="${x+17}" y="1307" font-size="15" fill="${t.color}">${E(t.label)}</text>`});const output=svg+'</g></svg>';return gameBasis?output.replaceAll('Tore /60','Tore /Spiel').replaceAll('Mengen /60 Min.','Mengen /Spiel').replaceAll('Vergleichsgruppe ≥ 120 Minuten','Mindestens 3 Einsätze').replaceAll('Mindestens 120 Minuten','Mindestens 3 Einsätze').replaceAll(fmt(minutes)+' Minuten',fmt(games)+' Einsätze · Spielzeitbasis unvollständig').replaceAll('Quelle: Opel HBL','Quelle: '+E(leagueName)):output;
}
export function createPlayerRadar(ctx){const model=createRadarModel(ctx.D),registry=new Map;let uid=0;
 function valueTable(data){return `<div class="table-scroll"><table><thead><tr><th>Kennzahl</th><th>Wert</th><th>Positions-Ø</th><th>n</th><th>Rang / Hinweis</th></tr></thead><tbody>${data.assessments.map(a=>`<tr><td>${E((NAMES[a.metric]||[a.metric]).join(' '))}</td><td>${fmt(a.value)} ${E(a.unit)}</td><td>${fmt(a.reference.mean)}</td><td>${a.reference.n}</td><td>${a.tier?E(a.tier.label)+' · P'+fmt(a.percentile):E(a.reason)}</td></tr>`).join('')}</tbody></table></div>`}
 function render(info){const id=String(++uid),data={...info,guideId:id,gameBasis:ctx.D.meta?.hasMinutes===false,games:info.stats?.games,leagueName:ctx.D.meta.leagueName||'Opel HBL',updatedAt:ctx.D.meta.abruf_utc,minutes:(seconds(info.stats?.timeOnPlayingField)||0)/60,assessments:model.player(info),logo:`/assets/crests/${info.team}.png`};registry.set(id,data);return `<section class="player-radar"><div class="radar-toolbar"><div><h3>Positionsradar</h3><p>${data.gameBasis?'Mengen /Spiel (Spielzeit fehlt)':'Mengen /60'} · Quoten % · Saisontore · Ø HPI · Ø Crunchtime</p></div><button class="btn light small" data-radar-open="${id}">Vergrößern &amp; Export</button></div><details class="radar-reading"><summary>ⓘ Radar verstehen</summary><div><p>Weiter außen bedeutet einen günstigeren Rang unter Spielern derselben Position und Liga. Die Zahl im Balken ist der tatsächliche Wert, nicht der Rang. Bei Fehlern und Karten ist weniger günstiger.</p><p>Schwarz gepunktet: Positionsdurchschnitt. Farbig gepunktet: typische Streuung (± 0,5 Standardabweichungen), kein Prognosebereich. Grau: Wert oder geeignete Datenbasis fehlt. <b>Eine Achse anklicken oder mit Tab und Enter auswählen, um sie zu erklären.</b></p></div></details>${info.showShortAppearance&&data.minutes>0&&data.minutes<POLICY.minMinutes?`<p class="radar-note">Geringe Einsatzzeit (${fmt(data.minutes)} Minuten). Die Werte pro 60 Minuten können stark schwanken. Vergleichsgruppe: gleiche Position, mindestens ${POLICY.minMinutes} Minuten.</p>`:''}<div class="radar-graphic">${radarSVG({...data,compact:true})}</div><details class="radar-values"><summary>Alle Radarwerte &amp; Datenbasis</summary>${valueTable(data)}</details><details class="radar-method"><summary>Methodik und Datenbasis</summary><p class="radar-note">${data.gameBasis?'Die Spielzeiten sind für diese Saison unvollständig. Mengen werden pro Einsatz berechnet. Vergleich ab drei Einsätzen innerhalb derselben Liga und Saison. ':''}Tore gesamt ist die Saisonanzahl für diese Teamzuordnung und hängt auch von der Einsatzzeit ab. HPI und Crunchtime sind die gelieferten Durchschnittsindizes, ohne Umrechnung auf 60 Minuten. ${data.gameBasis?'Mindestens drei Saison-Einsätze sind für diesen Radarvergleich erforderlich.':'Nur die Spielzeit entscheidet über die Mindestdatenbasis.'} Durchbruchwürfe sind Mengen je erfasstem Spiel. Die Durchbruchquote verwendet nur die als Durchbruch markierten Würfe. Vorhandene Quoten werden ohne Mindestversuche und ohne Glättung verglichen. Kleine Versuchszahlen können starke Ausschläge verursachen. Fehlende Werte werden nicht als 0 ergänzt. Fehler und Karten: weniger ist günstiger. „Feldwürfe Quote“ ist als Feldwurftore neben der Feldwurfquote umgesetzt.</p></details></section>`}
 async function exportChart(data,format){try{const response=await fetch(data.logo);if(!response.ok)throw Error('Wappen nicht verfügbar');const logoBlob=await response.blob(),logo=await new Promise((resolve,reject)=>{const r=new FileReader;r.onload=()=>resolve(r.result);r.onerror=reject;r.readAsDataURL(logoBlob)}),blob=new Blob([radarSVG({...data,logo})],{type:'image/svg+xml;charset=utf-8'});let output=blob;
 if(format==='png'){const u=URL.createObjectURL(blob);try{const image=new Image;await new Promise((res,rej)=>{image.onload=res;image.onerror=rej;image.src=u});const canvas=document.createElement('canvas');canvas.width=1800;canvas.height=1995;canvas.getContext('2d').drawImage(image,0,0,1800,1995);output=await new Promise(res=>canvas.toBlob(res,'image/png'));if(!output)throw Error('PNG konnte nicht erstellt werden')}finally{URL.revokeObjectURL(u)}}const url=URL.createObjectURL(output),a=document.createElement('a');a.href=url;a.download='HBL_Radar_'+data.name.replace(/[^\p{L}\p{N}]+/gu,'_')+'_'+(data.season||'2026/27').replace('/','-')+'.'+format;a.click();setTimeout(()=>URL.revokeObjectURL(url),1500);ctx.toast('Radar exportiert.')}catch(e){ctx.toast('Export fehlgeschlagen: '+e.message)}}
 function open(id){const data=registry.get(id);if(!data)return;document.querySelector('.radar-dialog')?.remove();const dialog=document.createElement('dialog');dialog.className='radar-dialog';dialog.setAttribute('aria-label',data.name+' · Positionsradar');dialog.innerHTML=`<div class="radar-modal-bar"><strong>${E(data.name)} · Positionsradar</strong><div><button class="btn light small" data-radar-zoom>Detailgröße</button><button class="btn light small" data-radar-export="png">PNG herunterladen</button><button class="btn light small" data-radar-export="svg">SVG herunterladen</button><button class="btn light small" data-radar-close aria-label="Radar schließen">Schließen ×</button></div></div><div class="radar-modal-content">${radarSVG(data)}${valueTable(data)}<p>Vergleichsgruppe: gleiche genaue Position ${data.gameBasis?'dieser Liga mit mindestens drei Einsätzen; Werte pro Spiel, keine Pro-60-Werte.':'mit mindestens 120 Minuten.'} Je Kennzahl wird n ausgewiesen; fehlende Werte sind ausgeschlossen. Keine Mindestversuche und keine Quotenglättung im Radar. Kleine Versuchszahlen können extreme Ränge erzeugen. Mittel und ±0,5 Standardabweichungen beschreiben die Verteilung, keine Konfidenzintervalle. Die strengere Einordnung in den übrigen Statistikansichten kann vom Radar abweichen.</p></div>`;document.body.append(dialog);dialog.querySelector('[data-radar-close]').onclick=()=>dialog.close();dialog.querySelector('[data-radar-zoom]').onclick=e=>{let zoom=dialog.classList.toggle('radar-zoom');e.target.textContent=zoom?'Grafik einpassen':'Detailgröße'};dialog.querySelectorAll('[data-radar-export]').forEach(el=>el.onclick=()=>exportChart(data,el.dataset.radarExport));dialog.addEventListener('close',()=>dialog.remove());bindAxes(dialog);dialog.showModal()}
 function bindAxes(root){root.querySelectorAll('[data-radar-metric]').forEach(el=>{const show=()=>{const data=registry.get(el.dataset.radarGuide),a=data?.assessments.find(a=>a.metric===el.dataset.radarMetric);if(!a)return;const scope=a.metric==='hpiAvg'?'hpi-index':a.metric==='crunchAvg'?'crunch':a.scope;openExplanationDialog(`<h2 id="detail-title">${E((NAMES[a.metric]||[a.metric]).join(' '))}</h2>${BREAKTHROUGH_GUIDES[a.metric]?`<p>${BREAKTHROUGH_GUIDES[a.metric]}</p>`:guideHTML(a.metric,scope)}<div class="notice"><b>Dieser Radarwert:</b> ${fmt(a.value)} ${E(a.unit)}<br>Positionsdurchschnitt: ${fmt(a.reference.mean)} ${E(a.unit)} · ${a.reference.n} geeignete Vergleichswerte in ${E(data.leagueName)}.<br>${a.tier?E(a.tier.label)+' · günstiger Positionsrang P'+fmt(a.percentile):E(a.reason)}</div><p>Datenbasis: ${data.gameBasis?fmt(data.games)+' Einsätze (mindestens 3)':fmt(data.minutes)+' Minuten (mindestens 120)'}. Radarquoten werden ohne Mindestversuche und ohne Glättung verglichen. Kleine Versuchszahlen können extreme Ränge erzeugen; die Tabellen können deshalb anders bewerten.</p>`)};el.onclick=show;el.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();show()}}})}
 function bind(root){bindAxes(root);root.querySelectorAll('[data-radar-open]').forEach(el=>el.onclick=()=>open(el.dataset.radarOpen))}return {render,bind};
}

```

### public/team-radar.mjs

```javascript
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

```

### public/history-compare.mjs

```javascript
import {selectLineup, LINEUP_POSITIONS} from './scouting.mjs';

const number = new Intl.NumberFormat('de-DE', {maximumFractionDigits: 2});
const escape = text => String(text ?? '').replace(/[&<>"']/g, c => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
})[c]);
const fmt = (n, unit) => Number.isFinite(n) ? number.format(n) + (unit === '%' ? ' %' : '') : '–';
const rowKey = row => (row.spieler_id || '') + '|' + row.team_id;
const label = row => row.spieler_id ? row.spieler + ' · ' + row.team : row.team;
const link = (id, season, kind) => '#' + (kind === 'team' ? 'team' : 'player') + '/' + encodeURIComponent(id) + '?season=' + encodeURIComponent(season);
const select = (caption, key, options, selected) => '<label>' + escape(caption) + '<select data-comparison="' + key + '">' +
  options.map(([v,l]) => '<option value="' + escape(v) + '"' + (v === selected ? ' selected' : '') + '>' + escape(l) + '</option>').join('') + '</select></label>';

export function registerHistoryCompare({seasons, load, stats, value, metricsFor}) {
  if (customElements.get('history-compare')) return;
  class HistoryCompare extends HTMLElement {
    connectedCallback() {
      const initial = this.getAttribute('season');
      this.years = [seasons.includes(initial) ? initial : seasons[0], seasons[Math.min(seasons.indexOf(initial) + 1, seasons.length - 1)]];
      this.kind = 'field';
      this.basis = 'game';
      this.choices = ['', ''];
      this.onchange = event => {
        const key = event.target.dataset.comparison;
        if (!key) return;
        const selection = event.target.value;
        if (key === 'kind') {
          this.kind = selection;
          this.choices = ['', ''];
          if (this.kind === 'team' && this.basis === 'hour') this.basis = 'game';
        } else if (key === 'basis') this.basis = selection;
        else if (key.startsWith('year')) this.years[Number(key.slice(-1))] = selection;
        else this.choices[Number(key.slice(-1))] = selection;
        this.draw();
      };
      this.draw();
    }
    async draw() {
      const generation = this.generation = (this.generation || 0) + 1;
      this.setAttribute('aria-busy', 'true');
      if (!this.innerHTML) this.textContent = 'Vergleich wird geladen …';
      try {
        const data = await Promise.all(this.years.map(load));
        if (this.generation !== generation || !this.isConnected) return;
        const candidates = data.map(d => stats(d, this.kind).slice().sort((a,b) => label(a).localeCompare(label(b),'de')));
        const rows = candidates.map((list,i) => {
          const choice = this.choices[i];
          const playerId = choice.split('|')[0];
          return list.find(r => rowKey(r) === choice) || (playerId && list.find(r => r.spieler_id === playerId)) || list[0];
        });
        this.choices = rows.map(r => r ? rowKey(r) : '');
        const kinds = [['field','Feldspieler'],['keeper','Torhüter'],['team','Teams']];
        const bases = [['game','Pro Spiel'],['total','Saison gesamt']];
        if (this.kind !== 'team') bases.push(['hour','Pro 60 Minuten']);
        const options = seasons.map(s => [s,s]);
        const controls = rows.map((r,i) => {
          const order = i ? 'B' : 'A';
          return select('Saison ' + order, 'year' + i, options, this.years[i]) +
            select((this.kind === 'team' ? 'Verein ' : 'Spieler ') + order, 'entry' + i,
              candidates[i].map(r => [rowKey(r), label(r)]), this.choices[i]);
        }).join('');
        const heading = rows.map((r,i) => '<th scope="col">' + (r ? '<a href="' + link(r.spieler_id || r.team_id, this.years[i],this.kind) +
          '">' + escape(label(r)) + '</a>' : '–') + '<br>' + escape(this.years[i]) + '</th>').join('');
        const items = [['games','Spiele','fixed'], ...metricsFor(this.kind, data).filter(([k]) => k !== 'games')];
        const body = items.map(([key,name,unit]) => '<tr><th scope="row">' + escape(name) + '</th>' + rows.map(r =>
          '<td>' + fmt(r && value(r,key,unit,this.basis), unit) + '</td>').join('') + '</tr>').join('');
        this.innerHTML = '<div class="filters">' + select('Vergleich', 'kind', kinds, this.kind) +
          select('Bezugsbasis', 'basis', bases, this.basis) + controls + '</div><div class="card table-scroll"><table><thead><tr><th>Kennzahl</th>' +
          heading + '</tr></thead><tbody>' + body + '</tbody></table></div><p class="sub">Ein Strich kennzeichnet fehlende Werte oder Bezugsgrößen.</p>';
      } catch {
        if (this.generation === generation) {
          this.innerHTML = '<p>Vergleichsdaten konnten nicht geladen werden.</p><button class="btn light">Erneut laden</button>';
          this.querySelector('button').onclick = () => this.draw();
        }
      } finally {
        if (this.generation === generation) this.removeAttribute('aria-busy');
      }
    }
  }
  customElements.define('history-compare', HistoryCompare);
}

export function historicalLineup(data, season) {
  if (!data.hpi?.some(r => Number.isFinite(r.avg))) return '<p>Für diese Saison liegen keine HPI-Werte vor.</p>';
  const games = new Map();
  for (const match of data.matches) {
    for (const id of [match.heim_id, match.gast_id]) games.set(id, (games.get(id) || 0) + 1);
  }
  const eligible = new Map();
  for (const row of [...data.field, ...data.keeper]) {
    const total = games.get(row.team_id);
    if (total > 0 && row.games * 3 >= total * 2) eligible.set(rowKey(row), row);
  }
  const items = data.hpi.filter(r => eligible.has(rowKey(r))).map(r => ({
    dc_id:r.spieler_id, team:{dc_id:r.team_id}, position:r.position, firstname:r.spieler,
    index:{avg:r.avg,matchdays:r.matchdays}
  }));
  const slots = selectLineup(items, data.roster || []);
  const names = {LW:'Linksaußen', LB:'Rückraum links', CB:'Rückraum Mitte', RB:'Rückraum rechts', RW:'Rechtsaußen', P:'Kreis', G:'Tor'};
  const rows = LINEUP_POSITIONS.map(pos => '<tr><th scope="row">' + names[pos] + '</th>' + [0,1].map(rank => {
    const player = slots[pos][rank];
    if (!player) return '<td>–</td>';
    const row = eligible.get(player.player + '|' + player.team);
    return '<td><a href="' + link(player.player,season,'field') + '">' + escape(row.spieler) + '</a><br>' +
      escape(row.team) + ' · Ø HPI ' + fmt(player.hpi) + '<br>' + fmt(row.games) + ' von ' + fmt(games.get(player.team)) + ' Spielen</td>';
  }).join('') + '</tr>').join('');
  return '<h3>HPI-Mannschaft der Saison ' + escape(season) + '</h3><p>Mindestens zwei Drittel der Ligaspiele des Vereins und drei Spieltage mit HPI-Wertung.</p>' +
    '<div class="card table-scroll"><table><thead><tr><th>Position</th><th>1. Besetzung</th><th>2. Besetzung</th></tr></thead><tbody>' + rows + '</tbody></table></div>';
}

```

## Gespeicherte ID-Zuordnungen und Rollen

```json
{
  "teamMap": {
    "febf038e-3952-11ef-b7c2-af5c55c3771d": "sr:competitor:3980",
    "fe99a935-3952-11ef-9dd4-af5c55c3771d": "sr:competitor:3996",
    "fe88f93b-3952-11ef-aa5d-af5c55c3771d": "sr:competitor:3993",
    "fef51771-3952-11ef-97b4-af5c55c3771d": "sr:competitor:3981",
    "fe7bdd16-3952-11ef-b585-af5c55c3771d": "sr:competitor:5453",
    "feb41b46-3952-11ef-9df6-af5c55c3771d": "sr:competitor:4007",
    "fea93a14-3952-11ef-a7e0-af5c55c3771d": "sr:competitor:5447",
    "fe80598a-3952-11ef-914c-af5c55c3771d": "sr:competitor:4004",
    "fea4237d-3952-11ef-9fcd-af5c55c3771d": "sr:competitor:3995",
    "fe8d1885-3952-11ef-9130-af5c55c3771d": "sr:competitor:6288",
    "fe911367-3952-11ef-9131-af5c55c3771d": "sr:competitor:3994",
    "fe848316-3952-11ef-8185-af5c55c3771d": "sr:competitor:3982",
    "febb3114-3952-11ef-b6f7-af5c55c3771d": "sr:competitor:6272",
    "feb06aa9-3952-11ef-ada1-af5c55c3771d": "sr:competitor:6268",
    "0045fbc4-3953-11ef-a217-af5c55c3771d": "sr:competitor:3997",
    "fe73c376-3952-11ef-8a18-af5c55c3771d": "sr:competitor:3984",
    "fe94eb8c-3952-11ef-bf8a-af5c55c3771d": "sr:competitor:5463",
    "ff49c9b8-3952-11ef-b8c6-af5c55c3771d": "sr:competitor:5462"
  },
  "playerMap": {
    "e225bb18-75e5-11f1-aa06-e9e1cff1a3fe": "sr:player:1290972",
    "51ec84a2-3953-11ef-bd56-a9530db97767": "sr:player:124630",
    "52065d5c-3953-11ef-9fe5-a9530db97767": "sr:player:125213",
    "b76cc550-44e9-11ef-ace4-330a4bf48c7e": "sr:player:1875608",
    "c267eb59-3954-11ef-a8c3-791010fc8985": "sr:player:1554855",
    "50c106ce-6bbe-11f0-819b-93c5b5c9c813": "sr:player:2372869",
    "447f8b1e-3953-11ef-8f39-855e48b08f9c": "sr:player:604492",
    "ff6dff4c-568b-11f0-831f-0bf218a71f24": "sr:player:1560410",
    "557ef24a-6148-11f0-8284-d717843d11c0": "sr:player:2819273",
    "0419ac61-3956-11ef-b3ac-2b303b141e24": "sr:player:2091597",
    "52251227-3953-11ef-9ac5-a9530db97767": "sr:player:345575",
    "0ea15eea-3956-11ef-acd7-63392ed267d4": "sr:player:1890154",
    "44603172-3953-11ef-a4d0-855e48b08f9c": "sr:player:176857",
    "86bf3a25-589d-11f0-b8ca-191b994c440f": "sr:player:1293830",
    "89fe4d53-3954-11ef-b29b-a919af319ee5": "sr:player:1262014",
    "46de4a75-3953-11ef-9b34-855e48b08f9c": "sr:player:918114",
    "ee4b4098-3955-11ef-abb0-a32b26a416b7": "sr:player:1560210",
    "20bf34e7-3956-11ef-8ea6-f300d8784a69": "sr:player:2747935",
    "000bf12a-440e-11ef-900e-21a94075aa18": "sr:player:1559140",
    "a1b12822-3954-11ef-aa37-85d73a57ae73": "sr:player:1298956",
    "f6f1f457-3955-11ef-b60f-e79bf7b1fa4b": "sr:player:1581488",
    "09f57fd5-630a-11f0-9c06-219c3a3b34f0": "sr:player:2184984",
    "ff49863f-3954-11ef-95e9-0d6c0b831129": "sr:player:2062927",
    "44ecfd7b-3953-11ef-a16c-855e48b08f9c": "sr:player:905126",
    "f52ffb1e-3954-11ef-ae6c-4143a9146400": "sr:player:1591856",
    "4574f8a8-3953-11ef-be3c-855e48b08f9c": "sr:player:257881",
    "38cc1ec4-3955-11ef-a2f8-bfbfc9e17c09": "sr:player:2237102",
    "fd8c9d8c-3954-11ef-a023-0d6c0b831129": "sr:player:1557564",
    "c5e93ec4-3954-11ef-a340-791010fc8985": "sr:player:1834276",
    "ac2f59b3-3954-11ef-b777-8165bb7d37eb": "sr:player:1564292",
    "46c672ef-3953-11ef-986c-855e48b08f9c": "sr:player:355978",
    "4460f950-7ba8-11f1-8c52-6b1fe9f718c5": "sr:player:1579850",
    "f6c11ead-3955-11ef-aac5-e79bf7b1fa4b": "sr:player:2411325",
    "4419d7ef-3953-11ef-8f7e-855e48b08f9c": "sr:player:356234",
    "f5440afb-3954-11ef-bcff-4143a9146400": "sr:player:1521943",
    "01be7e8c-3956-11ef-989c-2b303b141e24": "sr:player:797318",
    "0feef743-3956-11ef-83b0-63392ed267d4": "sr:player:1560268",
    "5ea1c047-97d3-11f1-ab81-f53bef464e88": "sr:player:2454593",
    "cee38a32-3954-11ef-a573-0d6c0b831129": "sr:player:1387503",
    "a081845e-3954-11ef-bddf-85d73a57ae73": "sr:player:1436958",
    "e7bc2ca4-3954-11ef-907b-0119270b4993": "sr:player:1290560",
    "0d97a4b4-3956-11ef-9a30-63392ed267d4": "sr:player:1611730",
    "a05fe51b-924f-11f1-bbf2-bf5561e74725": "sr:player:1560116",
    "ffbf8979-3954-11ef-99ec-0d6c0b831129": "sr:player:1637708",
    "43e2dd60-3953-11ef-a0c7-855e48b08f9c": "sr:player:1028491",
    "001f8872-9250-11f1-926b-89b65127af63": "sr:player:1613014",
    "e8441717-3954-11ef-9c0f-0119270b4993": "sr:player:1397085",
    "ec255972-3955-11ef-8b11-a32b26a416b7": "sr:player:2121216",
    "f4e53283-3954-11ef-b3af-4143a9146400": "sr:player:2169492",
    "5d10c4bb-3953-11ef-80c8-a9530db97767": "sr:player:874088",
    "8987685d-3954-11ef-b881-a919af319ee5": "sr:player:1257172",
    "af0943eb-6936-11f0-a6b1-8bb9614a9164": "sr:player:2183682",
    "e934f225-3954-11ef-82cd-0119270b4993": "sr:player:2060627",
    "72b0904d-7112-11f0-85e4-bf080c617e35": "sr:player:1560176",
    "197bed20-3956-11ef-a6d2-1fafd93a56d6": "sr:player:1869448",
    "d16dd35a-3954-11ef-b0dd-0d6c0b831129": "sr:player:1854144",
    "eb58fbbb-3955-11ef-bb1f-a32b26a416b7": "sr:player:2256155",
    "a12a1225-3954-11ef-b718-85d73a57ae73": "sr:player:1336684",
    "59de589a-7111-11f0-b122-5b5b2ef5c7fa": "sr:player:1887206",
    "9070766f-01d0-11f1-aa39-21cb756e84f1": "sr:player:1611014",
    "269db5e3-9af2-11f1-8971-a52a5bb9966b": "sr:player:2407903",
    "6c9aaf7b-6c37-11ef-aaac-a1111852e8bc": "sr:player:2184752",
    "f6ee8ec4-3955-11ef-9446-e79bf7b1fa4b": "sr:player:1515701",
    "5d227ee9-3954-11ef-a517-abb3924935a8": "sr:player:1112343",
    "0e90a306-3956-11ef-956e-63392ed267d4": "sr:player:2091203",
    "f30d64ee-3954-11ef-aec1-4143a9146400": "sr:player:2060371",
    "b834d082-9e3f-11f1-9de5-83d0aafc3afa": "sr:player:2819213",
    "1ea6784c-a862-11f1-92d4-87aa4f1f7365": "sr:player:2986827",
    "e4a845fd-6865-11f0-891d-2d18bed13368": "sr:player:1560150",
    "0da5d183-3956-11ef-ae35-63392ed267d4": "sr:player:1568538",
    "e6154451-3954-11ef-acfc-0119270b4993": "sr:player:1968383",
    "445b2cbc-3953-11ef-902b-855e48b08f9c": "sr:player:125108",
    "e2a198b5-76bf-11f0-b8e2-3958ec763839": "sr:player:898198",
    "73149571-3954-11ef-bbec-bdf3bafad9bd": "sr:player:904748",
    "e9721081-3954-11ef-a787-0119270b4993": "sr:player:1968395",
    "a22da207-3954-11ef-b0ba-85d73a57ae73": "sr:player:1290086",
    "4403140c-3953-11ef-85d4-855e48b08f9c": "sr:player:257843",
    "f312dd66-3954-11ef-9a65-4143a9146400": "sr:player:1968291",
    "eeb5fb18-3955-11ef-a189-a32b26a416b7": "sr:player:1386361",
    "51142c5c-3953-11ef-8fa6-a9530db97767": "sr:player:876390",
    "0f503bc7-3956-11ef-a8c8-63392ed267d4": "sr:player:903148",
    "343b428d-2f3e-11f0-ab37-e39ad5e0efb0": "sr:player:2746675",
    "e67d367c-3954-11ef-ae9b-0119270b4993": "sr:player:1290098",
    "5aa5f2ff-8b5d-11f1-9e11-5d02def43b02": "sr:player:2184974",
    "733bc91a-3954-11ef-9c27-bdf3bafad9bd": "sr:player:905094",
    "1237a16c-48ec-11ef-84f3-9dbb61b880c9": "sr:player:1340268",
    "0eedb316-3956-11ef-a46d-63392ed267d4": "sr:player:1340188",
    "fdcad02a-3954-11ef-9d41-0d6c0b831129": "sr:player:2061413",
    "511cf534-3953-11ef-8ceb-a9530db97767": "sr:player:1117095",
    "c34ae46e-6e2e-11f0-bc3c-cff559f92ec5": "sr:player:896628",
    "695180cc-3954-11ef-b103-bdf3bafad9bd": "sr:player:905500",
    "98313075-a8dc-11f0-a1c9-ab94ef6b5770": "sr:player:2809061",
    "4cdeae84-8a8a-11f1-91ee-3f4737bb33fb": "sr:player:2236488",
    "ece2df21-3955-11ef-a159-a32b26a416b7": "sr:player:2342241",
    "82180e32-8758-11f1-856c-7d21c375c76e": "sr:player:898314",
    "7df2970e-3954-11ef-b749-5fae856b6582": "sr:player:1254478",
    "fe9fc8c6-3954-11ef-b8d2-0d6c0b831129": "sr:player:905504",
    "475250a3-3953-11ef-8ffd-855e48b08f9c": "sr:player:925204",
    "eebba53f-3955-11ef-9887-a32b26a416b7": "sr:player:1291322",
    "4f7a5b40-3953-11ef-8e34-a9530db97767": "sr:player:869608",
    "475802bc-3953-11ef-b101-855e48b08f9c": "sr:player:925808",
    "baf7f865-9cb5-11f1-84d3-81476e18cade": "sr:player:3244112",
    "6c2e3883-9555-11f1-bbde-f3d6bde57e8e": "sr:player:1397301",
    "1c0b7ffb-3956-11ef-9512-1fafd93a56d6": "sr:player:2206164",
    "f2fc1b0a-3954-11ef-ae4a-4143a9146400": "sr:player:1968457",
    "eb53c5e4-3955-11ef-a561-a32b26a416b7": "sr:player:2280543",
    "0f46dff5-3956-11ef-bcc8-63392ed267d4": "sr:player:1298982",
    "f24b6a05-3954-11ef-a821-4143a9146400": "sr:player:2104590",
    "2e8660a9-48fe-11ef-94ec-011aa5a66154": "sr:player:1543987",
    "0deb05cf-3954-11ef-a6df-a3c22717a414": "sr:player:906726",
    "f5f23435-3953-11ef-9360-7f8c67faf7e7": "sr:player:872478",
    "bc05813f-d8fa-11f0-a873-0dd12a6d2d3b": "sr:player:2221668",
    "466d2c6f-3953-11ef-b7be-855e48b08f9c": "sr:player:994187",
    "ee217906-3955-11ef-997e-a32b26a416b7": "sr:player:1340052",
    "6af8bb1c-9795-11f1-a44d-9fb60ba104f9": "sr:player:2406053",
    "4504e1b7-3953-11ef-b91a-855e48b08f9c": "sr:player:119029",
    "8857c9cf-739b-11f0-80a4-4b2d3b5cb7b0": "sr:player:2062551",
    "fbe2c66b-76be-11f0-9c8c-9be7a7acc73d": "sr:player:1515725",
    "a26a44b6-3954-11ef-8627-85d73a57ae73": "sr:player:1293336",
    "ec9ae7a7-3955-11ef-8145-a32b26a416b7": "sr:player:2200816",
    "e979a8c1-3954-11ef-824c-0119270b4993": "sr:player:2062529",
    "2af8955e-76be-11f0-a4b0-d12e7a92d279": "sr:player:2184912",
    "43bffe17-3953-11ef-aec6-855e48b08f9c": "sr:player:873920",
    "4471a641-3953-11ef-8b14-855e48b08f9c": "sr:player:259941",
    "e96ac54e-3954-11ef-a1d1-0119270b4993": "sr:player:2077741",
    "e80ace3e-3954-11ef-b0e8-0119270b4993": "sr:player:2058099",
    "50158fe2-3953-11ef-a039-a9530db97767": "sr:player:257919",
    "10074d3c-784b-11f1-bdcf-99b75d46df35": "sr:player:1290272",
    "0bba0f31-a416-11f0-8adb-913b776d5dca": "sr:player:2406397",
    "2088e7a4-3956-11ef-9c38-f300d8784a69": "sr:player:2563451",
    "f98caff8-3955-11ef-8f23-e79bf7b1fa4b": "sr:player:2428725",
    "5229986a-3953-11ef-a0a0-a9530db97767": "sr:player:869458",
    "458c7c77-3953-11ef-b1d0-855e48b08f9c": "sr:player:876782",
    "cedbe2ed-3954-11ef-bc93-0d6c0b831129": "sr:player:1291920",
    "20a6348a-3956-11ef-afeb-f300d8784a69": "sr:player:2339365",
    "b8ed4ddf-3953-11ef-8678-a9530db97767": "sr:player:544378",
    "67705037-53d4-11ef-b5ec-5307176d7c7a": "sr:player:1983099",
    "f8b0333d-9631-11f0-81e0-690e308cf78d": "sr:player:3061379",
    "0c0ae2fc-3955-11ef-9707-791010fc8985": "sr:player:2183644",
    "c43e904f-3954-11ef-bb84-791010fc8985": "sr:player:1723108",
    "0e28e9c5-3956-11ef-8f44-63392ed267d4": "sr:player:2407493",
    "7f46eabc-3953-11ef-b836-adfc6251f87d": "sr:player:906724",
    "e8214860-3954-11ef-8e0c-0119270b4993": "sr:player:1874188",
    "387a20e2-3955-11ef-a472-bfbfc9e17c09": "sr:player:2060379",
    "bea224f4-4a71-11ef-95ac-67d38d4cfe0a": "sr:player:1516027",
    "e6784c94-3954-11ef-b88b-0119270b4993": "sr:player:2017339",
    "0d5c9f36-3956-11ef-9ab8-63392ed267d4": "sr:player:2625597",
    "4f53d460-3953-11ef-8697-a9530db97767": "sr:player:257887",
    "f430c9a2-3954-11ef-af28-4143a9146400": "sr:player:2147274",
    "c337d3d9-3954-11ef-855f-791010fc8985": "sr:player:1652709",
    "10563444-3956-11ef-8f1d-63392ed267d4": "sr:player:2013767",
    "0e0a34d7-3956-11ef-a7bd-63392ed267d4": "sr:player:1515939",
    "1a5fbf95-3956-11ef-b08d-1fafd93a56d6": "sr:player:2673951",
    "e7d95875-3954-11ef-bea4-0119270b4993": "sr:player:1958589",
    "e7ffe003-3954-11ef-86ab-0119270b4993": "sr:player:1315846",
    "e66fbddb-3954-11ef-bbb2-0119270b4993": "sr:player:1291140",
    "f2ef6543-3954-11ef-bf7f-4143a9146400": "sr:player:1261830",
    "e98959eb-3954-11ef-976b-0119270b4993": "sr:player:1515923",
    "e2d8f3cf-499e-11ef-9b0b-1d4689b5b1c7": "sr:player:1873586",
    "a25801d5-3954-11ef-a167-85d73a57ae73": "sr:player:905078",
    "5c6ed202-3953-11ef-b242-a9530db97767": "sr:player:875992",
    "eec47037-3955-11ef-9230-a32b26a416b7": "sr:player:904802",
    "0f3b6cf8-3956-11ef-8be4-63392ed267d4": "sr:player:904750",
    "73fc90c5-875b-11f1-832c-9787f158e33d": "sr:player:1560260",
    "a22437d6-3954-11ef-b2ca-85d73a57ae73": "sr:player:1280318",
    "0a40fc65-3955-11ef-bc4c-791010fc8985": "sr:player:1290402",
    "3aa84df5-639f-11f0-af73-5d896ccaa3cc": "sr:player:1521683",
    "389494bd-830c-11f0-a38a-d3bf08a7355a": "sr:player:2147788",
    "536547a7-4284-11ef-8ab4-2557a7dbe645": "sr:player:2147794",
    "fddb443b-3954-11ef-81bc-0d6c0b831129": "sr:player:1386989",
    "44e8a668-3953-11ef-91e1-855e48b08f9c": "sr:player:904800",
    "439bd541-3953-11ef-9550-855e48b08f9c": "sr:player:220939",
    "e7b68b08-3954-11ef-8a39-0119270b4993": "sr:player:1387007",
    "44c24903-3953-11ef-b05b-855e48b08f9c": "sr:player:174687",
    "e6ca43c1-3954-11ef-9a8c-0119270b4993": "sr:player:2028365",
    "5c830a14-3953-11ef-9735-a9530db97767": "sr:player:1028401",
    "b7d96c95-784b-11f1-93b9-f9246ff31f4e": "sr:player:902932",
    "8b83519f-791d-11f1-8372-85aa3d374322": "sr:player:1292990",
    "c26cc485-3954-11ef-b1b6-791010fc8985": "sr:player:1639730",
    "3c69b387-54c9-11ef-9eac-67cbd8511a1f": "sr:player:1560130",
    "15f51d01-3955-11ef-85d1-791010fc8985": "sr:player:1397299",
    "5d4b5f03-3953-11ef-9b4f-a9530db97767": "sr:player:345523",
    "5ca1d413-7b5b-11f1-baef-0130ae4df939": "sr:player:2691956",
    "e7c4b2f5-3954-11ef-857b-0119270b4993": "sr:player:887574",
    "f823490a-3955-11ef-80ea-e79bf7b1fa4b": "sr:player:1290976",
    "f759defc-3955-11ef-9e9e-e79bf7b1fa4b": "sr:player:1949342",
    "cf20fb65-3954-11ef-bd00-0d6c0b831129": "sr:player:1387567",
    "ff34bb32-3954-11ef-84bb-0d6c0b831129": "sr:player:1591822",
    "1d7939e6-7b5c-11f1-828a-b5a62ff168a4": "sr:player:2816305",
    "e9032a9b-3954-11ef-bf9c-0119270b4993": "sr:player:1341914",
    "00cf8cd3-3955-11ef-9a7b-0d6c0b831129": "sr:player:2188008",
    "e4804ce5-b4be-11f1-bbf4-e5690f15dc95": "sr:player:3260218",
    "5c0c66a3-3953-11ef-9b14-a9530db97767": "sr:player:876218",
    "9edfba7a-d206-11f0-8d2a-e9872e1e9256": "sr:player:3112752",
    "97aab120-3954-11ef-92a4-0119270b4993": "sr:player:1412553",
    "f29cad0e-3954-11ef-bf20-4143a9146400": "sr:player:2110364",
    "f4d50281-3954-11ef-a9dc-4143a9146400": "sr:player:2165860",
    "5070c682-3953-11ef-985f-a9530db97767": "sr:player:317365",
    "87dd39eb-8672-11f1-85b4-2541ecbc2945": "sr:player:1315830",
    "a04ca336-3954-11ef-a972-85d73a57ae73": "sr:player:1431101",
    "f7464792-3955-11ef-a5db-e79bf7b1fa4b": "sr:player:2406591",
    "f308fca1-3954-11ef-8ee5-4143a9146400": "sr:player:2125754",
    "5d817a1a-3954-11ef-be04-abb3924935a8": "sr:player:1086722",
    "e8f28acd-3954-11ef-9397-0119270b4993": "sr:player:1854132",
    "50ac0a45-3953-11ef-b230-a9530db97767": "sr:player:1028431",
    "fe801395-3954-11ef-8be8-0d6c0b831129": "sr:player:2091301",
    "9f9676b1-3954-11ef-bb81-85d73a57ae73": "sr:player:1261794",
    "8a8c7344-3954-11ef-a3f0-a919af319ee5": "sr:player:1263576",
    "a064891e-3954-11ef-9b42-85d73a57ae73": "sr:player:975877",
    "c24d4155-3954-11ef-bc36-791010fc8985": "sr:player:1339454",
    "ea2f7619-66eb-11f0-bed8-652e78f835a4": "sr:player:1930146",
    "11bf7319-3956-11ef-9ae9-63392ed267d4": "sr:player:1290244",
    "502a9c91-8743-11f0-9f0a-131eac8e2b00": "sr:player:3052039",
    "46bbefc6-3953-11ef-bb77-855e48b08f9c": "sr:player:260105",
    "73095b2c-3954-11ef-b8f9-bdf3bafad9bd": "sr:player:1261948",
    "fda2bd50-3954-11ef-bb18-0d6c0b831129": "sr:player:2206772",
    "7ea8d4b4-94ac-11f0-9fcb-dd954596529e": "sr:player:3060365",
    "75f95c14-8a89-11f1-8230-4b2af89ae61a": "sr:player:2183514",
    "b8564ae1-6938-11f0-9ca8-e109d193500c": "sr:player:1949358",
    "eb2bede2-3955-11ef-9170-a32b26a416b7": "sr:player:2297821",
    "c448e9b5-3954-11ef-b9e5-791010fc8985": "sr:player:1724488",
    "0f14168c-3956-11ef-8ddc-63392ed267d4": "sr:player:124190",
    "610d9c1c-686f-11f0-a394-db25dbf7fdbd": "sr:player:3032934",
    "86359685-6322-11f0-ade7-ff58d5df5364": "sr:player:1610064",
    "10375cb8-90c3-11f0-983b-2b2a8af5a1ae": "sr:player:3057237",
    "a3edb278-852b-11f1-8b63-79d041eabc6f": "sr:player:2061099",
    "38dee0aa-3955-11ef-b457-bfbfc9e17c09": "sr:player:2102838",
    "fe7b74cf-3954-11ef-810b-0d6c0b831129": "sr:player:1515707",
    "5ac012e7-3953-11ef-9245-a9530db97767": "sr:player:880856",
    "7dea5996-3954-11ef-8680-5fae856b6582": "sr:player:1254476",
    "310b977e-6323-11f0-90a7-d191aff8da87": "sr:player:1968411",
    "0e85363c-3956-11ef-bb8b-63392ed267d4": "sr:player:1559134",
    "0e3208f2-3956-11ef-98d9-63392ed267d4": "sr:player:2177032",
    "0177d559-3956-11ef-bc2e-2b303b141e24": "sr:player:2432483",
    "254f59f5-4299-11ef-ab45-d791ce441af3": "sr:player:2827323",
    "3763041f-8753-11f1-8c1c-09414ed55b68": "sr:player:2735480",
    "ed9f49c9-3955-11ef-acb3-a32b26a416b7": "sr:player:2367879",
    "c89cae77-852a-11f1-b27b-63d757589940": "sr:player:2457905",
    "46d32f0b-3953-11ef-aa75-855e48b08f9c": "sr:player:876354",
    "7355d995-3954-11ef-9029-bdf3bafad9bd": "sr:player:1070758",
    "f24f3c94-3954-11ef-85e1-4143a9146400": "sr:player:2060415",
    "cf7c2adf-3954-11ef-91ca-0d6c0b831129": "sr:player:1853680",
    "e957ba51-3954-11ef-8cda-0119270b4993": "sr:player:2077729",
    "a13ca197-3954-11ef-87fc-85d73a57ae73": "sr:player:1339456",
    "dd9e1c17-3954-11ef-b529-0119270b4993": "sr:player:1977639",
    "ab6a2453-3954-11ef-9a66-8165bb7d37eb": "sr:player:1341340",
    "2339d996-dd86-11ef-9788-995d96939302": "sr:player:2200728",
    "c2fb7efc-3954-11ef-9658-791010fc8985": "sr:player:1650545",
    "4f686756-3953-11ef-8e04-a9530db97767": "sr:player:320061",
    "81def6bf-e7ad-11ef-9453-8d178f082ab8": "sr:player:2187956",
    "cc3ac7ee-745b-11f1-ac5f-9bfaac64eccf": "sr:player:2063119",
    "e82d384c-3954-11ef-a205-0119270b4993": "sr:player:1341258",
    "a372604b-3954-11ef-9d0a-85d73a57ae73": "sr:player:1397179",
    "9c717609-b4f9-11f1-8fb6-a3cdd305874c": "sr:player:2744301",
    "5b69d1e9-3953-11ef-99fa-a9530db97767": "sr:player:869960",
    "2ceee0cb-52a6-11f0-8607-b1b18dd55e91": "sr:player:2764137",
    "91ac9125-4297-11ef-a90d-c516e77f2a40": "sr:player:2215172",
    "a3300d77-3954-11ef-b253-85d73a57ae73": "sr:player:1339700",
    "a02b5242-3954-11ef-b87e-85d73a57ae73": "sr:player:1387221",
    "664fd386-3953-11ef-9e67-2510cc07ea6e": "sr:player:869862",
    "5afbabad-3953-11ef-ae63-a9530db97767": "sr:player:356376",
    "a3356804-3954-11ef-8a2f-85d73a57ae73": "sr:player:1554895",
    "f44ca95d-3954-11ef-bbfa-4143a9146400": "sr:player:2149986",
    "0db79bb3-3956-11ef-9c9b-63392ed267d4": "sr:player:887292",
    "e31f1a4c-3955-11ef-9f86-2510cc07ea6e": "sr:player:2280885",
    "037bfc5a-3956-11ef-896e-2b303b141e24": "sr:player:2300047",
    "f3946b42-3954-11ef-bb80-4143a9146400": "sr:player:2138612",
    "c2431b6c-3954-11ef-8cd5-791010fc8985": "sr:player:1632198",
    "0abdce32-402a-11ef-bb35-e12377e42666": "sr:player:2819257",
    "4f58a816-3953-11ef-8711-a9530db97767": "sr:player:257897",
    "38da2783-3955-11ef-945b-bfbfc9e17c09": "sr:player:2275015",
    "0462f936-3956-11ef-a538-2b303b141e24": "sr:player:2569699",
    "dce145a5-3954-11ef-a7ce-0119270b4993": "sr:player:1888082",
    "31e27f09-784c-11f1-a206-0770e42693b9": "sr:player:903002",
    "dcc9fb52-3954-11ef-be6b-0119270b4993": "sr:player:1878686",
    "b9e07020-3954-11ef-885e-35f0fd7e8878": "sr:player:1591082",
    "5145e9b8-3953-11ef-90a0-a9530db97767": "sr:player:773537",
    "7eb80ff1-3954-11ef-a6fb-5fae856b6582": "sr:player:1254696",
    "049c9fbd-7e8b-11f1-a90d-e7500b7de26c": "sr:player:3221544",
    "f2b80a5b-9d84-11f1-b47b-55ed64b67b5f": "sr:player:3244156",
    "f39065ff-3954-11ef-949e-4143a9146400": "sr:player:2060377",
    "a319ca1e-7453-11f0-88df-c1c4002e32ac": "sr:player:2200820",
    "51c1bd65-3953-11ef-a7fa-a9530db97767": "sr:player:873822",
    "8b6f3b8f-3954-11ef-b124-a919af319ee5": "sr:player:1139150",
    "9135407b-8a8b-11f1-a721-f34f4e12ad6f": "sr:player:2407135",
    "c588b160-3954-11ef-9f9d-791010fc8985": "sr:player:547114",
    "aede3c88-3953-11ef-8737-e3f2de03a1b7": "sr:player:363552",
    "52790037-3953-11ef-8268-a9530db97767": "sr:player:777928",
    "cec6e41f-3954-11ef-be05-0d6c0b831129": "sr:player:1293658",
    "a034f30d-3954-11ef-a278-85d73a57ae73": "sr:player:1430991"
  },
  "roles": {
    "sr:player:1290972": "CB",
    "sr:player:124630": "LB",
    "sr:player:125213": "G",
    "sr:player:1875608": "RB",
    "sr:player:1554855": "LB",
    "sr:player:2372869": "RW",
    "sr:player:604492": "RB",
    "sr:player:1560410": "P",
    "sr:player:2819273": "CB",
    "sr:player:2091597": "P",
    "sr:player:345575": "LW",
    "sr:player:1890154": "CB",
    "sr:player:176857": "P",
    "sr:player:1293830": "G",
    "sr:player:1262014": "LW",
    "sr:player:918114": "RW",
    "sr:player:1560210": "LB",
    "sr:player:2747935": "LW",
    "sr:player:1559140": "G",
    "sr:player:1298956": "LB",
    "sr:player:1581488": "LW",
    "sr:player:2184984": "P",
    "sr:player:2062927": "LW",
    "sr:player:905126": "CB",
    "sr:player:1591856": "P",
    "sr:player:257881": "RB",
    "sr:player:2237102": "LB",
    "sr:player:1557564": "LB",
    "sr:player:1834276": "RB",
    "sr:player:1564292": "LB",
    "sr:player:355978": "CB",
    "sr:player:1579850": "RW",
    "sr:player:2411325": "CB",
    "sr:player:356234": "RB",
    "sr:player:1521943": "RW",
    "sr:player:797318": "P",
    "sr:player:1560268": "LB",
    "sr:player:2454593": "P",
    "sr:player:1387503": "RB",
    "sr:player:1436958": "LW",
    "sr:player:1290560": "P",
    "sr:player:1611730": "RW",
    "sr:player:1560116": "G",
    "sr:player:1637708": "LW",
    "sr:player:1028491": "G",
    "sr:player:1613014": "CB",
    "sr:player:1397085": "LB",
    "sr:player:2121216": "RB",
    "sr:player:2169492": "G",
    "sr:player:874088": "P",
    "sr:player:1257172": "RW",
    "sr:player:2183682": "CB",
    "sr:player:2060627": "RB",
    "sr:player:1560176": "LB",
    "sr:player:1869448": "G",
    "sr:player:1854144": "P",
    "sr:player:2256155": "LW",
    "sr:player:1336684": "P",
    "sr:player:1887206": "CB",
    "sr:player:1611014": "LB",
    "sr:player:2407903": "LW",
    "sr:player:2184752": "RW",
    "sr:player:1515701": "RB",
    "sr:player:1112343": "P",
    "sr:player:2091203": "RW",
    "sr:player:2060371": "LB",
    "sr:player:2819213": "CB",
    "sr:player:2986827": "LB",
    "sr:player:1560150": "CB",
    "sr:player:1568538": "RW",
    "sr:player:1968383": "G",
    "sr:player:125108": "G",
    "sr:player:898198": "LW",
    "sr:player:904748": "P",
    "sr:player:1968395": "LW",
    "sr:player:1290086": "P",
    "sr:player:257843": "RB",
    "sr:player:1968291": "CB",
    "sr:player:1386361": "LW",
    "sr:player:876390": "P",
    "sr:player:903148": "CB",
    "sr:player:2746675": "RW",
    "sr:player:1290098": "RB",
    "sr:player:2184974": "CB",
    "sr:player:905094": "G",
    "sr:player:1340268": "RB",
    "sr:player:1340188": "P",
    "sr:player:2061413": "LB",
    "sr:player:1117095": "RW",
    "sr:player:896628": "P",
    "sr:player:905500": "CB",
    "sr:player:2809061": "LB",
    "sr:player:2236488": "LW",
    "sr:player:2342241": "LW",
    "sr:player:898314": "LB",
    "sr:player:1254478": "CB",
    "sr:player:905504": "CB",
    "sr:player:925204": "G",
    "sr:player:1291322": "LW",
    "sr:player:869608": "LB",
    "sr:player:925808": "CB",
    "sr:player:3244112": "RW",
    "sr:player:1397301": "RW",
    "sr:player:2206164": "P",
    "sr:player:1968457": "RB",
    "sr:player:2280543": "RW",
    "sr:player:1298982": "G",
    "sr:player:2104590": "P",
    "sr:player:1543987": "RB",
    "sr:player:906726": "LB",
    "sr:player:872478": "P",
    "sr:player:2221668": "CB",
    "sr:player:994187": "LW",
    "sr:player:1340052": "RB",
    "sr:player:2406053": "LW",
    "sr:player:119029": "CB",
    "sr:player:2062551": "RB",
    "sr:player:1515725": "CB",
    "sr:player:1293336": "CB",
    "sr:player:2200816": "LB",
    "sr:player:2062529": "G",
    "sr:player:2184912": "RW",
    "sr:player:873920": "P",
    "sr:player:259941": "RW",
    "sr:player:2077741": "P",
    "sr:player:2058099": "RB",
    "sr:player:257919": "RW",
    "sr:player:1290272": "G",
    "sr:player:2406397": "G",
    "sr:player:2563451": "LB",
    "sr:player:2428725": "P",
    "sr:player:869458": "P",
    "sr:player:876782": "LW",
    "sr:player:1291920": "RB",
    "sr:player:2339365": "CB",
    "sr:player:544378": "P",
    "sr:player:1983099": "CB",
    "sr:player:3061379": "RB",
    "sr:player:2183644": "CB",
    "sr:player:1723108": "LW",
    "sr:player:2407493": "RW",
    "sr:player:906724": "CB",
    "sr:player:1874188": "LB",
    "sr:player:2060379": "RB",
    "sr:player:1516027": "P",
    "sr:player:2017339": "LB",
    "sr:player:2625597": "RW",
    "sr:player:257887": "LW",
    "sr:player:2147274": "G",
    "sr:player:1652709": "LB",
    "sr:player:2013767": "RW",
    "sr:player:1515939": "RB",
    "sr:player:2673951": "CB",
    "sr:player:1958589": "CB",
    "sr:player:1315846": "G",
    "sr:player:1291140": "P",
    "sr:player:1261830": "LW",
    "sr:player:1515923": "LB",
    "sr:player:1873586": "LB",
    "sr:player:905078": "RB",
    "sr:player:875992": "LW",
    "sr:player:904802": "P",
    "sr:player:904750": "LB",
    "sr:player:1560260": "RW",
    "sr:player:1280318": "CB",
    "sr:player:1290402": "P",
    "sr:player:1521683": "LB",
    "sr:player:2147788": "G",
    "sr:player:2147794": "G",
    "sr:player:1386989": "LB",
    "sr:player:904800": "RW",
    "sr:player:220939": "LB",
    "sr:player:1387007": "RB",
    "sr:player:174687": "LW",
    "sr:player:2028365": "RW",
    "sr:player:1028401": "RB",
    "sr:player:902932": "G",
    "sr:player:1292990": "RB",
    "sr:player:1639730": "LB",
    "sr:player:1560130": "CB",
    "sr:player:1397299": "RB",
    "sr:player:345523": "RW",
    "sr:player:2691956": "CB",
    "sr:player:887574": "LW",
    "sr:player:1290976": "LW",
    "sr:player:1949342": "G",
    "sr:player:1387567": "P",
    "sr:player:1591822": "P",
    "sr:player:2816305": "LB",
    "sr:player:1341914": "P",
    "sr:player:2188008": "LB",
    "sr:player:3260218": "RB",
    "sr:player:876218": "LB",
    "sr:player:3112752": "RB",
    "sr:player:1412553": "CB",
    "sr:player:2110364": "LB",
    "sr:player:2165860": "LW",
    "sr:player:317365": "G",
    "sr:player:1315830": "CB",
    "sr:player:1431101": "P",
    "sr:player:2406591": "G",
    "sr:player:2125754": "RW",
    "sr:player:1086722": "RB",
    "sr:player:1854132": "LW",
    "sr:player:1028431": "CB",
    "sr:player:2091301": "P",
    "sr:player:1261794": "RB",
    "sr:player:1263576": "P",
    "sr:player:975877": "RB",
    "sr:player:1339454": "CB",
    "sr:player:1930146": "RW",
    "sr:player:1290244": "LB",
    "sr:player:3052039": "LB",
    "sr:player:260105": "LW",
    "sr:player:1261948": "CB",
    "sr:player:2206772": "CB",
    "sr:player:3060365": "P",
    "sr:player:2183514": "LW",
    "sr:player:1949358": "RW",
    "sr:player:2297821": "G",
    "sr:player:1724488": "LB",
    "sr:player:124190": "RB",
    "sr:player:3032934": "CB",
    "sr:player:1610064": "RB",
    "sr:player:3057237": "RB",
    "sr:player:2061099": "P",
    "sr:player:2102838": "CB",
    "sr:player:1515707": "RW",
    "sr:player:880856": "LW",
    "sr:player:1254476": "LB",
    "sr:player:1968411": "CB",
    "sr:player:1559134": "LB",
    "sr:player:2177032": "LW",
    "sr:player:2432483": "RW",
    "sr:player:2827323": "G",
    "sr:player:2735480": "CB",
    "sr:player:2367879": "P",
    "sr:player:2457905": "RB",
    "sr:player:876354": "CB",
    "sr:player:1070758": "CB",
    "sr:player:2060415": "CB",
    "sr:player:1853680": "P",
    "sr:player:2077729": "RB",
    "sr:player:1339456": "RW",
    "sr:player:1977639": "RW",
    "sr:player:1341340": "G",
    "sr:player:2200728": "LB",
    "sr:player:1650545": "RB",
    "sr:player:320061": "LB",
    "sr:player:2187956": "LW",
    "sr:player:2063119": "LB",
    "sr:player:1341258": "LB",
    "sr:player:1397179": "P",
    "sr:player:2744301": "CB",
    "sr:player:869960": "CB",
    "sr:player:2764137": "LW",
    "sr:player:2215172": "P",
    "sr:player:1339700": "LB",
    "sr:player:1387221": "CB",
    "sr:player:869862": "RW",
    "sr:player:356376": "LB",
    "sr:player:1554895": "RB",
    "sr:player:2149986": "LW",
    "sr:player:887292": "RB",
    "sr:player:2280885": "RW",
    "sr:player:2300047": "CB",
    "sr:player:2138612": "CB",
    "sr:player:1632198": "P",
    "sr:player:2819257": "P",
    "sr:player:257897": "G",
    "sr:player:2275015": "LB",
    "sr:player:2569699": "LW",
    "sr:player:1888082": "P",
    "sr:player:903002": "G",
    "sr:player:1878686": "LB",
    "sr:player:1591082": "LW",
    "sr:player:773537": "RW",
    "sr:player:1254696": "P",
    "sr:player:3221544": "LB",
    "sr:player:3244156": "LB",
    "sr:player:2060377": "LB",
    "sr:player:2200820": "CB",
    "sr:player:873822": "RB",
    "sr:player:1139150": "LB",
    "sr:player:2407135": "CB",
    "sr:player:547114": "LW",
    "sr:player:363552": "P",
    "sr:player:777928": "RB",
    "sr:player:1293658": "G",
    "sr:player:1430991": "RW"
  }
}
```
