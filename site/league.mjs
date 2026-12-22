export const LEAGUE=(['hbl2','ehf','qhl','ec'].includes(new URLSearchParams(location.search).get('league'))?new URLSearchParams(location.search).get('league'):'hbl');
export const LEAGUE_NAME=LEAGUE==='ec'?'Europapokal':LEAGUE==='qhl'?'Quickline Handball League':LEAGUE==='ehf'?'EHF European League':LEAGUE==='hbl2'?'2. Bundesliga':'Opel HBL';
// Statische Auslieferung: /api/data?file=X wird zu data/X, alle anderen /api/-Aufrufe sind hier nicht verfügbar.
export function apiUrl(path){const u=new URL(path,'http://x');if(u.pathname==='/api/data')return 'data/'+u.searchParams.get('file')+(u.searchParams.get('version')?'?v='+encodeURIComponent(u.searchParams.get('version')):'');return path}
export function leagueFetch(path,options){const u=new URL(path,'http://x');if(u.pathname==='/api/data')return fetch(apiUrl(path),options);return Promise.resolve(new Response(JSON.stringify({error:'Auf dieser Seite nicht verfügbar.'}),{status:404,headers:{'Content-Type':'application/json'}}))}
