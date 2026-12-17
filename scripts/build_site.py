"""Render crawlable pages from the exact catalog deployed by Radar."""
from datetime import date, datetime
from html import escape
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

BASE = 'https://mastrcrak-hub.github.io/radar-mx/'
MARKER = '<!-- RADAR_STATIC_CARDS -->'
MONTHS = 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()
XMLNS = 'http://www.sitemaps.org/schemas/sitemap/0.9'


def human_day(value):
    day = date.fromisoformat(value)
    return f'{day.day} de {MONTHS[day.month-1]} de {day.year}'


def link_for(event):
    return f"eventos/{event['id']}/"


def date_html(event):
    def time_html(value):
        return f'<time datetime="{escape(value)}">{human_day(value)}</time>'
    start = time_html(event['date'])
    end = event.get('endDate')
    return start + (' al ' + time_html(end) if end and end != event['date'] else '')


def active_music(payload, today):
    records = {}
    for event in payload['events']:
        if event.get('type') != 'musica' or not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}', event.get('id', '')):
            continue
        if not all(isinstance(event.get(k), str) and event[k].strip() for k in ('name','venue','source','url','date')):
            continue
        try:
            url = urlsplit(event['url'])
            first = date.fromisoformat(event['date'])
            last = date.fromisoformat(event.get('endDate') or event['date'])
            if url.scheme != 'https' or not url.hostname or url.username or last < first or last < today:
                continue
        except ValueError:
            continue
        records[event['id']] = event
    return sorted(records.values(), key=lambda e:(e['date'],e['name'].casefold()))


def card(event):
    name = escape(event['name'])
    return (f'<article class="event-card"><div class="card-art" style="--bg:#351060;--glow:#ef21d0">'
            f'<div class="date">{date_html(event)}</div></div><div class="card-body">'
            f'<span class="type">MÚSICA · {escape(event["source"])}</span><h3 class="card-title">'
            f'<a href="{link_for(event)}">{name}</a></h3><p class="venue">{escape(event["venue"])}</p>'
            f'<p><a class="details-button" href="{link_for(event)}">Ver ficha ↗</a></p></div></article>')


def page(event):
    name, venue, source, official = (escape(event[k]) for k in ('name','venue','source','url'))
    canonical = BASE + link_for(event)
    description = f'{event["name"]} en {event["venue"]}, CDMX. {human_day(event["date"])}. Consulta la fecha y el enlace oficial.'
    when = event.get('time') or ''
    time_line = f'<p>Hora local: {escape(when[:5])} h</p>' if re.fullmatch(r'\d\d:\d\d(?::\d\d)?', when) else ''
    return (f'<!doctype html><html lang="es-MX"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{name} en CDMX | Radar MX</title><meta name="description" content="{escape(description)}">'
            f'<link rel="canonical" href="{canonical}"><link rel="stylesheet" href="../../styles.css"></head>'
            f'<body><main class="event-page"><nav aria-label="Navegación"><a href="../../">← Radar MX</a></nav>'
            f'<p class="eyebrow">Música · Ciudad de México</p><h1>{name}</h1>'
            f'<p><strong>Fecha:</strong> {date_html(event)}</p>{time_line}'
            f'<p><strong>Recinto:</strong> {venue}</p><a class="event-link" href="{official}" '
            f'rel="noopener">Consultar en {source} ↗</a>'
            f'<p>Confirma horarios, precios y disponibilidad en el enlace oficial.</p>'
            f'<p><a href="../../#results">Ver más conciertos y festivales en CDMX</a></p>'
            f'</main></body></html>')


def build(root, today=None):
    today = today or datetime.now(ZoneInfo('America/Mexico_City')).date()
    catalog = json.loads((root/'data'/'events.json').read_text())
    events = active_music(catalog, today)
    index = root/'index.html'
    template = index.read_text()
    if template.count(MARKER) != 1:
        raise ValueError('No se encontró el bloque estático de la portada')
    sitemap = ET.Element('urlset', {'xmlns': XMLNS})
    def add_url(url):
        ET.SubElement(ET.SubElement(sitemap,'url'),'loc').text = url
    add_url(BASE)
    for event in events:
        path = root / link_for(event) / 'index.html'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(page(event), encoding='utf-8')
        add_url(BASE + link_for(event))
    index.write_text(template.replace(MARKER, '\n'.join(map(card,events)) or '<p>Consulta pronto las próximas fechas.</p>'),encoding='utf-8')
    ET.ElementTree(sitemap).write(root/'sitemap.xml', encoding='utf-8', xml_declaration=True)
    print(f'{len(events)} fichas de conciertos y festivales en el sitemap.')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
