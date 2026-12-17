#!/usr/bin/env python3
"""Refresh Radar from official public listings; Ticketmaster is optional."""
import argparse, datetime as dt, json, os, pathlib, urllib.parse, urllib.request
from public_events import refresh_public
from zoneinfo import ZoneInfo

ROOT=pathlib.Path(__file__).resolve().parents[1]
OUT=ROOT/'data'/'events.json'
API='https://app.ticketmaster.com/discovery/v2/events.json'
TZ=ZoneInfo('America/Mexico_City')

def fetch(params):
    url=API+'?'+urllib.parse.urlencode(params)
    req=urllib.request.Request(url,headers={'User-Agent':'RadarMX/0.3 (event listing; official source links)','Accept':'application/json'})
    with urllib.request.urlopen(req,timeout=25) as resp:
        return json.load(resp)

def ticketmaster(key, now, today):
    start=now.strftime('%Y-%m-%dT%H:%M:%SZ')
    collected={}
    # Search in MX and filter by geographic proximity to CDMX. Avoid treating all MX events as local.
    for page in range(3):
        data=fetch({'apikey':key,'countryCode':'MX','classificationName':'music','latlong':'19.4326,-99.1332','radius':35,'unit':'km','startDateTime':start,'size':100,'page':page,'sort':'date,asc'})
        for event in data.get('_embedded',{}).get('events',[]):
            eid=event.get('id'); url=event.get('url'); name=event.get('name'); dates=event.get('dates',{}).get('start',{})
            local_date=dates.get('localDate')
            venues=event.get('_embedded',{}).get('venues',[])
            venue=venues[0] if venues else {}
            city=venue.get('city',{}).get('name','')
            loc=venue.get('location',{})
            try:
                lat=float(loc['latitude']);lon=float(loc['longitude'])
                # Broad CDMX bounding box; 35km radius query still includes neighboring municipalities.
                in_area=19.15<=lat<=19.65 and -99.38<=lon<=-98.90
            except (KeyError,TypeError,ValueError):
                in_area=city.lower() in ('ciudad de méxico','mexico city','méxico d.f.','ciudad de mexico','cdmx')
            if not (eid and url and name and local_date and in_area):continue
            if local_date < today.isoformat():continue
            cls=(event.get('classifications') or [{}])[0]
            seg=cls.get('segment',{}).get('name','')
            if seg.lower() != 'music' or event.get('dates', {}).get('status', {}).get('code') in ('cancelled','postponed'):
                continue
            if any(extra in name.casefold() for extra in ('estacionamiento', 'fastlane', 'sin boleto', 'no incluye boleto')):
                continue
            typ='musica'
            prices=event.get('priceRanges') or []
            minimum=min((p['min'] for p in prices if isinstance(p.get('min'),(float,int))),default=None)
            image=next((im.get('url') for im in event.get('images',[]) if im.get('ratio')=='16_9' and im.get('width',0)>=600),None)
            collected[eid]={'id':'tm-'+eid,'name':name,'type':typ,'date':local_date,'time':dates.get('localTime'),'venue':venue.get('name') or city or 'CDMX','city':city,'priceFrom':minimum,'currency':(prices[0].get('currency') if prices else None),'url':url,'image':image,'source':'Ticketmaster','sourceId':eid,'verifiedAt':now.isoformat(timespec='seconds'),'description':(event.get('info') or '')[:400]}
        if page+1>=data.get('page',{}).get('totalPages',1):break

    return list(collected.values())

def still_current(item, today):
    try:
        date = dt.date.fromisoformat(item.get('endDate') or item['date'])
        verified = dt.date.fromisoformat(item['verifiedAt'][:10])
        return date >= today and verified >= today - dt.timedelta(days=3)
    except (ValueError, KeyError, TypeError):
        return False

def sync(out):
    now = dt.datetime.now(dt.timezone.utc)
    today = now.astimezone(TZ).date()
    previous = json.loads(out.read_text(encoding='utf-8')) if out.exists() else {}
    results = dict(refresh_public(today, now.isoformat(timespec='seconds')))
    key = os.environ.get('TICKETMASTER_API_KEY', '').strip()
    if key:
        try:
            results['Ticketmaster'] = ticketmaster(key, now, today)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            # Never print the requested URL or the secret.
            print(f'Ticketmaster: fuente no disponible ({type(exc).__name__}).')
            results['Ticketmaster'] = None
    if all(items is None for items in results.values()):
        print('Ninguna fuente disponible. Se conserva el último catálogo sin cambiar su fecha.')
        return
    records = {item['id']: item for items in results.values() if items is not None for item in items}
    for item in previous.get('events', []):
        if item.get('source') in results and results[item['source']] is None and still_current(item, today):
            records.setdefault(item['id'], item)
    for item in json.loads((ROOT/'data'/'destacados.json').read_text(encoding='utf-8')):
        if dt.date.fromisoformat(item.get('endDate') or item['date']) >= today:
            records.setdefault(item['id'], item)
    promos = [item for item in previous.get('promos', []) if still_current(item, today)]
    payload = {'generatedAt': now.isoformat(timespec='seconds'),
               'source': ' / '.join(source for source, items in results.items() if items is not None),
               'events': sorted(records.values(), key=lambda e: (max(e['date'], today.isoformat()), e['name'])),
               'promos': promos}
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix('.tmp')
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    tmp.replace(out)
    print(f"{len(records)} eventos, {len(promos)} promociones vigentes. Fuentes: {payload['source']}.")

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=pathlib.Path, default=OUT)
    sync(parser.parse_args().out)
