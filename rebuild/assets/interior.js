(() => {
  const normalize = value => value.toLowerCase().normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
  const french = document.documentElement.lang.startsWith('fr');
  document.querySelectorAll('.interior [data-directory]').forEach(root => {
    const bar = root.querySelector('.ip-search');
    const search = bar.querySelector('input');
    const select = bar.querySelector('select');
    const clear = bar.querySelector('button');
    const count = root.querySelector('[role="status"]');
    const groups = root.querySelectorAll('[data-group]');
    const entries = [...root.querySelectorAll('[data-item]')].map(node => ({
      node, key: node.dataset.item, keywords: normalize(node.dataset.search || node.textContent)
    }));
    const apply = () => {
      const query = normalize(search.value);
      const words = query.split(' ');
      const code = select && [...select.options].some(o => o.value && o.value === query.toUpperCase());
      let visible = 0;
      entries.forEach(({node, key, keywords}) => {
        const matched = code ? key === query.toUpperCase() : words.every(w => keywords.includes(w));
        node.hidden = !matched || !!(select && select.value && key !== select.value);
        if (!node.hidden) visible++;
      });
      groups.forEach(group => { group.hidden = !group.querySelector('[data-item]:not([hidden])'); });
      clear.hidden = !(search.value || (select && select.value));
      count.hidden = clear.hidden;
      const number = french ? ' résultat' : ' result';
      count.textContent = visible ? visible + number + (visible === 1 ? '' : 's') : count.dataset.empty;
    };
    search.addEventListener('input', apply);
    if (select) select.addEventListener('change', apply);
    clear.addEventListener('click', () => {
      search.value = '';
      if (select) select.value = '';
      apply();
      search.focus();
    });
    bar.hidden = false;
    apply();
    window.addEventListener('pageshow', apply);
  });
})();
