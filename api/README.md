# API d'enrichissement (FastAPI)

Lancer en local :
    ENRICH_API_KEY=une_cle_longue api_venv/bin/uvicorn api.main:app --port 8000

POST /enrich   (en-tête X-API-Key)
  {"nom","prenom","email","telephone","code_postal","ville"}
→ {match_statut: fiable|probable|ambigu|faible|aucun_match, match_score, match_details, telephone_normalise, inst_siret, inst_enseigne, ...}
Les champs inst_* ne sont renvoyés que pour fiable/probable.

Branchement Zoho (temps réel) : Zoho Forms → Zoho Flow (déclencheur « nouvelle soumission ») → action Webhook/Custom function
POST /enrich → action « Créer un lead » Zoho CRM avec les champs inst_* mappés sur des champs personnalisés du module Leads.
Dédoublonnage : activer « Upsert » sur Email dans Flow/CRM.
Hébergement : serveur en UE (Scaleway, OVH, Hetzner…) en HTTPS ; la base est chargée en mémoire (~300 Mo), redémarrer après chaque mise à jour mensuelle.
