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
 "inst_siret":"...","inst_enseigne":"...","inst_adresse":"...","inst_site_web":"...",
 "inst_lat":"45.767","inst_lon":"4.832","inst_nom_dirigeant":"DUPONT","inst_prenom_dirigeant":"Marie",
 "inst_qualite_dirigeant":"Gérant","inst_annee_naissance_dirigeant":"1980","inst_contact_confiance":"haute"}
```
Sans correspondance : `{"match_statut":"aucun_match","match_score":0,...}`. Clé invalide : HTTP 401.

Score : 50 (nom+prénom) + 40 téléphone identique + 30 domaine email = site web (20 si proche du nom) + 25 code postal (8 même département) + 10 ville ; −15 si ambigu.

Champs `inst_*` renvoyés (fiable/probable) : siret, siren, segment, raison_sociale, enseigne, adresse, code_postal, ville, code_insee_commune, departement, est_siege, lat, lon, forme_juridique, type_entite, date_creation_etab, anciennete_ans, effectif, naf_rev2, prenom_dirigeant, nom_dirigeant, nom_naissance_dirigeant, annee_naissance_dirigeant, qualite_dirigeant, nb_dirigeants, autres_dirigeants, telephone, email, site_web, contact_source, contact_confiance.

Données personnelles : nom de naissance, année de naissance et autres dirigeants sont des données personnelles. Ne les mapper dans Zoho CRM que si le besoin est justifié (minimisation RGPD).
