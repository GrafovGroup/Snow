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

  const mobileActions = $('.mobile-actions');
  if (mobileActions) {
    const update = () => {
      const typing = document.activeElement?.matches('input,select,textarea,[contenteditable=true]');
      mobileActions.hidden = typing || nav.classList.contains('show') ||
        (window.visualViewport && window.visualViewport.height < window.innerHeight * 0.72);
    };
    document.addEventListener('focusin', update);
    document.addEventListener('focusout', () => requestAnimationFrame(update));
    window.visualViewport?.addEventListener('resize', update);
    new MutationObserver(update).observe(nav, {attributes:true, attributeFilter:['class']});
    update();
  }

  const normal = s => s.normalize('NFD').toLowerCase().replace(/[^a-z0-9]/g,'');
  const postalCity = value => /^[A-Z]\d[A-Z](?:[ -]?\d[A-Z]\d)?$/i.test(value.trim())
    ? window.SnowWeather?.lookup(value.trim()) || '' : '';
  const campaign = [...params].filter(([key]) => /^utm_(source|medium|campaign|content|term)$/.test(key));
  const source = /^\/(?!\/)[a-z0-9/-]{0,240}$/i.test(params.get('source') || '') ? params.get('source') : '';
  const locale = $('.locale');
  const quotePage = $('#quote-form');
  const quoteSelector = 'a[href^="/quote?"],a[href^="/fr/soumission?"]';
  const previous = document.referrer ? new URL(document.referrer) : null;
  const translatedFrom = previous?.origin === location.origin && previous.pathname === locale?.pathname
    ? previous.pathname : '';
  // A missing local translation points at the national guide. Keep its city
  // available for the enquiry, without overriding the directory's other cities.
  if (!quotePage && (source || translatedFrom || campaign.length)) {
    for (const link of all(quoteSelector)) {
      const target = new URL(link.href);
      if (translatedFrom) target.searchParams.set('source',translatedFrom);
      if (source && params.get('city') && !target.searchParams.has('city')) {
        target.searchParams.set('city',params.get('city').slice(0,120));
        target.searchParams.set('source',source);
      }
      for (const [key,value] of campaign) target.searchParams.set(key,value.slice(0,250));
      link.href = target.pathname + target.search;
    }
    if (locale) {
      const target = new URL(locale.href);
      if (fr && source && params.get('city') && !source.startsWith('/fr/')) target.pathname = source;
      for (const [key,value] of campaign) target.searchParams.set(key,value.slice(0,250));
      locale.href = target.pathname + target.search;
    }
  }

  const finder = $('.finder');
  if (finder) {
    const query = $('input', finder);
    const panel = $('#matches');
    const list = all('[data-find]',panel);
    const feedback = $('.city-feedback',finder);
    const entries = list.map(link => {
      const name = normal(link.textContent.split(',')[0]);
      return {link, name, slug:normal(link.dataset.find), full:name+normal(link.dataset.province)};
    });
    function results(){
      const q = normal(query.value);
      const slug = postalCity(query.value);
      if (slug) return entries.filter(r => r.link.dataset.find === slug);
      return entries.filter(r => [r.name,r.slug,r.full].some(key => key.includes(q)))
        .sort((a,b) => Number(b.name.startsWith(q))-Number(a.name.startsWith(q)));
    }
    function show(){
      const selected = results().slice(0,5);
      for(const link of list) link.hidden = true;
      const notice = $('.nomatch',panel);
      for(const {link} of selected){
        link.hidden = false;
        panel.insertBefore(link,notice);
      }
      notice.hidden = selected.length > 0;
      const enquire = $('a',notice);
      const target = new URL(enquire.href);
      // A postal code or an unrecognized free-text query may contain an address.
      if (/^[\p{L} .’'-]+$/u.test(query.value.trim())) target.searchParams.set('city',query.value.trim());
      else target.searchParams.delete('city');
      enquire.href = target.pathname + target.search;
      feedback.textContent = selected.length
        ? text('Suggestions. Use the arrow keys to choose a city.', 'Suggestions. Utilisez les flèches pour sélectionner une ville.')
        : text('No match. Ask about coverage.', 'Aucun résultat. Vérifiez la disponibilité.');
      panel.hidden = false;
    }
    query.addEventListener('input',show);
    query.addEventListener('focus',show);
    finder.addEventListener('keydown', e => {
      if (e.key === 'Escape') {query.focus();panel.hidden=true;feedback.textContent='';return;}
      if (!['ArrowDown','ArrowUp'].includes(e.key)) return;
      e.preventDefault();
      if (panel.hidden) show();
      const focusable = [query,...all('a',panel).filter(a=>!a.closest('[hidden]'))];
      const next = focusable.indexOf(document.activeElement) + (e.key === 'ArrowUp' ? -1 : 1);
      focusable[(next + focusable.length) % focusable.length].focus();
    });
    for (const event of ['click','focusin']) document.addEventListener(event, e => {
      if (!finder.contains(e.target)) { panel.hidden = true; feedback.textContent = ''; }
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

  function prepareQuote(form, field, clear) {
    const category = field('category'), topic = field('topic'), scope = field('scope');
    const property = field('property_type'), city = field('city'), timing = field('timing');
    const start = field('start_date'), end = field('end_date'), delivery = field('delivery');
    const options = Array.from(scope.options);
    const original = key => (params.get(key) || '').trim().slice(0,250);
    const matchName = (option, name) => name && [option.value, option.dataset.alt || '']
      .some(label => normal(label) === normal(name));
    const setChoice = (select, value) => {
      if (value && Array.from(select.options).some(opt => opt.value === value)) select.value = value;
    };

    // Historic links used localized titles such as "Deicer in St. John's"
    // and "Location bobcat — Québec". New links use stable topic IDs.
    const product = original('product') || original('subject');
    const [title, legacyCity] = original('topic') ? [product] : product.split(/ in | — /i,2);
    const aliases = {
      'pousseursaneige':'snow-pushers', 'locationepandeurasel':'salt-spreader-rental',
      'locationdeepandeurasel':'salt-spreader-rental', 'plow':'snow-plows', 'salt':'rock-salt'
    };
    const key = normal(title);
    const legacyKey = aliases[key] || (key.startsWith('location') ? key.replace(/^location(?!de)/,'locationde') : key);
    const selected = options.find(o => o.dataset.topic && o.dataset.topic === original('topic'))
      || options.find(o => o.dataset.topic && (o.dataset.topic === legacyKey || matchName(o,legacyKey)));
    const broad = {equipment:'equipment', equipement:'equipment', equipmentsupplypricing:'equipment', supplies:'supplies',
      fournitures:'supplies', rentals:'rental', location:'rental'};
    setChoice(category, selected?.dataset.category || original('category') || broad[key]);
    const oldProperty = original('property_type');
    const propertyChoice = Array.from(property.options).find(o => matchName(o, oldProperty)
      || (oldProperty && o.dataset.key === oldProperty.toLowerCase()));
    const presetCity = (original('city') || legacyCity || '').slice(0,120);
    city.value = presetCity;
    field('source').value = source || location.pathname;
    field('model').value = original('model');
    field('selection').value = original('selection');
    const custom = product && (!selected || selected.dataset.topic === 'other') && !broad[key];
    if (custom && !field('selection').value) field('selection').value = product;
    setChoice(timing, original('timing'));
    setChoice(field('frequency'), original('frequency'));
    setChoice(delivery, original('delivery'));
    const defaults = {residential:'residential-snow-removal', condo:'residential-snow-removal',
      commercial:'commercial-snow-removal', portfolio:'commercial-snow-removal',
      institutional:'snow-removal', municipal:'snow-removal'};
    function filterScope(preferred) {
      const choices = options.filter(o => !o.dataset.category || o.dataset.category === category.value);
      scope.replaceChildren(...choices);
      scope.value = choices.includes(preferred) ? preferred.value : '';
    }
    filterScope(selected || options.find(o => o.dataset.topic === (custom ? 'other' : defaults[propertyChoice?.dataset.key])));
    function defaultProperty() {
      const key = scope.selectedOptions[0]?.dataset.property;
      const existing = property.selectedOptions[0]?.dataset.key;
      if (key && defaults[existing] !== topic.value) {
        property.value = Array.from(property.options).find(o => o.dataset.key === key).value;
      }
    }
    if (propertyChoice) property.value = propertyChoice.value;
    function syncLocale() {
      if (!locale) return;
      const next = new URL(locale.href);
      const choice = scope.selectedOptions[0];
      const translated = {
        source: field('source').value, topic: topic.value, product: choice?.dataset.alt || '',
        property_type: category.value === 'service' ? property.selectedOptions[0]?.dataset.alt : '',
        category:category.value, timing:timing.value, frequency:field('frequency').disabled ? '' : field('frequency').value,
        delivery:delivery.disabled ? '' : delivery.value,
      };
      // Only carry pre-existing public link choices. Do not put typed personal
      // details, property addresses, postal codes or free-text notes into URLs.
      for (const key of ['model','selection']) {
        if (field(key).value === original(key)) translated[key] = original(key);
        else next.searchParams.delete(key);
      }
      if (custom && field('selection').value === product) translated.product = product;
      const supported = Object.values(window.SnowWeather?.cities || {})
        .some(r => [r.name,r.fr].some(name => typeof name === 'string' && normal(name) === normal(city.value)));
      translated.city = (supported || city.value === presetCity) ? city.value : '';
      for (const [key,value] of Object.entries(translated)) {
        if (value) next.searchParams.set(key,value);
        else next.searchParams.delete(key);
      }
      for (const [key,value] of campaign) next.searchParams.set(key,value.slice(0,250));
      locale.href = next.pathname + next.search;
    }
    function refresh(event) {
      const changed = event?.target;
      if (changed === category) filterScope();
      if (changed === category || changed === scope) {
        field('selection').value = '';
        field('model').value = '';
        clear(scope);
      }
      if (changed === property && scope.selectedOptions[0]?.dataset.property) {
        const mapped = defaults[property.selectedOptions[0]?.dataset.key];
        if (mapped) filterScope(options.find(o => o.dataset.topic === mapped));
      }
      const current = scope.selectedOptions[0];
      topic.value = current?.dataset.topic || '';
      if (changed === scope || (!changed && !propertyChoice)) defaultProperty();
      const date = timing.value === 'date';
      start.required = date;
      start.parentElement.firstChild.textContent = date ? text('Start date', 'Date de début')
        : text('Start date (optional)', 'Date de début (facultatif)');
      end.min = start.value;
      if (changed === start) clear(end);
      field('unit').required = category.value === 'supplies' && !!field('quantity').value;
      field('unit').parentElement.firstChild.textContent = field('unit').required
        ? text('Unit','Unité') : text('Unit (optional)','Unité (facultatif)');
      const condition = {
        date: date || category.value === 'rental',
        address: category.value === 'service' || delivery.value === 'delivery',
        selection: !!field('selection').value || topic.value === 'other',
      };
      for (const label of all('label[data-for]',form)) {
        const rule = label.dataset.for;
        label.hidden = !(condition[rule] ?? rule.split(' ').includes(category.value));
        const input = $('input,select,textarea',label);
        input.disabled = label.hidden;
        if (input.disabled) clear(input);
      }
      field('product').value = topic.value === 'other' ? field('selection').value.trim()
        : (current && current === selected && product && !legacyCity ? product : scope.value);
      syncLocale();
    }
    refresh();
    for (const select of [category,scope,property,timing,delivery,field('frequency'),start]) {
      select.addEventListener('change',refresh);
    }
    field('quantity').addEventListener('input',refresh);
    for (const control of [city,field('model'),field('selection')]) control.addEventListener('input',syncLocale);
    field('selection').addEventListener('input', () => {
      if (topic.value === 'other') field('product').value = field('selection').value.trim();
    });
    field('postal').addEventListener('input', event => {
      if (city.value.trim()) return;
      const slug = postalCity(event.target.value);
      const record = window.SnowWeather?.cities?.[slug];
      if (record) {city.value = (fr && record.fr) || record.name;clear(city);syncLocale();}
    });
    window.addEventListener('pageshow', event => { if (event.persisted) refresh(); });
  }

  for (const form of all('.request[data-kind=quote],.request[data-kind=contact],.request[data-kind=notify]')) {
    const kind = form.dataset.kind;
    const field = key => form.elements.namedItem(key);
    const status = $('[role=status]', form);
    const send = $('button[type=submit]',form);
    const track = state => form.dispatchEvent(new CustomEvent('snow:lead', {bubbles:true,detail:{
      state,kind,topic:field('topic')?.value || '',category:field('category')?.value || ''
    }}));
    form.addEventListener('input', () => track('start'), {once:true});
    const controls = all('input:not([type=hidden]):not([name=_gotcha]),select,textarea', form);
    const report = (message, target = status) => {
      status.textContent = message;
      target.focus();
    };
    const failed = message => {
      const contactLink = scheme => {
        const source = $('.sitefoot a[href^="' + scheme + ':"]');
        const link = source.cloneNode(false);
        link.textContent = source.textContent;
        return link;
      };
      status.replaceChildren(message, text(' Call ', ' Appelez au '), contactLink('tel'),
        text(' or email ', ' ou écrivez à '), contactLink('mailto'), '.');
      status.focus();
    };
    const validate = input => {
      const value = input.value.trim();
      if (input.validity.badInput) return text('Check this entry.', 'Vérifiez ce champ.');
      if (!value && input.required) return text('This field is required.', 'Ce champ est obligatoire.');
      if (!value) return '';
      if (input.type === 'email' && (!input.validity.valid || !/@[^@]+\.[^@]+$/.test(value)))
        return text('Enter a valid email address.', 'Entrez une adresse courriel valide.');
      if (input.name === 'postal' && !/^[ABCEGHJKLMNPRSTVXY]\d[ABCEGHJKLMNPRSTVWXYZ] ?\d[ABCEGHJKLMNPRSTVWXYZ]\d$/i.test(value))
        return text('Enter a Canadian postal code, such as M5V 2T6.', 'Entrez un code postal canadien, par exemple H2X 1Y4.');
      if (input.type === 'tel') {
        const number = value.replace(/\s*(?:ext\.?|x|poste)\s*\d{1,8}$/i,'').replace(/[\s().-]/g,'');
        if (!/^\+?\d{7,15}$/.test(number))
          return text('Enter a valid phone number.', 'Entrez un numéro de téléphone valide.');
      }
      if (input.name === 'end_date' && input.min && value < input.min)
        return text('Choose an end date on or after the start date.', 'La date de fin doit suivre la date de début ou être la même.');
      if (input.name === 'quantity' && !input.validity.valid)
        return text('Enter a quantity greater than zero.', 'Entrez une quantité supérieure à zéro.');
      if (input.type === 'file') {
        const files = Array.from(input.files);
        if (files.length > 5 || files.some(f => !['image/jpeg','image/png','image/webp'].includes(f.type) || f.size > 5242880 || !f.size))
          return text('Choose up to five JPEG, PNG or WebP photos, 5 MB each or less.', 'Joignez au plus cinq photos JPEG, PNG ou WebP de 5 Mo maximum chacune.');
      }
      return input.validity.valid ? '' : text('Check this entry.', 'Vérifiez ce champ.');
    };
    const clear = input => {
      input.removeAttribute('aria-invalid');
      input.removeAttribute('aria-describedby');
      $('.field-error',input.parentElement)?.remove();
    };
    const invalid = (input,message) => {
      const disclosure = input.closest('details');
      if (disclosure) disclosure.open = true;
      const hint = document.createElement('span');
      hint.className = 'field-error';
      hint.id = kind+'-error-'+controls.indexOf(input);
      hint.textContent = message;
      input.parentElement.append(hint);
      input.setAttribute('aria-describedby',hint.id);
      input.setAttribute('aria-invalid','true');
    };
    const review = () => {
      const first = $('[aria-invalid=true]', form);
      if (!first) return false;
      report(text('Check the highlighted fields and try again.', 'Vérifiez les champs indiqués et réessayez.'), first);
      return true;
    };
    if (kind === 'quote') prepareQuote(form,field,clear);
    form.addEventListener('input', event => {
      if (!controls.includes(event.target)) return;
      clear(event.target);
      if (!send.disabled && !$('[aria-invalid=true]', form)) status.textContent = '';
    });
    form.addEventListener('submit', async event => {
      event.preventDefault();
      if (send.disabled || form.classList.contains('done')) return;
      for (const input of controls) {
        clear(input);
        if (input.disabled) continue;
        const message = validate(input);
        if (message) invalid(input,message);
      }
      if (review()) return;
      if (!['https://snow.ca','https://www.snow.ca'].includes(location.origin)) {
        report(text('Preview only. Your information was not sent.', 'Aperçu seulement. Vos renseignements n’ont pas été envoyés.'));
        return;
      }
      if (field('_gotcha').value) {
        failed(text('Unable to send.', 'Envoi impossible.'));
        return;
      }
      const data = new FormData(form);
      for (const input of controls) {
        if (input.disabled) continue;
        if (input.type !== 'file') data.set(input.name,input.value.trim());
        else if (!input.files.length) data.delete(input.name);
      }
      if (kind === 'quote') {
        const attrs = Object.fromEntries(campaign);
        if (Object.keys(attrs).length) data.set('attribution',JSON.stringify(attrs).slice(0,4096));
      }
      status.textContent = text('Sending…','Envoi en cours…');
      send.disabled = true;
      form.setAttribute('aria-busy','true');
      const controller = new AbortController();
      const timer = setTimeout(()=>controller.abort(),65000);
      try {
        const response = await fetch(form.action,{
          method:'POST', body:data, headers:{Accept:'application/json'},
          credentials:'omit', redirect:'error', signal:controller.signal
        });
        if (response.status === 429) {
          failed(text('Too many requests. Please wait a few minutes and try again.', 'Trop de demandes. Patientez quelques minutes et réessayez.'));
          return;
        }
        if (response.status === 413) {
          failed(text('Please reduce the size of your submission and try again.', 'Réduisez la taille de votre envoi et réessayez.'));
          return;
        }
        const result = await response.json();
        if (response.ok && !result.error && !result.errors?.length && (result.ok === true || (result.ok !== false && result.next))) {
          const thanks = {
            quote: text('Thank you. We received your quote request.', 'Merci. Nous avons reçu votre demande de soumission.'),
            contact: text('Thank you. We received your message.', 'Merci. Nous avons reçu votre message.'),
            notify: text('Thank you. We received your signup request.', 'Merci. Nous avons reçu votre demande d’inscription.')
          };
          track('success');
          form.reset();
          form.classList.add('done');
          report(thanks[kind]);
          return;
        }
        for (const error of result.errors || []) {
          const input = field(error.field);
          if (!controls.includes(input) || input.disabled || input.hasAttribute('aria-invalid')) continue;
          invalid(input,input.type === 'email'
            ? text('Check your email address.', 'Vérifiez votre adresse courriel.')
            : text('Check this entry.', 'Vérifiez ce champ.'));
        }
        if (review()) track('error');
        else failed(text('Your message wasn’t accepted. Please try again.', 'Envoi refusé. Réessayez.'));
      } catch {
        failed(text('We couldn’t confirm delivery.', 'Envoi non confirmé.'));
      } finally {
        clearTimeout(timer);
        form.removeAttribute('aria-busy');
        if (!form.classList.contains('done')) {
          send.disabled = false;
          track('error');
        }
      }
    });
    // Keep native validation available until the localized submit listener is installed.
    form.noValidate = true;
  }
})();
