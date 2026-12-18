# SPDX-License-Identifier: MIT
"""Comprueba las 4 credenciales de GENESIS sin imprimir nunca su valor."""
import os
import re
import urllib.error
import urllib.request


def check(name, request_builder):
    try:
        req = request_builder()
        with urllib.request.urlopen(req, timeout=15) as response:
            response.read()
        return True, f'{name}: OK'
    except urllib.error.HTTPError as error:
        return False, f'{name}: FALLO (HTTP {error.code})'
    except Exception as error:
        return False, f'{name}: FALLO ({type(error).__name__})'


results = []

gemini = os.getenv('GEMINI_API_KEY', '')
if gemini:
    results.append(check('Gemini', lambda: urllib.request.Request(
        'https://generativelanguage.googleapis.com/v1beta/models',
        headers={'x-goog-api-key': gemini})))
else:
    results.append((False, 'Gemini: sin configurar'))

kaggle = os.getenv('KAGGLE_API_TOKEN', '')
if kaggle:
    results.append(check('Kaggle', lambda: urllib.request.Request(
        'https://www.kaggle.com/api/v1/datasets/list',
        headers={'Authorization': f'Bearer {kaggle}'})))
else:
    results.append((False, 'Kaggle: sin configurar'))

telegram = os.getenv('TELEGRAM_BOT_TOKEN', '')
if telegram and re.fullmatch(r'[0-9]+:[A-Za-z0-9_-]+', telegram):
    results.append(check('Telegram', lambda: urllib.request.Request(
        f'https://api.telegram.org/bot{telegram}/getMe')))
else:
    results.append((False, 'Telegram: sin configurar o con formato invalido'))

hf = os.getenv('HF_TOKEN', '')
if hf:
    results.append(check('Hugging Face', lambda: urllib.request.Request(
        'https://huggingface.co/api/whoami-v2',
        headers={'Authorization': f'Bearer {hf}'})))
else:
    results.append((False, 'Hugging Face: sin configurar'))

summary = '\n'.join(line for _, line in results)
print(summary)

owner = os.getenv('TELEGRAM_OWNER_ID', '')
if telegram and owner:
    import urllib.parse
    data = urllib.parse.urlencode({'chat_id': owner, 'text': 'Estado de credenciales GENESIS:\n' + summary}).encode()
    try:
        urllib.request.urlopen(urllib.request.Request(
            f'https://api.telegram.org/bot{telegram}/sendMessage', data=data), timeout=15)
    except Exception as error:
        print(f'No se pudo avisar por Telegram: {type(error).__name__}')

if not all(ok for ok, _ in results):
    raise SystemExit(1)
