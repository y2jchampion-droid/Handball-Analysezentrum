export const navigationGroups = [
  ['Spiele', 'calendar', ['matches', 'history', 'reports', 'predictions']],
  ['Teams', 'teams', ['teams', 'standings', 'teamradar', 'network', 'xg']],
  ['Spieler', 'person', ['players', 'keepers', 'compare']],
  ['Mehr', 'grid', ['lineups', 'hpi', 'benchmarks', 'quality']]
];

export function renderMobileNavigation(root, sections, current, icon = () => '') {
  if (!root) return;
  root.innerHTML = `<a class="bottom-tab" href="#overview" ${current === 'overview' ? 'aria-current="page"' : ''}>${icon('grid')}<span>Start</span></a>` +
    navigationGroups.map(([title, symbol, ids], index) => {
      const entries = ids.map(id => sections.find(section => section[0] === id)).filter(Boolean);
      if (!entries.length) return '';
      return `<div class="bottom-group"><button type="button" class="bottom-tab" data-bottom-group aria-expanded="false" aria-controls="bottom-items-${index}" ${ids.includes(current) ? 'data-current-group' : ''}>${icon(symbol)}<span>${title}</span></button>
        <div class="bottom-items" id="bottom-items-${index}" hidden><strong>${title}</strong>${entries.map(([id,label,entryIcon]) => `<a href="#${id}" ${id===current?'aria-current="page"':''}>${icon(entryIcon || symbol)}<span>${label}</span></a>`).join('')}${title==='Mehr'?`<a href="${new URLSearchParams(location.search).get('league')==='hbl2'?'./':'./?league=hbl2'}">${icon('grid')}<span>${new URLSearchParams(location.search).get('league')==='hbl2'?'Opel HBL':'2. HBL'}</span></a><a href="./?league=ec#cl/overview">${icon('chart')}<span>Europapokal (CL & EL)</span></a><a href="./?league=scout">${icon('person')}<span>Spielersuche (alle Ligen)</span></a><a href="./?league=scout#shortlist">${icon('person')}<span>Shortlist</span></a>`:''}</div></div>`;
    }).join('');
  const groups = [...root.querySelectorAll('[data-bottom-group]')];
  const close = () => {
    for (const group of groups) {
      group.setAttribute('aria-expanded','false');
      group.nextElementSibling.hidden = true;
    }
  };
  root.onclick = event => {
    const button = event.target.closest('[data-bottom-group]');
    if (button) {
      const opening = button.getAttribute('aria-expanded') === 'false';
      close();
      button.setAttribute('aria-expanded', String(opening));
      button.nextElementSibling.hidden = !opening;
    } else if (event.target.closest('a')) close();
  };
  root.onkeydown = event => {
    if (event.key !== 'Escape') return;
    const opened = groups.find(group => group.getAttribute('aria-expanded') === 'true');
    if (opened) {
      close();
      opened.focus();
    }
  };
  root.onfocusout = event => {
    if (event.relatedTarget && !root.contains(event.relatedTarget)) close();
  };
}
