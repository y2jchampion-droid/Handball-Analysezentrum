export const STAT_GROUPS = [
 {id:'offence',label:'Offensive',description:'Würfe, Tore, Wurfquoten, Vorlagen und Ballverluste'},
 {id:'defence',label:'Defensive',description:'Paraden, Gegentore, Blocks, Ballgewinne und Disziplin'},
 {id:'general',label:'Allgemeine Daten',description:'Einsätze, Spielzeit, Bewegung und übergreifende Leistungsindizes'}
];
export function statGroup(key){
 if(/^(goalKeeper|blocks$|steals$|twoMinuteSuspensions$|yellowCards$|redCards$|blueCards$)/.test(key))return 'defence';
 if(/(GoalsScored|ShootingAccuracy)$/.test(key)||['goalsScored','shots','shootingAccuracy','assists','technicalFaults'].includes(key))return 'offence';
 return 'general';
}
