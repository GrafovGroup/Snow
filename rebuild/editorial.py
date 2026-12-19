"""Guide copy, source notes and model comparisons for Snow.ca."""
from datetime import date
from html import escape as esc
import json
from pathlib import Path

import seo
from templates import quote_url

CONTENT = Path(__file__).resolve().parent / 'content'
SOURCES = json.loads((CONTENT / 'editorial-sources.json').read_bytes())
MODELS = json.loads((CONTENT / 'snow-blowers.json').read_bytes())
MONTHS = ('janvier février mars avril mai juin juillet août septembre octobre novembre décembre').split()
TOOLS = {
    'blower': '<blower-selector></blower-selector>',
    'cost': '<cost-calculator></cost-calculator>',
    'salt': '<salt-calculator></salt-calculator>',
}


def stamp(raw, fr):
    day = date.fromisoformat(raw)
    formatted = (f'{day.day} {MONTHS[day.month - 1]} {day.year}' if fr else
                 f'{day:%B} {day.day}, {day.year}')
    return f'<time datetime="{day.isoformat()}">{formatted}</time>'


def byline(view):
    published = seo.PAGES[view.path]['post_date']
    fields = [view.link(view.localize('/about'), view.t('By Snow.ca', 'Par Snow.ca'), 'ed-author')]
    if published:
        fields.append(view.t('Published ', 'Publié le ') + stamp(published, view.fr))
    fields.append(view.t('Updated ', 'Mis à jour le ') + stamp(seo.GUIDES_REVISED, view.fr))
    return '<div class="wrap ed-byline">' + ''.join(f'<span>{item}</span>' for item in fields) + '</div>'


def source_link(view, key, short=''):
    row = SOURCES[key]
    title = short or row.get(view.lang, row['title'])
    if view.fr and 'fr' not in row and not key.startswith('fr'):
        title += ' (en anglais)'
    return view.link(row['url'], title, 'ed-source', attrs=' data-source="' + key + '"')


def model_table(view):
    t = view.t
    caption = t('Six snow blowers compared', 'Six souffleuses à comparer')
    headings = t(('Model and code', 'Clearing system', 'Where to try it', 'What to check'),
                 ('Modèle et code', 'Mécanisme', 'Usage à envisager', 'À vérifier'))
    heading = ''.join(f'<th scope="col">{h}</th>' for h in headings)
    records = []
    for item in MODELS:
        name = item['make'] + ' ' + item['name']
        model = name + ' ' + item['code']
        stage = item['stages']
        width = str(item['width']) + t(' in', ' po')
        stage_label = t(f'{stage}-stage', '1 phase' if stage == 1 else f'{stage} phases')
        power, usage, caveat = item[view.lang]
        href = quote_url(view.page, 'snow-blowers', model=model,
                         product=t('Snow blower ', 'Souffleuse ') + model)
        ask = view.link(href, t('Request pricing', 'Demander un prix'), 'ed-ask',
                        attrs=f' data-quote-custom aria-label="{t("Request pricing for", "Demander un prix pour")} {esc(model)}"')
        src = source_link(view, item['source'], 'ARNS Equipment' if item['source'] == 'ariens' else
                          t('Specifications', 'Fiche technique'))
        records.append(f'<tr><th scope="row">{esc(name)}<span>{esc(item["code"])}</span>{ask}</th>'
                       f'<td><strong>{width} · {stage_label}</strong>{esc(power)}{src}</td>'
                       f'<td data-col="{headings[2]}">{esc(usage)}</td>'
                       f'<td data-col="{headings[3]}">{esc(caveat)}</td></tr>')
    note = t('Nominal clearing widths and package contents from the linked listings, checked ',
             'Largeurs nominales et contenu des ensembles selon les fiches consultées le ')
    return (f'<section class="ip-section ed-compare" id="models"><div class="wrap"><h2>{caption}</h2>'
            f'<p>{note}{stamp(SOURCES["e21"]["checked"], view.fr)}.</p>'
            f'<table aria-label="{caption}"><thead><tr>{heading}</tr></thead>'
            f'<tbody>{"".join(records)}</tbody></table></div></section>')


def render(view, guide):
    # The page wrapper has finished loading by the time an article is requested.
    from pages import COPY, feature, table
    t = view.t
    buttons = ''
    if guide.get('comparison'):
        buttons = view.button('#models', t('Compare six models', 'Comparer six modèles'), False)
    intro = view.hero(seo.breadcrumbs(view.path)[-2][1], guide['title'], guide['intro'], guide['image'], buttons)
    parts = ['<article class="ed-guide">', intro, byline(view), TOOLS.get(guide.get('tool'), '')]
    for i, (heading, text, *rows) in enumerate(guide['sections']):
        body = f'<p>{esc(text)}</p>'
        if rows:
            body += table(rows[0], heading)
        parts.append(feature(heading, body))
        if i == 0 and guide.get('comparison'):
            parts.append(model_table(view))
    first = COPY[guide['topics'][0]][view.lang]
    faq = guide.get('faq') or [(first['question'], first['answer'])]
    parts.append(view.faq(faq))
    sources = ''.join(f'<li>{source_link(view, key)}<small>{t("Checked ", "Consulté le ")}'
                      f'{stamp(SOURCES[key]["checked"], view.fr)}</small></li>' for key in guide['sources'])
    parts.append(feature(t('Sources', 'Sources'), f'<ul class="ed-sources">{sources}</ul>', classes='ip-tint'))
    parts.append('</article>')
    links = []
    for url in guide['links']:
        label = seo.GUIDES[url]['title']
        if url.startswith('/fr/') != view.fr:
            label += t(' (in French)', ' (en anglais)')
        links.append((url, label))
    links.extend((seo.NATIONAL[k][view.fr], seo.TOPICS[k][view.fr]) for k in guide['topics'])
    parts.append(view.related(t('Related guides and services', 'Guides et services connexes'), links))
    return ''.join(parts)
