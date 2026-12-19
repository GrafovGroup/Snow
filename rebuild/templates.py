"""The Polar site shell, home, lead forms and contact pages."""
import json
from html import escape as e
from urllib.parse import urlencode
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


@lru_cache(maxsize=2)
def footer(fr):
    t = lang(fr)
    groups = [
      (t('Snow services','Déneigement'),menus(fr)[0][1][:5]+[('/cities',t('Service locations','Villes desservies'))]),
      (t('Equipment & supplies','Matériel et fournitures'),menus(fr)[1][1][:2]+[('/supplies',t('Salt & deicers','Sel et déglaçants')),('/marketplace',t('Marketplace','Marché')),('/tenders',t('Tenders','Appels d’offres')),('/resources',t('Guides & resources','Guides et ressources'))]),
      ('Snow.ca',[('/about',t('About us','À propos')),('/contact',t('Contact us','Nous joindre')),('/crew',t('Snow.ca Crew','Équipe Snow.ca')),('/cabinet',t('Customer account','Compte client')),('/technology',t('Technology','Technologie')),('/insurance',t('Insurance','Assurance'))])]
    groups = ''.join('<div><h2>'+title+'</h2>'+''.join(link(url,label,fr) for url,label in items)+'</div>' for title,items in groups)
    return f"""<footer class="sitefoot"><div class="wrap">
    <div class="footgrid"><div><a href="{local('/',fr)}"><img src="/assets/reverse.svg" width="170" height="35" alt="Snow.ca"></a>
    {CALL}
    {EMAIL}
    {link('/quote',t('Get a quote','Soumission'),fr,'footquote',ARR)}</div>{groups}</div>
    <div class="footline"><span>{LEAF} © 2026 Snow.ca</span>{link('/privacy',t('Privacy','Confidentialité'),fr)}{link('/terms',t('Terms','Conditions'),fr)}</div>
    </div></footer>"""


def shell(page, body):
    path = page['path']
    fr = page['language']=='fr'
    t = lang(fr)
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
<a class="locale" hreflang="{t('fr','en')}" lang="{t('fr','en')}" href="{seo.other(path)}" aria-label="{t('Français','English')}">{icon('globe')}{t('FR','EN')}</a>
{link('/quote',t('Get a quote','Soumission'),fr,'btn primary',ARR)}
<button class="burger" aria-label="Menu" aria-expanded="false" aria-controls="navigation">{icon('menu')}{icon('close')}</button>
</div></div></header>
{body}{footer(fr)}</body></html>"""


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
        if fr and url not in seo.PAIRS:
            continue
        links.append(f'<a href="{local(url,fr)}" data-find="{e(slug)}">{e(name)}, {city["province"]}</a>')
    popular = ('montreal','quebec','laval','gatineau') if fr else ('toronto','montreal','ottawa','calgary')
    quick = ''.join(link('/cities/'+s,seo.city(s,True),fr) for s in popular)
    return f"""<div class="finder">
    <form class="citybar" role="search" action="{local('/cities',fr)}">
    {icon('pin')}<input aria-label="{t('Search by city','Recherche par ville')}" placeholder="{t('Enter your city','Entrez votre ville')}" name="q" type="search" autocomplete="off" maxlength="80" aria-controls="matches">
    <button class="btn primary">{t('Find services','Voir les services')}{ARR}</button></form>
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
    tiles = ''.join(f"""<a class="service-tile" href="{local('/services/'+key,fr)}"><div><img src="/images/hero/{photo}.webp" alt="" width="480" height="320"></div><h3>{name}{GO}</h3><p>{line}</p></a>""" for key,photo,name,line in cards)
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
    choices = ''.join(f'<a href="{local("/quote",fr)}?{urlencode({"property_type":it["value"]})}">{e(it["label"])}{ARR}</a>' for it in options)
    faq = questions(page,[
      (t('What does snow removal include?','Que comprend le déneigement?'),t('You choose the areas to clear, such as a driveway, entrance, parking lot or sidewalk. Ask for salting, snow hauling or a second visit after the street plow passes if you need them included.','Indiquez les surfaces à dégager, comme l’entrée, le stationnement ou le trottoir. Précisez si vous souhaitez un épandage de sel, du transport de neige ou un deuxième passage après la charrue municipale.')),
      (t('How much will it cost?','Quel est le prix du service?'),t('The price depends on the area, access, where snow can be piled and how often you need service. Include a photo with your request so the estimate can account for slopes, gates and narrow spaces.','Le prix dépend de la superficie, des accès, des zones d’accumulation et de la fréquence des visites. Joignez une photo pour montrer les pentes, les barrières et les passages étroits.')),
      (t('Can I request service for the whole winter?','Puis-je demander un contrat pour tout l’hiver?'),t('Yes. Choose a full winter contract on the quote form. Include the dates, snowfall trigger and hours when the property needs to be clear.','Oui. Sélectionnez le contrat hivernal dans la demande de soumission. Précisez les dates, le seuil d’accumulation et les heures auxquelles les accès doivent être dégagés.')),
      (t('What if my city is missing?','Que faire si ma ville ne figure pas dans la liste?'),t('Send a quote request with the site’s postal code. The team can check coverage and let you know which services are available.','Inscrivez le code postal du site dans votre demande de soumission. L’équipe pourra vérifier les services offerts dans votre secteur.'))])
    return f"""<main id="main" tabindex="-1" class="landing">
    <section class="hero">
    <img class="plow" src="/assets/polar.webp" alt="" width="1984" height="794" fetchpriority="high">
    <div class="wrap herocopy">
    <div class="canada">{LEAF}{t('Serving 80 cities across Canada','Au service de 80 villes au Canada')}</div>
    <h1>{title}<span>.</span></h1>
    <p>{t('Find local snow clearing, salting and hauling for your home, business or municipality.','Trouvez un service local de déneigement, d’épandage ou de transport pour votre propriété ou votre municipalité.')}</p>
    {city_search(fr)}</div></section>
    <section class="wrap hblock"><div class="hd"><div><span class="label">{t('Our services','Nos services')}</span><h2>{t('How can we help?','Que cherchez-vous?')}</h2></div>{link('/services',t('View all services','Tous les services'),fr,'textlink',ARR)}</div>
    <div class="service-grid">{tiles}</div></section>
    <section class="project"><div class="wrap"><div><span class="label">{t('Get a quote','Demande de prix')}</span><h2>{t('What needs clearing?','Que faut-il dégager?')}</h2></div><div class="choices">{choices}</div></div></section>
    <section class="wrap hblock"><div class="hd"><div><span class="label">{t('For contractors','Pour les entrepreneurs')}</span><h2>{t('Equipment & supplies','Équipement et fournitures')}</h2></div></div>
    <div class="gear">{gear}</div></section>
    <section class="learning"><div class="wrap"><div><span class="label">{t('Resources','Ressources')}</span><h2>{t('Winter guides','Guides pour l’hiver')}</h2>{link('/resources',t('View all guides','Tous les guides'),fr,'textlink',ARR)}</div><div>{reading}</div></div></section>
    {faq}</main>"""


def form_start(page, kind):
    t = lang(page['language']=='fr')
    subject = {'quote': t('Quote request','Demande de soumission'),
               'contact': t('Contact message','Message de contact'),
               'notify': t('Notification signup','Inscription aux avis')}[kind]
    return f"""<form class="request {kind}" data-kind="{kind}" method="post" action="{seo.FORMSPREE}" enctype="multipart/form-data">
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


def field(f,fr):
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
        minlength = 10 if name == 'notes' else 1
        control = f'<textarea name="{name}" rows="4" minlength="{minlength}" maxlength="5000"{extra}></textarea>'
    elif typ == 'file':
        control = '<input type="file" name="images[]" multiple accept="image/jpeg,image/png,image/webp"><small>'+('5 photos maximum, 5 Mo par photo' if fr else 'Up to 5 photos, 5 MB each')+' · JPEG, PNG, WebP</small>'
    else:
        limit = {'name':120,'address':256,'email':254,'city':120,'postal':7,'phone':40,'subject':200}[name]
        if name == 'postal':
            extra += ' pattern="[A-Za-z][0-9][A-Za-z] ?[0-9][A-Za-z][0-9]"'
        control = f'<input type="{typ}" name="{name}" maxlength="{limit}"{extra}>'
    cls = '' if name in ('name','email','city','postal','scope','frequency') else ' class="span2"'
    return f'<label{cls}>{title}{control}</label>'


def lead(page):
    fr = page['language']=='fr'
    t = lang(fr)
    quote = page['path'] in ('/quote','/fr/soumission')
    data = {f['name']:f for f in QUOTE[page['language']]['fields']}
    if quote:
        title = t('Get a quote','Demander une soumission')
        intro = t('Tell us what you need, where and when. For snow clearing, include any access restrictions and the time your property needs to be ready.','Indiquez les surfaces à dégager, les contraintes d’accès et l’heure à laquelle votre propriété doit être prête.')
        label = t('Request a quote','Envoyer ma demande')
        sets = [(t('Your property','Votre propriété'),['property_type','address','city','postal']),
                (t('Service details','Détails du service'),['scope','frequency','notes','images']),
                (t('Contact details','Coordonnées'),['name','email','phone'])]
        data['notes']['label'] = t('Project notes (at least 10 characters)','Précisions (10 caractères minimum)')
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
    if quote:
        options = list(data['scope']['options'])
        for option in [t('Equipment purchase or rental','Achat ou location d’équipement'),t('Salt and supplies','Sel et fournitures'),t('Other service','Autre service')]:
            options.append({'value':option,'label':option})
        data['scope'] = dict(data['scope'], options=options)
        data['frequency'] = dict(data['frequency'],label=t('Frequency','Fréquence'))
    content = form_start(page,'quote' if quote else 'contact')
    if quote:
        content += f'<aside class="requested" hidden>{t("Request","Demande")} <strong></strong></aside><input type="hidden" name="product">'
    for heading, names in sets:
        content += '<fieldset><legend>'+heading+'</legend><div class="fields">'+''.join(field(data[key],fr) for key in names)+'</div></fieldset>'
    content += form_end(fr,label)
    next_link = link('/contact',t('Contact us','Nous joindre'),fr,'textlink',ARR) if quote else link('/quote',t('Request a quote','Obtenir une soumission'),fr,'textlink',ARR)
    return f"""<main class="leadpage" id="main" tabindex="-1"><div class="wrap lead-grid">
    <div><nav class="crumb"><a href="{local('/',fr)}">{t('Home','Accueil')}</a> / {title}</nav>
    <h1>{title}<span>.</span></h1><p>{intro}</p>
    <aside class="helpline">{CALL}
    <small>{t('Daily in winter, 7 a.m. to 11 p.m. ET','Tous les jours en hiver, de 7 h à 23 h HE')}</small>
    {EMAIL}{next_link}</aside></div>
    {content}</div></main>"""


CUSTOM = {'/':home,'/fr':home,'/contact':lead,'/fr/contact':lead,'/quote':lead,'/fr/soumission':lead}
