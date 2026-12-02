export const LEAGUE=(['hbl2','ehf','qhl'].includes(new URLSearchParams(location.search).get('league'))?new URLSearchParams(location.search).get('league'):'hbl');
export const LEAGUE_NAME=LEAGUE==='qhl'?'Quickline Handball League':LEAGUE==='ehf'?'EHF European League':LEAGUE==='hbl2'?'2. Bundesliga':'Opel HBL';
export function apiUrl(path){const u=new URL(path,location.origin);u.searchParams.set('league',LEAGUE);return u.pathname+u.search}
export function leagueFetch(path,options){return fetch(apiUrl(path),options)}
