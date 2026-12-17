"""MusicVibe public event metadata; copy only names, dates, venues, and links."""
import datetime as dt
import hashlib
import html
import json
import re
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

MUSICVIBE = 'https://musicvibe.mx/eventos'
TZ = ZoneInfo('America/Mexico_City')

def download(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'RadarMX/0.4 (public concert calendar links)'})
    with urllib.request.urlopen(req, timeout=15) as res:
        raw = res.read(3000001)
        if len(raw) > 3000000 or urllib.parse.urlsplit(res.url).hostname != urllib.parse.urlsplit(url).hostname:
            raise ValueError('Respuesta inesperada')
        return raw.decode('utf-8-sig')

def musicvibe(raw, today, now):
    records = []
    cards = dict(re.findall(r'<a\b[^>]*href="(/eventos/[a-z0-9-]+)/?"[^>]*>(?:(?!</a>).)*?<h3\b[^>]*>([^<]+)</h3>', raw, re.S))
    blocks = [json.loads(block) for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S)]
    lists = [block['itemListElement'] for block in blocks if isinstance(block, dict) and block.get('@type') == 'ItemList' and 'itemListElement' in block]
    if not lists:
        raise ValueError('Catálogo no reconocido')
    for items in lists:
        for entry in items:
            event = entry.get('item', {})
            if event.get('@type') != 'MusicEvent' or any(x in event.get('eventStatus', '') for x in ('Cancelled', 'Postponed')):
                continue
            url = event.get('url', '')
            if not re.fullmatch(r'https://musicvibe\.mx/eventos/[a-z0-9-]+/?', url):
                continue
            loc = event.get('location', {})
            city = loc.get('address', {}).get('addressLocality', '')
            if city.split(',')[0].casefold().strip() not in ('ciudad de méxico', 'ciudad de mexico', 'cdmx'):
                continue
            start = dt.datetime.fromisoformat(event['startDate']).astimezone(TZ)
            if start.date() < today:
                continue
            path = urllib.parse.urlsplit(url).path.rstrip('/')
            name = html.unescape(cards.get(path, event.get('name', ''))).strip()
            venue = loc.get('name', '')
            if not name or not venue:
                continue
            uid = hashlib.sha256(f'{url}|{start.date()}'.encode()).hexdigest()[:16]
            records.append(dict(id=f'mv-{uid}', name=name, date=start.date().isoformat(), time=start.strftime('%H:%M'),
                                venue=venue, city='Ciudad de México', type='musica', url=url,
                                source='MusicVibe', verifiedAt=now))
    return records

def refresh_public(today, now):
    try:
        yield 'MusicVibe', musicvibe(download(MUSICVIBE), today, now)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f'MusicVibe: fuente no disponible ({type(exc).__name__}).')
        yield 'MusicVibe', None
