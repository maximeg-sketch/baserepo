#!/usr/bin/env python3
"""Ajoute téléphone / email / site web (source OpenStreetMap, licence ODbL) à out/instituts_actifs.csv.
Prérequis : enrichment/osm_beaute_fr.json (requête Overpass) et coordonnées Lambert (relues depuis le stock SIRENE).
Lancer : python3 -I scripts/enrich_osm.py
"""
import csv, json, math, os, re, subprocess, unicodedata, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
csv.field_size_limit(1 << 24)
IN = os.path.join(ROOT, "out", "instituts_actifs.csv")

def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()

def l93_to_wgs84(x, y):
    a, e = 6378137.0, 0.0818191910428158
    n_ = math.log(math.cos(math.radians(44)) / math.cos(math.radians(49)) *
                  0) if False else None
    p1, p2, p0, l0 = map(math.radians, (44, 49, 46.5, 3))
    m = lambda p: math.cos(p) / math.sqrt(1 - e * e * math.sin(p) ** 2)
    t = lambda p: math.tan(math.pi / 4 - p / 2) / ((1 - e * math.sin(p)) / (1 + e * math.sin(p))) ** (e / 2)
    n = (math.log(m(p1)) - math.log(m(p2))) / (math.log(t(p1)) - math.log(t(p2)))
    F = m(p1) / (n * t(p1) ** n)
    r0 = a * F * t(p0) ** n
    dx, dy = x - 700000, y - 6600000
    r = math.copysign(math.hypot(dx, r0 - dy), n)
    th = math.atan2(dx, r0 - dy)
    lon = th / n + l0
    tt = (r / (a * F)) ** (1 / n)
    ph = math.pi / 2 - 2 * math.atan(tt)
    for _ in range(10):
        ph = math.pi / 2 - 2 * math.atan(tt * ((1 - e * math.sin(ph)) / (1 + e * math.sin(ph))) ** (e / 2))
    return math.degrees(ph), math.degrees(lon)

# 1. coordonnées des SIRET de la base (relecture du stock établissements)
rows = list(csv.DictReader(open(IN, encoding="utf-8-sig"), delimiter=";"))
sirets = {r["siret"] for r in rows}
coords = {}
cmd = "unzip -p '%s' StockEtablissement_utf8.csv | LC_ALL=C grep -E ',96\\.0[24][A-Z],|,96\\.0[24][A-Z]$'" % os.path.join(ROOT, "StockEtablissement_utf8.zip")
p = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, text=True, encoding="utf-8")
for r in csv.reader(p.stdout):
    if r[2] in sirets and r[28] and r[29]:
        try: coords[r[2]] = l93_to_wgs84(float(r[28]), float(r[29]))
        except ValueError: pass
p.wait()

# 2. index spatial OSM
def first(t, *k):
    for x in k:
        v = t.get(x)
        if v: return v.split(";")[0].strip()
    return ""
def fmt_phone(s):
    d = re.sub(r"[^\d+]", "", s); d = re.sub(r"^(\+33|0033)", "0", d)
    return d if re.fullmatch(r"0[1-9]\d{8}", d) else ""
pois = []
for e in json.load(open(os.path.join(ROOT, "enrichment", "osm_beaute_fr.json")))["elements"]:
    t = e["tags"]; lat = e.get("lat") or e.get("center", {}).get("lat"); lon = e.get("lon") or e.get("center", {}).get("lon")
    tel = fmt_phone(first(t, "phone", "contact:phone", "mobile", "contact:mobile")); mail = first(t, "email", "contact:email").lower()
    web = first(t, "website", "contact:website")
    if lat and lon and (tel or mail or web):
        pois.append((lat, lon, norm(t.get("name", "")), tel, mail, web, f"{e['type']}/{e['id']}", t.get("addr:postcode", "")))
grid = collections.defaultdict(list)
for q in pois: grid[(round(q[0], 2), round(q[1], 2))].append(q)

def dist(a, b, c, d):
    return math.hypot((a - c) * 111000, (b - d) * 111000 * math.cos(math.radians(a)))
def sim(a, b):
    A, B = set(a.split()), set(b.split())
    return len(A & B) / max(len(A | B), 1) if A and B else 0

stats = collections.Counter()
for r in rows:
    r.update(telephone="", email="", site_web="", contact_source="", contact_confiance="", osm_id="", lat="", lon="")
    c = coords.get(r["siret"])
    if not c: stats["sans_coord"] += 1; continue
    r["lat"], r["lon"] = f"{c[0]:.6f}", f"{c[1]:.6f}"
    best = None
    for dx in (-0.01, 0, 0.01):
        for dy in (-0.01, 0, 0.01):
            for q in grid.get((round(c[0] + dx, 2), round(c[1] + dy, 2)), []):
                d = dist(c[0], c[1], q[0], q[1])
                if d > 150: continue
                s = max(sim(q[2], norm(r["enseigne"] + " " + r["raison_sociale"])), sim(q[2], norm(r["nom_commercial_matching"])))
                score = (3 if s >= 0.5 else 2 if (d < 40 and s > 0) else 1 if d < 25 else 0, -d)
                if score[0] and (best is None or score > best[0]): best = (score, q)
    if best:
        q = best[1]; conf = {3: "haute", 2: "moyenne", 1: "faible"}[best[0][0]]
        r.update(telephone=q[3], email=q[4], site_web=q[5], contact_source="OpenStreetMap (ODbL)", contact_confiance=conf, osm_id=q[6])
        stats[conf] += 1
        stats["tel"] += bool(q[3]); stats["mail"] += bool(q[4]); stats["web"] += bool(q[5])
out = list(rows[0].keys())
with open(IN, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, out, delimiter=";"); w.writeheader(); w.writerows(rows)
print(dict(stats), "sur", len(rows))
