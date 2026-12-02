// Teilen-Button, Lazy Loading, Dokumenttitel pro Ansicht
(() => {
  const lazy = root => root.querySelectorAll?.('img:not([loading])').forEach(i => { i.loading = 'lazy'; i.decoding = 'async'; });
  new MutationObserver(m => m.forEach(r => r.addedNodes.forEach(n => { if (n.nodeType === 1) { if (n.tagName === 'IMG' && !n.loading) { n.loading = 'lazy'; n.decoding = 'async'; } lazy(n); } }))).observe(document.documentElement, { childList: true, subtree: true });
  const toast = t => { const e = document.getElementById('toast'); if (!e) return; e.textContent = t; e.classList.add('show'); setTimeout(() => e.classList.remove('show'), 2200); };
  document.addEventListener('click', async ev => {
    if (!ev.target.closest('#share-btn')) return;
    const data = { title: document.title, text: 'HBL Analysezentrum – ' + (document.getElementById('crumb')?.textContent || ''), url: location.href };
    try { if (navigator.share) { await navigator.share(data); return; } } catch (e) { if (e.name === 'AbortError') return; }
    try { await navigator.clipboard.writeText(location.href); toast('Link kopiert'); } catch { prompt('Link kopieren:', location.href); }
  });
  const setTitle = () => { const c = document.getElementById('crumb')?.textContent; if (c) document.title = c + ' · HBL Analysezentrum'; };
  addEventListener('hashchange', () => setTimeout(setTitle, 400)); addEventListener('load', () => setTimeout(setTitle, 900));
})();
