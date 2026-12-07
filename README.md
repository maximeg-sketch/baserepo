# Base des instituts de beauté actifs en France + enrichissement de leads

Construit une base d'**environ 112 000 instituts actifs** (NAF 96.02B soins de beauté et 96.04Z spas/bronzage) à partir de SIRENE, l'enrichit en téléphone, site web et email, puis expose une **API** qui complète en temps réel les leads d'un formulaire Zoho avant livraison dans Zoho CRM.

## Architecture
Voir [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (schéma + flux).

    Pub Meta → Landing page → Zoho Forms → Zoho Flow → API /enrich → Zoho CRM (Leads)
                                                                   ↘ page /thankyou + pixel Facebook

## Structure
| Chemin | Rôle |
|---|---|
| `scripts/build_base_instituts.py` | Construit `out/instituts_actifs.csv` depuis les stocks SIRENE |
| `scripts/enrich_osm.py` | Ajoute téléphone/email/web depuis OpenStreetMap (ODbL) |
| `scripts/enrich_serper.py` | Ajoute téléphone/web depuis Google Maps via l'API Serper (payant) |
| `scripts/match_leads.py` | Enrichit un export CSV de leads (usage hors ligne) |
| `api/main.py` | API FastAPI `POST /enrich` |
| `docs/` | Documentation |

## Données d'entrée (non versionnées)
Placer dans la racine du projet :
- `StockEtablissement_utf8.zip` et `StockUniteLegale_utf8.zip` : https://www.data.gouv.fr/fr/datasets/base-sirene-des-entreprises-et-de-leurs-etablissements-siren-siret/
- `societes_beaute_dirigeants.tsv` : dirigeants des sociétés (colonnes : siren, nic, naf, forme juridique, date, nom, prénoms, année de naissance, qualité, flag).
- `enrichment/osm_beaute_fr.json` : export Overpass (requête dans [docs/DATA.md](docs/DATA.md)).

## Installation
    python3 -m venv api_venv && api_venv/bin/pip install -r requirements.txt
    cp .env.example .env   # puis renseigner les clés

## Reconstruire la base (mensuel)
    python3 -I scripts/build_base_instituts.py      # ~2 min, écrase out/instituts_actifs.csv
    python3 -I scripts/enrich_osm.py                # doit être relancé après chaque build
    python3 -I scripts/enrich_serper.py --limit 200 # optionnel, 1 crédit Serper par institut
Le cache `enrichment/serper_cache.jsonl` évite de payer deux fois la même requête ; `--merge-only` réinjecte le cache sans appel API.

## Lancer l'API
    set -a; source .env; set +a
    api_venv/bin/uvicorn api.main:app --host 0.0.0.0 --port 8000
Voir [api/README.md](api/README.md) et [docs/API.md](docs/API.md).

## Conformité
- Les dirigeants et entrepreneurs individuels sont des **données personnelles** : base à ne pas publier, durée de conservation à définir, droit d'opposition à prévoir.
- Les établissements « non diffusibles » SIRENE sont exclus.
- Données OpenStreetMap : mentionner « © OpenStreetMap contributors » (ODbL).
- Le formulaire doit informer du traitement et de l'enrichissement par sources publiques.
