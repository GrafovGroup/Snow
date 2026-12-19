(() => {
  'use strict';
  const fr = document.documentElement.lang === 'fr-CA';
  const t = (en, french) => fr ? french : en;
  const locale = fr ? 'fr-CA' : 'en-CA';
  const dollars = new Intl.NumberFormat(locale, {style:'currency',currency:'CAD'});
  const money = n => dollars.format(n);
  const metric = (event, path = location.pathname, topic = '') => {
    if (location.hostname !== 'snow.ca' || navigator.globalPrivacyControl || navigator.doNotTrack === '1') return;
    // Only a canonical path and known labels. No raw query strings or field values.
    if (!/^\/[a-z0-9/-]*$/.test(path)) return;
    fetch('/metrics.php', {method:'POST',keepalive:true,credentials:'omit',referrerPolicy:'no-referrer',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({event,path,topic,lang:fr?'fr':'en',device:matchMedia('(max-width: 767px)').matches?'mobile':'wide'})
    }).catch(() => {});
  };
  const external = document.referrer && new URL(document.referrer).hostname;
  metric(/(^|\.)(google\.[a-z.]+|bing\.com|duckduckgo\.com|search\.yahoo\.com)$/.test(external) ? 'search' : 'view');
  const from = new URLSearchParams(location.search).get('source');
  document.addEventListener('click', e => {
    if (e.target.closest('a[href^="tel:"]')) metric('phone');
    if (e.target.closest('a[href^="mailto:"]')) metric('mail');
  });
  document.addEventListener('snow:lead', e => {
    const {state,kind,topic} = e.detail;
    metric(kind + '-' + state, kind === 'quote' && from || location.pathname, topic);
  });

  function calculate(key, data) {
    if (key === 'blower') {
      const two = data.area === 'large' || data.snow === 'heavy' || data.ground !== 'paved';
      const machine = two ? t('Two-stage snow blower','Souffleuse à deux phases') :
        t('Single-stage snow blower','Souffleuse à une phase');
      const power = data.power === 'battery' ? t('Battery','Batterie') :
        data.power === 'gas' ? t('Gas','Essence') : t('Battery or gas','Batterie ou essence');
      const why = data.ground === 'slope' ? t('Compare self-propelled drive systems. Check the manufacturer’s slope limits for your site before choosing.',
          'Comparez les systèmes de traction. Vérifiez les limites de pente du fabricant pour votre terrain.') :
        data.ground === 'gravel' ? t('Check for adjustable skid shoes and confirm the model is suitable for your surface.',
          'Vérifiez les patins réglables et la compatibilité du modèle avec votre surface.') :
        data.snow === 'heavy' ? t('A separate auger and impeller help move dense snowbanks left by the plow.',
          'La tarière et la turbine séparées facilitent le déplacement des bancs de neige compactée.') :
        two ? t('A powered drive and a wider pass can reduce effort on a long route.',
          'La traction et une plus grande largeur de passage peuvent réduire les efforts sur un long parcours.') :
          t('For light snow on a paved driveway, a compact machine saves storage space and turns easily.',
          'Pour la neige légère sur une entrée pavée, une machine compacte prend peu de place et tourne facilement.');
      const tip = data.power === 'battery' ? t('Confirm the number of batteries, chargers and run time for your route.',
        'Confirmez le nombre de batteries, les chargeurs et l’autonomie pour votre parcours.') :
        data.power === 'gas' ? t('Compare starting systems and local engine service.', 'Comparez les démarreurs et les options d’entretien du moteur.') :
        t('Compare the complete battery kit with the cost of a gas model and maintenance.',
          'Comparez l’ensemble de batteries au prix d’un modèle à essence avec entretien.');
      return {title:machine, lines:[why, tip], selection:machine+' · '+power};
    }
    if (key === 'cost') {
      // Use cents for the crossover so an exact tie never rounds up by a visit.
      const cents = n => Math.round(n * 100);
      const budget = cents(data.season) + cents(data.extra);
      const total = cents(data.visit) * data.visits;
      const crossover = Math.ceil(budget/cents(data.visit));
      const title = total === budget ? t('Equal cost','Coût égal') :
        (total < budget ? t('Per visit saves ','Économie par passage sur la saison · ') :
          t('Seasonal saves ','Économie avec le forfait · ')) + money(Math.abs(total-budget)/100);
      return {title, lines:[
        t('Visits','Passages')+' · '+data.visits+' × '+money(data.visit)+' = '+money(total/100),
        t('Season','Saison')+' · '+money(data.season)+' + '+money(data.extra)+' = '+money(budget/100),
        t('The seasonal offer costs the same or less starting at visit '+crossover+'. Check for visit caps.',
          'Le forfait coûte autant ou moins à partir du passage nº '+crossover+'. Vérifiez les limites de passages.')],
        selection:t(data.visits+' visits vs seasonal service',data.visits+' passages ou forfait saisonnier')};
    }
    const grams = Math.round(data.kg*1000);
    const required = Math.round(data.weight*1000000);
    const units = Math.ceil(required/grams);
    const packaged = Math.round(data.price*100)*units + Math.round(data.bagFee*100);
    const loose = Math.round(data.bulk*required/10000) + Math.round(data.bulkFee*100);
    const tonnes = units * grams / 1000000;
    const title = packaged === loose ? t('Equal order totals','Commandes au même prix') :
      (packaged < loose ? t('Packaged order saves ','Économie en sacs ou palettes · ') :
        t('Bulk order saves ','Économie en vrac · ')) + money(Math.abs(packaged-loose)/100);
    return {title, lines:[
      t('Bags or pallets','Sacs ou palettes')+' · '+units+' × '+data.kg.toLocaleString(locale)+' kg · '+money(packaged/100)+' ('+money(packaged/(100*tonnes))+'/t)',
      t('Bulk','Vrac')+' · '+data.weight.toLocaleString(locale)+' t · '+money(loose/100)+' ('+money(loose/(100*data.weight))+'/t)',
      t('Packaged orders round up to whole units. Delivered cost per tonne uses actual weight. Confirm the bulk minimum.',
        'Les sacs et les palettes sont arrondis à l’unité supérieure. Le coût livré par tonne utilise le poids réel. Confirmez le minimum en vrac.')],
      selection:data.weight.toLocaleString(locale)+t(' t · Bulk vs '+units+' units',' t · Vrac ou '+units+' unités')};
  }

  function node(tag, content) {
    const el = document.createElement(tag);
    el.textContent = content;
    return el;
  }
  document.querySelectorAll('[data-calc]').forEach(section => {
    const form = section.querySelector('form'), result = section.querySelector('.pt-result');
    const quote = section.querySelector('.pt-quote');
    let original;
    const initial = () => original || (original = quote.href);
    const key = section.dataset.calc;
    form.hidden = false;
    form.addEventListener('input', () => {result.replaceChildren(); quote.href = initial();});
    form.addEventListener('submit', e => {
      e.preventDefault();
      const data = Object.fromEntries([...form.querySelectorAll('[data-field]')].map(input =>
        [input.dataset.field,input.type === 'number' ? input.valueAsNumber : input.value]));
      const output = calculate(key, data);
      result.replaceChildren(node('strong', output.title),...output.lines.map(line => node('p',line)));
      const url = new URL(initial());
      url.searchParams.set('selection',output.selection);
      quote.href = url.href;
      metric(key);
    });
  });

  const form = document.querySelector('[data-local="tender"]');
  if (!form) return;
  const list = document.querySelector('[data-bids]'), status = document.querySelector('[data-log-status]');
  const key = 'snow.bids.1';
  const field = name => form.querySelector('[data-field="'+name+'"]');
  const msg = () => {status.textContent = t('Storage unavailable. Dates will last only until you leave this page.',
    'Stockage indisponible. Les dates disparaîtront lorsque vous quitterez la page.');};
  const urlOK = value => {
    try { const u = new URL(value); return u.protocol === 'https:' && !u.username && !u.password; }
    catch { return false; }
  };
  let bids = [];
  try {
    const stored = JSON.parse(localStorage.getItem(key) || '[]');
    bids = stored.filter(b => typeof b.ref === 'string' && /^\d{4}-\d\d-\d\d$/.test(b.due) &&
      isFinite(Date.parse(b.due)) && (!b.url || urlOK(b.url)));
  } catch { msg(); }
  function calendar(bid) {
    const day = bid.due.replaceAll('-','');
    const title = bid.ref.replace(/[\r\n]/g,' ').replace(/[\\;,]/g,'\\$&');
    const created = new Date().toISOString().replace(/[-:]/g,'').replace(/\.\d+Z/,'Z');
    const data = ['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Snow.ca//Tender//EN','BEGIN:VEVENT',
      'UID:'+crypto.randomUUID()+'@snow.ca','DTSTAMP:'+created,'DTSTART;VALUE=DATE:'+day,
      'SUMMARY:'+t('Bid due','Clôture')+' - '+title,'BEGIN:VALARM','TRIGGER:-P1D',
      'ACTION:DISPLAY','DESCRIPTION:'+title,'END:VALARM','END:VEVENT','END:VCALENDAR',''].join('\r\n');
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([data], {type:'text/calendar;charset=utf-8'}));
    link.download = 'Snow-'+bid.due+'.ics';
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href),30000);
  }
  function store() {
    try {localStorage.setItem(key,JSON.stringify(bids));}
    catch {msg();}
    render();
  }
  function render() {
    list.replaceChildren();
    bids.sort((a,b) => a.due.localeCompare(b.due));
    bids.forEach((bid,i) => {
      const row = document.createElement('div');
      const name = node(bid.url ? 'a' : 'strong',bid.ref);
      if (bid.url) {name.href=bid.url; name.rel='noopener noreferrer';}
      const day = new Date(bid.due+'T00:00:00');
      const now = new Date(); now.setHours(0,0,0,0);
      const label = day < now ? t('Past date','Date passée') : t('Due','Clôture');
      const date = node('span',label+' · '+day.toLocaleDateString(locale,{dateStyle:'medium'}));
      const save = node('button',t('Calendar file','Calendrier'));
      const remove = node('button',t('Remove','Supprimer'));
      save.onclick = () => calendar(bid);
      remove.onclick = () => {bids.splice(i,1); store();};
      row.append(name,date,save,remove);
      list.append(row);
    });
  }
  form.hidden = false;
  field('url').addEventListener('input', () => field('url').setCustomValidity(''));
  form.onsubmit = e => {
    e.preventDefault();
    const ref=field('ref').value.trim(), due=field('due').value, url=field('url').value.trim();
    if (url && !urlOK(url)) {
      field('url').setCustomValidity(t('Use an HTTPS link.','Utilisez un lien HTTPS.'));
      return field('url').reportValidity();
    }
    bids = bids.filter(b => b.ref !== ref);
    bids.push({ref,due,url});
    status.textContent = t('Tender saved.','Appel d’offres enregistré.');
    store();
    form.reset();
    metric('tender');
  };
  render();
})();
