// Official observations, forecasts and warning titles from ECCC GeoMet.
// The Canadian postal prefix lookup runs locally, before any network request.
(() => {
  'use strict';
  const data = window.SnowWeatherData;
  if (!data) return;
  const {cities, prefixes} = data;
  const owns = (o, key) => Object.prototype.hasOwnProperty.call(o, key);
  const lookup = value => {
    const code = String(value || '').toUpperCase().replace(/[ -]/g, '');
    if (!/^[ABCEGHJKLMNPRSTVXY]\d[ABCEGHJKLMNPRSTVWXYZ](?:\d[ABCEGHJKLMNPRSTVWXYZ]\d)?$/.test(code)) return '';
    return prefixes[code.slice(0, 3)] || '';
  };
  window.SnowWeather = {lookup, cities};
  const fr = document.documentElement.lang.startsWith('fr');
  const lang = fr ? 'fr' : 'en';
  const t = (en, french) => fr ? french : en;
  const loc = value => value?.[lang] ?? '';
  const num = n => Number.isFinite(n) ? n.toLocaleString(lang+'-CA', {maximumFractionDigits:1}) : '';
  const temp = n => Number.isFinite(n) ? num(n)+'°' : '—';
  const person = slug => fr ? cities[slug].fr : cities[slug].name;
  const cityURL = c => t('https://weather.gc.ca/en/location/', 'https://meteo.gc.ca/fr/location/')+'index.html?coords='+c.lat+','+c.lon;
  const labelFor = c => loc(c.station);
  const recent = (iso, hours) => {
    const delta = Date.now()-Date.parse(iso);
    return delta > -300000 && delta < hours*3600000;
  };
  const list = v => Array.isArray(v) ? v : [];
  function elem(tag, cls, text) {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text !== undefined) el.textContent = text;
    return el;
  }
  function link(url, title) {
    const el = elem('a', '', title);
    el.href = url;
    return el;
  }
  function stamp(iso, city, short=false) {
    if (!Number.isFinite(Date.parse(iso))) return '';
    const options = {timeZone:city.tz, hour:'numeric', minute:'2-digit'};
    if (!short) Object.assign(options, {month:'short', day:'numeric', timeZoneName:'short'});
    return new Date(iso).toLocaleString(lang+'-CA',options);
  }
  async function get(url, format, limit) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), limit);
    try {
      const r = await fetch(url, {signal:controller.signal, credentials:'omit',referrerPolicy:'no-referrer'});
      if (!r.ok) throw new Error('Unavailable');
      return await r[format]();
    } finally { clearTimeout(timeout); }
  }
  async function weather(slug) {
    const id = cities[slug].station.id;
    const idPath = 'https://api.weather.gc.ca/collections/citypageweather-realtime/items/'+id+'?f=json';
    const sources = ['/weather.php?city='+encodeURIComponent(slug), idPath];
    for (const src of sources) {
      try {
        const item = (await get(src, 'json', src === idPath ? 7000 : 7500)).properties;
        if (item?.identifier === id && recent(item.lastUpdated,3)) return item;
      } catch (_) { /* A static preview or a busy cache can use GeoMet directly. */ }
    }
    throw new Error('No recent report');
  }
  function details(c, p) {
    const wrap = elem('div','wx-now');
    const current = p.currentConditions;
    const fresh = current && recent(loc(current.timestamp),3);
    const area = elem('div','wx-label');
    area.append(elem('span','wx-eyebrow',c.station.nearby ?
      t('Nearby forecast area','Secteur de prévision voisin') : t('Forecast area','Secteur de prévision')),
      elem('strong','',labelFor(c)));
    wrap.append(area);
    if (fresh) {
      const n = loc(current.temperature?.value);
      const value = elem('div','wx-reading');
      value.append(elem('strong','',Number.isFinite(n) ? temp(n)+'C' : '—'),elem('span','',loc(current.condition)));
      const note = elem('div','wx-label');
      note.append(elem('span','wx-eyebrow',t('Observed','Observation')),
        elem('strong','',stamp(loc(current.timestamp),c)),elem('span','',loc(current.station?.value)));
      wrap.append(value,note);
      const wind = loc(current.wind?.speed?.value);
      if (Number.isFinite(wind)) {
        const metric = elem('div','wx-label wx-wind');
        metric.append(elem('span','wx-eyebrow',t('Wind','Vent')),elem('strong','',loc(current.wind.direction?.value)+' '+num(wind)+' km/h'));
        wrap.append(metric);
      }
    } else wrap.append(elem('p','',t('No recent observation from this station.', 'Aucune observation récente pour cette station.')));
    return wrap;
  }
  function outlook(c, p, topic, compact) {
    const accumulation = topic === 'snowfall-accumulation';
    const box = elem('div','wx-outlook');
    const forecast = p.forecastGroup;
    const periods = list(forecast?.forecasts);
    if (!recent(loc(forecast?.timestamp),16) || !periods.length) {
      box.append(elem('p','wx-small',t('Forecast unavailable. See the official forecast below.', 'Prévisions indisponibles. Consultez le site officiel ci-dessous.')));
      return box;
    }
    const row = elem('div','wx-periods');
    const issue = stamp(loc(forecast.timestamp),c);
    box.append(elem('p','wx-small',t('Forecast issued ','Prévisions publiées le ')+issue));
    if (accumulation) box.append(elem('p','wx-tip',t(
      'Amounts are forecast for individual periods. A missing amount does not mean zero snow. These are not measured totals.',
      'Quantités prévues par période. Une quantité non précisée ne signifie pas zéro neige. Il ne s’agit pas de mesures au sol.')));
    for (const f of periods.slice(0,accumulation ? 6 : 3)) {
      const card = elem('div','wx-period');
      const amount = f.precipitation?.accumulation;
      const hasSnow = amount?.name?.en === 'snow' && amount?.amount?.units?.en === 'cm' && Number.isFinite(loc(amount.amount.value));
      const cel = loc(f.temperatures?.temperature?.[0]?.value);
      const line = elem('div','wx-line');
      line.append(elem('strong','',loc(f.period?.textForecastName) || loc(f.period?.value)),
        elem('strong','wx-amount',accumulation ? (hasSnow ? num(loc(amount.amount.value))+' cm' : '—') : temp(cel)));
      const brief = loc(f.abbreviatedForecast?.textSummary);
      card.append(line,elem('p','',compact ? brief || loc(f.textSummary) : loc(f.textSummary) || brief));
      if (hasSnow && !accumulation) card.append(elem('span','wx-tag',t('Snow ','Neige ')+num(loc(amount.amount.value))+' cm'));
      row.append(card);
    }
    box.append(row);
    return box;
  }
  function timeline(c, p) {
    const g = p.hourlyForecastGroup;
    const rows = list(g?.hourlyForecasts).filter(h => Date.parse(h.timestamp)>Date.now()).slice(0,12);
    const box = elem('div','wx-hours');
    if (!recent(loc(g?.timestamp),16) || !rows.length) {
      box.append(elem('p','wx-small',t('Hourly forecast unavailable.', 'Prévisions horaires indisponibles.')));
      return box;
    }
    box.append(elem('p','wx-small',t('Hourly outlook issued ','Prévisions horaires publiées le ')+stamp(loc(g.timestamp),c)));
    const scroller = elem('div','wx-scroll');
    const table = elem('table');
    const header = table.createTHead().insertRow();
    for (const name of [t('Local time','Heure locale'),t('Conditions','Conditions'), '°C', t('Precipitation chance','Probabilité de précipitations'),t('Wind','Vent')]) {
      const cell = elem('th','',name);
      cell.scope = 'col';
      header.append(cell);
    }
    const body = table.createTBody();
    for (const h of rows) {
      const row = body.insertRow();
      const pop = loc(h.lop?.value), wind = loc(h.wind?.speed?.value);
      for (const value of [stamp(h.timestamp,c,true),loc(h.condition),temp(loc(h.temperature?.value)),
        Number.isFinite(pop) ? pop+'%' : '—',Number.isFinite(wind) ? num(wind)+' km/h' : '—']) row.insertCell().textContent = value;
    }
    scroller.append(table);
    box.append(scroller);
    return box;
  }
  function activeWarnings(p) {
    return list(p.warnings).filter(w => loc(w.description) && Date.parse(loc(w.eventIssue)) <= Date.now() &&
      Date.parse(loc(w.expiryTime)) > Date.now());
  }
  function alertUrl(w, c) {
    try {
      const url = new URL(loc(w.url));
      if (['https://weather.gc.ca','https://meteo.gc.ca'].includes(url.origin)) return url.href;
    } catch (_) {}
    return cityURL(c);
  }
  function bulletins(c, warnings, topic, p) {
    const el = elem('div','wx-bulletins');
    for (const w of warnings) {
      const card = elem('div','wx-alarm');
      card.append(elem('strong','',loc(w.description)),elem('p','',
        t('Issued ','Publiée le ')+stamp(loc(w.eventIssue),c)+t(' · Expires ',' · Expire le ')+stamp(loc(w.expiryTime),c)),
        link(alertUrl(w,c),t('Read the full official alert','Lire l’alerte officielle intégrale')));
      el.append(card);
    }
    if (topic === 'snow-alerts' || topic === 'storm-tracker' || warnings.length) {
      const note = t('Check the official forecast for current alerts in your exact area.',
        'Vérifiez les alertes officielles pour votre secteur précis.');
      const empty = Array.isArray(p.warnings) ? t('No active alerts shown in this report. ', 'Aucune alerte active dans ce bulletin. ') :
        t('Alerts unavailable. ', 'Alertes indisponibles. ');
      el.append(elem('p','wx-tip',(warnings.length ? '' : empty)+note));
    }
    return el;
  }

  // Separate current WMS snapshots, each tied to an explicit ECCC UTC time.
  const wms = 'https://geo.weather.gc.ca/geomet?SERVICE=WMS&VERSION=1.3.0&';
  const layer = 'Radar_1km_SfcPrecipType';
  async function radar(c, slug) {
    const name = person(slug);
    const card = elem('div','wx-radar');
    const status = elem('p','wx-small',t('Loading radar…','Chargement du radar…'));
    card.append(status);
    const fail = () => {
      status.textContent = t('Radar unavailable. Open Canada radar below for the latest map.',
        'Radar indisponible. Ouvrez la carte radar du Canada ci-dessous.');
      card.replaceChildren(status);
    };
    try {
      const xml = await get(wms+'REQUEST=GetCapabilities&LAYER='+layer,'text',6500);
      const doc = new DOMParser().parseFromString(xml,'application/xml');
      const latest = doc.querySelector('Dimension[name="time"]')?.getAttribute('default');
      if (!recent(latest,0.5)) throw new Error('stale radar');
      const controls = elem('div','wx-times');
      const frame = elem('div','wx-map');
      const halfLon = 1.65 / Math.cos(c.lat*Math.PI/180);
      const bbox = [c.lat-1,c.lon-halfLon,c.lat+1,c.lon+halfLon].map(n => n.toFixed(4)).join(',');
      const center = elem('span','wx-pin',name);
      const svg = document.createElementNS('http://www.w3.org/2000/svg','svg');
      svg.setAttribute('viewBox','0 0 990 600');
      svg.setAttribute('aria-hidden','true');
      const base = document.createElementNS(svg.namespaceURI,'use');
      base.setAttribute('href','/assets/weather-map.svg#'+slug);
      svg.append(base);
      const legend = elem('div','wx-key');
      for (const [tone,label] of [['snow',t('Snow','Neige')],['mixed',t('Mixed','Mixte')],['rain',t('Rain','Pluie')],['hail',t('Hail / rain','Grêle / pluie')],['ice',t('Freezing rain','Pluie verglaçante')]]) {
        legend.append(elem('span','wx-'+tone,label));
      }
      legend.append(link(wms+'REQUEST=GetLegendGraphic&SLD_VERSION=1.1.0&LAYER='+layer+
        '&FORMAT=image/png&STYLE=SfcPrecipType_Dis'+(fr?'_Fr':''), t('Full legend','Légende complète')));
      const snap = mins => {
        const iso = new Date(Date.parse(latest)-mins*60000).toISOString().replace('.000Z','Z');
        const img = new Image();
        img.alt = t('Precipitation radar near ', 'Radar des précipitations près de ')+name+' · '+stamp(iso,c);
        img.referrerPolicy='no-referrer';
        img.onerror = () => { if (frame.contains(img)) fail(); };
        frame.replaceChildren(svg,img,center);
        img.src = wms+'REQUEST=GetMap&LAYERS='+layer+'&STYLES=&CRS=EPSG:4326&WIDTH=990&HEIGHT=600&FORMAT=image/png&TRANSPARENT=TRUE&BBOX='+bbox+'&TIME='+iso;
        status.textContent = t('Precipitation type · ', 'Type de précipitation · ')+stamp(iso,c);
        for (const b of controls.children) b.setAttribute('aria-pressed',String(+b.dataset.delay===mins));
      };
      for (const n of [60,30,0]) {
        const b = elem('button','',n ? '−'+n+' min' : t('Latest','Plus récent'));
        b.type='button'; b.dataset.delay=n;
        b.addEventListener('click',()=>snap(n));
        controls.append(b);
      }
      card.append(controls,frame,legend,elem('p','wx-small',t(
        'North up · about 365 km across. Blank areas can indicate no coverage. Use the official map to confirm.',
        'Nord en haut · largeur d’environ 365 km. Les zones vides peuvent signaler une absence de couverture. Consultez la carte officielle.')));
      snap(0);
    } catch (_) {fail();}
    return card;
  }

  function mount(root) {
    const $ = query => root.querySelector(query);
    const compact = root.classList.contains('wx-compact');
    const panel = $('[data-wx-body]'), status = $('[data-wx-status]');
    const selector = $('[data-wx-city]'), postal = $('[data-wx-postal]'), refresh = $('[data-wx-refresh]');
    const notify = $('[data-wx-notify]'), note = $('[data-wx-note]');
    const query = new URLSearchParams(location.search).get('city');
    const choice = owns(cities,query) ? query : Object.keys(cities).find(id =>
      query && [cities[id].name,cities[id].fr].includes(query));
    let slug = selector && choice ? choice : root.dataset.wx;
    let topic = root.dataset.topic, enabled = false, last = null, busy = false, lastCheck = 0, generation = 0;
    const announced = new Set();
    const allow = notify && window.isSecureContext && typeof window.Notification === 'function';
    function toggle(on) {
      enabled = on;
      notify.setAttribute('aria-pressed',String(on));
      notify.textContent = on ? t('Stop browser notices','Arrêter les avis') : t('Notify me in this tab','Activer les avis dans cet onglet');
      note.textContent = on ? t('Watching for new ECCC alerts for ', 'Surveillance des nouvelles alertes d’ECCC pour ')+labelFor(cities[slug])+'.' : '';
    }
    if (allow) {
      notify.hidden=false;
      notify.addEventListener('click',async () => {
        if (enabled) return toggle(false);
        const selected = slug;
        try {
          if (await Notification.requestPermission() !== 'granted') throw new Error();
          if (slug === selected) toggle(true);
        } catch (_) {
          note.textContent = t('Browser notices unavailable. Try WeatherCAN.', 'Avis indisponibles. Essayez MétéoCAN.');
        }
      });
    }
    const announce = (warnings,c) => {
      for (const w of warnings) {
        const key = loc(w.eventIssue)+'|'+loc(w.description)+'|'+loc(w.url);
        const isNew = !announced.has(key);
        announced.add(key);
        if (enabled && isNew) {
          try {
            const notice = new Notification(loc(w.description), {body:'ECCC · '+labelFor(c),tag:key,lang:lang+'-CA'});
            notice.onclick = () => { window.focus(); window.location.assign(alertUrl(w,c)); };
          } catch (_) {
            toggle(false);
            note.textContent=t('Use WeatherCAN for mobile notifications.', 'Utilisez MétéoCAN pour les avis mobiles.');
          }
        }
      }
    };
    function display(p) {
      const c = cities[slug], warnings = activeWarnings(p);
      panel.replaceChildren(details(c,p),bulletins(c,warnings,topic,p));
      if (topic === 'snow-radar') {
        const mountPoint = elem('div','wx-radar-holder',t('Loading radar…','Chargement du radar…'));
        panel.append(mountPoint);
        radar(c,slug).then(el=>mountPoint.replaceChildren(el));
      } else if (topic === 'storm-tracker') panel.append(timeline(c,p));
      else if (topic !== 'snow-alerts') panel.append(outlook(c,p,topic,compact));
      status.textContent = t('ECCC report · ','Bulletin ECCC · ')+stamp(p.lastUpdated,c);
      announce(warnings,c);
    }
    async function update() {
      if (busy) return;
      const token = ++generation;
      busy=true;
      refresh.disabled=true;
      lastCheck = Date.now();
      status.textContent = t('Checking the latest report…','Vérification du dernier bulletin…');
      try {
        const next = await weather(slug);
        if (token !== generation) return;
        display(next);
        last=next;
      } catch (_) {
        if (token !== generation) return;
        last=null;
        panel.replaceChildren();
        status.textContent = t('Current report unavailable. Check the official links below.',
          'Bulletin indisponible. Consultez les liens officiels ci-dessous.');
        if (topic === 'snow-radar') {
          const placeholder = elem('div');
          panel.append(placeholder);
          radar(cities[slug],slug).then(el=>placeholder.replaceChildren(el));
        }
      } finally {
        if (token === generation) {busy=false;refresh.disabled=false;}
      }
    }
    function locationUI() {
      const c = cities[slug];
      if (selector) selector.value = slug;
      $('[data-wx-name]').textContent = person(slug);
      $('[data-wx-official]').href = cityURL(c);
      const expand = $('[data-wx-expand]');
      if (expand) expand.href = expand.pathname+'?city='+slug;
      root.dataset.wx = slug;
    }
    function choose(value) {
      if (!owns(cities,value) || value === slug) return;
      if (enabled) toggle(false);
      slug=value; generation++; busy=false; last=null;
      panel.replaceChildren();
      locationUI();
      update();
    }
    locationUI();
    if (selector) {
      $('.wx-pick').hidden=false;
      const hint = $('[data-wx-hint]');
      selector.addEventListener('change',()=>{postal.value='';hint.textContent='';choose(selector.value);});
      const find = () => {
        const result=lookup(postal.value);
        if (!result) {
          hint.textContent = t('No match. Choose a city from the list.', 'Aucun résultat. Sélectionnez une ville.');
          return;
        }
        hint.textContent=t('Approximate match · ', 'Résultat approximatif · ')+person(result);
        choose(result);
      };
      $('[data-wx-find]').addEventListener('click',find);
      postal.addEventListener('keydown',e=>{ if (e.key==='Enter') {e.preventDefault();find();} });
    }
    const tabs = root.querySelectorAll('[data-wx-tab]');
    if (tabs.length) $('.wx-tabs').hidden=false;
    for (const tab of tabs) tab.addEventListener('click',()=>{
      topic=tab.dataset.wxTab;
      for (const other of tabs) other.setAttribute('aria-pressed',String(other===tab));
      if (last && Date.now()-lastCheck < 300000) display(last);
      else update();
    });
    refresh.hidden=false;
    refresh.addEventListener('click',update);
    let started = false;
    const start = () => { if (!started) {started=true; if (!lastCheck) update();} };
    if ('IntersectionObserver' in window) {
      const io = new IntersectionObserver(entries=>{
        if (entries.some(e=>e.isIntersecting)) {io.disconnect();start();}
      },{rootMargin:'180px'});
      io.observe(root);
    } else start();
    const tick = () => {
      if (started && (enabled || !document.hidden) && Date.now()-lastCheck>=299000) update();
    };
    window.setInterval(tick,300000);
    document.addEventListener('visibilitychange',tick);
    window.addEventListener('pageshow',tick);
  }
  for (const root of document.querySelectorAll('[data-wx]')) mount(root);
})();
