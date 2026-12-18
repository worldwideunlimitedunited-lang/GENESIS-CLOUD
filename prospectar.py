# SPDX-License-Identifier: MIT
"""Busca prospectos reales en fuentes publicas permitidas (OpenStreetMap),
filtrando negocios con contacto publico pero sin sitio web registrado.
No raspa Google Maps ni LinkedIn: usa datos que los propios negocios
publicaron voluntariamente bajo licencia abierta (ODbL)."""
import argparse
import json
import re
import sqlite3
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

MIRRORS = [
    'https://maps.mail.ru/osm/tools/overpass/api/interpreter',
    'https://overpass-api.de/api/interpreter',
]
CATEGORIAS = {
    'dentista': 'amenity"="dentist',
    'abogado': 'office"="lawyer',
    'constructora': 'office"="construction_company',
    'clinica': 'amenity"="clinic',
}

db = sqlite3.connect(Path(__file__).with_name('radar.sqlite'))
db.execute('''CREATE TABLE IF NOT EXISTS prospectos(
    slug TEXT PRIMARY KEY, nombre TEXT, categoria TEXT, ciudad TEXT,
    email TEXT, telefono TEXT, estado TEXT DEFAULT "nuevo", encontrado TEXT)''')


def slugify(text):
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('ascii')
    text = re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')
    return text or 'negocio'


def buscar(categoria, bbox, ciudad, limite=10):
    clave = CATEGORIAS[categoria]
    query = (f'[out:json][timeout:20];'
             f'node["{clave}"]["email"][!"website"]({bbox});'
             f'out center tags {limite};')
    last_error = None
    for mirror in MIRRORS:
        for intento, espera in enumerate((0, 3, 8)):
            if espera:
                time.sleep(espera)
            try:
                req = urllib.request.Request(
                    mirror, data=('data=' + urllib.parse.quote(query)).encode(),
                    headers={'User-Agent': 'Mozilla/5.0 (GenesisResearch/1.0)',
                             'Content-Type': 'application/x-www-form-urlencoded'})
                with urllib.request.urlopen(req, timeout=25) as r:
                    data = json.loads(r.read())
                nuevos = 0
                for el in data.get('elements', []):
                    t = el.get('tags', {})
                    nombre = t.get('name')
                    email = t.get('email') or t.get('contact:email')
                    if not nombre or not email:
                        continue
                    slug = slugify(nombre)
                    with db:
                        cur = db.execute(
                            'INSERT OR IGNORE INTO prospectos(slug, nombre, categoria, ciudad, email, telefono, encontrado) '
                            'VALUES (?,?,?,?,?,?,datetime("now"))',
                            (slug, nombre, categoria, ciudad, email, t.get('phone') or t.get('mobile'), ))
                        nuevos += cur.rowcount
                return nuevos
            except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError,
                    json.JSONDecodeError) as e:
                last_error = e
                continue
    print(f'  sin datos para {categoria}/{ciudad}: {last_error}')
    return 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--categoria', choices=CATEGORIAS, required=True)
    parser.add_argument('--bbox', required=True, help='sur,oeste,norte,este')
    parser.add_argument('--ciudad', required=True)
    parser.add_argument('--limite', type=int, default=10)
    args = parser.parse_args()
    n = buscar(args.categoria, args.bbox, args.ciudad, args.limite)
    print(f'Prospectos nuevos guardados: {n}')
