// xG-Berechnung aus einer HBL-Statistikzeile (Spiegel von scripts/xg.py). rates = D.xgRates
const TYPED = ['wing', 'nineMetre', 'pivot', 'fastBreak', 'backCourt'];
const CAP = {wing: 'Wing', nineMetre: 'NineMetre', pivot: 'Pivot', fastBreak: 'FastBreak', backCourt: 'BackCourt'};
const n = v => Number(v) || 0;

export function attempts(s) {
  const out = {};
  for (const k of [...TYPED, 'sevenMetre']) {
    const g = n(s[k + 'GoalsScored']), a = s[k + 'ShootingAccuracy'];
    out[k] = a ? [g / (a / 100), g] : [0, 0];
  }
  const fg = n(s.fieldGoalsScored), fa = s.fieldShootingAccuracy;
  let field = fa ? fg / (fa / 100) : TYPED.reduce((t, k) => t + out[k][0], 0);
  if (!fa && n(s.shots)) field = Math.max(0, n(s.shots) - out.sevenMetre[0]);
  out.rest = [Math.max(0, field - TYPED.reduce((t, k) => t + out[k][0], 0)), Math.max(0, fg - TYPED.reduce((t, k) => t + out[k][1], 0))];
  return out;
}

export function faced(s) {
  const out = {};
  const total = n(s.goalKeeperShotsSaved) + n(s.goalKeeperGoalsAgainst);
  const fs = n(s.goalKeeperFieldShotsSaved), fa = s.goalKeeperFieldSaveAccuracy;
  let field = fa ? fs / (fa / 100) : null;
  for (const k of TYPED) {
    const sv = n(s['goalKeeper' + CAP[k] + 'ShotsSaved']), a = s['goalKeeper' + CAP[k] + 'SaveAccuracy'];
    out[k] = a ? [sv / (a / 100), sv] : [0, 0];
  }
  const s7 = n(s.goalKeeperSevenMetreShotsSaved), a7 = s.goalKeeperSevenMetreSaveAccuracy;
  if (field === null) field = total - (a7 ? s7 / (a7 / 100) : 0);
  const f7 = Math.max(0, total - field);
  out.sevenMetre = [f7, Math.min(s7, f7)];
  out.rest = [Math.max(0, field - TYPED.reduce((t, k) => t + out[k][0], 0)), Math.max(0, fs - TYPED.reduce((t, k) => t + out[k][1], 0))];
  return out;
}

/** Erwartete Tore aus allen Würfen einer Zeile. */
export function xgOf(s, rates) {
  if (!s || !rates) return null;
  return Object.entries(attempts(s)).reduce((t, [k, [a]]) => t + a * (rates[k]?.conv || 0), 0);
}

/** Verhinderte Tore eines Torhüters: erwartete − tatsächliche Gegentore. null ohne Würfe aufs Tor. */
export function preventedOf(s, rates) {
  if (!s || !rates) return null;
  const f = faced(s), tot = Object.values(f).reduce((t, [x]) => t + x, 0);
  if (tot < 1) return null;
  const xga = Object.entries(f).reduce((t, [k, [x]]) => t + x * (rates[k]?.goalOnTarget || 0), 0);
  return xga - n(s.goalKeeperGoalsAgainst);
}
