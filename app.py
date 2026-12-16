import os
import re
import json
import base64
import binascii
import hmac
from flask import Flask, request, jsonify
import requests

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024

# Les cles sont chargees depuis les variables d'environnement (Coolify ou .env local).
from dotenv import load_dotenv
load_dotenv()
MISTRAL_API_KEY = os.getenv('MISTRAL_API_KEY', '')
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY', '')
API_TOKEN = os.getenv('API_TOKEN', '')
REQUIRE_API_TOKEN = os.getenv('REQUIRE_API_TOKEN', 'false').lower() in ('true', '1', 'yes')

PROMPT = '''Extrait les informations de cette facture ou ticket de caisse congolais (RDC).
Retourne UNIQUEMENT un objet JSON valide de la forme :
{
 "vendeur": null, "nif": null, "date": null, "montant": null,
 "numero": null, "code": null,
 "articles": [{"designation": "...", "montant": "0.00"}],
 "confiance": 0.0, "devise": null, "montant_ht": null,
 "tva": null, "taux_tva": null, "montant_paye": null,
 "code_def": null, "numero_def": null
}
Consignes :
- Date YYYY-MM-DD ; montants en chaînes décimales sans séparateur de milliers ; devise CDF ou USD.
- "montant" = total TTC et non montant remis par le client.
- "articles" = montants affichés sur les lignes articles, sans inventer de TVA individuelle.
- NIF, code de vérification DGI et numéro DEF : distingue-les ; retourne null si absents ou illisibles.
- "code" = code de vérification affiché ; "code_def" = code DEF/DGI s'il est distinct ; "numero_def" = numéro de dispositif DEF.
- Ne devine jamais les valeurs absentes. "confiance" est une estimation, pas un score OCR certifié.
'''


def request_api(url, key, payload):
    try:
        response = requests.post(
            url,
            json=payload,
            headers={'Authorization': 'Bearer ' + key},
            timeout=90,
        )
    except requests.RequestException as exc:
        raise RuntimeError('Impossible de joindre le fournisseur: ' + str(exc))
    if not response.ok:
        raise RuntimeError('Erreur fournisseur HTTP %s' % response.status_code)
    return response.json()


def parse_json(text):
    text = text.strip()
    text = re.sub(r'^```(?:json)?\s*|\s*```$', '', text, flags=re.I)
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError('Réponse JSON non objet')
    keys = ['vendeur', 'nif', 'date', 'montant', 'numero', 'code', 'articles',
            'confiance', 'devise', 'montant_ht', 'tva', 'taux_tva',
            'montant_paye', 'code_def', 'numero_def']
    result = {k: data.get(k) for k in keys}
    result['articles'] = result['articles'] if isinstance(result['articles'], list) else []
    return result


def extract_mistral(image_url):
    if not MISTRAL_API_KEY or MISTRAL_API_KEY.startswith('COLLE_'):
        raise ValueError('Configurer MISTRAL_API_KEY dans les variables d environnement')
    ocr = request_api('https://api.mistral.ai/v1/ocr', MISTRAL_API_KEY, {
        'model': 'mistral-ocr-latest',
        'document': {'type': 'image_url', 'image_url': image_url},
    })
    texte = '\n'.join(page.get('markdown', '') for page in ocr.get('pages', []))
    if not texte.strip():
        raise ValueError('Mistral OCR n’a détecté aucun texte')
    result = request_api('https://api.mistral.ai/v1/chat/completions', MISTRAL_API_KEY, {
        'model': 'mistral-small-latest',
        'messages': [
            {'role': 'system', 'content': PROMPT},
            {'role': 'user', 'content': 'Texte OCR de la facture :\n' + texte},
        ],
        'response_format': {'type': 'json_object'},
        'temperature': 0,
    })
    return parse_json(result['choices'][0]['message']['content'])


def extract_openai(image_url):
    if not OPENAI_API_KEY or OPENAI_API_KEY.startswith('COLLE_'):
        raise ValueError('Configurer OPENAI_API_KEY dans les variables d environnement')
    result = request_api('https://api.openai.com/v1/chat/completions', OPENAI_API_KEY, {
        'model': 'gpt-4.1-mini',
        'messages': [
            {'role': 'system', 'content': PROMPT},
            {'role': 'user', 'content': [
                {'type': 'text', 'text': 'Analyse la facture présente sur cette image.'},
                {'type': 'image_url', 'image_url': {'url': image_url, 'detail': 'high'}},
            ]},
        ],
        'response_format': {'type': 'json_object'},
        'temperature': 0,
    })
    return parse_json(result['choices'][0]['message']['content'])


@app.post('/ocr')
def ocr():
    if REQUIRE_API_TOKEN and not API_TOKEN:
        return jsonify({'erreur': 'Configuration serveur: API_TOKEN absent'}), 503
    if API_TOKEN:
        authorization = request.headers.get('Authorization', '')
        if not hmac.compare_digest(authorization.encode('utf-8'), ('Bearer ' + API_TOKEN).encode('utf-8')):
            return jsonify({'erreur': 'Non autorise'}), 401
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({'erreur': 'Corps JSON requis'}), 400
    image = body.get('image', '')
    modele = body.get('modele', 'mistral')
    if not isinstance(image, str) or not isinstance(modele, str):
        return jsonify({'erreur': 'image et modele doivent etre des chaines'}), 400
    image = image.strip()
    modele = modele.lower()
    if modele not in ('mistral', 'openai'):
        return jsonify({'erreur': 'modele doit etre mistral ou openai'}), 400
    if not image:
        return jsonify({'erreur': 'Parametre image (base64) manquant'}), 400

    if image.startswith('data:'):
        if not re.match(r'^data:image/(jpeg|png|webp);base64,', image, re.I):
            return jsonify({'erreur': 'Data URL image invalide'}), 400
        mime, image = image.split(',', 1)
        mime = mime[5:].split(';')[0].lower()
    else:
        mime = 'image/jpeg'

    image = image.replace('-', '+').replace('_', '/')
    image += '=' * (-len(image) % 4)
    try:
        raw = base64.b64decode(image, validate=True)
    except (binascii.Error, ValueError):
        return jsonify({'erreur': 'Base64 invalide'}), 400
    if not raw or len(raw) > 5 * 1024 * 1024:
        return jsonify({'erreur': 'Image vide ou > 5 Mo'}), 413
    if raw.startswith(b'\xff\xd8\xff'):
        mime = 'image/jpeg'
    elif raw.startswith(b'\x89PNG\r\n\x1a\n'):
        mime = 'image/png'
    elif raw[:4] == b'RIFF' and raw[8:12] == b'WEBP':
        mime = 'image/webp'
    else:
        return jsonify({'erreur': 'Format image non reconnu (JPEG/PNG/WebP)'}), 415

    image_url = 'data:%s;base64,%s' % (mime, base64.b64encode(raw).decode('ascii'))
    try:
        data = extract_mistral(image_url) if modele == 'mistral' else extract_openai(image_url)
        return jsonify(data)
    except ValueError as exc:
        return jsonify({'erreur': str(exc)}), 400
    except (RuntimeError, KeyError, IndexError, json.JSONDecodeError) as exc:
        app.logger.exception('Erreur fournisseur OCR')
        return jsonify({'erreur': 'Erreur du fournisseur OCR ou de sa reponse'}), 502


@app.get('/health')
def health():
    return jsonify({'statut': 'ok'})


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=int(os.getenv('PORT', '5000')), debug=False)
