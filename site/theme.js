(() => {
  const root = document.documentElement;
  const preferenceKey = 'hbl-color-theme';
  try {
    if (localStorage.getItem(preferenceKey) === 'dark') root.dataset.theme = 'dark';
  } catch {}

  document.addEventListener('DOMContentLoaded', () => {
    const toggle = document.getElementById('theme-toggle');
    const updateToggle = () => {
      const dark = root.dataset.theme === 'dark';
      toggle.setAttribute('aria-pressed', String(dark));
      document.querySelector('meta[name="theme-color"]').content = dark ? '#111111' : '#191919';
    };
    updateToggle();
    toggle.addEventListener('click', () => {
      const dark = root.dataset.theme !== 'dark';
      if (dark) root.dataset.theme = 'dark';
      else delete root.dataset.theme;
      try { localStorage.setItem(preferenceKey, dark ? 'dark' : 'light'); } catch {}
      updateToggle();
    });
  });
})();
