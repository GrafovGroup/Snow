"""Snow.ca search metadata, canonical paths and WHC release archives.

Source route inventory and localization data are read-only. Paths here are
root-relative, slashless except for the homepage and case-sensitive.
"""
import csv
from html import escape
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit, urlunsplit
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
SERVER = HERE / 'server'
DOCS = HERE.parent / 'docs'
CONTENT = HERE.parent / 'archive/content'
BASE = 'https://snow.ca'
BRAND = 'Snow.ca'
PHONE = '+1-888-471-7669'
PHONE_DISPLAY = '(888) 471 - SNOW (7669)'
PHONE_HREF = 'tel:' + PHONE.replace('-', '')
EMAIL = 'info@snow.ca'
FORMSPREE = 'https://formspree.io/f/xqpbdvav'
# Advance this timestamp for each release. Repeated builds of a given
# release use identical ZIP file times and therefore identical bytes.
RELEASE_TIME = (2026, 12, 19, 20, 30, 0)
# The English and French guides were rewritten for this edition.
GUIDES_REVISED = '2026-12-19'


def _csv(name):
    with (DOCS / (name + '.csv')).open(encoding='utf-8', newline='') as stream:
        yield from csv.DictReader(stream)


def _data(name):
    return json.loads((CONTENT / (name + '.json')).read_text(encoding='utf-8'))


def _fr(path):
    return path == '/fr' or path.startswith('/fr/')


PAGES = {r['path']: r for r in _csv('pages')}
NEW_PAGES = {
    '/tools': ('Snow removal calculators and equipment selector', 'Compare seasonal snow removal quotes, choose a snow blower, calculate salt delivery costs and check contractor directories.'),
    '/fr/outils': ('Calculateurs de déneigement et choix de souffleuse', 'Comparez les contrats de déneigement, choisissez une souffleuse, calculez le prix du sel livré et consultez les répertoires municipaux.'),
}
for path, (title, summary) in NEW_PAGES.items():
    PAGES[path] = dict(path=path, title=title+' | Snow.ca', description=summary, h1=title,
                       section='Planning tools', lang='fr-CA' if _fr(path) else 'en-CA',
                       en_ca=BASE+'/tools', fr_ca=BASE+'/fr/outils', noindex='False',
                       robots=PAGES['/resources']['robots'], post_date='',
                       og_image=BASE+'/images/hero/cost-hub.webp')
INDEXABLE = frozenset(p for p, r in PAGES.items() if r['noindex'] == 'False')
GUIDES = json.loads((HERE / 'content/guides.json').read_text(encoding='utf-8'))
CITIES = _data('cities')
PROVINCES = {p['code']: p for p in _data('provinces')}
TOPICS = {
    'snow-removal': ('Snow removal', 'Déneigement'),
    'commercial-snow-removal': ('Commercial snow removal', 'Déneigement commercial'),
    'residential-snow-removal': ('Residential snow removal', 'Déneigement résidentiel'),
    'snow-plowing': ('Snow plowing', 'Déblaiement de neige'),
    'snow-shoveling': ('Snow shovelling', 'Pelletage de neige'),
    'sidewalk-snow-removal': ('Sidewalk snow removal', 'Déneigement des trottoirs'),
    'de-icing': ('De-icing', 'Déglaçage'),
    'ice-control': ('Ice control', 'Contrôle de la glace'),
    'roof-snow-removal': ('Roof snow removal', 'Déneigement de toiture'),
    'snow-hauling': ('Snow hauling', 'Transport de neige'),
    'snow-blowers': ('Snow blowers', 'Souffleuses à neige'),
    'snow-plows': ('Snow plows', 'Chasse-neige'),
    'snow-shovels': ('Snow shovels', 'Pelles à neige'),
    'salt-spreaders': ('Salt spreaders', 'Épandeurs à sel'),
    'snow-melters': ('Snow melters', 'Fondeuses à neige'),
    'snow-pushers': ('Snow pushers', 'Pousse-neige'),
    'rock-salt': ('Rock salt', 'Sel de déglaçage'),
    'ice-melt': ('Ice melt', 'Fondant à glace'),
    'calcium-chloride': ('Calcium chloride', 'Chlorure de calcium'),
    'magnesium-chloride': ('Magnesium chloride', 'Chlorure de magnésium'),
    'sodium-chloride': ('Sodium chloride', 'Chlorure de sodium'),
    'brine-deicer': ('Brine de-icer', 'Saumure de déglaçage'),
    'deicer': ('De-icer', 'Déglaçant'),
    'traction-grit': ('Traction grit', 'Sable de traction'),
    'snow-blower-rental': ('Snow blower rental', 'Location de souffleuse'),
    'skid-steer-rental': ('Skid steer rental', 'Location de mini-chargeuse'),
    'mini-skid-steer-rental': ('Mini skid steer rental', 'Location de mini-chargeuse compacte'),
    'bobcat-rental': ('Bobcat rental', 'Location de Bobcat'),
    'loader-rental': ('Loader rental', 'Location de chargeuse'),
    'snow-plow-truck-rental': ('Snow plow truck rental', 'Location de camion chasse-neige'),
    'salt-spreader-rental': ('Salt spreader rental', 'Location d’épandeur à sel'),
    'commercial-snow-insurance': ('Commercial snow insurance', 'Assurance commerciale de déneigement'),
    'snow-contractor-insurance': ('Snow contractor insurance', 'Assurance pour entrepreneurs en déneigement'),
    'slip-and-fall-insurance': ('Slip-and-fall insurance', 'Assurance contre les chutes et glissades'),
    'used-snow-equipment': ('Used snow equipment', 'Équipement de déneigement usagé'),
    'snow-equipment-listings': ('Snow equipment listings', 'Annonces d’équipement de déneigement'),
    'snow-forecast': ('Snow forecast', 'Prévisions de neige'),
    'snow-radar': ('Snow radar', 'Radar de neige'),
    'snow-alerts': ('Snow alerts', 'Alertes de neige'),
    'storm-tracker': ('Storm tracker', 'Suivi des tempêtes'),
    'snowfall-accumulation': ('Snowfall accumulation', 'Accumulation de neige'),
}


def city(slug, fr=False):
    if fr and slug in ('montreal', 'quebec'):
        return {'montreal': 'Montréal', 'quebec': 'Québec'}[slug]
    return CITIES[slug]['name']


def region_name(code, fr=False):
    expanded = {'PE': ('Prince Edward Island', 'Île-du-Prince-Édouard'),
                'NL': ('Newfoundland and Labrador', 'Terre-Neuve-et-Labrador'),
                'NT': ('Northwest Territories', 'Territoires du Nord-Ouest'),
                'NU': ('Nunavut', 'Nunavut')}
    if code in expanded:
        return expanded[code][fr]
    return PROVINCES[code]['name_fr' if fr else 'name_en']


def _pairs():
    # French pages usually name their exact English counterpart, including
    # the provincial tender boards. Four directories point one level too high.
    corrected = {
        '/fr/ressources/comparaisons': '/resources/comparisons',
        '/fr/ressources/couts': '/resources/cost',
        '/fr/ressources/guides': '/resources/guides',
        '/fr/ressources/guides-pratiques': '/resources/how-to',
        '/fr/ressources/guides-pratiques/achat-pelle-neige': '/resources/guides/snow-shovel-buying-guide',
    }
    pairs = {}
    for fr, row in PAGES.items():
        if not _fr(fr) or fr == '/fr/assurance/biens-d-hiver':
            continue
        en = corrected.get(fr, urlsplit(row['en_ca']).path or '/')
        if en not in PAGES or en in pairs or _fr(en):
            raise ValueError('Missing or ambiguous English equivalent of ' + fr)
        pairs[fr], pairs[en] = en, fr
    return pairs


PAIRS = _pairs()
TOPIC_SLUGS = _data('local-topics')


def _national(topic):
    if topic.endswith('-rental'):
        path = '/equipment/rentals/' + topic.removesuffix('-rental')
    elif topic in ('used-snow-equipment', 'snow-equipment-listings'):
        path = '/marketplace'
    else:
        path = next((f'/{family}/{topic}' for family in ('services', 'equipment', 'supplies', 'insurance')
                     if f'/{family}/{topic}' in PAGES), '/technology/weather-intelligence')
    return path, PAIRS[path]


NATIONAL = {t: _national(t) for t in TOPICS}
_TOPIC_PATHS = {p: t for t, routes in NATIONAL.items() for p in routes
                if p not in NATIONAL['snow-radar'] + NATIONAL['used-snow-equipment']}
_LOCAL = {f'/{slug}/{t}': (slug, t) for slug in CITIES for t in TOPICS}
_LOCAL.update({PAIRS[p]: value for p, value in _LOCAL.items() if p in PAIRS})


def _repair_routes():
    # Corrections to links in rendered copy, breadcrumbs and service URLs.
    routes = {
        '/merch': '/crew', '/fr/boutique': '/fr/equipage',
        '/marketplace/used-snow-equipment': '/marketplace',
        '/cabinet/account': '/cabinet', '/fr/cabinet/compte': '/fr/cabinet',
        '/insurance/winter-property': '/insurance',
        '/insurance/winter-property-insurance': '/insurance',
        '/fr/assurance/assurance-deneigement-commercial': '/fr/assurance/assurance-commerciale-deneigement',
        '/fr/assurance/assurance-entrepreneur-deneigement': '/fr/assurance/assurance-contracteur-deneigement',
        '/fr/assurance/propriete-hivernale': '/fr/assurance/biens-d-hiver',
        '/resources/how-to/snow-shovel-buying-guide': '/resources/guides/snow-shovel-buying-guide',
    }
    # Confirmed pre-launch crawl errors. Match just these observed typos.
    # Arbitrary numbered paths and future real slugs must stay independent.
    numbered = (
        '/cabinet2',
        '/equipment/rentals/bobcat10',
        '/equipment/rentals/mini-skid-steer9',
        '/equipment/rentals/skid-steer8',
        '/equipment/rentals/snow-blower7',
        '/equipment/rentals6',
        '/equipment/salt-spreaders3',
        '/equipment/snow-blowers0',
        '/equipment/snow-melters4',
        '/equipment/snow-plows1',
        '/equipment/snow-pushers5',
        '/equipment/snow-shovels2',
        '/fr/equipement/chasse-neige1',
        '/fr/equipement/fondeuses-a-neige4',
        '/fr/equipement/location/bobcat3',
        '/fr/equipement/location/mini-chargeuse7',
        '/fr/equipement/pelles-a-neige2',
        '/fr/equipement/pousseurs-a-neige5',
        '/fr/fournitures/chlorure-de-calcium2',
        '/fr/fournitures/chlorure-de-sodium4',
        '/fr/fournitures/fondant-a-glace0',
        '/fr/fournitures/sable-de-traction7',
        '/fr/fournitures/sel-de-deglacage1',
        '/fr/services/controle-de-glace7',
        '/fr/services/deblaiement-de-neige3',
        '/fr/services/deglacage6',
        '/fr/services/deneigement-residentiel2',
        '/fr/services/deneigement0',
        '/fr/services/pelletage-de-neige4',
        '/fr/services/transport-de-neige9',
        '/insurance3',
        '/supplies/calcium-chloride2',
        '/supplies/deicer6',
        '/supplies/ice-melt0',
        '/supplies/rock-salt1',
        '/supplies/sodium-chloride4',
        '/supplies/traction-grit7',
        '/technology/dispatch1',
        '/technology/weather-intelligence0',
    )
    routes.update({p: re.sub(r'[0-9]+$', '', p) for p in numbered})
    routes.update({
        '/services/windrow-clearing': '/services/residential-snow-removal',
        '/services/snowmelter-maintenance-and-repair': '/equipment/snow-melters',
        '/equipment/loader-attachments': '/equipment/snow-pushers',
        '/equipment/snow-machines': '/equipment',
    })
    for issue in _csv('link-issues'):
        if issue['issue'] in ('anchor destination', 'breadcrumb destination', 'Service URL'):
            routes[issue['target']] = issue['expected_target']
        # Former, missing French city alternates lead to the right French
        # national section. They are deliberately not declared translations.
        if issue['issue'] == 'alternate destination' and issue['source'] in _LOCAL:
            routes[issue['target']] = NATIONAL[_LOCAL[issue['source']][1]][1]
    for source, target in routes.items():
        if source in PAGES or target not in PAGES:
            raise ValueError(f'Invalid alias {source} -> {target}')
    return routes


REDIRECTS = _repair_routes()


def _media_aliases():
    """Only the archived fonts and map graphics have static replacements."""
    media = HERE.parent / 'site/_next/static/media'
    aliases = {}
    for file in sorted(media.iterdir()):
        if not re.fullmatch(r'[\w.~\-]+\.(?:woff2|png)', file.name):
            continue
        name = file.name
        if name.startswith('caa3a2e1cccd8315-'):
            name = 'geist.woff2'
        elif name.startswith('797e433ab948586e-'):
            name = 'mono.woff2'
        aliases['/_next/static/media/' + file.name] = '/assets/' + name
    return aliases


MEDIA_ALIASES = _media_aliases()


def other(path):
    """Return an exact translation or a useful directory in the other language."""
    path = urlsplit(path).path.rstrip('/') or '/'
    path = REDIRECTS.get(path, path)
    if path in PAIRS:
        return PAIRS[path]
    if path in _LOCAL:
        return NATIONAL[_LOCAL[path][1]][1]
    while '/' in path:
        path = path.rpartition('/')[0]
        if path in PAIRS:
            return PAIRS[path]
    return '/fr'


def fix(url, fr=False):
    """Repair an internal URL, retaining parameters and fragment identifiers."""
    if not url:
        return url
    parsed = urlsplit(url)
    if parsed.netloc and parsed.netloc.lower() not in ('snow.ca', 'www.snow.ca'):
        return url
    if not parsed.netloc and not parsed.path.startswith('/'):
        return url
    path = parsed.path.rstrip('/') or '/'
    if path.endswith('/index.html') or path == '/index':
        path = path.rpartition('/')[0] or '/'
    elif path.endswith('.html') and path[:-5] in PAGES:
        path = path[:-5]
    path = REDIRECTS.get(path, path)
    query = parsed.query
    if path in ('/quote', '/fr/soumission'):
        args = query.split('&')
        if fr or 'lang=fr' in query.lower().split('&'):
            path = '/fr/soumission'
            query = '&'.join(s for s in args if s.lower() != 'lang=fr')
    return urlunsplit(('', '', path, query, parsed.fragment))


_LABELS = {
    '/': ('Home', 'Accueil'), '/about': ('About us', 'À propos'),
    '/cabinet': ('Account', 'Compte'), '/cities': ('Cities', 'Villes'),
    '/contact': ('Contact us', 'Nous joindre'), '/crew': ('Snow.ca Crew', 'Équipe Snow.ca'),
    '/equipment': ('Equipment', 'Équipement'), '/equipment/rentals': ('Rentals', 'Location'),
    '/insurance': ('Insurance', 'Assurance'), '/marketplace': ('Marketplace', 'Marché'),
    '/privacy': ('Privacy', 'Confidentialité'), '/terms': ('Terms', 'Conditions'),
    '/quote': ('Get a quote', 'Demander une soumission'), '/resources': ('Resources', 'Ressources'),
    '/resources/comparisons': ('Comparisons', 'Comparaisons'), '/resources/cost': ('Costs', 'Coûts'),
    '/resources/guides': ('Buying guides', 'Guides d’achat'),
    '/resources/how-to': ('How-to guides', 'Guides pratiques'),
    '/services': ('Services', 'Services'), '/supplies': ('Supplies', 'Fournitures'),
    '/technology': ('Technology', 'Technologie'),
    '/technology/dispatch': ('Dispatch planning', 'Planification des opérations'),
    '/technology/cabinet': ('Operator accounts', 'Comptes des opérateurs'),
    '/technology/weather-intelligence': ('Weather', 'Météo'),
    '/tools': ('Planning tools', 'Outils de planification'),
    '/tenders': ('Tenders', 'Appels d’offres'),
}


def _label(path):
    fr = _fr(path)
    en = PAIRS.get(path) if fr else path
    if en in _LABELS:
        return _LABELS[en][fr]
    if path in _TOPIC_PATHS:
        return TOPICS[_TOPIC_PATHS[path]][fr]
    if path in _LOCAL:
        return TOPICS[_LOCAL[path][1]][fr]
    if path in GUIDES:
        return GUIDES[path]['title']
    if PAGES[path]['section'] == 'City hubs':
        return city(path.split('/')[-1], fr)
    if PAGES[path]['section'] == 'Regional tenders':
        return region_name(path.split('/')[-1].upper(), fr)
    return PAGES[path]['h1'].rstrip('.')


def breadcrumbs(path):
    """Return the visible breadcrumb trail as (path, label) tuples."""
    fr = _fr(path)
    home = '/fr' if fr else '/'
    if path in _LOCAL:
        city_slug = _LOCAL[path][0]
        hub = '/fr/villes' if fr else '/cities'
        trail = [home, hub, hub + '/' + city_slug, path]
    else:
        parent = path
        trail = []
        while parent:
            if parent in PAGES:
                trail.append(parent)
            parent = parent.rpartition('/')[0]
        if home not in trail:
            trail.append(home)
        trail.reverse()
    return [(p, _label(p)) for p in trail]


# Give a local product, rental or forecast its own summary. The old site used
# the same claim about dispatched crews for all 41 topics in every city.
_SUMMARIES = {
    'services': ('Review clearing options, site access and service schedules. Request a quote for your property.',
                 'Comparez les options, les horaires et les conditions d’accès. Demandez une soumission pour votre propriété.'),
    'equipment': ('Compare equipment types and features for your property. Ask about pricing and availability.',
                  'Comparez les modèles et les caractéristiques selon votre terrain. Demandez les prix et les disponibilités.'),
    'rentals': ('Compare rental periods and equipment options. Ask about rates and availability for your dates.',
                'Comparez les durées de location et les modèles. Vérifiez les tarifs et la disponibilité pour vos dates.'),
    'supplies': ('Compare winter maintenance products and quantities. Ask about pricing for your site.',
                 'Comparez les produits d’entretien hivernal et les quantités. Demandez un prix pour votre site.'),
    'insurance': ('Review coverage questions, contract documents and winter maintenance records to discuss with your broker.',
                  'Préparez les questions, les contrats et les registres d’entretien hivernal à examiner avec votre courtier.'),
    'weather': ('Check local conditions and find Canadian weather resources for planning your next snow clearing visit.', ''),
    'marketplace': ('Explore equipment options and find out how to get updates when the marketplace opens.', ''),
}

# Paired summaries for entrances with seasonal counts or conflicting service
# claims in the archived metadata. Rebuild-specific page overrides win.
_INTRO = {
    '/': ('Snow removal, equipment and supplies in Canada',
          'Explore snow removal, ice control, equipment, rentals and winter supplies across 80 Canadian cities. Request a quote for your property.'),
    '/fr': ('Déneigement, équipement et fournitures au Canada',
            'Explorez les services de déneigement et de déglaçage, la location et les fournitures d’hiver au Canada. Demandez une soumission en français.'),
    '/about': ('About Snow.ca', 'Learn how Snow.ca helps Canadians compare snow removal, ice control, equipment and supplies for winter maintenance.'),
    '/fr/a-propos': ('À propos de Snow.ca', 'Découvrez comment Snow.ca aide les Canadiens à comparer les services de déneigement, les équipements et les fournitures d’hiver.'),
    '/contact': ('Contact Snow.ca', f'Call {PHONE_DISPLAY} or email {EMAIL} about snow removal, equipment, supplies or a quote request.'),
    '/fr/contact': ('Joindre Snow.ca', f'Appelez au {PHONE_DISPLAY} ou écrivez à {EMAIL} au sujet du déneigement, de l’équipement ou d’une soumission.'),
    '/privacy': ('Privacy policy', 'Learn what information Snow.ca collects through this website, how it is used and how to ask a privacy question.'),
    '/fr/confidentialite': ('Politique de confidentialité', 'Découvrez quels renseignements Snow.ca recueille sur son site, leur utilisation et comment poser une question sur la confidentialité.'),
    '/terms': ('Terms of use', 'Read the terms for using Snow.ca, reviewing site information and submitting a request for a quote.'),
    '/fr/conditions': ('Conditions d’utilisation', 'Consultez les conditions d’utilisation du site Snow.ca pour la consultation des renseignements et les demandes de soumission.'),
    '/crew': ('Snow.ca Crew', 'Find out about Snow.ca Crew and planned winter workwear for snow removal teams.'),
    '/fr/equipage': ('Équipe Snow.ca', 'Découvrez le projet de vêtements de travail d’hiver de Snow.ca pour les équipes de déneigement.'),
    '/technology/dispatch': ('Snow removal dispatch', 'Explore how forecast updates, site access and snow accumulation affect winter service schedules.'),
    '/technology/cabinet': ('Snow operator portal', 'Explore proposed operator tools for managing snow clearing schedules and keeping site records.'),
    '/cabinet': ('Snow.ca account updates', 'Find out about upcoming account features and sign up for updates.'),
    '/fr/cabinet': ('Actualités du compte Snow.ca', 'Découvrez les fonctionnalités prévues et inscrivez-vous pour recevoir les nouvelles du compte Snow.ca.'),
    '/marketplace': ('Snow equipment marketplace', 'Find out about the upcoming snow equipment marketplace and sign up for launch updates.'),
    '/fr/marche': ('Marché de l’équipement de déneigement', 'Découvrez le projet de marché et inscrivez-vous pour connaître la date de lancement.'),
    '/tenders': ('Snow removal tenders in Canada', 'Find provincial and territorial procurement sites for public snow removal and winter maintenance contracts.'),
    '/fr/appels-offres': ('Appels d’offres en déneigement au Canada', 'Consultez les portails provinciaux et territoriaux pour trouver des contrats publics de déneigement et d’entretien hivernal.'),
    '/technology/weather-intelligence': ('Snow forecasts and weather radar in Canada', 'Find Canadian snow forecasts, weather radar and alerts to help plan winter maintenance.'),
    '/fr/technologie/intelligence-meteo': ('Prévisions de neige et radar météo au Canada', 'Consultez les prévisions de neige, le radar et les alertes météo au Canada pour planifier l’entretien hivernal.'),
    '/technology': ('Weather and snow dispatch technology', 'Explore weather information, snow clearing schedules and site records for winter maintenance.'),
    '/fr/technologie': ('Météo et gestion du déneigement', 'Découvrez les outils météo, les horaires de déneigement et les registres d’entretien hivernal.'),
    '/insurance': ('Snow removal insurance in Canada', 'Explore questions about coverage, winter contracts and maintenance records to discuss with an insurance broker.'),
    '/fr/assurance': ('Assurance déneigement au Canada', 'Préparez vos questions sur les garanties, les contrats et les registres de déneigement à examiner avec votre courtier.'),
    '/quote': ('Request a snow removal quote', 'Describe your property, service needs and preferred schedule to request a snow removal quote in Canada.'),
    '/fr/soumission': ('Demande de soumission pour le déneigement', 'Précisez votre type de propriété, les services souhaités et l’horaire pour demander une soumission de déneigement.'),
}


def _search_copy(path):
    if path in GUIDES:
        return GUIDES[path]['title'] + ' | Snow.ca', GUIDES[path]['intro']
    if path in _INTRO:
        title, desc = _INTRO[path]
        return (title if BRAND in title else title + ' | Snow.ca'), desc
    row, fr = PAGES[path], _fr(path)
    section = row['section']
    if path in _LOCAL or path in _TOPIC_PATHS:
        if path in _LOCAL:
            slug, topic = _LOCAL[path]
            place = city(slug, fr) + ', ' + CITIES[slug]['province']
            where = (' à ' if fr else ' in ') + place
        else:
            topic = _TOPIC_PATHS[path]
            where = ' au Canada' if fr else ' in Canada'
        title = TOPICS[topic][fr] + where
        return title + ' | Snow.ca', title + '. ' + _SUMMARIES[section.split()[-1]][fr]
    if section == 'City hubs':
        slug = path.split('/')[-1]
        name = city(slug, fr) + ', ' + CITIES[slug]['province']
        if fr:
            return ('Services de déneigement à ' + name + ' | Snow.ca',
                    f'Explorez le déneigement, le déglaçage, l’équipement et les fournitures à {name}. Demandez une soumission en français.')
        return ('Snow services in ' + name + ' | Snow.ca',
                f'Explore snow removal, ice control, equipment, supplies and rentals in {name}. Request a quote for your property.')
    if section == 'Regional tenders':
        region = _label(path)
        if fr:
            return (f'Appels d’offres en déneigement — {region} | Snow.ca',
                    f'{region} — Trouvez les portails publics et les renseignements utiles pour répondre aux appels d’offres en entretien hivernal.')
        return (f'Snow removal tenders in {region} | Snow.ca',
                f'Find procurement portals and information for public snow clearing and winter maintenance contracts in {region}.')
    return row['title'].replace('snow.ca', BRAND), row['description'].replace('snow.ca', BRAND)


def _google_verification():
    html = (HERE.parent / 'site/index.html').read_text(encoding='utf-8')
    return re.search(r'name="google-site-verification" content="([^"]+)"', html)[1]


_VERIFICATION = _google_verification()
_IMAGES = _data('image-catalog')
_ALT = {v['src']: v['alt'] for v in _IMAGES['images'].values()}
_SIZES = {x['path']: (x['width'], x['height']) for x in _csv('images')}
# The rebuild replaces the old default social card.
_SIZES.pop('/og-default.webp', None)
with (HERE / 'assets/polar.webp').open('rb') as _hero:
    _header = _hero.read(30)
if _header[8:16] == b'WEBPVP8 ' and _header[23:26] == b'\x9d\x01\x2a':
    _SIZES['/og-default.webp'] = tuple(int.from_bytes(_header[i:i+2], 'little') & 0x3fff for i in (26, 28))


def _image(page):
    path = page['path']
    fr = _fr(path)
    slug = _LOCAL[path][0] if path in _LOCAL else (path.split('/')[-1] if PAGES[path]['section'] == 'City hubs' else None)
    image = page.get('image')
    if isinstance(image, dict):
        image = image.get('src')
    if image:
        image = urlsplit(image).path
    elif slug:
        image = urlsplit(PAGES['/cities/' + slug]['og_image']).path
    elif path in ('/', '/fr'):
        image = '/og-default.webp'
    elif PAGES[path]['section'] == 'Regional tenders':
        image = '/images/hero/tenders-municipal.webp'
    elif path in ('/equipment/rentals', '/fr/equipement/location', '/equipment/rentals/bobcat', '/fr/equipement/location/bobcat'):
        image = '/images/hero/equipment-yard.webp'
    elif path == '/fr/assurance/biens-d-hiver':
        image = '/images/hero/insurance-winter-property.webp'
    else:
        equivalent = PAIRS.get(path, path) if fr else path
        image = urlsplit(PAGES[equivalent]['og_image']).path
    alt = page.get('image_alt') or _ALT.get(image, {}).get('fr' if fr else 'en')
    if not alt and slug:
        place = city(slug, fr)
        alt = f'Paysage hivernal à {place}' if fr else f'Winter in {place}'
    if not alt:
        alt = 'Déneigement au Canada' if fr else 'Snow removal in Canada'
    return image, alt


def _faq(page):
    pairs = page.get('faq')
    if pairs is None:
        pairs = [b for s in page.get('sections', []) for b in s.get('blocks', [])
                 if isinstance(b, dict) and 'question' in b and 'answer' in b]
    if isinstance(pairs, dict):
        pairs = pairs.items()
    for item in pairs:
        if isinstance(item, dict):
            q = item.get('question') or item.get('q')
            a = item.get('answer') or item.get('a')
        else:
            q, a = item
        if q and a:
            yield {'@type': 'Question', 'name': q.replace('**', '').strip(),
                   'acceptedAnswer': {'@type': 'Answer', 'text': a.replace('**', '').strip()}}


def _graph(page, title, description, image):
    path = page['path']
    row, url = PAGES[path], BASE + path
    lang, section = row['lang'], row['section']
    publisher = {'@id': BASE + '/#organization'}
    org = {'@type': 'Organization', **publisher, 'name': BRAND, 'url': BASE + '/',
           'logo': BASE + '/assets/logo.svg', 'telephone': PHONE, 'email': EMAIL,
           'contactPoint': {'@type': 'ContactPoint', 'contactType': 'customer service',
                            'telephone': PHONE, 'email': EMAIL, 'availableLanguage': ['en-CA', 'fr-CA'], 'areaServed': 'CA'}}
    site = {'@type': 'WebSite', '@id': BASE + '/#website', 'name': BRAND, 'url': BASE + '/',
            'publisher': publisher, 'inLanguage': ['en-CA', 'fr-CA']}
    web = {'@type': 'WebPage', '@id': url + '#webpage', 'url': url, 'name': title,
           'description': description, 'inLanguage': lang, 'image': image, 'publisher': publisher,
           'isPartOf': {'@id': site['@id']}}
    graph = [org, site, web]
    trail = breadcrumbs(path)
    if len(trail) > 1:
        web['breadcrumb'] = {'@id': url + '#breadcrumb'}
        graph.append({'@type': 'BreadcrumbList', **web['breadcrumb'], 'itemListElement': [
            {'@type': 'ListItem', 'position': i, 'name': label, 'item': BASE + dest}
            for i, (dest, label) in enumerate(trail, 1)]})
    entity = None
    if section == 'Articles':
        entity = {'@type': 'Article', 'headline': page.get('heading') or title, 'author': publisher,
                  'publisher': publisher, 'inLanguage': lang, 'dateModified': GUIDES_REVISED}
        if row['post_date']:
            entity['datePublished'] = row['post_date']
    elif section in ('City hubs', 'City services', 'City rentals', 'National services', 'National rentals'):
        area = {'@type': 'Country', 'name': 'Canada'}
        if section.startswith('City'):
            slug = _LOCAL[path][0] if path in _LOCAL else path.split('/')[-1]
            area = {'@type': 'City', 'name': city(slug, _fr(path)), 'containedInPlace': {
                '@type': 'AdministrativeArea', 'name': CITIES[slug]['province'], 'containedInPlace': area}}
        service = _label(path) if section != 'City hubs' else TOPICS['snow-removal'][_fr(path)]
        entity = {'@type': 'Service', 'serviceType': service, 'areaServed': area}
    elif section in ('National equipment', 'National supplies'):
        # The old AggregateOffers disagreed with displayed prices on six
        # product pages. No current offer is inferred from informational copy.
        web['@type'] = 'CollectionPage'
    if entity:
        web['mainEntity'] = {'@id': url + '#' + entity['@type'].lower()}
        graph.append({**entity, **web['mainEntity'], 'name': title.removesuffix(' | Snow.ca'),
                      'url': url, 'description': description, 'image': image,
                      'mainEntityOfPage': {'@id': web['@id']}})
    answers = list(_faq(page))
    if answers:
        graph.append({'@type': 'FAQPage', '@id': url + '#faq', 'url': url,
                      'inLanguage': lang, 'mainEntity': answers})
    return {'@context': 'https://schema.org', '@graph': graph}


def _alternates(path):
    if path in PAIRS:
        en, fr = (PAIRS[path], path) if _fr(path) else (path, PAIRS[path])
        return [('en-CA', en), ('fr-CA', fr), ('x-default', en)]
    return []


def head(page):
    """Build inner head HTML. Pass the exact visible Q&A list in page['faq']."""
    path = page['path']
    row, url = PAGES[path], BASE + path
    default_title, default_desc = _search_copy(path)
    title = page.get('title') or default_title
    description = page.get('description') or default_desc
    image_path, alt = _image(page)
    image = BASE + image_path
    tags = ['<meta charset="utf-8">', '<meta name="viewport" content="width=device-width, initial-scale=1">',
            '<title>' + escape(title) + '</title>', f'<link rel="canonical" href="{url}">']
    for lang, route in _alternates(path):
        tags.append(f'<link rel="alternate" hreflang="{lang}" href="{BASE + route}">')
    meta = {
        'description': description, 'robots': row['robots'], 'google-site-verification': _VERIFICATION,
        'og:type': 'article' if row['section'] == 'Articles' else 'website',
        'og:locale': row['lang'].replace('-', '_'), 'og:site_name': BRAND, 'og:url': url,
        'og:title': title, 'og:description': description, 'og:image': image,
        'og:image:alt': alt, 'twitter:card': 'summary_large_image', 'twitter:title': title,
        'twitter:description': description, 'twitter:image': image, 'twitter:image:alt': alt,
    }
    if image_path in _SIZES:
        meta['og:image:width'], meta['og:image:height'] = _SIZES[image_path]
    if image_path.endswith('.webp'):
        meta['og:image:type'] = 'image/webp'
    if path in PAIRS:
        meta['og:locale:alternate'] = PAGES[PAIRS[path]]['lang'].replace('-', '_')
    if row['post_date']:
        meta['article:published_time'] = row['post_date']
    if path in GUIDES:
        meta['article:modified_time'] = GUIDES_REVISED
    for key, value in meta.items():
        attr = 'property' if key.startswith(('og:', 'article:')) else 'name'
        tags.append(f'<meta {attr}="{key}" content="{escape(str(value))}">')
    weather = path in ('/', '/fr', '/quote', '/fr/soumission', '/technology/weather-intelligence',
                       '/fr/technologie/intelligence-meteo') or row['section'] in ('City weather', 'City hubs')
    tags.extend([
        '<link rel="icon" type="image/svg+xml" href="/icon.svg">',
        '<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">',
        '<link rel="manifest" href="/manifest.webmanifest">',
        '<link rel="stylesheet" href="/assets/site.css">',
        '<link rel="stylesheet" href="/assets/interior.css">',
        '<link rel="stylesheet" href="/assets/tools.css">',
    ])
    if path in GUIDES:
        tags.append('<link rel="stylesheet" href="/assets/editorial.css">')
    if weather:
        tags.extend(['<link rel="stylesheet" href="/assets/weather.css">',
                     '<script defer src="/assets/weather-data.js"></script>',
                     '<script defer src="/assets/weather.js"></script>'])
    tags.extend([
        '<script defer src="/assets/tools.js"></script>',
        '<script defer src="/assets/site.js"></script>',
        '<script defer src="/assets/interior.js"></script>',
    ])
    data = json.dumps(_graph(page, title, description, image), ensure_ascii=False, separators=(',', ':'))
    tags.append('<script type="application/ld+json">' + data.replace('<', '\\u003c') + '</script>')
    # Version client assets together to avoid a stale script controlling a new form.
    return re.sub(r'(/assets/[a-z.-]+\.(?:css|js))"', r'\1?v=261219c"', '\n'.join(tags))


def _repair_rules():
    # Group sibling aliases pointing to one destination so the same rule
    # handles all nine Québec city names without matching unknown cities.
    grouped = {}
    for src, dest in sorted(REDIRECTS.items()):
        if not all(re.fullmatch(r'/[a-z0-9/-]+', value) for value in (src, dest)):
            raise ValueError('Unexpected alias path ' + src)
        parent, _, leaf = src[1:].rpartition('/')
        if parent.startswith('fr/') and parent[3:] in CITIES:
            grouped.setdefault((leaf, dest), []).append(parent[3:])
        else:
            yield src[1:], dest
    for (leaf, dest), cities in grouped.items():
        yield 'fr/(?:' + '|'.join(cities) + ')/' + leaf, dest


def htaccess(staging=False):
    """Preview paths locally on a temporary origin. Only production forces TLS."""
    host = '' if staging else (
        'RewriteCond %{HTTPS} !=on [OR]\n'
        r'RewriteCond %{HTTP_HOST} !^snow\.ca$ [NC]' + '\n'
        'RewriteRule ^ https://snow.ca%{REQUEST_URI} [R=301,L,NE]')
    stage = 'Header always set X-Robots-Tag "noindex, nofollow"' if staging else ''
    forms = '' if staging else ' https://formspree.io'
    # A 307 retains the original POST body. Do not forward query parameters
    # or allow the staging vhost to relay requests to the production form.
    legacy = '' if staging else (
        'RewriteCond %{REQUEST_METHOD} =POST\n'
        f'RewriteRule ^api/(?:quote|notify|contact)/?$ {FORMSPREE} [R=307,L,QSD]')
    repairs = '\n'.join(
        f'RewriteRule ^{src}(?:/index\\.html|\\.html|/+)?$ __BASE__{dest} [R=301,L]'
        for src, dest in _repair_rules())
    media = '\n'.join(
        f'RewriteRule ^{re.escape(src[1:])}$ __BASE__{dest} [R=301,L]'
        for src, dest in MEDIA_ALIASES.items())
    template = (SERVER / 'htaccess').read_text(encoding='utf-8')
    return (template.replace('__HOST__', host).replace('__STAGE__', stage)
            .replace('__FORMS__', forms).replace('__LEGACY__', legacy)
            .replace('__MEDIA__', media)
            .replace('__REPAIRS__', repairs).replace('__BASE__', '' if staging else BASE))


def _sitemap():
    sitemap = ET.Element('urlset', {'xmlns': 'http://www.sitemaps.org/schemas/sitemap/0.9',
                                  'xmlns:xhtml': 'http://www.w3.org/1999/xhtml'})
    for path in sorted(INDEXABLE):
        node = ET.SubElement(sitemap, 'url')
        ET.SubElement(node, 'loc').text = BASE + path
        for lang, target in _alternates(path):
            if target in INDEXABLE:
                ET.SubElement(node, 'xhtml:link', rel='alternate', hreflang=lang, href=BASE + target)
    ET.indent(sitemap)
    return ET.tostring(sitemap, encoding='utf-8', xml_declaration=True) + b'\n'


def _guide(fr=False):
    home = '/fr' if fr else '/'
    lines = ['# Snow.ca', '', '> ' + _INTRO[home][1], '',
             ('Pour une soumission, précisez votre ville, le type de propriété et le service souhaité. '
              'Confirmez les prix et les disponibilités avant de réserver.' if fr else
              'For a quote, include the city, property type and service required. '
              'Confirm pricing and availability before booking.'),
             '', '## Répertoires' if fr else '## Directories', '']
    for path in ['/', '/services', '/cities', '/equipment', '/equipment/rentals', '/supplies', '/insurance',
                 '/technology/weather-intelligence', '/tenders', '/tools', '/resources', '/about', '/contact', '/quote']:
        target = PAIRS[path] if fr else path
        lines.append(f'- [{_label(target)}]({BASE}{target})')
    lines.extend(['', '## Services', ''])
    for topic, routes in NATIONAL.items():
        if routes[0].startswith('/services/'):
            lines.append(f'- [{TOPICS[topic][fr]}]({BASE}{routes[fr]})')
    lines.extend(['', '## Guides', ''])
    for path in sorted(GUIDES):
        if fr == _fr(path):
            lines.append(f'- [{_label(path)}]({BASE}{path})')
    lines.extend(['', '## Contact', '', '- ' + PHONE_DISPLAY, '- ' + EMAIL, '',
                  f'- [English]({BASE}/llms.txt)', f'- [Français]({BASE}/fr/llms.txt)',
                  f'- [Sitemap]({BASE}/sitemap.xml)', ''])
    return '\n'.join(lines)


def finalize(out):
    """Add static routing, crawler files and app icons."""
    out = Path(out)
    (out / 'fr').mkdir(parents=True, exist_ok=True)
    (out / '.htaccess').write_text(htaccess(), encoding='utf-8')
    shutil.copyfile(SERVER / '404.html', out / '404.html')
    (out / 'sitemap.xml').write_bytes(_sitemap())
    # Preserve each crawler's public access rules, including the distinction
    # between a section landing page and the child pages below it.
    shutil.copyfile(HERE.parent / 'site/robots.txt', out / 'robots.txt')
    for name in ('llms.txt', 'fr/llms.txt', 'llms-fr.txt'):
        (out / name).write_text(_guide(name != 'llms.txt'), encoding='utf-8')
    manifest = {
        'name': BRAND, 'short_name': BRAND, 'start_url': '/', 'display': 'browser',
        'icons': [{'src': '/icon.svg', 'sizes': 'any', 'type': 'image/svg+xml'},
                  {'src': '/apple-touch-icon.png', 'sizes': '180x180', 'type': 'image/png'}]}
    (out / 'manifest.webmanifest').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')


def package(out):
    """Build reproducible, root-level WHC ZIPs. No source tree or local settings."""
    out = Path(out)
    paths = {}
    required = {'404.html', 'robots.txt', 'sitemap.xml', 'llms.txt', 'fr/llms.txt',
                'llms-fr.txt', 'manifest.webmanifest', 'apple-touch-icon.png', 'favicon.ico', 'icon.svg',
                'og-default.webp', '.htaccess', 'assets/site.css', 'assets/site.js',
                'assets/logo.svg', 'assets/interior.css', 'assets/interior.js', 'assets/mark.svg',
                'assets/reverse.svg', 'assets/geist.woff2', 'assets/mono.woff2'}
    required.update({'metrics.php', 'weather.php', 'weather-stations.json', 'assets/tools.js', 'assets/tools.css',
                     'assets/editorial.css', 'assets/weather-data.js', 'assets/weather.js', 'assets/weather.css', 'assets/weather-map.svg',
                     'assets/polar-640.webp', 'assets/polar-1024.webp'})
    required.update((p[1:] + '/' if p != '/' else '') + 'index.html' for p in PAGES)
    required.update(p[1:] for p in _SIZES if p.startswith('/images/'))
    required.update(dest[1:] for dest in MEDIA_ALIASES.values())
    for path in sorted(out.rglob('*')):
        key = path.relative_to(out).as_posix()
        if path.is_symlink():
            raise ValueError(f'Unexpected symlink in document root: {key}')
        if not path.is_file() or path.name == '.DS_Store':
            continue
        if key not in required and not re.fullmatch(r'assets/[\w-][\w.-]*\.(?:css|js|svg|woff2|png|jpe?g|webp|avif)', key):
            raise ValueError(f'Unexpected file in document root: {key}')
        paths[key] = path
    missing = required.difference(paths)
    if missing:
        raise ValueError(f'Missing public files, including {sorted(missing)[0]}')
    if paths['.htaccess'].read_text(encoding='utf-8') != htaccess():
        raise ValueError('Build the document root again to refresh production rules.')
    archives = []
    with TemporaryDirectory(dir=out.parent) as stage:
        for name in ('Snow-WHC-staging.zip', 'Snow-WHC-production.zip', 'Snow-rules-production.zip'):
            tmp = Path(stage) / name
            entries = ['.htaccess'] if '-rules-' in name else paths
            with ZipFile(tmp, 'w') as z:
                for key in entries:
                    data = paths[key].read_bytes()
                    if key == '.htaccess' and '-staging' in name:
                        data = htaccess(staging=True).encode()
                    info = ZipInfo(key, date_time=RELEASE_TIME)
                    info.create_system = 3
                    info.external_attr = 0o100644 << 16
                    z.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=6)
            with ZipFile(tmp) as z:
                if z.testzip() or z.namelist() != list(entries):
                    raise ValueError('Invalid ZIP ' + name)
            archives.append(tmp)
        return [archive.replace(out.parent / archive.name) for archive in archives]
