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
