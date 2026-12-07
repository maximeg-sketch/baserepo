# Données

Colonnes de `out/instituts_actifs.csv` : identité (siret, siren, raison_sociale, enseigne), adresse, forme_juridique, type_entite (Société / Entrepreneur individuel), anciennete_ans, effectif, dirigeant (prénom, nom, nom de naissance, année de naissance, qualité), clés de matching (`cle_nom_prenom`, `cle_cp_ville`), contacts (telephone, email, site_web, contact_source, contact_confiance, osm_id), lat/lon, qualite_score, alertes.

`contact_confiance` : haute / moyenne / faible (la « faible » = simple proximité géographique, à ne pas utiliser sans vérification).

Requête Overpass (OpenStreetMap) pour `enrichment/osm_beaute_fr.json` :
```
[out:json][timeout:600];
area["ISO3166-1"="FR"][admin_level=2]->.fr;
( nwr["shop"~"^(beauty|massage|nail|tanning)$"](area.fr);
  nwr["leisure"~"^(tanning_salon|spa)$"](area.fr);
  nwr["amenity"="spa"](area.fr);
  nwr["beauty"](area.fr); );
out center tags;
```
Limites connues : SIRENE n'a ni téléphone ni email ; couverture contacts ≈ 5 % ; 10 000 établissements sans coordonnées.
