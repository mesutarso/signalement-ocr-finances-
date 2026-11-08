# API OCR factures — Flask / Mistral / OpenAI / Coolify

API Python Flask conservant l'endpoint **POST /ocr**, le JSON `{"image":"BASE64", "modele":"mistral"}` ou `"openai"`, et l'extraction des champs fiscaux RDC.

## 1. Fichiers du dépôt GitHub

- `app.py` : endpoint OCR et `/health`
- `Dockerfile` : image Python 3.11, serveur Gunicorn (port 5000)
- `requirements.txt` : dépendances
- `.env.example` : variables à renseigner; **ne jamais committer `.env`**
- `test_local.py` : test manuel de l'endpoint

## 2. Tester sur Mac avant le déploiement

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Modifier .env avec les nouvelles clés Mistral et OpenAI.
python app.py
```

Dans un second terminal :

```bash
python3 test_local.py facture.jpg mistral
python3 test_local.py facture.jpg openai
```

Pour utiliser un token local, configurer `API_TOKEN` dans `.env` et ajouter `--token VOTRE_TOKEN` au script.

## 3. GitHub

Créer un dépôt vide sur GitHub, décompresser ce ZIP puis, depuis le dossier `ocr-flask-coolify` :

```bash
git init
git add .
git commit -m "API OCR Flask avec Docker et Coolify"
git branch -M main
git remote add origin https://github.com/COMPTE/ocr-flask-coolify.git
git push -u origin main
```

**Sécurité :** le fichier Flask fourni précédemment contenait des clés réelles dans son code. **Révoquer et renouveler ces clés chez Mistral et OpenAI**, puis n'utiliser que les nouvelles valeurs dans Coolify. Ne jamais pousser l'ancien fichier ni un `.env` sur GitHub.

## 4. Coolify

1. New Resource → Application → sélectionner le dépôt GitHub et la branche `main`.
2. Build Pack / Build Type : **Dockerfile**, chemin `./Dockerfile`.
3. Exposed port / Port : **5000**. Attacher un domaine et activer HTTPS dans Coolify.
4. Dans **Environment Variables** ajouter les variables ci-dessous (runtime) :

```dotenv
MISTRAL_API_KEY=nouvelle_cle_mistral
OPENAI_API_KEY=nouvelle_cle_openai
API_TOKEN=une_longue_valeur_aleatoire
REQUIRE_API_TOKEN=true
```

5. Le `Dockerfile` contient déjà un `HEALTHCHECK` vers **`/health`** sur le port 5000 : Coolify peut utiliser ce contrôle sans `curl`.
6. Deploy. Après déploiement, tester `https://votre-domaine/health`, puis le POST `/ocr`.

Le Dockerfile force `REQUIRE_API_TOKEN=true`. L'endpoint `/ocr` refusera les requêtes si `API_TOKEN` n'est pas défini ou si le header d'autorisation est incorrect. Le `/health` reste public.

## 5. Appeler l'API en POST (base64 déjà disponible)

```http
POST https://votre-domaine/ocr
Content-Type: application/json
Authorization: Bearer une_longue_valeur_aleatoire

{"image":"BASE64_COMPLET", "modele":"mistral"}
```

Commande cURL avec `requete.json` contenant déjà le base64 :

```bash
curl -sS -X POST 'https://votre-domaine/ocr' \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer une_longue_valeur_aleatoire' \
  --data-binary @requete.json
```

## 6. Points importants

- `GET /health` répond `{"statut":"ok"}`.
- `POST /ocr` accepte JPEG, PNG, WebP en base64 (y compris `data:image/...;base64,`).
- `modele` = `mistral` ou `openai`.
- `MAX_CONTENT_LENGTH` = 8 Mo pour la requête; image décodée <= 5 Mo.
- Deux appels Mistral : OCR puis extraction via `mistral-small-latest`; OpenAI : `gpt-4.1-mini` sur l'image.
- La qualité d'extraction et les références de modèles doivent être testées avec vos clés en production.
- Activer les protections HTTPS/accès/rate limiting en frontal dans Coolify si service exposé publiquement.
- Le code syntaxique et les vérifications hors réseau peuvent être testés localement; un build Docker réel et les appels fournisseurs requièrent un environnement Docker et des clés actives.
