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

Le dépôt de production est `https://github.com/mesutarso/signalement-ocr-finances-`, branche `main`. Le remote `origin` reste celui de Herdys ; les publications de production utilisent le remote `prod` :

```bash
git push prod main
```

**Sécurité :** le fichier Flask fourni précédemment contenait des clés réelles dans son code. **Révoquer et renouveler ces clés chez Mistral et OpenAI**, puis n'utiliser que les nouvelles valeurs dans Coolify. Ne jamais pousser l'ancien fichier ni un `.env` sur GitHub.

## 4. Coolify

1. Dans `TOMBOLA / production`, application `signalements-ocr`, sélectionner le dépôt de production via la GitHub App existante et la branche `main`.
2. Build Pack / Build Type : **Dockerfile**, chemin `./Dockerfile`.
3. Port interne : **5000**, réseau Docker `coolify`, nom interne `signalements-ocr`. Ne configurer aucun domaine public ni port hôte. Le backend utilise `http://signalements-ocr:5000/ocr` ; seul le frontend de la plateforme est exposé sur Internet.
4. Dans **Environment Variables** ajouter les variables ci-dessous (runtime) :

```dotenv
MISTRAL_API_KEY=nouvelle_cle_mistral
OPENAI_API_KEY=nouvelle_cle_openai
API_TOKEN=une_longue_valeur_aleatoire
REQUIRE_API_TOKEN=true
```

5. Le `Dockerfile` contient déjà un `HEALTHCHECK` Python vers **`/health`** sur le port 5000. Dans Coolify 4.6, laisser le contrôle HTTP du tableau de bord désactivé pour utiliser ce contrôle natif, sans ajouter `curl`.
6. Activer **Deploy on push (webhooks)**. Un push sur `main` via `prod` déclenche la construction et le déploiement par la GitHub App. Vérifier le commit et l’état `running:healthy` dans les journaux Coolify.
7. Depuis le réseau privé, tester `http://signalements-ocr:5000/health`, puis le POST `/ocr`.

Le Dockerfile force `REQUIRE_API_TOKEN=true`. L'endpoint `/ocr` refusera les requêtes si `API_TOKEN` n'est pas défini ou si le header d'autorisation est incorrect. Le `/health` est sans authentification, mais reste accessible uniquement sur le réseau privé.

## 5. Appeler l'API en POST (base64 déjà disponible)

```http
POST http://signalements-ocr:5000/ocr
Content-Type: application/json
Authorization: Bearer une_longue_valeur_aleatoire

{"image":"BASE64_COMPLET", "modele":"mistral"}
```

Commande cURL avec `requete.json` contenant déjà le base64 :

```bash
curl -sS -X POST 'http://signalements-ocr:5000/ocr' \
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
- L’API reste privée : ne pas lui attribuer de domaine public ou de port hôte.
- Le code syntaxique et les vérifications hors réseau peuvent être testés localement; un build Docker réel et les appels fournisseurs requièrent un environnement Docker et des clés actives.
