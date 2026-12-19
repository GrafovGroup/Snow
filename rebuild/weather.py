"""Build the local city index and render bilingual Snow.ca weather panels.

City forecasts come from the ECCC GeoMet citypageweather-realtime collection.
The frozen station index was matched within province to weather-links.json.
GeoNames Canadian prefixes were adapted to the 80 city markets, omitting
rural regions and unresolved matches. The visitor's code stays in the browser.
"""
from html import escape
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'content'


def _read(name):
    return json.loads((DATA / ('weather-' + name + '.json')).read_text(encoding='utf-8'))


MARKETS = json.loads((ROOT.parent / 'archive/content/cities.json').read_text(encoding='utf-8'))
STATIONS = _read('stations')
POINTS = _read('links')
POSTAL = _read('postal')
TOPICS = {
    'snow-forecast': ('Forecast', 'Prévisions'),
    'snow-radar': ('Radar', 'Radar'),
    'snow-alerts': ('Alerts', 'Alertes'),
    'snowfall-accumulation': ('Snowfall', 'Chutes de neige'),
    'storm-tracker': ('Storm tracker', 'Suivi des tempêtes'),
}
ZONES = {
    'ON': 'Toronto', 'QC': 'Toronto', 'BC': 'Vancouver', 'AB': 'Edmonton',
    'SK': 'Regina', 'MB': 'Winnipeg', 'NS': 'Halifax', 'NB': 'Moncton', 'PE': 'Halifax',
    'NL': 'St_Johns', 'YT': 'Whitehorse', 'NT': 'Yellowknife',
}


def _name(slug, fr):
    if fr and slug in ('montreal', 'quebec'):
        return 'Montréal' if slug == 'montreal' else 'Québec'
    return MARKETS[slug]['name']


def build(out):
    """The weather data script has place names, forecast IDs and coarse prefixes only."""
    assert set(MARKETS) == set(STATIONS) == set(POINTS) == set(POSTAL['prefixes'])
    out = Path(out)
    (out / 'assets').mkdir(exist_ok=True, parents=True)
    cities = {}
    by_prefix = {}
    for slug, place in MARKETS.items():
        province = place['province']
        lat, lon = map(float, POINTS[slug].split(','))
        cities[slug] = dict(name=place['name'], fr=_name(slug, True), province=province, lat=lat, lon=lon,
                            tz='America/' + ZONES[province], station=STATIONS[slug])
        for fsa in POSTAL['prefixes'][slug].split():
            assert len(fsa) == 3 and fsa not in by_prefix
            by_prefix[fsa] = slug
    payload = json.dumps(dict(cities=cities, prefixes=by_prefix), ensure_ascii=False, separators=(',', ':'))
    (out / 'assets/weather-data.js').write_text(
        '// Postal prefixes adapted from GeoNames (CC BY 4.0) https://www.geonames.org/\n'
        '// Weather stations from Environment and Climate Change Canada https://eccc-msc.github.io/open-data/en/licence/\n'
        'window.SnowWeatherData=' + payload + ';\n', encoding='utf-8')
    shutil.copyfile(DATA / 'weather-stations.json', out / 'weather-stations.json')
    shutil.copyfile(ROOT / 'server/weather.php', out / 'weather.php')


def render(slug='', topic='', fr=False, compact=False):
    """A city-specific dashboard or a national city selector with offline links."""
    t = lambda en, french: french if fr else en
    city = slug or ('montreal' if fr else 'toronto')
    topic = topic or 'snow-forecast'
    name = escape(_name(city, fr))
    label = t('Snow outlook', 'Aperçu des chutes de neige') if compact else t('Local weather', 'Météo locale')
    forecast = t('https://weather.gc.ca/en/location/', 'https://meteo.gc.ca/fr/location/') + 'index.html?coords=' + POINTS[city]
    radar = t('https://weather.gc.ca/index_e.html', 'https://meteo.gc.ca/index_f.html') + '?layers=radar'
    weathercan = t('https://www.canada.ca/en/mobile/weathercan.html', 'https://www.canada.ca/fr/mobile/meteocan.html')
    licence = 'https://eccc-msc.github.io/open-data/' + t('en', 'fr') + '/licence/'
    select, tabs, notices, expand, postal = '', '', '', '', ''
    if not slug:
        options = ''.join(f'<option value="{s}"{" selected" if s == city else ""}>'
                          f'{escape(_name(s, fr))}, {v["province"]}</option>' for s, v in MARKETS.items())
        select = f"""<div class="wx-pick" hidden>
          <label>{t('City', 'Ville')}<select data-wx-city>{options}</select></label>
          <label>{t('Or postal code', 'Ou code postal')}<input type="search" data-wx-postal maxlength="7" autocapitalize="characters"
            spellcheck="false" autocomplete="off" placeholder="M5V 2T6"></label>
          <button type="button" data-wx-find>{t('Find', 'Trouver')}</button>
          <p data-wx-hint role="status"></p></div>"""
        postal = (f' · {t("Postal areas adapted from", "Régions postales adaptées de")} '
                  '<a href="https://www.geonames.org/">GeoNames</a> '
                  '(<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>)')
    if compact:
        path = t('/technology/weather-intelligence', '/fr/technologie/intelligence-meteo')
        expand = f'<a class="wx-more" data-wx-expand href="{path}?city={city}">{t("Full forecast and radar", "Prévisions et radar")} →</a>'
    else:
        if slug and not fr:
            menu = ''.join(f'<a href="/{city}/{k}"' + (' aria-current="page"' if k == topic else '') +
                           f'>{v[fr]}</a>' for k,v in TOPICS.items())
            tabs = f'<nav class="wx-tabs" aria-label="Weather in {name}">{menu}</nav>'
        else:
            buttons = ''.join(f'<button type="button" aria-pressed="{str(k == topic).lower()}" data-wx-tab="{k}">{v[fr]}</button>'
                              for k,v in TOPICS.items())
            tabs = f'<div class="wx-tabs" role="group" aria-label="{t("Weather views", "Vues météo")}" hidden>{buttons}</div>'
        notices = f"""<div class="wx-notify">
          <button type="button" data-wx-notify aria-pressed="false" hidden>{t('Notify me in this tab', 'Activer les avis dans cet onglet')}</button>
          <p data-wx-note role="status"></p>
          <p>{t('Browser notices check for new alerts every five minutes while this page is open. Background tabs may pause. For ongoing alerts, use', 'Cet onglet vérifie les nouvelles alertes toutes les cinq minutes. En arrière-plan, les avis peuvent être interrompus. Pour rester informé, utilisez')}
          <a href="{weathercan}">{t('WeatherCAN', 'MétéoCAN')}</a>.</p></div>"""
    heading = f'{label} · <span data-wx-name>{name}</span>'
    return f"""<section class="wx{' wx-compact' if compact else ''}" data-wx="{city}" data-topic="{topic}" aria-label="{label}">
      <div class="wrap"><div class="wx-shell">
        <div class="wx-top"><h2>{heading}</h2>{select}</div>
        {tabs}
        <div data-wx-body></div>
        <div class="wx-foot">
          <div class="wx-status"><span role="status" data-wx-status>{t('Check the official forecast for current conditions.', 'Consultez les conditions sur le site officiel.')}</span>
          <button type="button" data-wx-refresh hidden>{t('Refresh', 'Actualiser')}</button></div>
          <div class="wx-links"><a data-wx-official href="{forecast}">{t('Official local forecast', 'Prévisions locales officielles')}</a>
          <a href="{radar}">{t('Canada radar', 'Radar du Canada')}</a>{expand}</div>
          {notices}
          <p class="wx-credit">{t('Data Source', 'Source des données')} · <a href="{licence}">{t('Environment and Climate Change Canada', 'Environnement et Changement climatique Canada')}</a>{postal}</p>
        </div>
      </div></div></section>"""
