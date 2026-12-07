"""API d'enrichissement des leads (Zoho Forms -> /enrich -> Zoho CRM).
Lancer : ENRICH_API_KEY=xxx api_venv/bin/uvicorn api.main:app --host 0.0.0.0 --port 8000
"""
import csv, os, re, sqlite3, unicodedata, collections
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel
import phonenumbers

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV = os.environ.get("BASE_CSV", os.path.join(ROOT, "out", "instituts_actifs.csv"))
API_KEY = os.environ.get("ENRICH_API_KEY", "")
FREE = {"gmail", "hotmail", "yahoo", "outlook", "orange", "free", "sfr", "wanadoo", "laposte", "icloud", "live", "msn", "bbox", "neuf", "aol", "proton", "protonmail", "gmx", "yahoo", "me"}
csv.field_size_limit(1 << 24)

def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()

def phone_fr(p):
    try:
        n = phonenumbers.parse(p or "", "FR")
        if phonenumbers.is_valid_number(n):
            return phonenumbers.format_number(n, phonenumbers.PhoneNumberFormat.NATIONAL).replace(" ", "")
    except Exception:
        pass
    return ""

def domain_of(url):
    d = re.sub(r"^https?://(www\.)?", "", (url or "").lower()).split("/")[0]
    return d

# ---- chargement en mémoire ----
BASE = {}
BY_NAME = collections.defaultdict(list)
BY_PHONE = collections.defaultdict(list)
def load():
    BASE.clear(); BY_NAME.clear(); BY_PHONE.clear()
    for r in csv.DictReader(open(CSV, encoding="utf-8-sig"), delimiter=";"):
        BASE[r["siret"]] = r
        if r["cle_nom_prenom"]: BY_NAME[r["cle_nom_prenom"]].append(r["siret"])
        if r["nom_naissance_dirigeant"] and r["prenom_dirigeant"]:
            k = norm(r["nom_naissance_dirigeant"]) + "|" + norm(r["prenom_dirigeant"])
            if k != r["cle_nom_prenom"]: BY_NAME[k].append(r["siret"])
        if r["telephone"]: BY_PHONE[r["telephone"]].append(r["siret"])
load()

app = FastAPI(title="Enrichissement leads instituts")

class Lead(BaseModel):
    nom: str = ""
    prenom: str = ""
    email: str = ""
    telephone: str = ""
    code_postal: str = ""
    ville: str = ""

FIELDS = ["siret", "siren", "segment", "raison_sociale", "enseigne", "adresse", "code_postal", "ville", "forme_juridique",
          "type_entite", "date_creation_etab", "anciennete_ans", "effectif", "site_web", "telephone", "email", "naf_rev2",
          "code_insee_commune", "departement", "est_siege", "lat", "lon",
          "prenom_dirigeant", "nom_dirigeant", "nom_naissance_dirigeant", "annee_naissance_dirigeant",
          "qualite_dirigeant", "nb_dirigeants", "autres_dirigeants", "contact_source"]

def score_one(r, lead, tel, dom, cp, ville):
    s, why = 50, ["nom+prenom"]
    if tel and tel == r["telephone"]: s += 40; why.append("telephone")
    web = domain_of(r["site_web"])
    name = norm(r["enseigne"] + " " + r["raison_sociale"]).replace(" ", "")
    if dom:
        if web and (dom == web.split(".")[0] or web.startswith(dom)): s += 30; why.append("domaine_email=site")
        elif len(dom) > 3 and (dom in name or (name and name in dom)): s += 20; why.append("domaine_email~nom")
    if cp and r["code_postal"] == cp: s += 25; why.append("code_postal")
    elif cp and r["code_postal"][:2] == cp[:2]: s += 8; why.append("departement")
    if ville and norm(r["ville"]) == ville: s += 10; why.append("ville")
    return min(s, 100), why

@app.get("/healthz")
def health(): return {"ok": True, "instituts": len(BASE)}

@app.post("/enrich")
def enrich(lead: Lead, x_api_key: str = Header(default="")):
    if not API_KEY or x_api_key != API_KEY:
        raise HTTPException(401, "clé API invalide")
    nom, pren = norm(lead.nom), norm(lead.prenom).split(" ")[0] if norm(lead.prenom) else ""
    tel = phone_fr(lead.telephone)
    dom = lead.email.split("@")[-1].split(".")[0].lower() if "@" in lead.email else ""
    dom = "" if dom in FREE else norm(dom).replace(" ", "")
    cp, ville = lead.code_postal.strip(), norm(lead.ville)
    out = {"telephone_normalise": tel, "match_statut": "aucun_match", "match_score": 0, "match_details": ""}
    cands = list(dict.fromkeys(BY_NAME.get(nom + "|" + pren, []) + BY_NAME.get(pren + "|" + nom, []))) if nom and pren else []
    mode = "nom"
    if not cands and tel and BY_PHONE.get(tel):   # filet de sécurité : le téléphone du lead = celui de l'institut
        cands, mode = BY_PHONE[tel], "telephone"
    if not cands: return out
    scored = sorted(((*score_one(BASE[c], lead, tel, dom, cp, ville), c) for c in cands), key=lambda x: -x[0])
    sc, why, siret = scored[0]
    if mode == "telephone": sc, why = 75, ["telephone_seul"]
    ambigu = len(scored) > 1 and sc - scored[1][0] < 10
    if ambigu: sc -= 15
    statut = "ambigu" if ambigu else ("fiable" if sc >= 75 else "probable" if sc >= 60 else "faible")
    r = BASE[siret]
    out.update(match_statut=statut, match_score=sc, match_details="+".join(why), nb_candidats=len(scored))
    if statut in ("fiable", "probable"):
        out.update({f"inst_{k}": r[k] for k in FIELDS}); out["inst_contact_confiance"] = r["contact_confiance"]
    return out
