#!/usr/bin/env python3
"""Enrichit out/instituts_actifs.csv (téléphone, site web) via l'API Serper /places (fiches Google).

Clé : variable d'environnement SERPER_API_KEY, ou fichier .env à la racine du projet (SERPER_API_KEY=xxxx).
Usage :
  python3 -I scripts/enrich_serper.py --limit 200      # test sur 200 instituts
  python3 -I scripts/enrich_serper.py --limit 20000    # lot plus grand (reprise automatique via le cache)
  python3 -I scripts/enrich_serper.py --merge-only     # réinjecte le cache dans le CSV sans appel API
Chaque réponse est mise en cache (enrichment/serper_cache.jsonl) : un institut n'est jamais interrogé 2 fois.
"""
import argparse, csv, json, math, os, re, sys, threading, time, unicodedata, urllib.request
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IN = os.path.join(ROOT, "out", "instituts_actifs.csv")
CACHE = os.path.join(ROOT, "enrichment", "serper_cache.jsonl")
csv.field_size_limit(1 << 24)

def key():
    k = os.environ.get("SERPER_API_KEY", "")
    envf = os.path.join(ROOT, ".env")
    if not k and os.path.exists(envf):
        for l in open(envf):
            if l.startswith("SERPER_API_KEY="): k = l.split("=", 1)[1].strip().strip("'\"")
    return k

def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()
STOP = {"institut", "beaute", "de", "la", "le", "les", "et", "sarl", "sas", "eurl", "spa", "des", "du", "d", "l", "by"}
def toks(s): return {t for t in norm(s).split() if t not in STOP}
def sim(a, b):
    A, B = toks(a), toks(b)
    return len(A & B) / max(len(A | B), 1) if A and B else 0
def dist(a, b, c, d): return math.hypot((a - c) * 111000, (b - d) * 111000 * math.cos(math.radians(a)))
def fmt_phone(s):
    d = re.sub(r"[^\d+]", "", s or ""); d = re.sub(r"^(\+33|0033)", "0", d)
    return d if re.fullmatch(r"0[1-9]\d{8}", d) else ""

def query_for(r):
    name = r["enseigne"].split(" / ")[0] or r["raison_sociale"]
    return f"{name} institut beauté {r['code_postal']} {r['ville']}"

def best_place(r, places):
    best = None
    for p in places:
        s = max(sim(p.get("title", ""), r["enseigne"] + " " + r["raison_sociale"]), sim(p.get("title", ""), r["nom_commercial_matching"]))
        addr = p.get("address", "")
        cp_ok = r["code_postal"] in addr
        d = dist(float(r["lat"]), float(r["lon"]), p["latitude"], p["longitude"]) if r["lat"] and p.get("latitude") else 9e9
        if d < 80 and s > 0 or cp_ok and s >= 0.5: conf = "haute"
        elif d < 80 or cp_ok and s > 0: conf = "moyenne"
        else: continue
        score = (conf == "haute", s, -d)
        if best is None or score > best[0]: best = (score, p, conf)
    return best

def call(q, k):
    req = urllib.request.Request("https://google.serper.dev/places", data=json.dumps({"q": q, "gl": "fr", "hl": "fr"}).encode(),
                                 headers={"X-API-KEY": k, "Content-Type": "application/json"})
    for i in range(4):
        try:
            return json.load(urllib.request.urlopen(req, timeout=30))
        except urllib.error.HTTPError as e:
            if e.code in (401, 403): sys.exit(f"Clé refusée (HTTP {e.code}) : vérifiez SERPER_API_KEY / crédits.")
            if e.code == 429 or e.code >= 500: time.sleep(2 ** i); continue
            body = e.read().decode(errors="ignore")
            if e.code == 400 and "credits" in body.lower():
                print("Crédits Serper épuisés : arrêt.", file=sys.stderr); os._exit(3)
            return {"error": e.code}
        except Exception: time.sleep(2 ** i)
    return {"error": "timeout"}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--merge-only", action="store_true")
    ap.add_argument("--workers", type=int, default=8); a = ap.parse_args()
    rows = list(csv.DictReader(open(IN, encoding="utf-8-sig"), delimiter=";"))
    cache = {}
    if os.path.exists(CACHE):
        for l in open(CACHE): j = json.loads(l); cache[j["siret"]] = j
    if not a.merge_only:
        k = key()
        if not k: sys.exit("SERPER_API_KEY introuvable (variable d'environnement ou .env).")
        # priorité : sans téléphone, avec enseigne, sociétés avant EI
        todo = [r for r in rows if r["siret"] not in cache and not r["telephone"]]
        todo.sort(key=lambda r: (not r["enseigne"], r["type_entite"] != "Société", r["siret"]))
        todo = todo[:a.limit]
        print(f"{len(todo)} requêtes à lancer (≈ {len(todo)} crédits Serper)", file=sys.stderr)
        lock = threading.Lock(); f = open(CACHE, "a"); n = [0]
        def work(r):
            res = call(query_for(r), k)
            with lock:
                if "error" not in res:
                    rec = {"siret": r["siret"], "places": res.get("places", [])[:5]}; cache[r["siret"]] = rec
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n"); f.flush()
                n[0] += 1
                if n[0] % 500 == 0: print(n[0], "faits", file=sys.stderr)
        with ThreadPoolExecutor(a.workers) as ex: list(ex.map(work, todo))
        f.close()
    got = 0
    for r in rows:
        c = cache.get(r["siret"])
        if not c or r["telephone"] or not r["lat"]: continue
        b = best_place(r, c["places"])
        if b:
            p, conf = b[1], b[2]; tel = fmt_phone(p.get("phoneNumber"))
            if tel or p.get("website"):
                r.update(telephone=tel, site_web=p.get("website", "") or r["site_web"], contact_source="Google Maps (via Serper)",
                         contact_confiance=conf, osm_id=""); got += 1
    with open(IN, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, list(rows[0].keys()), delimiter=";"); w.writeheader(); w.writerows(rows)
    print(f"{got} instituts enrichis via Serper ({len(cache)} en cache)")
main()
