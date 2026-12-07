# API

`GET /healthz` → `{"ok": true, "instituts": 112049}`

`POST /enrich` — en-tête `X-API-Key: <ENRICH_API_KEY>`

Requête :
```json
{"nom":"Dupont","prenom":"Marie","email":"marie@gmail.com","telephone":"+33 6 12 34 56 78","code_postal":"69001","ville":"Lyon"}
```
Réponse :
```json
{"telephone_normalise":"0612345678","match_statut":"fiable","match_score":100,"match_details":"nom+prenom+telephone+code_postal","nb_candidats":1,
 "inst_siret":"...","inst_enseigne":"...","inst_adresse":"...","inst_site_web":"..."}
```
Sans correspondance : `{"match_statut":"aucun_match","match_score":0,...}`. Clé invalide : HTTP 401.

Score : 50 (nom+prénom) + 40 téléphone identique + 30 domaine email = site web (20 si proche du nom) + 25 code postal (8 même département) + 10 ville ; −15 si ambigu.
