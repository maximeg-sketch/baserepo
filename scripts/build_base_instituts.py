#!/usr/bin/env python3
"""Construit la base des instituts de beauté actifs en France à partir de SIRENE.

Entrées (dans le dossier parent) :
  - work/etab_96_raw.csv            : lignes pré-filtrées de StockEtablissement (NAF 96.02/96.04)
  - StockUniteLegale_utf8.zip       : stock unités légales
  - societes_beaute_dirigeants.tsv  : dirigeants (siren, nic, naf, fj, date, nom, prénoms, naissance, qualité, flag)
Sorties : out/instituts_actifs.csv + out/rapport_qualite.txt

Lancer : python3 -I scripts/build_base_instituts.py
"""
import csv, os, re, subprocess, unicodedata, collections, datetime, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "out"); os.makedirs(OUT, exist_ok=True)
csv.field_size_limit(1 << 24)

ETAB_HDR = ("siren,nic,siret,statutDiffusionEtablissement,dateCreationEtablissement,trancheEffectifsEtablissement,"
 "anneeEffectifsEtablissement,activitePrincipaleRegistreMetiersEtablissement,dateDernierTraitementEtablissement,"
 "etablissementSiege,nombrePeriodesEtablissement,complementAdresseEtablissement,numeroVoieEtablissement,"
 "indiceRepetitionEtablissement,dernierNumeroVoieEtablissement,indiceRepetitionDernierNumeroVoieEtablissement,"
 "typeVoieEtablissement,libelleVoieEtablissement,codePostalEtablissement,libelleCommuneEtablissement,"
 "libelleCommuneEtrangerEtablissement,distributionSpecialeEtablissement,codeCommuneEtablissement,codeCedexEtablissement,"
 "libelleCedexEtablissement,codePaysEtrangerEtablissement,libellePaysEtrangerEtablissement,identifiantAdresseEtablissement,"
 "coordonneeLambertAbscisseEtablissement,coordonneeLambertOrdonneeEtablissement,complementAdresse2Etablissement,"
 "numeroVoie2Etablissement,indiceRepetition2Etablissement,typeVoie2Etablissement,libelleVoie2Etablissement,"
 "codePostal2Etablissement,libelleCommune2Etablissement,libelleCommuneEtranger2Etablissement,distributionSpeciale2Etablissement,"
 "codeCommune2Etablissement,codeCedex2Etablissement,libelleCedex2Etablissement,codePaysEtranger2Etablissement,"
 "libellePaysEtranger2Etablissement,dateDebut,etatAdministratifEtablissement,enseigne1Etablissement,enseigne2Etablissement,"
 "enseigne3Etablissement,denominationUsuelleEtablissement,activitePrincipaleEtablissement,"
 "nomenclatureActivitePrincipaleEtablissement,caractereEmployeurEtablissement,activitePrincipaleNAF25Etablissement").split(",")

EFFECTIF = {"NN": "non employeur", "00": "0", "01": "1-2", "02": "3-5", "03": "6-9", "11": "10-19", "12": "20-49",
            "21": "50-99", "22": "100-199", "31": "200-249", "32": "250-499", "41": "500-999", "42": "1000-1999",
            "51": "2000-4999", "52": "5000-9999", "53": "10000+"}
SEGMENT = {"96.02B": "Institut de beauté (soins)", "96.04Z": "Spa / bronzage / entretien corporel"}
TITLE = {"M": "M", "F": "Mme"}


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def clean(s):
    return re.sub(r"\s+", " ", (s or "").strip())


# ---------- 1. établissements actifs ----------
etabs = {}
os.makedirs(os.path.join(ROOT, "work"), exist_ok=True)
RAW = os.path.join(ROOT, "work", "etab_96_raw.csv")
if not os.path.exists(RAW):  # pré-filtre rapide du stock de 10 Go (~2 min)
    subprocess.run("unzip -p '%s' StockEtablissement_utf8.csv | LC_ALL=C grep -E ',96\\.0[24][A-Z],|,96\\.0[24][A-Z]$' > '%s'"
                   % (os.path.join(ROOT, "StockEtablissement_utf8.zip"), RAW), shell=True, check=False)
for r in csv.reader(open(RAW, encoding="utf-8")):
    d = dict(zip(ETAB_HDR, r))
    if d["etatAdministratifEtablissement"] != "A":
        continue
    if d["activitePrincipaleEtablissement"] not in SEGMENT:
        continue
    if d["codePaysEtrangerEtablissement"] or not re.fullmatch(r"\d{5}", d["codePostalEtablissement"]):
        continue  # hors France ou adresse masquée/absente
    etabs[d["siret"]] = d
sirens = {d["siren"] for d in etabs.values()}
print("établissements actifs:", len(etabs), "sirens:", len(sirens), file=sys.stderr)

# ---------- 2. unités légales ----------
ul = {}
p = subprocess.Popen(["unzip", "-p", os.path.join(ROOT, "StockUniteLegale_utf8.zip"), "StockUniteLegale_utf8.csv"],
                     stdout=subprocess.PIPE, text=True, encoding="utf-8", bufsize=1 << 20)
rd = csv.reader(p.stdout)
H = next(rd); ix = {k: i for i, k in enumerate(H)}
for r in rd:
    if r[0] in sirens:
        ul[r[0]] = r
p.stdout.close(); p.wait()
print("unités légales:", len(ul), file=sys.stderr)

# ---------- 3. dirigeants ----------
dirs = collections.defaultdict(list)
tsv = os.path.join(ROOT, "societes_beaute_dirigeants.tsv")
for r in csv.reader(open(tsv, encoding="utf-8"), delimiter="\t"):
    if len(r) >= 9 and r[0] in sirens and r[5]:
        dirs[r[0]].append((clean(r[5]), clean(r[6]), clean(r[7]), clean(r[8])))

# ---------- 4. assemblage ----------
FIELDS = ["siret", "siren", "segment", "naf_rev2", "naf_2025", "statut_diffusion", "est_siege", "raison_sociale", "enseigne",
          "denomination_usuelle", "nom_commercial_matching", "forme_juridique", "type_entite", "date_creation_etab",
          "anciennete_ans", "effectif", "adresse", "code_postal", "ville", "code_insee_commune", "departement",
          "civilite_ei", "prenom_dirigeant", "nom_dirigeant", "nom_naissance_dirigeant", "annee_naissance_dirigeant",
          "qualite_dirigeant", "nb_dirigeants", "autres_dirigeants", "cle_nom_prenom", "cle_cp_ville",
          "date_maj_sirene", "date_extraction", "qualite_score", "alertes"]
today = datetime.date.today()
rows = []
for siret, d in etabs.items():
    u = ul.get(d["siren"])
    if not u or u[ix["etatAdministratifUniteLegale"]] != "A":
        continue  # unité légale cessée -> on écarte
    g = lambda k: clean(u[ix[k]])
    nom_ul = g("nomUsageUniteLegale") or g("nomUniteLegale")
    prenom_ul = g("prenomUsuelUniteLegale") or g("prenom1UniteLegale")
    denom = g("denominationUniteLegale")
    enseignes = [clean(d[k]) for k in ("enseigne1Etablissement", "enseigne2Etablissement", "enseigne3Etablissement") if clean(d[k])]
    ei = bool(nom_ul and not denom)  # entrepreneur individuel
    diffu = d["statutDiffusionEtablissement"] == "O" and g("statutDiffusionUniteLegale") == "O"
    addr = " ".join(x for x in [d["numeroVoieEtablissement"], d["indiceRepetitionEtablissement"], d["typeVoieEtablissement"],
                                 d["libelleVoieEtablissement"]] if clean(x))
    if d["complementAdresseEtablissement"]:
        addr = clean(d["complementAdresseEtablissement"]) + " – " + addr
    cp = d["codePostalEtablissement"]; dep = d["codeCommuneEtablissement"][:3] if cp.startswith(("97", "98")) else d["codeCommuneEtablissement"][:2]
    created = d["dateCreationEtablissement"]
    anc = ""
    if created:
        try:
            y = datetime.date.fromisoformat(created); anc = round((today - y).days / 365.25, 1)
        except ValueError:
            pass
    # personne physique de référence
    civ = TITLE.get(g("sexeUniteLegale"), "")
    if ei:
        pren, nom, nom_nais, naiss, qual, nbd, autres = prenom_ul, nom_ul, g("nomUniteLegale"), "", "Entrepreneur individuel", 1, ""
    else:
        L = dirs.get(d["siren"], [])
        if L:
            first = L[0]
            nom_full = first[0]
            m = re.match(r"^(.*?)\s*\((.*)\)$", nom_full)
            nom, nom_nais = (m.group(1), m.group(2)) if m else (nom_full, "")
            pren = first[1].split(" ")[0].title() if first[1] else ""
            naiss, qual, nbd = first[2], first[3], len(L)
            autres = " | ".join(f"{x[1].split(' ')[0].title()} {x[0]} ({x[3]})" for x in L[1:5])
        else:
            pren = nom = nom_nais = naiss = qual = autres = ""; nbd = 0
        civ = ""
    raison = denom or (f"{prenom_ul.title()} {nom_ul.upper()}" if ei else "")
    commercial = enseignes[0] if enseignes else (clean(d["denominationUsuelleEtablissement"]) or g("denominationUsuelle1UniteLegale") or raison)
    alertes = []
    if not diffu: alertes.append("non_diffusible_partiel")
    if not enseignes: alertes.append("sans_enseigne")
    if not ei and not nom: alertes.append("dirigeant_inconnu")
    if d["dateDernierTraitementEtablissement"][:4] < str(today.year - 3): alertes.append("maj_ancienne")
    if d["activitePrincipaleEtablissement"] != "96.02B" and d["activitePrincipaleNAF25Etablissement"] not in ("96.22Y", "96.23Y"):
        alertes.append("naf_incoherent")
    score = 100 - 15 * ("non_diffusible_partiel" in alertes) - 10 * ("sans_enseigne" in alertes) \
            - 15 * ("dirigeant_inconnu" in alertes) - 10 * ("maj_ancienne" in alertes) - 20 * ("naf_incoherent" in alertes)
    rows.append({
        "siret": siret, "siren": d["siren"], "segment": SEGMENT[d["activitePrincipaleEtablissement"]],
        "naf_rev2": d["activitePrincipaleEtablissement"], "naf_2025": d["activitePrincipaleNAF25Etablissement"],
        "statut_diffusion": "diffusible" if diffu else "partiellement diffusible",
        "est_siege": "oui" if d["etablissementSiege"] == "true" else "non",
        "raison_sociale": raison, "enseigne": " / ".join(enseignes), "denomination_usuelle": clean(d["denominationUsuelleEtablissement"]),
        "nom_commercial_matching": commercial, "forme_juridique": g("categorieJuridiqueUniteLegale"),
        "type_entite": "Entrepreneur individuel" if ei else "Société", "date_creation_etab": created, "anciennete_ans": anc,
        "effectif": EFFECTIF.get(d["trancheEffectifsEtablissement"], ""), "adresse": clean(addr), "code_postal": cp,
        "ville": clean(d["libelleCommuneEtablissement"]), "code_insee_commune": d["codeCommuneEtablissement"], "departement": dep,
        "civilite_ei": civ, "prenom_dirigeant": pren.title() if pren else "", "nom_dirigeant": nom.upper(),
        "nom_naissance_dirigeant": nom_nais.upper(), "annee_naissance_dirigeant": naiss, "qualite_dirigeant": qual,
        "nb_dirigeants": nbd, "autres_dirigeants": autres,
        "cle_nom_prenom": (norm(nom) + "|" + norm(pren)) if nom else "", "cle_cp_ville": cp + "|" + norm(d["libelleCommuneEtablissement"]),
        "date_maj_sirene": d["dateDernierTraitementEtablissement"][:10], "date_extraction": today.isoformat(),
        "qualite_score": max(score, 0), "alertes": ",".join(alertes),
    })

rows.sort(key=lambda r: (r["departement"], r["code_postal"], r["siret"]))
with open(os.path.join(OUT, "instituts_actifs.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, FIELDS, delimiter=";"); w.writeheader(); w.writerows(rows)

# ---------- 5. rapport ----------
C = collections.Counter
with open(os.path.join(OUT, "rapport_qualite.txt"), "w", encoding="utf-8") as f:
    n = len(rows)
    f.write(f"Instituts actifs : {n}\n")
    for k, v in C(r["segment"] for r in rows).most_common(): f.write(f"  {k}: {v}\n")
    f.write(f"Entités : {dict(C(r['type_entite'] for r in rows))}\n")
    f.write(f"Diffusion : {dict(C(r['statut_diffusion'] for r in rows))}\n")
    f.write(f"Avec enseigne : {sum(1 for r in rows if r['enseigne'])} | avec personne identifiée : {sum(1 for r in rows if r['nom_dirigeant'])}\n")
    f.write(f"Alertes : {dict(C(a for r in rows for a in r['alertes'].split(',') if a))}\n")
    f.write(f"Score moyen : {sum(r['qualite_score'] for r in rows)/n:.1f}\n")
    f.write(f"Clés nom|prénom uniques : {len({r['cle_nom_prenom'] for r in rows if r['cle_nom_prenom']})}\n")
print("OK", n, file=sys.stderr)
