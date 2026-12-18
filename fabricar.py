# SPDX-License-Identifier: MIT
"""Genera, para cada prospecto nuevo, una landing page, un guion de chatbot
y un reporte de auditoria honesto (sin inventar datos del negocio que no
tenemos). Requiere GEMINI_API_KEY. No envia nada; solo fabrica el activo."""
import json
import os
import re
import sqlite3
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).parent
MODELO = 'gemini-3.8-flash'


def slugify(text):
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('ascii')
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-') or 'negocio'


def _pedir(prompt, api_key, timeout=55):
    req = urllib.request.Request(
        f'https://generativelanguage.googleapis.com/v1beta/models/{MODELO}:generateContent',
        data=json.dumps({'contents': [{'parts': [{'text': prompt}]}]}).encode(),
        headers={'x-goog-api-key': api_key, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read())
    return data['candidates'][0]['content']['parts'][0]['text']


def _con_reintentos(prompt, api_key):
    error = None
    for intento in range(3):
        if intento:
            espera = 35 if isinstance(error, urllib.error.HTTPError) and error.code == 429 else 5
            time.sleep(espera)
        try:
            return _pedir(prompt, api_key)
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as e:
            error = e
    raise error


BASE = ("No inventes servicios especificos que no se confirmen ni datos de "
        "contacto distintos a los dados. Responde SOLO con el contenido "
        "pedido, sin explicaciones ni comillas envolventes.\n")


def generar(lead, api_key):
    comun = (f"Negocio real: {lead['nombre']} | Categoria: {lead['categoria']} | "
             f"Ciudad: {lead['ciudad']} | Telefono: {lead['telefono'] or 'no disponible'} | "
             f"Correo: {lead['email']} | Senal: no tiene sitio web publico registrado.\n")

    landing = _con_reintentos(
        BASE + comun + 'Genera una landing page HTML completa y breve (menos de '
        '120 lineas), profesional, en el idioma mas probable del pais de la '
        'ciudad indicada, con categorias GENERICAS de servicio tipicas de ese '
        'tipo de negocio (deja claro con un comentario HTML que son ejemplos). '
        'Usa solo el telefono y correo dados. Responde solo el HTML.', api_key)

    chatbot = _con_reintentos(
        BASE + comun + 'Genera un guion de exactamente 6 preguntas y respuestas '
        'de atencion al cliente para este tipo de negocio, en texto plano, '
        'formato "Usuario: ... / Bot: ...".', api_key)

    auditoria = _con_reintentos(
        BASE + comun + 'Genera un reporte en markdown de maximo 120 palabras, '
        'honesto y sin exagerar, explicando que se detecto (falta de sitio web '
        'publico) y el beneficio concreto de tener uno. Debe indicar '
        'explicitamente que es un PROTOTIPO de ejemplo, no una auditoria '
        'exhaustiva del negocio real.', api_key)

    return {'landing_html': landing, 'chatbot_script': chatbot, 'auditoria_md': auditoria}


def main():
    api_key = os.environ['GEMINI_API_KEY']
    db = sqlite3.connect(RAIZ / 'radar.sqlite')
    columnas = [c[1] for c in db.execute("PRAGMA table_info(prospectos)")]
    if 'fabricado' not in columnas:
        db.execute('ALTER TABLE prospectos ADD COLUMN fabricado TEXT')

    pendientes = db.execute(
        "SELECT slug, nombre, categoria, ciudad, email, telefono FROM prospectos "
        "WHERE fabricado IS NULL").fetchall()
    print(f'Prospectos pendientes de fabricar: {len(pendientes)}')
    for slug, nombre, categoria, ciudad, email, telefono in pendientes:
        lead = dict(nombre=nombre, categoria=categoria, ciudad=ciudad, email=email, telefono=telefono)
        try:
            activos = generar(lead, api_key)
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError,
                KeyError, json.JSONDecodeError) as e:
            print(f'  {slug}: ERROR fabricando ({e})')
            continue
        carpeta = RAIZ / 'pilotos' / slug
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / 'index.html').write_text(activos['landing_html'], encoding='utf-8')
        (carpeta / 'chatbot.txt').write_text(activos['chatbot_script'], encoding='utf-8')
        (carpeta / 'auditoria.md').write_text(activos['auditoria_md'], encoding='utf-8')
        with db:
            db.execute('UPDATE prospectos SET fabricado = datetime("now") WHERE slug = ?', (slug,))
        print(f'  {slug}: OK -> pilotos/{slug}/')


if __name__ == '__main__':
    main()
