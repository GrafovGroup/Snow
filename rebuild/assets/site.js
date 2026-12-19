(() => {
  'use strict';
  const $ = (selector, parent = document) => parent.querySelector(selector);
  const all = (selector, parent = document) => Array.from(parent.querySelectorAll(selector));
  const fr = document.documentElement.lang.startsWith('fr');
  const text = (en, french) => fr ? french : en;
  const params = new URLSearchParams(location.search);
  const nav = $('#navigation');
  const burger = $('.burger');
  const groups = all('.navgroup');
  const closeGroups = except => groups.forEach(d => { if (d !== except) d.open = false; });
  const menu = open => {
    if (!burger) return;
    nav.classList.toggle('show', open);
    burger.setAttribute('aria-expanded', String(open));
    if (!open) closeGroups();
  };
  burger?.addEventListener('click', () => {
    const open = !nav.classList.contains('show');
    menu(open);
    if (open) $('summary',nav).focus({preventScroll:true});
  });
  for (const details of groups) {
    details.addEventListener('toggle', () => { if (details.open) closeGroups(details); });
  }
  document.addEventListener('click', e => {
    if (!e.target.closest('.navgroup')) closeGroups();
    if (!e.target.closest('.sitehead')) menu(false);
  });
  document.addEventListener('focusin', e => {
    if (!e.target.closest('.sitehead')) menu(false);
    else closeGroups(e.target.closest('.navgroup'));
  });
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape') return;
    const group = $('.navgroup[open]');
    if (group) {
      group.open = false;
      $('summary',group).focus();
    } else if (nav?.classList.contains('show')) {
      menu(false);
      burger.focus();
    }
  });
  matchMedia('(max-width:1050px)').addEventListener('change', () => menu(false));

  const finder = $('.finder');
  if (finder) {
    const query = $('input', finder);
    const panel = $('#matches');
    const list = all('[data-find]',panel);
    const normal = s => s.normalize('NFD').toLowerCase().replace(/[^a-z0-9]/g,'');
    const entries = list.map(link => ({
      link, name: normal(link.textContent.split(',')[0]), slug: normal(link.dataset.find),
      full: normal(link.textContent)
    }));
    function results(){
      const q = normal(query.value);
      return entries.filter(r => [r.name,r.slug,r.full].some(key => key.includes(q)))
        .sort((a,b) => Number(b.name.startsWith(q))-Number(a.name.startsWith(q)));
    }
    function show(){
      const selected = results();
      for(const link of list) link.hidden = true;
      const notice = $('.nomatch',panel);
      for(const {link} of selected.slice(0,5)){
        link.hidden = false;
        panel.insertBefore(link,notice);
      }
      notice.hidden = selected.length > 0;
      const enquire = $('a',notice);
      const target = new URL(enquire.href);
      target.searchParams.set('city',query.value.trim());
      enquire.href = target.href;
      panel.hidden = false;
    }
    query.addEventListener('input',show);
    query.addEventListener('focus',show);
    finder.addEventListener('keydown', e => {
      if (e.key === 'Escape') {query.focus();panel.hidden=true;return;}
      if (!['ArrowDown','ArrowUp'].includes(e.key)) return;
      e.preventDefault();
      if (panel.hidden) show();
      const focusable = [query,...all('a',panel).filter(a=>!a.closest('[hidden]'))];
      const next = focusable.indexOf(document.activeElement) + (e.key === 'ArrowUp' ? -1 : 1);
      focusable[(next + focusable.length) % focusable.length].focus();
    });
    for (const event of ['click','focusin']) document.addEventListener(event, e => {
      if (!finder.contains(e.target)) panel.hidden = true;
    });
    $('.citybar').addEventListener('submit', e => {
      if (!query.value.trim()) return;
      e.preventDefault();
      const q = normal(query.value);
      const matches = results();
      const exact = matches.find(r=>[r.name,r.full,r.slug].includes(q));
      if (exact || matches.length === 1) location.assign((exact || matches[0]).link.href);
      else {query.focus();show();}
    });
  }

  for (const form of all('.request')) {
    const kind = form.dataset.kind;
    const field = key => form.elements.namedItem(key);
    const status = $('[role=status]', form);
    const send = $('button[type=submit]',form);
    if (kind === 'quote') {
      const type = params.get('property_type');
      const property = field('property_type');
      const selected = Array.from(property.options).find(opt => opt.value===type);
      if (selected) property.value = type;
      else if (type) {
        const key = type.toLowerCase();
        const i = /^(residential|résidentiel)/.test(key) ? 1 : /^commercial/.test(key) ? 3 : /^(municipal|contrat municipal)/.test(key) ? 6 : 0;
        property.selectedIndex = i;
      }
      field('city').value = (params.get('city') || '').slice(0,120);
      const product = (params.get('product') || params.get('subject') || '').trim().slice(0,250);
      if (product) {
        field('product').value = product;
        if (/rentals?|location |blower|snow plows|shovels|spreaders|melters|pushers|souffleuse|chasse-neige|pelles|épandeurs|fondeuses|pousse-neige/i.test(product)) field('scope').selectedIndex = 7;
        else if (/rock salt|brine|chloride|grit|deicer|ice melt|sel de|saumure|chlorure|sable de|fondant|déglaçant/i.test(product)) field('scope').selectedIndex = 8;
        else if (/roof|toiture/i.test(product)) field('scope').selectedIndex = 4;
        else if (/ice control|de-icing|contrôle de la glace|déglaçage/i.test(product)) field('scope').selectedIndex = 3;
        else if (/sidewalk|trottoir/i.test(product)) field('scope').selectedIndex = 5;
        $('.requested',form).hidden = false;
        $('.requested strong',form).textContent = product;
      }
      const locale = $('.locale');
      if (locale) {
        const next = new URL(locale.href);
        for (const key of ['city','property_type','subject','product']) {
          if (params.has(key)) next.searchParams.set(key,params.get(key));
        }
        locale.href = next.href;
      }
    }
    form.addEventListener('input', e => {
      e.target.removeAttribute('aria-invalid');
      if(e.target.setCustomValidity) e.target.setCustomValidity('');
    });
    form.addEventListener('submit', async event => {
      event.preventDefault();
      if (send.disabled) return;
      const data = new FormData(form);
      const report = message => {status.textContent = message;status.focus();};
      if (kind === 'quote') {
        const photos = field('images[]');
        const files = Array.from(photos.files);
        if (files.length>5 || files.some(f=>!['image/jpeg','image/png','image/webp'].includes(f.type) || f.size>5242880)){
          photos.setCustomValidity(text('Choose up to five JPEG, PNG or WebP photos, 5 MB each or less.','Joignez au plus cinq photos JPEG, PNG ou WebP de 5 Mo maximum chacune.'));
          photos.reportValidity();
          return;
        }
        data.set('image_count',String(files.length));
        const attrs = Object.fromEntries([...params].filter(([key])=>/^utm_(source|medium|campaign|content|term)$/.test(key)));
        data.set('attribution',JSON.stringify(attrs).slice(0,4096));
      }
      if (!['https://snow.ca','https://www.snow.ca'].includes(location.origin)) {
        report(text('Preview only. Your information was not sent.','Aperçu seulement. Vos renseignements n’ont pas été envoyés.'));
        return;
      }
      status.textContent = text('Sending…','Envoi en cours…');
      send.disabled = true;
      const controller = new AbortController();
      const timer = setTimeout(()=>controller.abort(),65000);
      try {
        const response = await fetch(form.action,{method:'POST',body:data,headers:{Accept:'application/json'},redirect:'error',signal:controller.signal});
        const result = await response.json();
        if (response.ok && result.ok === true) {
          form.reset();
          form.classList.add('done');
          report(kind==='notify' ? text('Thanks. You’re on the list.','Merci. Vous êtes sur la liste.') : text('Thank you. We received your request.','Merci. Nous avons reçu votre demande.'));
          return;
        }
        if(!result.message) throw new Error('No confirmation');
        status.textContent = result.message;
        const inputs = (result.fields || []).map(key=>field(key==='images'?'images[]':key)).filter(Boolean);
        inputs.forEach(el=>el.setAttribute('aria-invalid','true'));
        (inputs[0] || status).focus();
      } catch {
        report(text('We couldn’t confirm delivery. Please contact hello@snow.ca or call 1-888-471-7669.','Envoi non confirmé. Écrivez à hello@snow.ca ou appelez le 1-888-471-7669.'));
      } finally {
        clearTimeout(timer);
        if(!form.classList.contains('done')) send.disabled = false;
      }
    });
  }
})();
