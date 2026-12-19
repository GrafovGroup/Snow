"""Generate Snow.ca inner pages from the public archive and edited bilingual copy."""
from functools import lru_cache
from html import escape as esc
import json
from pathlib import Path
import re
from urllib.parse import urlencode, urlsplit

import seo
import planning
import municipal
import weather as forecasts

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parent / 'archive' / 'content'


def read(name, root=ARCHIVE):
    return json.loads((root / (name + '.json')).read_bytes())


COPY = read('topics', HERE / 'content')
SOURCE = {p['path']: p for group in ('core-pages', 'location-pages', 'tender-pages',
                                     'category-pages', 'editorial-pages') for p in read(group)}
SLUGS = read('local-topics')
IMAGES = read('image-catalog')['images']
# Coordinates from Environment Canada's provincial location directories.
WEATHER = read('weather-links', HERE / 'content')
CREW = read('crew')
CITIES = seo.CITIES
AREAS = seo.PROVINCES
NAMES = seo.TOPICS
VERTICALS = {
    'services': ('Snow removal services', 'Services de déneigement'),
    'equipment': ('Snow equipment', 'Équipement de déneigement'),
    'supplies': ('Winter supplies', 'Fournitures d’hiver'),
    'rentals': ('Equipment rentals', 'Location d’équipement'),
    'insurance': ('Winter insurance', 'Assurance hivernale'),
    'marketplace': ('Equipment marketplace', 'Marché de l’équipement'),
    'weather': ('Snow and weather', 'Neige et météo'),
}
HUBS = {k: '/' + k for k in VERTICALS}
HUBS.update(rentals='/equipment/rentals', weather='/technology/weather-intelligence')
FAMILIES = {t: seo.PAGES['/toronto/' + t]['section'].split()[-1] for t in COPY}
NATIONAL = {p: t for t, urls in seo.NATIONAL.items() for p in urls
            if FAMILIES[t] not in ('weather', 'marketplace')}
CITIES_BY_NAME = sorted(CITIES, key=lambda k: CITIES[k]['name'])
ARROW = ('<svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" fill="none" '
         'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
         '<path d="M4 12h16M13 5l7 7-7 7"/></svg>')


def city_photo(slug):
    return SOURCE['/cities/' + slug]['sections'][0]['images'][0]['src']


def image_src(key):
    return key if key.startswith('/') else IMAGES[key]['src']


def image(key, alt='', eager=False):
    policy = 'fetchpriority="high"' if eager else 'loading="lazy"'
    return f'<img src="{esc(image_src(key))}" alt="{esc(alt)}" {policy} decoding="async">'


def table(rows, caption):
    heads = ''.join(f'<th scope="col">{esc(val)}</th>' for val in rows[0])
    cells = ''.join('<tr><th scope="row">' + esc(r[0]) + '</th>' +
                    ''.join(f'<td>{esc(val)}</td>' for val in r[1:]) + '</tr>' for r in rows[1:])
    return (f'<div class="ip-table" tabindex="0" role="region" aria-label="{esc(caption)}">'
            f'<table><thead><tr>{heads}</tr></thead><tbody>{cells}</tbody></table></div>')


def tables(path):
    return [b['table'] for s in SOURCE[path]['sections'] for b in s['blocks']
            if isinstance(b, dict) and 'table' in b]


def text_list(values):
    return '<ul class="ip-checks">' + ''.join(f'<li>{esc(v)}</li>' for v in values) + '</ul>'


def feature(title, body, aside='', classes=''):
    return (f'<section class="ip-feature {classes}"><div class="wrap ip-columns"><div>'
            f'<h2>{esc(title)}</h2>{aside}</div><div class="ip-prose">{body}</div></div></section>')


def grid(items, cls=''):
    return f'<div class="ip-grid {cls}">' + ''.join(items) + '</div>'


def shelf(heading, items, anchor='', classes=''):
    ident = f' id="{anchor}"' if anchor else ''
    return (f'<section class="ip-section {classes}"{ident}><div class="wrap">'
            f'<h2>{esc(heading)}</h2>{items}</div></section>')


class Interior:
    def __init__(self, page):
        self.page = page
        self.path = page['path']
        self.lang = page['language']
        self.fr = self.lang == 'fr'
        self.en = seo.PAIRS.get(self.path, self.path) if self.fr else self.path
        self.page['faq'] = []
        self.action = self.t('Request a quote', 'Demander une soumission')

    def t(self, en, fr):
        return fr if self.fr else en

    def localize(self, path):
        return seo.PAIRS[path] if self.fr else path

    def city(self, slug):
        return seo.city(slug, self.fr)

    def link(self, url, label, cls='', arrow=False, attrs=''):
        href = esc(seo.fix(url, self.fr))
        return f'<a class="{cls}" href="{href}"{attrs}>{esc(label)}{ARROW if arrow else ""}</a>'

    def button(self, url, label, primary=True):
        return self.link(url, label, 'btn ' + ('primary' if primary else 'light'), primary)

    def quote(self, item='', slug=''):
        args = {}
        if item:
            args['product'] = item
        if slug:
            args['city'] = self.city(slug)
        return self.localize('/quote') + ('?' + urlencode(args) if args else '')

    def crumbs(self):
        chain = seo.breadcrumbs(self.path)
        links = ''.join(self.link(url, label) for url, label in chain[:-1])
        return (f'<nav class="wrap crumbs" aria-label="{self.t("Breadcrumb", "Fil d’Ariane")}">{links}'
                f'<span aria-current="page">{esc(chain[-1][1])}</span></nav>')

    def hero(self, label, heading, intro, photo='', buttons='', place='', alt=''):
        # Keep visible headings and social/structured metadata in sync.
        self.page['heading'] = heading + place
        if not (self.page.get('topic') or self.page.get('city') or self.en.startswith('/tenders/')):
            self.page['description'] = intro
            self.page['title'] = heading + ' | Snow.ca'
        pic = ''
        if photo:
            alt = alt or heading
            self.page.update(image=image_src(photo), image_alt=alt)
            pic = '<div class="ip-photo">' + image(photo, alt, True) + '</div>'
        place_label = f'<span>{esc(place)}</span>' if place else ''
        chunks = f'<div class="ip-actions">{buttons}</div>' if buttons else ''
        return (f'<div class="ip-hero{"" if pic else " ip-simple"}"><div class="wrap">'
                f'<div class="ip-summary"><div class="ip-kicker">{esc(label)}</div>'
                f'<h1>{esc(heading)}{place_label}</h1><p>{esc(intro)}</p>{chunks}</div>{pic}</div></div>')

    def faq(self, pairs):
        if not pairs:
            return ''
        self.page['faq'].extend({'question': q, 'answer': a} for q, a in pairs)
        entries = ''.join(f'<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>' for q, a in pairs)
        return feature(self.t('Common questions', 'Questions fréquentes'), entries, classes='ip-faq')

    def card(self, url, name, intro, img='', label='', attrs=''):
        pic = f'<div class="ip-thumb">{image(img)}</div>' if img else ''
        badge = f'<small>{esc(label)}</small>' if label else ''
        return (f'<a class="ip-card" href="{esc(seo.fix(url, self.fr))}"{attrs}>{pic}'
                f'<div class="ip-card-copy">{badge}<h3>{esc(name)}{ARROW}</h3>'
                f'<p>{esc(intro)}</p></div></a>')

    def local_path(self, slug, topic):
        return self.t('/', '/fr/') + slug + '/' + SLUGS[topic][self.lang]

    def topic_card(self, topic, city='', attrs=''):
        content = COPY[topic]
        url = self.local_path(city, topic) if city else seo.NATIONAL[topic][self.fr]
        return self.card(url, NAMES[topic][self.fr], content[self.lang]['intro'], content['image'], attrs=attrs)

    def related(self, heading, links):
        return shelf(heading, '<div class="ip-links">' + ''.join(
            self.link(p, label, 'ip-row', True) for p, label in links if p != self.path) + '</div>')

    def cta(self, item='', slug=''):
        name = self.city(slug) if slug else ''
        title = (self.t(f'Plan your project in {name}', f'Votre projet à {name}') if name else
                 self.t('Tell us what you need', 'Parlez-nous de votre projet'))
        body = self.t('Share the details of your property, equipment or supply order.',
                      'Précisez vos besoins pour votre propriété, votre équipement ou vos fournitures.')
        return (f'<section class="ip-cta"><div class="wrap"><div><h2>{esc(title)}</h2><p>{body}</p></div>'
                + self.button(self.quote(item, slug), self.action) + '</div></section>')

    def filter(self, prompt, content, options=None, option_label=''):
        select = ''
        if options:
            select = (f'<select aria-label="{esc(option_label)}"><option value="">{esc(option_label)}</option>' +
                      ''.join(f'<option value="{k}">{esc(name)}</option>' for k, name in options) + '</select>')
        empty = self.t('No matches. Try another search.', 'Aucun résultat. Modifiez votre recherche.')
        return (f'<div data-directory><div class="ip-search" hidden>'
                f'<label><svg width="21" height="21" viewBox="0 0 24 24" fill="none" aria-hidden="true" '
                f'stroke="currentColor" stroke-width="1.8"><circle cx="10" cy="10" r="7"/>'
                f'<path d="M15 15l6 6"/></svg><input type="search" aria-label="{esc(prompt)}" '
                f'placeholder="{esc(prompt)}" autocomplete="off"></label>{select}'
                f'<button type="button" hidden>{self.t("Clear","Effacer")}</button></div>'
                f'<p class="ip-count" role="status" data-empty="{empty}" hidden></p>{content}</div>')

    def city_directory(self, topic=''):
        # Every destination is a server-rendered link even with scripts disabled.
        content = city_links(self.fr, topic)
        prompt = self.t('Search by city or province', 'Rechercher une ville')
        regions = [(code, seo.region_name(code, self.fr)) for code in sorted(AREAS)]
        return self.filter(prompt, content, regions, self.t('All regions', 'Toutes les régions'))

    def cities(self):
        title = self.t('Find your city', 'Trouvez votre ville')
        intro = self.t('Explore snow removal, equipment and winter supplies in 80 Canadian cities.',
                       'Demandez une soumission en français dans 80 villes. Neuf villes du Québec proposent aussi des guides locaux en français.')
        hero = self.hero(self.t('City directory', 'Répertoire des villes'), title, intro)
        return hero + '<section class="wrap ip-directory">' + self.city_directory() + '</section>' + self.cta()

    def location(self, slug):
        city = CITIES[slug]
        name = self.city(slug)
        hero = self.hero(seo.region_name(city['province'], self.fr),
                         self.t('Snow services', 'Services de déneigement'),
                         self.t(f'Find a clearing service for your property in {name}, compare equipment or plan a supply order.',
                                f'Trouvez un service pour votre propriété à {name}, comparez l’équipement ou planifiez une commande.'),
                         city_photo(slug), self.button(self.quote(slug=slug), self.action),
                         self.t(' in ', ' à ') + name, self.t(f'Winter in {name}', f'Hiver à {name}'))
        groups = []
        for k, labels in VERTICALS.items():
            topics = [t for t in COPY if FAMILIES[t] == k and self.lang in SLUGS[t]]
            if not topics:
                continue
            links = ''.join(self.link(self.local_path(slug, t), NAMES[t][self.fr], 'ip-row', True,
                                      f' data-item="{k}"') for t in topics)
            groups.append(f'<div class="ip-group" data-group><h3>{labels[self.fr]}</h3>'
                          f'<div class="ip-links">{links}</div></div>')
        directory = self.filter(self.t('Search services and products', 'Rechercher un service ou un produit'),
                                ''.join(groups))
        title = self.t(f'Explore {name}', f'Explorer les options à {name}')
        return hero + forecasts.render(slug=slug, fr=self.fr, compact=True) + shelf(title, directory) + self.local_info(slug) + self.cta(slug=slug)

    def local_info(self, slug, family=''):
        city = CITIES[slug]
        name = self.city(slug)
        areas = ', '.join(city['neighbourhoods'][:-1]) + self.t(' and ', ' et ') + city['neighbourhoods'][-1]
        body = self.t(f'Share your postal code and the closest intersection. Whether you’re in {areas}, '
                      'access for a plow or delivery truck can change from one block to the next.',
                      f'Précisez votre code postal et l’intersection la plus proche. Dans les secteurs de {areas}, '
                      'les accès pour une charrue ou un camion de livraison varient d’une rue à l’autre.')
        if family == 'weather':
            body = f'Conditions can differ across {name}. Check observations near your site in {areas} before planning a visit.'
        elif family == 'marketplace':
            body = f'For a pickup or delivery in {areas}, confirm the nearest intersection and whether the site has space to load a trailer.'
        note = municipal.note(slug, self.fr) if family in ('', 'services', 'weather') else ''
        return feature(self.t(f'Winter in {name}', f'L’hiver à {name}'),
                       f'<p>{esc(body)}</p>' + note,
                       self.link(city['hubs'][self.lang], self.t('All local options', 'Toutes les options locales'),
                                 'ip-more', True) if self.path != city['hubs'][self.lang] else '', 'ip-tint')


    def catalog(self, family):
        title = VERTICALS[family][self.fr]
        introductions = {
            'services': ('From the end of your driveway to a full commercial lot, choose the work you need and request a price for your address.',
                         'De l’entrée résidentielle au stationnement commercial, choisissez les travaux à prévoir et demandez un prix pour votre adresse.'),
            'equipment': ('Compare snow blowers, plows, shovels and attachments by the work you need to do.',
                          'Comparez les souffleuses, les chasse-neige, les pelles et les accessoires selon les travaux à réaliser.'),
            'rentals': ('Choose a machine, then ask about rates, attachments and delivery for your dates.',
                        'Choisissez une machine, puis vérifiez les tarifs, les accessoires et la livraison pour vos dates.'),
            'supplies': ('Compare salt, ice melt, liquid treatments and traction materials. Request a price for bags, pallets or bulk delivery.',
                         'Comparez le sel, les fondants, les solutions liquides et les abrasifs. Demandez un prix en sacs, sur palette ou en vrac.'),
            'insurance': ('Organize winter service contracts, site records and equipment lists for a conversation with a licensed broker.',
                          'Préparez vos contrats, vos registres d’entretien et votre liste d’équipement pour une rencontre avec un courtier autorisé.'),
        }
        related = {
            'services': ('/cities', 'Find your city', 'Trouver votre ville'),
            'equipment': ('/equipment/rentals', 'Explore rentals', 'Voir les locations'),
            'rentals': ('/equipment', 'Compare equipment', 'Comparer l’équipement'),
            'supplies': ('/services/ice-control', 'Explore ice control', 'Contrôle de la glace'),
            'insurance': ('/services/commercial-snow-removal', 'Commercial services', 'Services commerciaux'),
        }
        path, en, fr = related[family]
        hero = self.hero(self.t('Snow.ca / Canada', 'Snow.ca / Canada'), title, introductions[family][self.fr],
                         buttons=self.button(self.localize(path), self.t(en, fr), False))
        cards = [self.topic_card(topic, attrs=' data-item=""') for topic in NAMES if FAMILIES[topic] == family]
        if family == 'insurance' and self.fr:
            cards.append(self.card('/fr/assurance/biens-d-hiver', 'Assurance des biens en hiver',
                                   'Préparez la description des bâtiments et des équipements à examiner avec votre courtier.',
                                   'insurance-winter-property', attrs=' data-item=""'))
        contents = grid(cards)
        if family != 'insurance':
            contents = self.filter(self.t('Search ' + title.lower(), 'Rechercher dans cette section'), contents)
        result = hero + '<section class="wrap ip-directory"><h2 class="ip-sr">' + esc(title) + '</h2>' + contents + '</section>'
        if family == 'insurance':
            return result + feature(self.t('About these guides', 'À propos de ces guides'),
                                    '<p>' + self.t('These guides help you prepare questions. Ask your broker to confirm the coverage, exclusions and limits that apply to your policy.',
                                                   'Ces guides vous aident à préparer vos questions. Demandez à votre courtier de confirmer les garanties, les exclusions et les limites de votre police.') + '</p>',
                                    classes='ip-tint')
        return result + self.cta()

    def comparison(self, topic):
        # Selected archived examples only. Skip legal, operational and safety claims.
        choices = {
            'en': {'snow-removal': 0, 'commercial-snow-removal': 0, 'residential-snow-removal': 0,
                   'snow-shoveling': 0, 'snow-plowing': 0, 'sidewalk-snow-removal': 1,
                   'roof-snow-removal': 0, 'ice-control': 0,
                   'snow-blowers': 0, 'snow-pushers': 0, 'snow-melters': 1,
                   'calcium-chloride': 1, 'magnesium-chloride': 0, 'rock-salt': 1,
                   'brine-deicer': 1, 'skid-steer-rental': 0, 'bobcat-rental': 0,
                   'loader-rental': 1, 'mini-skid-steer-rental': 2, 'snow-plow-truck-rental': 0,
                   'snow-blower-rental': 0, 'salt-spreader-rental': 0},
            'fr': {'snow-removal': 0, 'commercial-snow-removal': 0, 'snow-hauling': 0,
                   'snow-plowing': 0, 'snow-blowers': 0, 'snow-shovels': 0, 'salt-spreaders': 0,
                   'snow-plows': 0, 'sodium-chloride': 0, 'rock-salt': 0, 'brine-deicer': 0},
        }
        number = choices[self.lang].get(topic)
        if number is None:
            return ''
        rows = tables(seo.NATIONAL[topic][self.fr])[number]
        return self.examples(rows)

    def examples(self, rows):
        # No market ranges without dated quotes for the same scope and location.
        if '$' in str(rows) or 'CAD' in str(rows):
            return ''
        heading = self.t('Compare options', 'Comparer les options')
        note = self.t('Examples for planning. Confirm exact specifications with your supplier.',
                      'Exemples pour la planification. Confirmez les caractéristiques du matériel avec votre fournisseur.')
        return feature(heading, table(rows, heading), f'<p class="ip-note">{note}</p>')

    def forecast_url(self, slug=''):
        domain = self.t('weather.gc.ca', 'meteo.gc.ca')
        if slug in WEATHER:
            return f'https://{domain}/{self.lang}/location/index.html?coords={WEATHER[slug]}'
        return f'https://{domain}/canada_{self.lang[0]}.html'

    def detail(self, topic, slug=''):
        family = FAMILIES[topic]
        title, record = NAMES[topic][self.fr], COPY[topic]
        copy = record[self.lang]
        place = self.city(slug) if slug else ''
        national = seo.NATIONAL[topic][self.fr]
        label = VERTICALS[family][self.fr]
        if slug:
            label += '  /  ' + seo.region_name(CITIES[slug]['province'], self.fr)
        informational = family in ('insurance', 'weather', 'marketplace')
        if family == 'weather':
            buttons = self.button(self.forecast_url(slug), 'Check Canada’s weather')
        elif family == 'marketplace':
            buttons = self.button('/marketplace', 'Get marketplace updates')
        elif family == 'insurance':
            buttons = self.button(self.localize('/insurance'), self.t('All insurance guides', 'Guides d’assurance'))
        else:
            action = self.action if family == 'services' else self.t('Request pricing', 'Demander un prix')
            buttons = self.button(self.quote(title, slug), action)
            if slug:
                buttons += self.button(CITIES[slug]['hubs'][self.lang], self.t('Explore ', 'Explorer ') + place, False)
            else:
                buttons += self.button('#locations', self.t('Find your city', 'Trouver votre ville'), False)
        if slug and family in ('services', 'weather'):
            photo, alt = city_photo(slug), self.t(f'Winter in {place}', f'Hiver à {place}')
        else:
            photo, alt = record['image'], title
        body = self.hero(label, title, copy['intro'], photo, buttons,
                         (self.t(' in ', ' à ') + place) if slug else '', alt)
        if family == 'weather':
            body += forecasts.render(slug, topic, self.fr)
        if family == 'marketplace':
            body += feature('Marketplace status', f'<p>There are no active listings on Snow.ca for {esc(place)}. Compare new equipment or check local rental options while the marketplace is in development.</p>',
                            self.link(self.local_path(slug, 'snow-blower-rental'), 'Local snow blower rentals', 'ip-more', True))
        if informational:
            heading = self.t('What to check', 'Points à vérifier')
        else:
            heading = self.t('What to include in your request', 'À préciser dans votre demande')
        related = self.link(national, self.t('National guide', 'Guide national'), 'ip-more', True) if slug else ''
        paragraph = '<p>' + esc(copy['details']) + '</p>'
        if slug:
            paragraph += '<p>' + esc(self.context(slug, family)) + '</p>'
        body += feature(heading, paragraph, related)
        if slug and family != 'insurance':
            body += self.local_info(slug, family)
        if not slug:
            body += self.comparison(topic)
        pairs = [(copy['question'], copy['answer'])]
        if not slug and topic == 'snow-melters':
            pairs.append((
                self.t('What should I include in a snow melter maintenance or repair request?',
                       'Que dois-je préciser pour l’entretien ou la réparation d’une fondeuse à neige?'),
                self.t('Include the make, model, operating hours and location. Describe the issue or the maintenance you need, and ask the supplier to confirm service availability, travel charges and parts lead times.',
                       'Indiquez la marque, le modèle, les heures de fonctionnement et le lieu. Décrivez le problème ou l’entretien souhaité. Demandez au fournisseur de confirmer ses disponibilités, les frais de déplacement et les délais pour les pièces.')))
        if not slug and topic == 'snow-pushers':
            pairs.append((
                self.t('Which loader attachments fit my machine?',
                       'Quels accessoires conviennent à ma chargeuse?'),
                self.t('Send the loader model, coupler type and the width of the narrowest passage. Ask the supplier to check the attachment weight and hydraulic requirements against your machine’s specifications.',
                       'Précisez le modèle de la chargeuse, le type d’attache et la largeur du passage le plus étroit. Demandez au fournisseur de vérifier le poids et les besoins hydrauliques de l’accessoire selon les spécifications de votre chargeuse.')))
        if not informational:
            if slug:
                q = self.t(f'How do I check availability in {place}?', f'Comment vérifier la disponibilité à {place}?')
                a = self.t(f'Include the postal code, the date you need and a description of the site in your request for {title.lower()}. Wait for confirmation of the date and price before scheduling work.',
                           'Dans votre demande, précisez le code postal, la date souhaitée et les caractéristiques du site. Attendez la confirmation de la date et du prix avant de prévoir les travaux.')
            else:
                q = self.t('Can I ask for options in my area?', 'Puis-je demander des options dans ma région?')
                a = self.t('Choose your city below to start a local request. If you cannot find your town, include its name and postal code in the quote form so availability can be checked.',
                           'Choisissez votre ville ci-dessous pour une demande locale. Si votre municipalité ne figure pas dans la liste, indiquez son nom et son code postal dans le formulaire.')
            pairs.append((q, a))
        body += planning.related(self, topic, family, slug)
        body += self.faq(pairs)
        if not slug and not informational:
            body += shelf(self.t('Find your city', 'Trouver votre ville'), self.city_directory(topic), 'locations')
        if slug:
            same = [t for t in COPY if t != topic and FAMILIES[t] == family and self.lang in SLUGS[t]]
            peer = {'ice-control': 'de-icing', 'de-icing': 'ice-control'}.get(topic)
            same = [t for t in same if t != peer][:5] + (['snow-removal'] if family != 'services' else [])
            links = [(self.local_path(slug, t), NAMES[t][self.fr]) for t in same]
            links.append((CITIES[slug]['hubs'][self.lang], self.t('All options in ', 'Toutes les options à ') + place))
            body += self.related(self.t(f'More in {place}', f'À découvrir à {place}'), links)
        return body if informational else body + self.cta(title, slug)

    def context(self, slug, family):
        city = CITIES[slug]
        place = self.city(slug)
        first, second = city['neighbourhoods'][:2]
        if family == 'weather':
            return f'For a site in {first} or {second}, compare the latest forecast for {place} with local observations. Check the issue time on the Environment and Climate Change Canada page.'
        if family == 'insurance':
            return f'For a property in {place}, {city["province"]}, identify the closest intersection, the site boundaries and any shared access. A licensed broker can review the actual documents for the site.'
        if family == 'marketplace':
            return f'For pickup in {place}, agree on a location, loading arrangements and transport costs. The marketplace is in development. You can sign up to receive launch news.'
        snow, temp = city['annualSnowfallCm'], city['winterTemperatureC']
        if family == 'supplies':
            return self.t(f'For delivery in {place}, give the access width, unloading method and storage capacity. Include the product concentration when comparing liquid treatments.',
                          f'Pour une livraison à {place}, précisez la largeur de l’accès, le mode de déchargement et la capacité de stockage. Comparez aussi la concentration des produits liquides.')
        if family in ('rentals', 'equipment'):
            return self.t(f'For equipment in {place}, measure the narrowest gate, note the surface and specify the amount of snow you usually move in one pass.',
                          f'Pour votre équipement à {place}, mesurez le passage le plus étroit, décrivez la surface et précisez la quantité de neige à déplacer par passage.')
        if snow >= 200:
            return self.t(f'With about {snow} cm of snow per year in {place}, space for piles can shrink over the season. Identify a second storage area or ask about off-site hauling.',
                          f'Avec environ {snow} cm de neige par année à {place}, les zones de dépôt peuvent se remplir. Prévoyez un deuxième emplacement ou demandez le transport de la neige.')
        if temp >= -3:
            return self.t(f'In {place}, include any spots where runoff crosses an entrance or pools near a ramp. This helps the team plan for refreezing after a thaw.',
                          f'À {place}, indiquez les endroits où l’eau traverse une entrée ou s’accumule près d’une rampe pour aider l’équipe à prévoir les risques de regel.')
        return self.t(f'For winter service in {place}, specify when your property needs to open after overnight snow. Ask how return visits during a long storm would be handled.',
                      f'Pour les travaux à {place}, indiquez l’heure d’ouverture des lieux après une chute de neige nocturne. Vérifiez comment les retours sont prévus pendant une longue tempête.')

    def tenders(self):
        title = self.t('Snow removal tenders', 'Appels d’offres en déneigement')
        if self.en == '/tenders':
            hero = self.hero(self.t('Public procurement', 'Marchés publics'), title,
                             self.t('Choose a province or territory to find purchasing portals and examples of public buyers. Check the issuing authority for current opportunities and deadlines.',
                                    'Choisissez une province ou un territoire pour trouver les portails d’achat et les organismes publics. Consultez l’organisme responsable pour les offres et les échéances en vigueur.'),
                             'tenders-municipal', self.button('#regions', self.t('Choose a region', 'Choisir une région')))
            codes = sorted([*AREAS, 'NU'], key=lambda code: seo.region_name(code, self.fr))
            links = [(self.localize('/tenders/' + code.lower()), seo.region_name(code, self.fr)) for code in codes]
            regions = '<div class="ip-links">' + ''.join(self.link(p, name, 'ip-row', True)
                                                        for p, name in links) + '</div>'
            body = hero + shelf(self.t('Provinces and territories', 'Provinces et territoires'), regions, 'regions')
        else:
            code = self.path.split('/')[-1].upper()
            region = seo.region_name(code, self.fr)
            source = SOURCE[self.en]
            section = source['sections'][3]
            portal_names = [section['blocks'][i + 1].removesuffix(' (mandatory)') for i, label in enumerate(section['blocks']) if label == '◆ Portal']
            portals = [x['href'] for x in section['links'] if x['href'].startswith('https://')]
            updated = {
                'https://www.ontario.ca/page/find-government-contracts': 'https://ontariotenders.bravosolution.com/esop/nac-host/public/web/about.html',
                'https://www.gov.nl.ca/snb/government-purchasing-agency': 'https://www.gov.nl.ca/ppa/bidding-opportunities/',
                'https://www.seao.ca': 'https://seao.gouv.qc.ca/',
                'https://www.fin.gov.nt.ca/en/services/procurement': 'https://www.fin.gov.nt.ca/en/services/contracting',
                'https://gov.nu.ca/finance/information/procurement': 'https://nni.gov.nu.ca/tendermain',
                'https://vendor.purchasingconnection.ca': 'https://purchasing.alberta.ca/',
            }
            links = [self.link(updated.get(url, url), name, 'ip-row', True) for url, name in zip(portals, portal_names)]
            buyers = [re.sub(r'^\d+ ', '', b['li']) for b in source['sections'][4]['blocks']
                      if isinstance(b, dict) and 'li' in b]
            body = self.hero(self.t('Public procurement', 'Marchés publics'), title + ' — ' + region,
                             self.t('Find snow clearing and winter maintenance opportunities through the purchasing portals below. Confirm deadlines and any changes in the original tender documents.',
                                    'Consultez les portails d’achat pour trouver des contrats d’entretien hivernal. Confirmez les échéances et les modifications dans les documents officiels.'),
                             buttons=self.button(self.localize('/tenders'), self.t('All regions', 'Toutes les régions'), False))
            body += feature(self.t('Where to search', 'Où chercher'), ''.join(links))
            if buyers:
                body += feature(self.t('Public buyers to look for', 'Organismes à rechercher'), text_list(buyers),
                                classes='ip-tint')
        body += planning.tracker(self)
        body += feature(self.t('Before submitting a bid', 'Avant de soumissionner'), text_list([
            self.t('Read the full scope and mark the route boundaries, priority sites and hours of operation.',
                   'Lisez le devis et repérez les limites des circuits, les sites prioritaires et les heures de service.'),
            self.t('Check for a mandatory meeting, site visit, registration step or addendum.',
                   'Vérifiez si une rencontre, une visite ou une inscription est obligatoire et consultez les addendas.'),
            self.t('Match each route with equipment, operators and a backup plan. List any subcontracted work.',
                   'Attribuez les machines, le personnel et une solution de relève à chaque circuit. Précisez la sous-traitance.'),
            self.t('Confirm the required documents, submission channel, closing time and time zone with the buyer.',
                   'Confirmez les pièces requises, le mode de dépôt, l’heure de clôture et le fuseau horaire auprès du donneur d’ouvrage.')]))
        return body + self.faq([(self.t('Where should I submit a bid?', 'Où dois-je déposer ma soumission?'),
                                 self.t('Follow the instructions in the buyer’s tender notice. Snow.ca provides a directory and does not accept bids for public buyers.',
                                        'Suivez les instructions du donneur d’ouvrage. Snow.ca fournit un répertoire et ne reçoit pas de soumissions pour les organismes publics.'))])

    def notices(self):
        title, intro, photo = {
            '/cabinet': (self.t('Your Snow.ca account', 'Votre compte Snow.ca'),
                         self.t('A place to keep winter service requests and visit records together is in development. Sign up to hear when accounts open.',
                                'Un espace pour regrouper vos demandes et vos rapports de visite est en préparation. Inscrivez-vous pour connaître la date d’ouverture.'), 'tech-cabinet'),
            '/marketplace': (self.t('Snow equipment marketplace', 'Marché de l’équipement de déneigement'),
                             self.t('We’re preparing a marketplace for buyers and sellers of snow equipment. Sign up to hear when listings open.',
                                    'Un marché pour acheter et vendre du matériel de déneigement est en préparation. Inscrivez-vous pour connaître la date de lancement.'), 'marketplace-used-equipment-yard'),
            '/crew': (self.t('Snow.ca Crew', 'Équipage Snow.ca'),
                      self.t('A winter workwear collection for operators, property teams and everyone out before the first plow. Get an email when the collection is available.',
                             'Une collection de vêtements d’hiver pour les équipes sur le terrain dès l’aube. Recevez un courriel dès que la collection sera disponible.'), 'crew'),
        }[self.en]
        body = self.hero(self.t('Coming soon', 'À venir'), title, intro, photo)
        body += feature(self.t('Get launch news', 'Recevoir les nouvelles du lancement'), '<notify-form></notify-form>')
        if self.en == '/crew':
            body += shelf(self.t('The collection', 'La collection'), grid([
                f'<div class="ip-card"><div class="ip-thumb">{image(row["img"])}</div><div class="ip-card-copy">'
                f'<h3>{esc(row["name"])}</h3><p>{esc(row["blurb"])}</p></div></div>'
                for row in CREW[self.lang]['cats']], 'ip-four'))
        return body + self.related(self.t('Explore Snow.ca', 'Explorer Snow.ca'), [
            (self.localize(HUBS[k]), VERTICALS[k][self.fr]) for k in ('services', 'equipment', 'rentals')])

    def policy(self):
        # Preserve the dated policy and terms verbatim, including the distinction
        # between the original platform and the new site's actual form handling.
        privacy = self.en == '/privacy'
        original = self.page['sections']
        if privacy:
            notice = self.t('Snow.ca uses Formspree to receive quote requests, contact messages and signups for launch notifications.',
                            'Snow.ca utilise Formspree pour recevoir vos demandes de soumission, vos messages et vos inscriptions aux avis de lancement.')
            body = self.hero('Snow.ca', self.page['heading'], notice)
            purpose = self.t('When you submit a form, Formspree receives your contact details and the information you include. Snow.ca uses these details to respond to your request or send the update you asked for.',
                             'Lorsque vous envoyez un formulaire, Formspree reçoit vos coordonnées et les renseignements que vous fournissez. Snow.ca les utilise pour répondre à votre demande ou vous transmettre l’avis demandé.')
            processing = self.t('Formspree may process and store this information outside Canada, including in the United States. Please leave out sensitive information such as payment details or access codes.',
                                'Formspree peut traiter et conserver ces renseignements à l’extérieur du Canada, notamment aux États-Unis. Évitez de fournir des renseignements sensibles comme des données de paiement ou des codes d’accès.')
            policy = self.link('https://formspree.io/legal/privacy-policy/',
                               self.t('Read Formspree’s privacy policy', 'Lire la politique de confidentialité de Formspree (en anglais)'))
            contact = self.link(self.localize('/contact'), self.t('Ask a privacy question', 'Poser une question sur la confidentialité'), 'ip-more', True)
            body += feature(self.t('How we use your information', 'Utilisation de vos renseignements'),
                            f'<p>{esc(purpose)}</p><p>{esc(processing)}</p><p>{policy}</p>', contact)
            body += feature(self.t('Tools and usage counts', 'Outils et statistiques'),
                '<p>' + self.t('Calculations and postal prefix matching run in your browser. Tender reminders stay in browser storage. Alert selections last for the current page. The weather service requests a city forecast. Maps and backup forecasts may connect directly to Environment and Climate Change Canada.',
                              'Les calculs et la recherche par préfixe postal se font dans votre navigateur. Le suivi des appels d’offres reste dans le navigateur. Les avis météo restent actifs sur la page ouverte. La météo utilise une ville. Les cartes et les prévisions de secours peuvent se connecter directement à Environnement et Changement climatique Canada.') + '</p><p>' +
                self.t('Snow.ca counts page views, search referrals, tool use, phone taps and form steps by page, language, device class and topic. These counters use no tracking cookies and exclude form answers, contact details and IP addresses. Normal server logs are separate. Browser Do Not Track and Global Privacy Control signals disable these counters.',
                       'Snow.ca compte les visites, les arrivées de moteurs de recherche, les calculs, les clics téléphoniques et les étapes des formulaires par page, langue, type d’appareil et sujet. Ces compteurs sans témoins excluent vos réponses, vos coordonnées et votre adresse IP. Les journaux du serveur sont distincts. Les signaux Do Not Track et Global Privacy Control désactivent ces compteurs.') + '</p>')
        else:
            legacy = self.t('The text below dates from May 2026. References to earlier hosting providers, platforms and account features describe the previous website. Confirm current availability and service details in your written quote or agreement.',
                            'Le texte ci-dessous date de mai 2026. Les références aux anciens hébergeurs, aux plateformes et aux fonctions de compte décrivent le site précédent. Confirmez les services et les disponibilités dans votre soumission ou votre entente écrite.')
            body = self.hero('Snow.ca', self.page['heading'], legacy)
        sections = []
        for block in original[1]['blocks']:
            if isinstance(block, dict) and 'h3' in block:
                sections.append((block['h3'], []))
            elif sections:
                sections[-1][1].append(block)
        jump = ''.join(self.link(f'#clause-{i}', title, 'ip-index-link') for i, (title, _) in enumerate(sections, 1))
        nav = f'<nav aria-label="{self.t("Contents", "Sommaire")}">{jump}</nav>'
        intro = next(b['p'] for b in original[0]['blocks'] if isinstance(b, dict) and 'p' in b)
        article = f'<p>{esc(intro)}</p>'
        for i, (title, items) in enumerate(sections, 1):
            article += f'<h2 id="clause-{i}">{esc(title)}</h2>'
            for block in items:
                if isinstance(block, dict) and 'li' in block:
                    article += f'<ul><li>{esc(block["li"])}</li></ul>'
                else:
                    copy = block['p'] if isinstance(block, dict) else block
                    if copy.startswith('- '):
                        article += text_list(copy[2:].split(' - '))
                    else:
                        article += f'<p>{esc(copy)}</p>'
        article = article.replace('</ul><ul>', '')
        article = re.sub(r'([a-z]+@snow\.ca)', r'<a href="mailto:\1">\1</a>', article)
        if privacy:
            headline = self.t('Archived privacy policy · May 22, 2026', 'Politique de confidentialité archivée · 22 mai 2026')
            legacy = self.t('This earlier policy describes the previous website. Its providers, storage locations and retention periods do not describe how the current forms work.',
                            'Cette politique décrit l’ancien site. Les fournisseurs, les lieux de stockage et les durées de conservation qui y figurent ne décrivent pas le fonctionnement des formulaires actuels.')
            return (body + f'<div class="wrap ip-faq ip-directory"><details><summary>{headline}</summary>'
                    f'<p>{esc(legacy)}</p><div class="ip-policy">{nav}<article class="ip-prose">{article}</article>'
                    '</div></details></div>')
        return body + f'<div class="wrap ip-policy">{nav}<article class="ip-prose">{article}</article></div>'

    def about(self):
        body = self.hero(self.t('About Snow.ca', 'À propos de Snow.ca'),
                         self.t('Winter work across Canada', 'L’entretien hivernal au Canada'),
                         self.t('Snow.ca helps homeowners, property teams and contractors plan snow clearing, compare equipment and request supplies in English or French.',
                                'Snow.ca aide les propriétaires, les gestionnaires et les entrepreneurs à planifier le déneigement, à comparer l’équipement et à demander des fournitures en français ou en anglais.'),
                         'about-snow-ca-fleet', self.button(self.localize('/contact'), self.t('Contact us', 'Nous joindre')))
        body += feature(self.t('What happens after you ask?', 'Que se passe-t-il après votre demande?'),
           '<p>' + self.t('Your request goes to Snow.ca at info@snow.ca. Include your city, dates and the work or equipment you need. A city guide gives you planning information. Service area, availability, price and the provider must be confirmed before you book.',
                          'Snow.ca reçoit votre demande à info@snow.ca. Précisez la ville, les dates et les travaux ou le matériel recherchés. Les guides locaux servent à planifier. Confirmez le secteur desservi, la disponibilité, le prix et le fournisseur avant de réserver.') + '</p>')
        body += shelf(self.t('How can we help?', 'Comment pouvons-nous vous aider?'), grid([
            self.card(self.localize(HUBS[k]), VERTICALS[k][self.fr], desc, img)
            for k, desc, img in (
                ('services', self.t('Plan a driveway visit, a commercial route or a seasonal clearing agreement.',
                                    'Planifiez une visite résidentielle, un circuit commercial ou un contrat saisonnier.'), 'service-residential-snow-removal'),
                ('rentals', self.t('Compare machines and attachments for your winter maintenance route.',
                                   'Comparez les machines et les accessoires pour vos travaux d’entretien.'), 'equipment-yard'),
                ('supplies', self.t('Request a price for salt, blended ice melt or a bulk delivery.',
                                    'Demandez un prix pour le sel, les fondants ou une livraison en vrac.'), 'supplies-salt-depot'))]))
        return body + self.related(self.t('Find the right starting point', 'Par où commencer?'),
                                   [(self.localize(p), self.t(en, fr)) for p, en, fr in [
                                       ('/cities', 'Find a city', 'Trouver une ville'),
                                       ('/resources', 'Read the guides', 'Lire les guides'),
                                       ('/tenders', 'Explore public tenders', 'Consulter les appels d’offres')]]) + self.cta()

    def technology(self):
        weather = self.en == '/technology/weather-intelligence'
        cabinet = self.en == '/technology/cabinet'
        dispatch = self.en == '/technology/dispatch'
        if weather:
            title = self.t('Snow forecasts and radar', 'Prévisions de neige et radar')
            intro = self.t('Use Environment and Climate Change Canada for current forecasts, radar and warnings. Select your location on the official weather site.',
                           'Consultez les prévisions, les images radar et les alertes d’Environnement et Changement climatique Canada. Choisissez votre localité sur le site météo officiel.')
            photo = 'tech-weather-radar'
        elif cabinet:
            title, photo = 'Snow.ca operator accounts', 'tech-cabinet'
            intro = 'An operator account can bring site contacts, route notes and visit records together. Sign up for news about upcoming account features.'
        elif dispatch:
            title, photo = 'Planning a snow dispatch route', 'tech-dispatch'
            intro = 'A workable snow route starts with access times, equipment needs and a clear order for visiting properties.'
        else:
            title, photo = self.t('Winter operations', 'Opérations hivernales'), 'technology-dashboard'
            intro = self.t('Plan a route around the forecast, the properties on your list and the records you want after a visit.',
                           'Planifiez une tournée selon les prévisions, les propriétés à visiter et les renseignements à consigner après chaque passage.')
        if weather:
            buttons = self.button(self.forecast_url(),
                                  self.t('Check Canada’s weather', 'Consulter la météo'))
        elif cabinet:
            buttons = self.button('/cabinet', 'Get account updates')
        else:
            buttons = self.button(self.localize('/technology/weather-intelligence'), self.t('Weather resources', 'Ressources météo'))
        body = self.hero(self.t('Technology', 'Technologie'), title, intro, photo, buttons)
        if weather:
            body += forecasts.render(fr=self.fr)
            entries = []
            for city in CITIES_BY_NAME:
                if city not in WEATHER:
                    continue
                entries.append(self.link(self.forecast_url(city), self.city(city), 'ip-row', True))
            if entries:
                body += shelf(self.t('City forecasts', 'Prévisions locales'), '<div class="ip-links">' + ''.join(entries) + '</div>')
        else:
            body += feature(self.t('What to record', 'Éléments à consigner'), text_list([
                self.t('Before the event, record priority entrances, site contacts, gate access and operating hours.',
                       'Avant les précipitations, indiquez les entrées prioritaires, les personnes-ressources, les accès et les heures d’ouverture.'),
                self.t('During the visit, track arrival and departure times, observed conditions and the work completed.',
                       'Pendant la visite, notez les heures d’arrivée et de départ, les conditions observées et les travaux réalisés.'),
                self.t('After the visit, flag blocked areas and assign a time for any return.',
                       'Après la visite, signalez les zones bloquées et prévoyez le prochain passage au besoin.')]))
        links = [(self.localize('/cities'), self.t('City directory', 'Répertoire des villes')),
                 (self.localize('/technology'), self.t('Winter operations', 'Opérations hivernales'))]
        if not self.fr:
            links += [('/technology/dispatch', 'Dispatch planning'), ('/technology/cabinet', 'Operator accounts')]
        links += [(self.localize('/services'), self.t('Snow removal services', 'Services de déneigement'))]
        return body + self.related(self.t('More resources', 'Autres ressources'), links)

    def resources(self):
        if self.path in GUIDES:
            from editorial import render
            return render(self, GUIDES[self.path])
        intros = {
            '/resources': ('Explore practical guides to winter equipment, clearing costs and ice control.',
                           'Explorez les guides de déneigement, les comparatifs de prix et les options de déglaçage.'),
            '/resources/guides': ('Compare snow equipment and materials for the jobs on your winter list.',
                                  'Comparez l’équipement et les produits utiles pour vos travaux d’hiver.'),
            '/resources/cost': ('Build a winter maintenance budget from the work your property needs.',
                                'Préparez votre budget d’entretien hivernal selon les travaux à prévoir.'),
            '/resources/how-to': ('Plan for everyday winter maintenance around the house and on shared paths.',
                                  'Planifiez l’entretien courant autour de la maison et dans les allées communes.'),
            '/resources/comparisons': ('Compare products for icy surfaces by what they contain and how they are sold.',
                                       'Comparez les produits pour surfaces glacées selon leur composition et leur format.'),
        }
        title = seo.breadcrumbs(self.path)[-1][1]
        result = self.hero(self.t('Winter library', 'Bibliothèque d’hiver'), title, intros[self.en][self.fr])
        choices = [self.localize(p) for p in intros if p != '/resources']
        if self.en == '/resources':
            nav = ''.join(self.link(p, seo.breadcrumbs(p)[-1][1], 'ip-guide-link', True) for p in choices)
            result += f'<nav class="wrap ip-guide-links" aria-label="{esc(title)}">{nav}</nav>'
        else:
            choices = [self.path]
        for parent in choices:
            links = [self.card(p, d['title'], d['intro'], d['image']) for p, d in GUIDES.items()
                     if p.startswith(parent + '/')]
            label = (seo.breadcrumbs(parent)[-1][1] if self.en == '/resources' else
                     self.t('Further reading', 'À lire'))
            result += shelf(label, grid(links, 'ip-spotlight' if len(links) == 1 else ''))
        if self.en != '/resources':
            result += self.related(self.t('More resources', 'Autres ressources'),
                                   [(self.localize('/resources'), self.t('All resources', 'Toutes les ressources'))])
        return result

    def content(self):
        if self.page.get('topic'):
            return self.detail(self.page['topic'], self.page['city'])
        if self.page.get('city'):
            return self.location(self.page['city'])
        if self.path in NATIONAL:
            return self.detail(NATIONAL[self.path])
        if self.en == '/tools':
            return planning.hub(self)
        if self.en == '/cities':
            return self.cities()
        if self.en in ('/privacy', '/terms'):
            return self.policy()
        if self.en in ('/crew', '/marketplace', '/cabinet'):
            return self.notices()
        if self.en.startswith('/tenders'):
            return self.tenders()
        if self.en.startswith('/technology'):
            return self.technology()
        if self.en.startswith('/resources'):
            return self.resources()
        if self.en == '/about':
            return self.about()
        if self.path == '/fr/assurance/biens-d-hiver':
            return self.hero('Assurance', 'Assurance des biens en hiver',
                             'Préparez la description de votre bâtiment, de ses équipements et des travaux d’entretien avant votre rencontre avec le courtier.',
                             'insurance-winter-property', self.button('/fr/assurance', 'Guides d’assurance')) + feature(
                'Documents à préparer', text_list(['Plans de toiture et historique des travaux',
                                                   'État des locaux inoccupés et modalités de surveillance',
                                                   'Contrats de déneigement et rapports de visite',
                                                   'Liste des biens et des équipements à examiner avec le courtier']))
        for family, hub in HUBS.items():
            if self.en == hub:
                return self.catalog(family)
        raise KeyError(self.path)


GUIDES = read('guides', HERE / 'content')


def render(page):
    """Render main and populate the working record with its actual FAQ and heading."""
    interior = Interior(page)
    return '<main class="interior" id="main" tabindex="-1">' + interior.crumbs() + interior.content() + '</main>'


@lru_cache(maxsize=None)
def city_links(fr, topic):
    """Render a searchable city list with links to the matching local detail."""
    lang = 'fr' if fr else 'en'
    rows = []
    for slug in CITIES_BY_NAME:
        city = CITIES[slug]
        name, code = seo.city(slug, fr), city['province']
        quote_only = lang not in city['hubs'] or (topic and lang not in SLUGS[topic])
        caption = ' · Soumission' if quote_only else ''
        if quote_only:
            params = {'city': name}
            if topic:
                params.update(topic=topic, product=seo.TOPICS[topic][fr])
            url = '/fr/soumission?' + urlencode(params)
        else:
            url = city['hubs'][lang] if not topic else ('/fr/' if fr else '/') + slug + '/' + SLUGS[topic][lang]
        terms = esc(' '.join([name, code, seo.region_name(code, fr), slug]))
        rows.append(f'<a href="{esc(seo.fix(url, fr))}" data-item="{code}" data-search="{terms}" '
                    f'class="ip-row"><span>{esc(name)} <small>{code}{caption}</small></span>{ARROW}</a>')
    return '<div class="ip-links ip-locations">' + ''.join(rows) + '</div>'
