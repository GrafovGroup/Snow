"""Winter operations sources linked directly from the relevant markets."""
from html import escape
import json
from pathlib import Path

SOURCES = {
    'toronto': ('https://www.toronto.ca/services-payments/streets-parking-transportation/road-maintenance/winter-maintenance/levels-of-snow-clearing-service/',
                'Check Toronto’s windrow service for your street. If the plow comes after a driveway visit, ask what a return trip to clear the entrance will cost.'),
    'calgary': ('https://www.calgary.ca/roads/conditions/sanding-plowing-priorities.html',
                'Check Calgary’s priority routes before setting the first visit. Price the loading area separately if deliveries start before the rest of the property opens.'),
    'edmonton': ('https://www.edmonton.ca/transportation/on_your_streets/seasonal-parking-ban',
                 'Check Edmonton’s parking ban phase before asking residents to move cars. Agree on a second pass if vehicles prevent a complete first visit.'),
    'montreal': ('https://montreal.ca/carte-des-operations-de-deneigement',
                 'Use Montréal’s operations map to coordinate vehicle access with street loading. Specify whether a second pass at the garage entrance is included.',
                 'Consultez la carte de Montréal pour coordonner le déplacement des véhicules et le chargement dans la rue. Précisez si un retour devant le garage est inclus.'),
    'quebec': ('https://www.ville.quebec.qc.ca/citoyens/mobilite/stationnement/deneigement/index.aspx',
               'Check Québec City’s parking instructions before scheduling access to a shared driveway. Count each entrance and specify where the snow can be piled.',
               'Consultez les consignes de stationnement de la Ville de Québec avant de planifier le déneigement d’une entrée partagée. Comptez les accès et identifiez les zones de dépôt.'),
    'ottawa': ('https://ottawa.ca/en/parking-roads-and-travel/parking/winter-parking/winter-weather-parking-bans',
               'Check Ottawa’s winter parking notices before arranging access. Agree on where vehicles will go, when the crew can return and how the return is priced.'),
    'mississauga': ('https://www.mississauga.ca/services-and-programs/transportation-and-streets/roads-and-sidewalks/snow-clearing/',
                    'Compare Mississauga’s clearing services with your site plan. Mark the private path from the sidewalk to your door and ask for its own line on the quote.'),
    'winnipeg': ('https://www.winnipeg.ca/services-programs/transportation-roads-parking/road-boulevard-maintenance/know-your-zone-app',
                 'Use Winnipeg’s Know Your Zone tool when coordinating street access. Confirm how the crew prices a lane entrance that needs another pass after plowing.'),
    'hamilton': ('https://www.hamilton.ca/home-neighbourhood/getting-around/streets-sidewalks/sidewalk-snow-clearing',
                 'Check Hamilton’s sidewalk clearing information for your frontage. For a corner property, list the length on each street and any connecting steps.'),
    'surrey': ('https://www.surrey.ca/services-payments/parking-streets-transportation/winter-snow-ice-control-operations',
               'Check Surrey’s winter routes before planning deliveries. Ask for a separate price for ice control where runoff crosses loading ramps or entrances.'),
}

DATA = Path(__file__).parent/'content/snowfall.json'
HISTORY = json.loads(DATA.read_text()) if DATA.is_file() else {}


def note(slug, fr):
    if slug not in SOURCES:
        return ''
    url, *copy = SOURCES[slug]
    label = 'Opérations municipales' if fr else 'City winter operations'
    text = f'<p>{escape(copy[fr])} <a class="pt-source" href="{url}">{label} ↗</a></p>'
    if slug in HISTORY:
        record = HISTORY[slug]
        title = 'Normale annuelle de neige' if fr else 'Historical annual snowfall normal'
        text += (f'<p class="ip-caption">{title} · {escape(record["station"])} · {escape(record["period"])} · '
                 f'<a class="pt-source" href="{escape(record["url"])}">{record["cm"]} cm · ECCC ↗</a></p>')
    return text
