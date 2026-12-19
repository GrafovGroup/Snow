"""The Polar site shell, home, lead forms and contact pages."""
import json
import re
from html import escape as e, unescape
from urllib.parse import urlencode, parse_qsl, urlsplit
from functools import lru_cache
import seo

QUOTE = json.loads((seo.CONTENT/'quote-form.json').read_bytes())
ICONS = {
    'arrow':'M4 12h16m-7-7 7 7-7 7',
    'go':'M5 19 19 5M6 5h13v13',
    'down':'m6 9 6 6 6-6',
    'globe':'M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 1 1 19 0ZM2.5 12h19M12 2.5c-5 4-5 15 0 19 5-4 5-15 0-19Z',
    'menu':'M2 6h20M2 12h20M2 18h20',
    'close':'M5 5l14 14M5 19 19 5',
    'pin':'M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0Zm-5 0a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z',
    'phone':'M3 4.5A1.5 1.5 0 0 1 4.5 3h3l2 5-2.1 2.2a16 16 0 0 0 6.4 6.4l2.2-2.1 5 2v3a1.5 1.5 0 0 1-1.5 1.5A16.5 16.5 0 0 1 3 4.5Z',
    'mail':'M2 5h20v14H2z M2 6l10 8L22 6',
    'plus':'M12 4v16M4 12h16',
}
def icon(key):
    return f'<svg class="ico {key}" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="{ICONS[key]}"/></svg>'


LEAF = '<svg class="leaf" aria-hidden="true" viewBox="0 0 32 32" fill="currentColor"><path d="m16 1 3.1 6.1 3.3-1.9-1.7 10.1 4.5-5 1.1 2.6 4.9-.9-1.6 5 2.2 1.1-8.5 6 1.2 2.4-7.8-1.2.2 5.7h-1.8l.2-5.7-7.8 1.2 1.2-2.4-8.5-6L2.4 17 .8 12l4.9.9 1.1-2.6 4.5 5L9.6 5.2l3.3 1.9z"/></svg>'
ARR, GO = icon('arrow'), icon('go')
CALL = f'<a href="{seo.PHONE_HREF}">{icon("phone")}{seo.PHONE_DISPLAY}</a>'
EMAIL = f'<a href="mailto:{seo.EMAIL}">{icon("mail")}{seo.EMAIL}</a>'


def local(path, fr):
    return seo.PAIRS[path] if fr else path


def lang(fr):
    return lambda en, french: french if fr else en


def link(path, name, fr, cls='', end=''):
    return f'<a class="{cls}" href="{local(path,fr)}">{name}{end}</a>'


# Topic IDs are independent of locale, editorial headlines and option order.
CATEGORIES = {
    'service': ('Snow removal & ice control', 'Déneigement et déglaçage'),
    'rental': ('Equipment rental', 'Location d’équipement'),
    'equipment': ('Equipment purchase', 'Achat d’équipement'),
    'supplies': ('Salt & supplies', 'Sel et fournitures'),
}
CATALOG = {'/services': 'service', '/equipment/rentals': 'rental',
           '/equipment': 'equipment', '/supplies': 'supplies'}
CATEGORY = {key: CATALOG[paths[0].rsplit('/', 1)[0]] for key, paths in seo.NATIONAL.items()
            if paths[0].rsplit('/', 1)[0] in CATALOG}
NATIONAL = {path: key for key in CATEGORY for path in seo.NATIONAL[key]}
GUIDE_TOPIC = {
    '/resources/cost/snow-removal-cost': 'snow-removal',
    '/resources/cost/snow-cleaning-cost': 'snow-removal',
    '/resources/guides/best-snow-blower': 'snow-blowers',
    '/resources/guides/best-snow-blower-2026': 'snow-blowers',
    '/resources/guides/electric-snow-thrower': 'snow-blowers',
    '/resources/guides/roof-snow-load': 'roof-snow-removal',
    '/resources/guides/snow-plow-buying-guide': 'snow-plows',
    '/resources/guides/snow-shovel-buying-guide': 'snow-shovels',
    '/resources/how-to/remove-ice': 'ice-control',
}
PROPERTY = {'residential-snow-removal': 'residential', 'commercial-snow-removal': 'commercial'}


def quote_url(page, topic='', **overrides):
    """Return a raw internal URL. Escape once when inserting it in HTML."""
    fr = page['language'] == 'fr'
    path = page['path']
    en = seo.PAIRS.get(path, path) if fr else path
    keyword = topic or page.get('topic') or NATIONAL.get(path) or GUIDE_TOPIC.get(en)
    params = {}
    if keyword in CATEGORY:
        params.update(topic=keyword, product=seo.TOPICS[keyword][fr], category=CATEGORY[keyword])
        if keyword in PROPERTY:
            choices = QUOTE[page['language']]['hero']['options']
            params['property_type'] = next(o['value'] for o in choices if o['key'] == PROPERTY[keyword])
    elif en in CATALOG:
        params['category'] = CATALOG[en]
    elif en in ('/resources/guides/calcium-vs-rock-salt', '/resources/comparisons/ice-melt-vs-salt'):
        params['category'] = 'supplies'
    if page.get('city') in seo.CITIES:
        params['city'] = seo.city(page['city'], fr)
    params['source'] = path
    params.update(overrides)
    return local('/quote', fr) + '?' + urlencode({k:v for k,v in params.items() if v})


QUOTE_LINK = re.compile(r'(?<![-\w])href="(/(?:quote|fr/soumission)(?:\?[^"#]*)?)"')


def contextual_links(page, body, destination):
    """Unify the default calls to action while keeping custom city and model choices."""
    def rewrite(match):
        query = urlsplit(unescape(match[1])).query
        args = dict(parse_qsl(query))
        url = quote_url(page, **args) if args else destination
        return f'href="{e(url)}"'
    return QUOTE_LINK.sub(rewrite, body)


def mobile_actions(fr, destination):
    t = lang(fr)
    call = t('Call', 'Appeler')
    return f"""<aside class="mobile-actions" aria-label="{t('Contact Snow.ca', 'Joindre Snow.ca')}">
    <div><a class="btn quick-call" href="{seo.PHONE_HREF}" aria-label="{call} {seo.PHONE_DISPLAY}">{icon('phone')}{call}</a>
    <a class="btn primary" href="{e(destination)}">{t('Get a quote','Soumission')}{ARR}</a></div>
    <small>{t('Send a quote request anytime','Demandes de soumission en tout temps')}</small></aside>"""


@lru_cache(maxsize=2)
def menus(fr):
    t = lang(fr)
    return [
        (t('Services','Services'),[
            ('/services',t('All services','Tous les services')),
            ('/services/residential-snow-removal', t('Residential snow removal','Déneigement résidentiel')),
            ('/services/commercial-snow-removal', t('Commercial snow removal','Déneigement commercial')),
            ('/services/snow-plowing', t('Snow plowing','Déblaiement')),
            ('/services/ice-control', t('Ice control','Contrôle de la glace')),
            ('/services/roof-snow-removal', t('Roof snow removal','Déneigement de toiture')),
            ('/services/snow-hauling', t('Snow hauling','Transport de neige'))]),
        (t('Equipment','Équipement'),[
            ('/equipment',t('All equipment','Tout l’équipement')),
            ('/equipment/rentals', t('Equipment rentals','Location d’équipement')),
            ('/equipment/snow-plows', t('Snow plows','Chasse-neige')),
            ('/equipment/snow-blowers', t('Snow blowers','Souffleuses à neige')),
            ('/equipment/salt-spreaders', t('Salt spreaders','Épandeurs à sel')),
            ('/marketplace', t('Marketplace','Marché'))]),
        (t('Supplies','Fournitures'), [('/supplies',t('Supplies','Fournitures'))]),
        (t('Locations','Villes'), [('/cities',t('Locations','Villes'))]),
        (t('Resources','Ressources'), [
            ('/resources',t('All resources','Toutes les ressources')),
            ('/tools',t('Tools & calculators','Outils et calculateurs')),
            ('/resources/cost', t('Cost guides','Guides de prix')),
            ('/resources/guides', t('Buying guides','Guides d’achat')),
            ('/resources/how-to', t('How-to guides','Guides pratiques')),
            ('/resources/comparisons',t('Comparisons','Comparaisons')),
            ('/tenders', t('Tenders','Appels d’offres')),
            ('/insurance', t('Insurance','Assurance')),
            ('/technology', t('Technology','Technologie'))])]


@lru_cache(maxsize=2)
def nav(fr):
    links = []
    for title, rows in menus(fr):
        if len(rows) == 1:
            links.append(link(rows[0][0],title,fr,'navlink'))
        else:
            sub = ''.join(link(url, label, fr, end=ARR if i==0 else '') for i,(url,label) in enumerate(rows))
            links.append(f'<details class="navgroup"><summary>{title}{icon("down")}</summary><div>{sub}</div></details>')
    links.append(link('/contact','Contact',fr,'navlink'))
    return ''.join(links)


def footer(fr, destination):
    t = lang(fr)
    groups = [
      (t('Snow services','Déneigement'),menus(fr)[0][1][:5]+[('/cities',t('City directory','Répertoire des villes'))]),
      (t('Equipment & supplies','Matériel et fournitures'),menus(fr)[1][1][:2]+[('/supplies',t('Salt & deicers','Sel et déglaçants')),('/marketplace',t('Marketplace','Marché')),('/tenders',t('Tenders','Appels d’offres')),('/resources',t('Guides & resources','Guides et ressources'))]),
      ('Snow.ca',[('/about',t('About us','À propos')),('/contact',t('Contact us','Nous joindre')),('/crew',t('Snow.ca Crew','Équipe Snow.ca')),('/cabinet',t('Customer account','Compte client')),('/technology',t('Technology','Technologie')),('/insurance',t('Insurance','Assurance'))])]
    groups = ''.join('<div><h2>'+title+'</h2>'+''.join(link(url,label,fr) for url,label in items)+'</div>' for title,items in groups)
    return f"""<footer class="sitefoot"><div class="wrap">
    <div class="footgrid"><div><a href="{local('/',fr)}"><img src="/assets/reverse.svg" width="170" height="35" alt="Snow.ca"></a>
    {CALL}
    {EMAIL}
    <a href="{e(destination)}" class="footquote">{t('Get a quote','Soumission')}{ARR}</a></div>{groups}</div>
    <div class="footline"><span>{LEAF} © 2026 Snow.ca</span>{link('/privacy',t('Privacy','Confidentialité'),fr)}{link('/terms',t('Terms','Conditions'),fr)}</div>
    </div></footer>"""


def shell(page, body):
    path = page['path']
    fr = page['language']=='fr'
    t = lang(fr)
    destination = '#quote-form' if path == local('/quote', fr) else quote_url(page)
    body = contextual_links(page, body, destination)
    switch = seo.other(path)
    if page.get('city') in seo.CITIES and path not in seo.PAIRS:
        switch += '?' + urlencode({'city': seo.city(page['city'], True), 'source': path})
    sticky = (page.get('city') or path in NATIONAL or path in seo.GUIDES
              or (seo.PAIRS.get(path, path) if fr else path) in CATALOG)
    # Keep the dated policy text in the archive, formatting the number at display time.
    if path in (local('/privacy',fr), local('/terms',fr)):
        call = f'<a href="{seo.PHONE_HREF}">{seo.PHONE_DISPLAY}</a>'
        body = body.replace('888-471-SNOW (888-471-7669)', call).replace('888-471-SNOW', call)
    return f"""<!doctype html>
<html lang="{t('en','fr')}-CA"><head>
{seo.head(page)}
<link rel="preload" as="font" type="font/woff2" href="/assets/geist.woff2" crossorigin>
</head><body>
<a class="skip" href="#main">{t('Skip to content','Passer au contenu')}</a>
<header class="sitehead"><div class="wrap topbar">
<a href="{local('/',fr)}" class="brand"><img src="/assets/logo.svg" alt="Snow.ca" width="180" height="38"></a>
<nav id="navigation" aria-label="{t('Main navigation','Navigation principale')}">{nav(fr)}</nav>
<div class="head-actions">
<a class="locale" hreflang="{t('fr','en')}" lang="{t('fr','en')}" href="{e(switch)}" aria-label="{t('Français','English')}">{icon('globe')}{t('FR','EN')}</a>
<a class="btn primary" href="{e(destination)}">{t('Get a quote','Soumission')}{ARR}</a>
<button class="burger" aria-label="Menu" aria-expanded="false" aria-controls="navigation">{icon('menu')}{icon('close')}</button>
</div></div></header>
{body}{footer(fr, destination)}{mobile_actions(fr, destination) if sticky else ''}</body></html>"""


def questions(page, data):
    page['faq'] = data
    t = lang(page['language']=='fr')
    rows = ''.join(f'<details><summary>{e(q)}{icon("plus")}</summary><p>{e(a)}</p></details>' for q,a in data)
    return f"""<section class="wrap qa"><div><span class="label">{t('Frequently asked questions','Foire aux questions')}</span><h2>{t('Before you book','Avant de réserver')}</h2></div><div>{rows}</div></section>"""


def city_search(fr):
    t = lang(fr)
    links = []
    for slug,city in seo.CITIES.items():
        url = '/cities/'+slug
        name = seo.city(slug,True)
        needs_quote = fr and url not in seo.PAIRS
        target = '/fr/soumission?' + urlencode({'city': name}) if needs_quote else local(url,fr)
        note = '<small>Soumission en français</small>' if needs_quote else ''
        links.append(f'<a href="{e(target)}" data-find="{e(slug)}" data-province="{city["province"]}">{e(name)}, {city["province"]}{note}</a>')
    popular = ('montreal','quebec','laval','gatineau') if fr else ('toronto','montreal','ottawa','calgary')
    quick = ''.join(link('/cities/'+s,seo.city(s,True),fr) for s in popular)
    return f"""<div class="finder">
    <form class="citybar" role="search" action="{local('/cities',fr)}">
    {icon('pin')}<input aria-label="{t('Search by city or postal code','Recherche par ville ou code postal')}" placeholder="{t('City or postal code','Ville ou code postal')}" name="q" type="search" autocomplete="off" maxlength="80" aria-controls="matches">
    <button class="btn primary">{t('Find services','Rechercher')}{ARR}</button></form>
    <span class="city-feedback" role="status"></span>
    <div id="matches" hidden>{''.join(links)}<div class="nomatch" hidden>{t('City not listed?','Votre ville ne figure pas dans la liste?')} {link('/quote',t('Ask about coverage','Vérifier la disponibilité'),fr)}</div>{link('/cities',t('All locations','Toutes les villes'),fr,'allcities',ARR)}</div>
    </div><div class="quick"><span>{t('Popular','En vedette')}</span>{quick}</div>"""


def home(page):
    fr = page['language']=='fr'
    t = lang(fr)
    page['image'] = '/og-default.webp'
    page['image_alt'] = t('Snowplow clearing a snowy road at dusk','Chasse-neige sur une route enneigée au crépuscule')
    title = t('Snow removal<br>&amp; ice control','Déneigement<br>et déglaçage')
    cards = [
      ('residential-snow-removal', 'city-canada-winter',t('Residential','Résidentiel'),t('Driveways, front steps and walkways','Entrées, perrons et allées')),
      ('commercial-snow-removal','service-commercial',t('Commercial','Commercial'),t('Parking lots, loading docks and paths','Stationnements, quais et accès')),
      ('ice-control','supply-ice-melt',t('Ice control','Déglaçage'),t('Salting, de-icing and pre-treatment','Épandage de sel et prétraitement')),
      ('snow-hauling','service-snow-hauling',t('Snow hauling','Transport de neige'),t('Loading and off-site removal','Chargement et transport hors site'))]
    tiles = ''.join(f"""<a class="service-tile" href="{local('/services/'+key,fr)}"><div><img src="/images/hero/{photo}.webp" alt="" width="480" height="320" loading="lazy" decoding="async"></div><h3>{name}{GO}</h3><p>{line}</p></a>""" for key,photo,name,line in cards)
    products = [
      ('/equipment','equipment-snow-plows',t('Snow equipment','Équipement'),t('Compare snow plows, blowers and spreaders by clearing width, capacity and vehicle fit.','Comparez les charrues, les souffleuses et les épandeurs selon la largeur et la capacité.')),
      ('/equipment/rentals','marketplace-used-equipment',t('Equipment rentals','Location d’équipement'),t('Find a loader for a tight lot or a plow truck for a full route.','Trouvez une chargeuse pour un petit terrain ou un camion pour toute une tournée.')),
      ('/supplies','supplies-salt-depot',t('Salt & supplies','Sel et fournitures'),t('Choose between bulk salt, bagged ice melt and liquid brine for your site.','Choisissez entre le sel en vrac, le fondant en sacs et la saumure pour votre terrain.'))]
    gear = ''.join(f'<a href="{local(url,fr)}"><img src="/images/hero/{photo}.webp" width="480" height="300" loading="lazy" alt=""><h3>{name}{ARR}</h3><p>{txt}</p></a>' for url,photo,name,txt in products)
    stories = [
      ('/resources/cost/snow-removal-cost','article-snow-removal-cost',t('How much does snow removal cost?','Combien coûte le déneigement?')),
      ('/resources/comparisons/ice-melt-vs-salt','article-ice-melt-vs-salt',t('Ice melt or rock salt?','Fondant ou sel de déglaçage?')),
      ('/resources/guides/best-snow-blower-2026','article-snow-blower-2026',t('Choosing a snow blower','Comment choisir une souffleuse'))]
    reading = ''.join(f'<a href="{local(url,fr)}"><img src="/images/hero/{photo}.webp" width="100" height="70" loading="lazy" alt="">{caption}{GO}</a>' for url,photo,caption in stories)
    options = QUOTE[page['language']]['hero']['options']
    starting_topics = {'residential':'residential-snow-removal', 'commercial':'commercial-snow-removal', 'municipal':'snow-removal'}
    choices = ''.join(f'<a href="{e(quote_url(page, starting_topics[it["key"]], property_type=it["value"]))}">{e(it["label"])}{ARR}</a>' for it in options)
    faq = questions(page,[
      (t('What does snow removal include?','Que comprend le déneigement?'),t('You choose the areas to clear, such as a driveway, entrance, parking lot or sidewalk. Ask for salting, snow hauling or a second visit after the street plow passes if you need them included.','Indiquez les surfaces à dégager, comme l’entrée, le stationnement ou le trottoir. Précisez si vous souhaitez un épandage de sel, du transport de neige ou un deuxième passage après la charrue municipale.')),
      (t('How much will it cost?','Quel est le prix du service?'),t('The price depends on the area, access, where snow can be piled and how often you need service. Include a photo with your request so the estimate can account for slopes, gates and narrow spaces.','Le prix dépend de la superficie, des accès, des zones d’accumulation et de la fréquence des visites. Joignez une photo pour montrer les pentes, les barrières et les passages étroits.')),
      (t('Can I request service for the whole winter?','Puis-je demander un contrat pour tout l’hiver?'),t('Yes. Choose a full winter contract on the quote form. Include the dates, snowfall trigger and hours when the property needs to be clear.','Oui. Sélectionnez le contrat hivernal dans la demande de soumission. Précisez les dates, le seuil d’accumulation et les heures auxquelles les accès doivent être dégagés.')),
      (t('What if my city is missing?','Que faire si ma ville ne figure pas dans la liste?'),t('Send a quote request with the site’s postal code. The team can check coverage and let you know which services are available.','Inscrivez le code postal du site dans votre demande de soumission. L’équipe pourra vérifier les services offerts dans votre secteur.'))])
    return f"""<main id="main" tabindex="-1" class="landing">
    <section class="hero">
    <picture><source media="(max-width: 575px)" srcset="/assets/polar-640.webp">
    <source media="(max-width: 1024px)" srcset="/assets/polar-1024.webp">
    <img class="plow" src="/assets/polar.webp" alt="" width="1984" height="794" fetchpriority="high"></picture>
    <div class="wrap herocopy">
    <div class="canada">{LEAF}{t('Guides for 80 Canadian cities','Guides pour 80 villes au Canada')}</div>
    <h1>{title}<span>.</span></h1>
    <p>{t('Find local snow clearing, salting and hauling for your home, business or municipality.','Trouvez un service local de déneigement, d’épandage ou de transport pour votre propriété ou votre municipalité.')}</p>
    {city_search(fr)}</div></section>
    <section class="wrap hblock"><div class="hd"><div><span class="label">{t('Our services','Nos services')}</span><h2>{t('How can we help?','Que cherchez-vous?')}</h2></div>{link('/services',t('View all services','Tous les services'),fr,'textlink',ARR)}</div>
    <div class="service-grid">{tiles}</div></section>
    <section class="project"><div class="wrap"><div><span class="label">{t('Get a quote','Demande de prix')}</span><h2>{t('What needs clearing?','Que faut-il dégager?')}</h2></div><div class="choices">{choices}</div></div></section>
    <home-extras></home-extras>
    <section class="wrap hblock"><div class="hd"><div><span class="label">{t('For contractors','Pour les entrepreneurs')}</span><h2>{t('Equipment & supplies','Équipement et fournitures')}</h2></div></div>
    <div class="gear">{gear}</div></section>
    <section class="learning"><div class="wrap"><div><span class="label">{t('Resources','Ressources')}</span><h2>{t('Winter guides','Guides pour l’hiver')}</h2>{link('/resources',t('View all guides','Tous les guides'),fr,'textlink',ARR)}</div><div>{reading}</div></div></section>
    {faq}</main>"""


def form_start(page, kind):
    t = lang(page['language']=='fr')
    subject = {'quote': t('Quote request','Demande de soumission'),
               'contact': t('Contact message','Message de contact'),
               'notify': t('Notification signup','Inscription aux avis')}[kind]
    ident = ' id="quote-form"' if kind == 'quote' else ''
    return f"""<form class="request {kind}"{ident} data-kind="{kind}" method="post" action="{seo.FORMSPREE}" enctype="multipart/form-data">
    <input type="hidden" name="_subject" value="Snow.ca | {subject}">
    <input type="hidden" name="kind" value="{kind}"><input type="hidden" name="locale" value="{page['language']}">
    <input type="hidden" name="page" value="{page['path']}">
    <label class="trap" aria-hidden="true">{t('Leave this blank','Laissez ce champ vide')}<input name="_gotcha" type="text" tabindex="-1" autocomplete="off"></label>"""


def form_end(fr, label):
    t = lang(fr)
    return f"""<div class="submitrow"><button class="btn primary" type="submit">{label}{ARR}</button>
    {link('/privacy',t('Privacy policy','Confidentialité'),fr)}</div>
    <div role="status" aria-live="polite" aria-atomic="true" tabindex="-1"></div></form>"""


def notify(page):
    fr = page['language']=='fr'
    t = lang(fr)
    feature = {'/cabinet':'accounts','/marketplace':'marketplace','/crew':'crew'}[seo.other(page['path']) if fr else page['path']]
    return f"""{form_start(page,'notify')}<input name="feature" type="hidden" value="{feature}">
    <input name="source" type="hidden" value="{page['path']}">
    <label>{t('Email address','Courriel')}<input type="email" name="email" autocomplete="email" maxlength="254" placeholder="{t('you@example.ca','vous@exemple.ca')}" required></label>
    {form_end(fr,t('Notify me','Me prévenir'))}"""


def field(f,fr,show=''):
    name, typ = f['name'], f['type']
    title = e(f['label'])
    extra = ' required' if f.get('required') else ''
    if not extra and '(' not in title:
        title += ' (facultatif)' if fr else ' (optional)'
    if f.get('placeholder'):
        extra += ' placeholder="'+e(f['placeholder'])+'"'
    if name in ('name','email','city','postal','address','phone'):
        extra += ' autocomplete="'+{'city':'address-level2','postal':'postal-code','address':'street-address','phone':'tel'}.get(name,name)+'"'
    if typ == 'select':
        options = ''.join(f'<option value="{e(o["value"])}">{e(o["label"])}</option>' for o in f['options'])
        control = f'<select name="{name}"{extra}>{options}</select>'
    elif typ == 'textarea':
        minlength = 1
        control = f'<textarea name="{name}" rows="4" minlength="{minlength}" maxlength="5000"{extra}></textarea>'
    elif typ == 'file':
        control = '<input type="file" name="images[]" multiple accept="image/jpeg,image/png,image/webp"><small>'+('5 photos maximum, 5 Mo par photo' if fr else 'Up to 5 photos, 5 MB each')+' · JPEG, PNG, WebP</small>'
    else:
        limit = {'name':120,'address':256,'email':254,'city':120,'postal':7,'phone':40,'subject':200}[name]
        if name == 'postal':
            extra += ' pattern="[A-Za-z][0-9][A-Za-z] ?[0-9][A-Za-z][0-9]"'
        control = f'<input type="{typ}" name="{name}" maxlength="{limit}"{extra}>'
    cls = '' if name in ('name','email','city','postal','scope','frequency') else ' class="span2"'
    visibility = f' data-for="{show}"' if show else ''
    return f'<label{cls}{visibility}>{title}{control}</label>'


def quote_fields(page, data):
    """All fields remain usable with native POST. JS filters optional follow-ups."""
    fr = page['language'] == 'fr'
    t = lang(fr)
    optional = t(' (optional)', ' (facultatif)')
    choose = t('Choose…', 'Choisir…')

    def row(caption, control, show='', full=False):
        attrs = f' data-for="{show}"' if show else ''
        if full:
            attrs += ' class="span2"'
        return f'<label{attrs}>{caption}{control}</label>'

    def select(key, caption, options, show='', required=False, full=False):
        attrs = ' required' if required else ''
        controls = ''.join(f'<option value="{e(value)}">{e(title)}</option>' for value,title in options)
        return row(caption, f'<select name="{key}"{attrs}>{controls}</select>', show, full)

    def entry(key, caption, show='', typ='text', attrs='', full=False):
        extra = ' maxlength="250"' if typ == 'text' else ''
        return row(caption, f'<input type="{typ}" name="{key}"{extra}{attrs}>', show, full)

    def group(title, fields):
        return f'<fieldset><legend>{title}</legend><div class="fields">{"".join(fields)}</div></fieldset>'

    def choice(value, other, attrs=''):
        return f'<option value="{e(value)}" data-alt="{e(other)}"{attrs}>{e(value)}</option>'

    options = [f'<option value="">{choose}</option>']
    for topic, category in CATEGORY.items():
        labels = seo.TOPICS[topic]
        attrs = f' data-category="{category}" data-topic="{topic}"'
        if topic in PROPERTY:
            attrs += f' data-property="{PROPERTY[topic]}"'
        options.append(choice(labels[fr], labels[not fr], attrs))
    combinations = [
        ('plowing-salting', 'Plowing + salting', 'Déneigement + épandage'),
        ('plowing-salting-hauling', 'Plowing + salting + hauling', 'Déneigement + épandage + transport'),
        ('winter-contract', 'Full winter contract', 'Contrat hivernal complet'),
    ]
    for topic, en, french in combinations:
        options.append(choice(t(en,french), t(french,en), f' data-topic="{topic}" data-category="service"'))
    options.append(f'<option value="other" data-topic="other">{t("Other / help me choose","Autre / aidez-moi à choisir")}</option>')
    scope = row(t('Service or product', 'Service ou produit'),
                '<select name="scope" required>'+''.join(options)+'</select>', full=True)

    def properties(locale):
        return next(f['options'] for f in QUOTE[locale]['fields'] if f['name']=='property_type')

    props = f'<option value="">{choose}</option>'
    for index,(en, french) in enumerate(zip(properties('en')[1:], properties('fr')[1:])):
        names = (en['value'],french['value'])
        key = ('residential','condo','commercial','portfolio','institutional','municipal')[index]
        props += choice(names[fr], names[not fr], f' data-key="{key}"')
    property_type = row(t('Property type', 'Type de propriété')+optional,
                        '<select name="property_type">'+props+'</select>', 'service')
    timing = [('flexible', t('Flexible dates', 'Dates flexibles')),
              ('soon', t('As soon as possible', 'Dès que possible')),
              ('week', t('Within a week', 'Dans une semaine')),
              ('date', t('Choose a date', 'Choisir une date'))]
    labels = [('', choose)]
    frequency = labels + [('once', t('One visit', 'Un passage')),
                          ('storm', t('After each storm', 'Après chaque tempête')),
                          ('season', t('Full winter', 'Toute la saison'))]
    logistics = labels + [('pickup', t('Pickup', 'Ramassage')), ('delivery', t('Delivery', 'Livraison'))]
    units = labels + [('bags', t('Bags', 'Sacs')), ('pallets', t('Pallets', 'Palettes')),
                      ('tonnes', t('Tonnes', 'Tonnes')), ('kg', 'kg'), ('litres', t('Litres','Litres'))]
    fields = group(t('What do you need?', 'Que cherchez-vous?'), [
        field(data['city'],fr), field(dict(data['postal'],required=False),fr),
        select('category',t('Request type','Type de demande'),[(k,v[fr]) for k,v in CATEGORIES.items()],required=True),
        select('timing',t('When?', 'Quand?'),timing), scope,
        entry('start_date',t('Start date','Date de début'),'date','date'),
        entry('end_date',t('End date','Date de fin')+optional,'rental','date'),
        property_type, select('frequency',t('Frequency','Fréquence')+optional,frequency,'service'),
        entry('quantity',t('Quantity','Quantité')+optional,'supplies','number',' min="0.01" step="any" inputmode="decimal"'),
        select('unit',t('Unit','Unité')+optional,units,'supplies'),
        entry('model',t('Model or machine','Modèle ou machine')+optional,'rental equipment'),
        select('delivery',t('Pickup or delivery','Mode de réception')+optional,logistics,'rental equipment supplies'),
        entry('selection',t('Your selection','Votre sélection'),'selection',full=True),
    ])
    notes = dict(data['notes'],label=t('Additional details', 'Précisions'),required=False,
                 placeholder=t('Anything else we should know?', 'Autre chose à savoir?'))
    photos = dict(data['images'],label=t('Photos', 'Photos'))
    address = field(dict(data['address'],required=False,label=t('Street address','Adresse municipale')),fr,'address')
    fields += f"""<details class="quote-more"><summary>{t('Add site details or photos','Ajouter des précisions ou des photos')}{icon('plus')}</summary>
    <div class="fields">{address}
    {entry('surfaces',t('Surfaces to clear','Surfaces à dégager'),'service',full=True)}
    {entry('access',t('Access or parking restrictions','Accès ou restrictions de stationnement'),'service',full=True)}
    {entry('attachments',t('Attachments needed','Accessoires requis'),'rental equipment',full=True)}
    {field(notes,fr)}{field(photos,fr)}</div></details>"""
    return fields


def lead(page):
    fr = page['language']=='fr'
    t = lang(fr)
    quote = page['path'] in ('/quote','/fr/soumission')
    data = {f['name']:f for f in QUOTE[page['language']]['fields']}
    content = form_start(page,'quote' if quote else 'contact')
    if quote:
        title = t('Get a quote','Demander une soumission')
        intro = t('Send your request to Snow.ca. Share your city, what you need and when. We’ll use your email to follow up about availability and pricing.',
                  'Envoyez votre demande à Snow.ca. Indiquez votre ville, vos besoins et vos dates. Nous vous répondrons par courriel au sujet des disponibilités et des prix.')
        label = t('Request a quote','Envoyer ma demande')
        content += '<input type="hidden" name="source"><input type="hidden" name="topic"><input type="hidden" name="product">'
        content += quote_fields(page, data)
        sets = [(t('Contact details','Coordonnées'),['name','email','phone'])]
    else:
        title = t('Contact us','Nous joindre')
        intro = t('Have a service question, a partnership idea or a request for your site? Send the details here.','Une question sur le service, une idée de partenariat ou une demande pour votre site? Écrivez-nous.')
        label = t('Send message','Envoyer le message')
        data['message'] = dict(type='textarea',name='message',label=t('Message','Message'),required=True)
        data['subject'] = dict(type='text',name='subject',label=t('Subject','Objet'))
        sets = [(t('Send us a message','Écrivez-nous'),['name','email','phone','subject','message'])]
    page['heading'] = title
    page['faq'] = []
    page['image'] = '/images/hero/'+('service-commercial' if quote else 'city-canada-winter')+'.webp'
    for heading, names in sets:
        content += '<fieldset><legend>'+heading+'</legend><div class="fields">'+''.join(field(data[key],fr) for key in names)+'</div></fieldset>'
    content += form_end(fr,label)
    next_link = link('/contact',t('Contact us','Nous joindre'),fr,'textlink',ARR) if quote else link('/quote',t('Request a quote','Obtenir une soumission'),fr,'textlink',ARR)
    return f"""<main class="leadpage" id="main" tabindex="-1"><div class="wrap lead-grid">
    <div><nav class="crumb"><a href="{local('/',fr)}">{t('Home','Accueil')}</a> / {title}</nav>
    <h1>{title}<span>.</span></h1><p>{intro}</p>
    <aside class="helpline">{CALL}
    <small>{t('Send an online request anytime','Demandes en ligne en tout temps')}</small>
    {EMAIL}{next_link}</aside></div>
    {content}</div></main>"""


CUSTOM = {'/':home,'/fr':home,'/contact':lead,'/fr/contact':lead,'/quote':lead,'/fr/soumission':lead}
