#!/usr/bin/env python3
"""Enrichit un export de leads Meta avec la base instituts.
Usage : python3 -I scripts/match_leads.py leads.csv out/leads_enrichis.csv
Colonnes attendues dans leads.csv (séparateur , ou ;) : nom, prenom, email, telephone [, code_postal, ville]
"""
import csv, re, sys, os, unicodedata, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FREE = {"gmail","hotmail","yahoo","outlook","orange","free","sfr","wanadoo","laposte","icloud","live","msn","bbox","neuf","aol","proton","protonmail"}

def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii","ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+"," ",s).strip()

def phone(p):
    p = re.sub(r"[^\d+]","",p or "")
    p = re.sub(r"^(\+33|0033)","0",p)
    return p if re.fullmatch(r"0[1-9]\d{8}",p) else ""

base = list(csv.DictReader(open(os.path.join(ROOT,"out","instituts_actifs.csv"),encoding="utf-8-sig"),delimiter=";"))
by_key = collections.defaultdict(list)
for r in base:
    if r["cle_nom_prenom"]: by_key[r["cle_nom_prenom"]].append(r)
    for a in r["autres_dirigeants"].split(" | "):
        pass

def match(lead):
    nom, pren = norm(lead.get("nom")), norm(lead.get("prenom"))
    cands = by_key.get(nom+"|"+pren.split(" ")[0], []) if nom and pren else []
    if not cands: return None, 0, "aucun_candidat"
    dom = (lead.get("email","").split("@")[-1].split(".")[0]).lower()
    dom = "" if dom in FREE else norm(dom).replace(" ","")
    cp, ville = (lead.get("code_postal") or "").strip(), norm(lead.get("ville"))
    scored = []
    for c in cands:
        s = 50
        name = norm(c["enseigne"]+" "+c["raison_sociale"]).replace(" ","")
        if dom and len(dom) > 3 and (dom in name or name and name in dom): s += 30
        if cp and c["code_postal"] == cp: s += 25
        elif cp and c["code_postal"][:2] == cp[:2]: s += 8
        if ville and norm(c["ville"]) == ville: s += 15
        scored.append((s, c))
    scored.sort(key=lambda x: -x[0])
    best = scored[0]
    if len(scored) > 1 and best[0] - scored[1][0] < 10: return best[1], best[0]-15, "ambigu(%d candidats)" % len(scored)
    return best[1], best[0], "ok"

def main(inp, outp):
    raw = open(inp, encoding="utf-8-sig").read()
    delim = ";" if raw.split("\n")[0].count(";") > raw.split("\n")[0].count(",") else ","
    leads = list(csv.DictReader(raw.splitlines(), delimiter=delim))
    cols = ["siret","segment","raison_sociale","enseigne","adresse","code_postal","ville","forme_juridique","date_creation_etab","effectif","anciennete_ans"]
    with open(outp,"w",newline="",encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, list(leads[0].keys())+["telephone_normalise","match_score","match_statut"]+["inst_"+c for c in cols], delimiter=";")
        w.writeheader()
        for l in leads:
            c, sc, st = match(l)
            row = dict(l); row["telephone_normalise"] = phone(l.get("telephone")); row["match_score"] = sc; row["match_statut"] = st
            if c and sc >= 50: row.update({"inst_"+k: c[k] for k in cols})
            w.writerow(row)
if __name__ == "__main__": main(*sys.argv[1:3])
