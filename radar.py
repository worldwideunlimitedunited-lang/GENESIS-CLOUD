# SPDX-License-Identifier: MIT
import argparse
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError

topics = {
    'facturas': ('invoice-x/invoice2data', 'microsoft/trocr-base-printed'),
    'audio': ('ggml-org/whisper.cpp', 'openai/whisper-small'),
    'documentos': ('docling-project/docling', 'Qwen/Qwen3-4B'),
}
parser = argparse.ArgumentParser(description='Radar de oportunidades')
parser.add_argument('--resultado', choices=topics)
parser.add_argument('--venta', type=int, choices=[0, 1])
args = parser.parse_args()
if bool(args.resultado) != (args.venta is not None):
    parser.error('Usa --resultado TEMA --venta 0 o 1 juntos')

db = sqlite3.connect(Path(__file__).with_name('radar.sqlite'))
db.execute('CREATE TABLE IF NOT EXISTS historial(fecha, url, valor)')
db.execute('CREATE TABLE IF NOT EXISTS pilotos(fecha, tema, venta)')
now = datetime.now(timezone.utc).isoformat()
if args.resultado:
    with db:
        db.execute('INSERT INTO pilotos VALUES (?,?,?)', (now, args.resultado, args.venta))
    print('Resultado registrado:', args.resultado, args.venta)
    raise SystemExit

def priority(topic):
    wins, total = db.execute('SELECT coalesce(sum(venta),0), count(*) FROM pilotos WHERE tema=?', (topic,)).fetchone()
    return (wins + 1) / (total + 2), total

print('Radar UTC', now, '| Cambios desde la lectura anterior, no ventas')
readings = 0
for topic in sorted(topics, key=priority, reverse=True):
    repo, model = topics[topic]
    score, count = priority(topic)
    print(f'\n{topic}: prioridad {score:.3f} ({count} pilotos)')
    print(f'https://github.com/{repo}/issues | https://huggingface.co/{model}')
    for url, key in [(f'https://api.github.com/repos/{repo}', 'stargazers_count'),
                     (f'https://huggingface.co/api/models/{model}', 'downloads')]:
        try:
            request = Request(url)
            if url.startswith('https://api.github.com/') and os.getenv('GITHUB_TOKEN'):
                request.add_unredirected_header('Authorization', 'Bearer ' + os.environ['GITHUB_TOKEN'])
            with urlopen(request, timeout=12) as response:
                value = int(json.load(response)[key])
        except (URLError, OSError, ValueError, KeyError, TypeError) as error:
            print(key, 'sin datos:', error)
            continue
        previous = db.execute('SELECT valor FROM historial WHERE url=? ORDER BY rowid DESC LIMIT 1', (url,)).fetchone()
        print(key, value, f'({value - previous[0]:+d})' if previous else '(base)')
        if previous is None or previous[0] != value:
            with db:
                db.execute('INSERT INTO historial VALUES (?,?,?)', (now, url, value))
        readings += 1
if not readings:
    raise SystemExit('Sin lecturas nuevas')
