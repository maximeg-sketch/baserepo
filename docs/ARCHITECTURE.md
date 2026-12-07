# Architecture

```mermaid
flowchart LR
  A[Pub Meta Ads] --> B[Landing page]
  B --> C[Zoho Forms<br/>nom, prénom, email, tél, code postal, consentement]
  C -->|soumission| D[Zoho Flow]
  D -->|POST /enrich JSON| E[API FastAPI<br/>en UE, HTTPS]
  E --> F[(Base instituts<br/>112 000 lignes en mémoire)]
  F --> E
  E -->|match + score| D
  D -->|upsert sur email| G[Zoho CRM<br/>module Leads + champs inst_*]
  C -->|redirection| H[Page /thankyou<br/>pixel Facebook]
  H -.->|événement Lead| A
```

## Décisions
- Cible : **propriétaires d'instituts** ; matching sur nom + prénom du gérant, renforcé par code postal (obligatoire dans le formulaire), téléphone et domaine email.
- Enrichissement **temps réel**, synchrone (la base est en mémoire).
- Retour vers Meta : redirection vers `/thankyou` avec le pixel Facebook (pas d'API Conversions).
- Doublons : mise à jour de la fiche existante (upsert sur email).
- Les champs d'enrichissement restent **sur la fiche Lead** (pas de compte séparé pour l'instant).
- Base mise à jour **tous les mois** (SIRENE).

## Statuts de match
`fiable` (score ≥ 75), `probable` (≥ 60), `ambigu` (plusieurs candidats proches), `faible`, `aucun_match`. Seuls fiable/probable renvoient les champs `inst_*`.

## Champs personnalisés Zoho CRM à créer (module Leads)
`inst_siret`, `inst_siren`, `inst_raison_sociale`, `inst_enseigne`, `inst_adresse`, `inst_code_postal`, `inst_ville`, `inst_forme_juridique`, `inst_type_entite`, `inst_lat`, `inst_lon`, `inst_prenom_dirigeant`, `inst_nom_dirigeant`, `inst_qualite_dirigeant`, `inst_date_creation_etab`, `inst_effectif`, `inst_site_web`, `match_statut`, `match_score`, `match_details`.

## Hébergement
Serveur en UE (Scaleway, OVH, Hetzner), HTTPS, `ENRICH_API_KEY` secrète. Mise à jour mensuelle : reconstruire le CSV puis redémarrer l'API.
