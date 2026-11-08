import argparse
import base64
import json
from pathlib import Path

import requests

parser = argparse.ArgumentParser(description='Tester l API OCR depuis une image locale')
parser.add_argument('image', help='Chemin vers facture.jpg')
parser.add_argument('modele', nargs='?', default='mistral', choices=['mistral', 'openai'])
parser.add_argument('--url', default='http://127.0.0.1:5000/ocr')
parser.add_argument('--token', default=None, help='Token API Bearer si configure')
args = parser.parse_args()
image = base64.b64encode(Path(args.image).read_bytes()).decode('ascii')
headers = {'Authorization': 'Bearer ' + args.token} if args.token else {}
response = requests.post(args.url, json={'image': image, 'modele': args.modele}, headers=headers, timeout=200)
print('HTTP', response.status_code)
try:
    print(json.dumps(response.json(), indent=2, ensure_ascii=False))
except ValueError:
    print(response.text[:1000])
response.raise_for_status()
