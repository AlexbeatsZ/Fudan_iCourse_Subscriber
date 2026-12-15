// Applied synchronously in <head>: shares the classic page's `icourse_theme` preference.
(() => {
  const media = matchMedia('(prefers-color-scheme: dark)');
  const preference = () => {
    try { const value = localStorage.getItem('icourse_theme'); return value === 'light' || value === 'dark' ? value : 'system'; }
    catch { return 'system'; }
  };
  const apply = () => {
    const value = preference(), root = document.documentElement;
    root.dataset.theme = value === 'system' ? (media.matches ? 'dark' : 'light') : value;
    root.dataset.themePreference = value;
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', root.dataset.theme === 'dark' ? '#101417' : '#f6f9fe');
  };
  apply();
  media.addEventListener('change', apply);
  window.icourseTheme = {
    get: preference,
    set(value) { try { localStorage.setItem('icourse_theme', value); } catch {} apply(); },
  };
})();
