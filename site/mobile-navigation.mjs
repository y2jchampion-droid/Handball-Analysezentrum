export const navigationGroups = [
  ['Spiele', 'calendar', ['matches', 'history', 'reports', 'predictions']],
  ['Teams', 'teams', ['teams', 'standings', 'teamradar', 'network', 'xg']],
  ['Spieler', 'person', ['players', 'keepers', 'compare']],
  ['Mehr', 'grid', ['lineups', 'hpi', 'benchmarks', 'quality']]
];

export const directTabs = [
  ['overview', 'Start', 'grid', '#overview'],
  ['matches', 'Spiele', 'calendar', '#matches'],
  ['teams', 'Teams', 'teams', '#teams'],
  ['suche', 'Suche', 'person', './?league=scout#suche'],
  ['shortlist', 'Liste', 'chart', './?league=scout#shortlist']
];

export function renderMobileNavigation(root, sections, current, icon = () => '') {
  if (!root) return;
  const direct = new Set(['overview', 'matches', 'teams']);
  const more = navigationGroups.flatMap(([, , ids]) => ids).filter(id => !direct.has(id))
    .map(id => sections.find(section => section[0] === id)).filter(Boolean);
  const extra = [['compare-link', 'Spielervergleich', 'person', '#compare'], ['glossar', 'Glossar', 'grid', './?league=scout#glossar']];
  root.innerHTML = directTabs.map(([id, label, symbol, href]) => `<a class="bottom-tab" href="${href}" ${id === current ? 'aria-current="page"' : ''}>${icon(symbol)}<span>${label}</span></a>`).join('') +
    `<div class="bottom-group"><button type="button" class="bottom-tab" data-bottom-group aria-expanded="false" aria-controls="bottom-items-more" ${more.some(([id]) => id === current) ? 'data-current-group' : ''}>${icon('grid')}<span>Mehr</span></button>
        <div class="bottom-items" id="bottom-items-more" hidden><strong>Mehr</strong>${more.map(([id, label, entryIcon]) => `<a href="#${id}" ${id === current ? 'aria-current="page"' : ''}>${icon(entryIcon || 'grid')}<span>${label}</span></a>`).join('')}${extra.filter(([id]) => id !== 'compare-link' || !more.some(([m]) => m === 'compare')).map(([, label, symbol, href]) => `<a href="${href}">${icon(symbol)}<span>${label}</span></a>`).join('')}</div></div>`;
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

// Gleiche untere Navigation außerhalb des HBL-Bereichs (Spielersuche, Glossar): Links führen in die HBL-Ansicht zurück.
export function renderSiteNavigation(root, current, icon) {
  if (!root) return;
  const tabs = directTabs.map(([id, label, symbol, href]) => [id, label, symbol, href.startsWith('#') ? './' + href : href.replace('./?league=scout', '')]);
  const more = [['players', 'Feldspieler', 'person', './#players'], ['keepers', 'Torhüter', 'person', './#keepers'], ['compare', 'Spielervergleich', 'person', './#compare'],
    ['standings', 'Tabelle', 'chart', './#standings'], ['hpi', 'HPI', 'chart', './#hpi'], ['glossar', 'Glossar', 'book', '#glossar'], ['ec', 'Europapokal', 'grid', './?league=ec'], ['wm', 'WM 2027', 'grid', './?league=wm']];
  root.innerHTML = tabs.map(([id, label, symbol, href]) => `<a class="bottom-tab" href="${href}" ${id === current ? 'aria-current="page"' : ''}>${icon(symbol)}<span>${label}</span></a>`).join('') +
    `<div class="bottom-group"><button type="button" class="bottom-tab" data-bottom-group aria-expanded="false" ${more.some(([id]) => id === current) ? 'data-current-group' : ''}>${icon('grid')}<span>Mehr</span></button>
      <div class="bottom-items" hidden><strong>Mehr</strong>${more.map(([id, label, symbol, href]) => `<a href="${href}" ${id === current ? 'aria-current="page"' : ''}>${icon(symbol)}<span>${label}</span></a>`).join('')}</div></div>`;
  const btn = root.querySelector('[data-bottom-group]'), box = btn.nextElementSibling;
  root.onclick = e => { if (e.target.closest('[data-bottom-group]')) { const o = btn.getAttribute('aria-expanded') === 'false'; btn.setAttribute('aria-expanded', String(o)); box.hidden = !o } else if (e.target.closest('a')) { btn.setAttribute('aria-expanded', 'false'); box.hidden = true } };
}
