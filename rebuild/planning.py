"""Bilingual tools. All inputs stay on the device until a visitor requests a quote."""
from html import escape
from urllib.parse import urlencode

import seo
import templates
import weather

TOOLS = {
    'cost': ('Snow removal costs', 'Coût du déneigement'),
    'blower': ('Snow blower finder', 'Choix de souffleuse'),
    'salt': ('Delivered salt costs', 'Prix du sel livré'),
    'contractors': ('Contractor directories', 'Répertoires municipaux'),
}
GUIDE = '/resources/guides/'
SALT = ['/resources/comparisons/ice-melt-vs-salt', GUIDE+'calcium-vs-rock-salt', '/resources/how-to/remove-ice']
COST = ['/resources/cost/snow-removal-cost', '/resources/cost/snow-cleaning-cost']
BLOWER = [GUIDE+'best-snow-blower', GUIDE+'best-snow-blower-2026', GUIDE+'electric-snow-thrower']


def shortcuts(fr, home=False):
    url = ('/fr/outils' if fr else '/tools') if home else ''
    links = ''.join(f'<a href="{url}#{key}">{names[fr]} <span aria-hidden="true">↗</span></a>'
                    for key, names in TOOLS.items())
    title = 'Outils de planification' if fr else 'Winter planning tools'
    return f'<div class="wrap pt-links">{f"<h2>{title}</h2>" if home else ""}<nav aria-label="{title}">{links}</nav></div>'


def fill(page, body):
    fr = page['language'] == 'fr'
    if '<home-extras>' in body:
        body = body.replace('<home-extras></home-extras>', shortcuts(fr, True) + weather.render(fr=fr, compact=True))
    for marker, key in [('blower-selector', 'blower'), ('cost-calculator', 'cost'), ('salt-calculator', 'salt')]:
        if '<' + marker + '>' in body:
            body = body.replace(f'<{marker}></{marker}>', calculator(page, key))
    return body


def calculator(page, key):
    fr = page['language'] == 'fr'
    def t(en, french):
        return french if fr else en

    def number(field, en, french, minimum='0.01', step='0.01', maximum='100000000'):
        return (f'<label>{t(en, french)}<input data-field="{field}" type="number" required min="{minimum}" '
                f'max="{maximum}" step="{step}" inputmode="{"numeric" if step == "1" else "decimal"}"></label>')

    def choices(field, en, french, options):
        options = ''.join(f'<option value="{code}">{label[fr]}</option>' for code, *label in options)
        return f'<label>{t(en,french)}<select data-field="{field}">{options}</select></label>'

    if key == 'blower':
        description = t('Start with the snow you move most often. Check the machine’s overall width against your narrowest gate and storage door.',
                        'Pensez aux conditions habituelles. Comparez la largeur totale de la machine à celle de votre portail et de votre remise.')
        fields = choices('area', 'Space to clear', 'Surface à dégager', [
            ('small', 'Walkway or small driveway', 'Allée ou petite entrée'),
            ('medium', 'Two-car driveway', 'Entrée pour deux voitures'),
            ('large', 'Long driveway or large yard', 'Longue entrée ou grande cour')])
        fields += choices('snow', 'Typical snow', 'Type de neige', [
            ('light', 'Light, fresh snow', 'Neige fraîche et légère'),
            ('heavy', 'Wet, deep or plow-packed', 'Lourde, profonde ou compactée')])
        fields += choices('ground', 'Ground', 'Terrain', [
            ('paved', 'Level pavement', 'Surface pavée et plane'), ('gravel', 'Gravel or uneven', 'Gravier ou surface inégale'),
            ('slope', 'Sloped', 'En pente')])
        fields += choices('power', 'Power preference', 'Alimentation', [
            ('either', 'Open to either', 'Aucune préférence'),
            ('battery', 'Battery', 'Batterie'), ('gas', 'Gas', 'Essence')])
        button, action = t('Find a machine', 'Choisir une machine'), t('Ask about this class', 'Demander un prix')
        topic = 'snow-blowers'
    elif key == 'cost':
        description = t('Compare two offers in CAD for the same surfaces and snow depth. Include any per-visit extras in the visit rate. Count repeat passes if billed separately.',
                        'Comparez deux offres en dollars canadiens pour les mêmes surfaces et le même seuil de neige. Incluez les suppléments et comptez les retours facturables.')
        fields = (number('visit', 'Price per visit ($)', 'Prix par passage ($)') +
                  number('visits', 'Expected visits', 'Passages prévus', '1', '1', '1000') +
                  number('season', 'Seasonal price ($)', 'Forfait saisonnier ($)') +
                  number('extra', 'Seasonal extras ($, enter 0 if none)', 'Extras du forfait ($, sinon 0)', '0'))
        button, action = t('Compare totals', 'Comparer les totaux'), t('Request service pricing', 'Demander un tarif')
        topic = 'snow-removal'
    else:
        description = t('Enter your supplier’s CAD prices for the same material and tax basis. For a pallet, use the full pallet weight and price as one unit. Include all freight and surcharges for each order.',
                        'Entrez les prix du même produit en dollars canadiens, taxes traitées de la même façon. Pour une palette, utilisez son poids et son prix total. Incluez tous les frais de transport.')
        fields = (number('kg', 'Bag or pallet weight (kg)', 'Poids du sac ou de la palette (kg)') +
                  number('price', 'Price per bag or pallet ($)', 'Prix du sac ou de la palette ($)') +
                  number('weight', 'Tonnes needed', 'Tonnes requises', '0.001', '0.001', '100000') +
                  number('bulk', 'Bulk price per tonne ($)', 'Prix en vrac par tonne ($)') +
                  number('bagFee', 'Bag or pallet delivery ($)', 'Livraison des sacs ou palettes ($)', '0') +
                  number('bulkFee', 'Bulk delivery ($)', 'Livraison en vrac ($)', '0'))
        button, action = t('Compare delivered costs', 'Comparer les coûts livrés'), t('Request a supply quote', 'Demander un prix')
        topic = 'rock-salt'
    if key != 'blower':
        original = page.get('topic') or seo._TOPIC_PATHS.get(page['path'])
        if original and seo.NATIONAL[original][0].startswith('/supplies/' if key == 'salt' else '/services/'):
            topic = original
    href = escape(templates.quote_url(page, topic))
    tip = t('Enable JavaScript for the interactive tool.', 'Activez JavaScript pour utiliser cet outil.')
    return f"""<section id="{key}" class="pt-tool" data-calc="{key}">
      <div class="wrap pt-panel">
        <div><h2>{TOOLS[key][fr]}</h2><p>{description}</p></div>
        <div><noscript>{tip}</noscript>
        <form data-local="{key}" hidden><div class="pt-fields">{fields}</div>
        <button class="btn primary" type="submit">{button}</button></form>
        <div class="pt-result" aria-live="polite" aria-atomic="true"></div>
        <a class="pt-quote" data-quote-custom href="{href}">{action} →</a></div>
      </div></section>"""


def directories(view):
    t = view.t
    regions = [
        ('Ottawa, ON', 'https://ottawa.ca/en/business/permits-and-licences/business-licences/snow-plow-list-licensed-contractors',
         t('Licensed snow plow contractors', 'Entrepreneurs en déneigement titulaires de permis')),
        ('Oakville, ON', 'https://www.oakville.ca/business-development/licences/licensed-contractors/',
         t('General contractor licence list. Check the scope with the town.', 'Registre général des entrepreneurs. Vérifiez la portée du permis auprès de la Ville.')),
        ('Airdrie, AB', 'https://www.airdrie.ca/index.cfm?serviceID=1904',
         t('Private street clearing permits and city contact', 'Permis de déneigement privé des rues et coordonnées de la Ville'))]
    text = t('Use the city’s own records to check the name on a written quote. Confirm the current licence, insurance, route, clearing depth and return policy with the contractor. These municipal sources are independent of Snow.ca.',
             'Consultez les registres municipaux pour vérifier le nom sur la soumission. Confirmez la validité du permis, les assurances, le secteur, le seuil de neige et les retours avec l’entrepreneur. Ces sources sont indépendantes de Snow.ca.')
    entries = ''.join(f'<a href="{url}"><strong>{name} ↗</strong><span>{line}</span></a>' for name, url, line in regions)
    return f'<section id="contractors" class="wrap pt-directory"><h2>{TOOLS["contractors"][view.fr]}</h2><p>{text}</p><div>{entries}</div></section>'


def hub(view):
    title, intro = seo.NEW_PAGES[view.path]
    t = view.t
    body = view.hero(t('Planning tools', 'Outils de planification'), title, intro)
    body += shortcuts(view.fr)
    body += ''.join(calculator(view.page, k) for k in ('cost', 'blower', 'salt'))
    body += directories(view)
    return body + view.related(t('More planning tools', 'Autres outils'), [
        (view.localize('/technology/weather-intelligence'), t('Local forecast, warnings and radar', 'Prévisions, alertes et radar')),
        (view.localize('/tenders')+'#tracker', t('Tender deadline tracker', 'Suivi des appels d’offres')),
        (view.localize('/resources'), t('Browse all guides', 'Tous les guides'))])


def related(view, topic, family, slug):
    if family not in ('supplies', 'services', 'equipment', 'rentals'):
        return ''
    if topic in ('snow-blowers', 'snow-blower-rental'):
        group, calc = BLOWER, 'blower'
    elif family == 'supplies' or topic in ('de-icing', 'ice-control', 'salt-spreaders', 'salt-spreader-rental'):
        group, calc = SALT, 'salt'
    elif family == 'services':
        group, calc = COST, 'cost'
        if topic == 'roof-snow-removal':
            group = [GUIDE+'roof-snow-load'] + group
    elif topic == 'snow-shovels':
        group, calc = [GUIDE+'snow-shovel-buying-guide'], None
    else:
        group, calc = [GUIDE+'snow-plow-buying-guide', COST[1]], None
    links = []
    for en in group:
        target = seo.PAIRS.get(en, en) if view.fr else en
        suffix = ' (en anglais)' if view.fr and target == en else ''
        links.append((target, seo.GUIDES[target]['title'] + suffix))
    if family == 'services':
        links.append((view.localize('/tools')+'#contractors', TOOLS['contractors'][view.fr]))
    if topic in ('de-icing', 'ice-control'):
        other = 'de-icing' if topic == 'ice-control' else 'ice-control'
        links.insert(0, (view.local_path(slug, other) if slug else seo.NATIONAL[other][view.fr], seo.TOPICS[other][view.fr]))
    body = ''
    if calc and not slug and topic not in ('brine-deicer', 'salt-spreaders', 'salt-spreader-rental'):
        body = calculator(view.page, calc)
    elif calc and topic != 'brine-deicer':
        query = '?' + urlencode({'source': view.path, 'city': view.city(slug)}) if slug else ''
        links.insert(0, (view.localize('/tools')+query+'#'+calc, TOOLS[calc][view.fr]))
    return body + view.related(view.t('Compare before you request a quote', 'Comparer avant de demander un prix'), links)


def tracker(view):
    t = view.t
    header = t('Track a tender', 'Suivre un appel d’offres')
    note = t('Save the reference and closing date from the buyer’s notice on this device. Check the notice for the exact time, time zone and addenda. Calendar files mark the day only.',
             'Enregistrez sur cet appareil la référence et la date de clôture de l’avis. Vérifiez l’heure, le fuseau et les addendas auprès de l’acheteur. Le calendrier marque la journée seulement.')
    source = t('https://canadabuys.canada.ca/en/tender-opportunities?current_tab=t&amp;words=snow%20removal',
               'https://achatscanada.canada.ca/fr/occasions-de-marche?current_tab=t&amp;words=d%C3%A9neigement')
    return f"""<section class="pt-tool" id="tracker">
    <div class="wrap pt-panel"><div><h2>{header}</h2><p>{note}</p>
    <a class="pt-quote" href="{source}">{t('Search CanadaBuys', 'Chercher sur AchatsCanada')} ↗</a></div>
    <div><form data-local="tender" hidden><div class="pt-fields">
    <label>{t('Buyer and reference','Acheteur et référence')}<input data-field="ref" maxlength="90" required pattern=".*\\S.*"></label>
    <label>{t('Closing date','Date de clôture')}<input data-field="due" type="date" min="2020-01-01" max="2100-12-31" required></label>
    <label>{t('Notice link (optional)','Lien de l’avis (facultatif)')}<input data-field="url" type="url" maxlength="1024" pattern="https://.+" placeholder="https://"></label></div>
    <button type="submit" class="btn primary">{t('Add tender','Ajouter')}</button></form>
    <noscript>{t('Enable JavaScript to save dates.', 'Activez JavaScript pour enregistrer les dates.')}</noscript>
    <p data-log-status role="status"></p><div data-bids></div></div></div></section>"""
