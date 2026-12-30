"""Tests des règles (normes + collections), sans navigateur : python tests/test_regles.py"""
import sys, itertools, random; import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from formulaire import *
from questions import compute_norms
def run(g, annexe=()):
    r=analyser_population({"population":"X","grille":g},list(annexe))
    return [n["id"] for n in r["normes"]], r
def check(g, attendu, annexe=(), msg=''):
    ids,r=run(g,annexe)
    ok = set(attendu)==set(ids)
    print(('OK ' if ok else 'KO '), g, annexe, '->', ids, '' if ok else f'ATTENDU {attendu}', msg)
check({}, [])
check({"HVO":"+"}, ["ISO20471-CL3"])
check({"HVN":"+"}, ["ISO20471-CL1"])
check({"GEN":"+"}, ["EN14404-N0"])
check({"EN342":"+"}, ["EN342"]); check({"EN14058":"+"}, ["EN14058"]); check({"EN343":"+"}, ["EN343"])
check({"CL1":"+"}, ["ISO11611-CL1"]); check({"CL2":"+"}, ["ISO11611-CL2"])
check({"CL1":"+"}, ["ISO11611-CL2"], ["Soudure_C2_Machines_espaces_confines"])
check({"STAT":"+"}, ["ISO1149-5"]); check({"ARC":"+"}, ["IEC61482-2"]); check({"CHIM":"+"}, ["EN13034-6"])
check({"B":"+"}, ["ISO11612A1B1C1D0E0F0"]); check({"C":"+++"}, ["ISO11612A1B1C1D0E0F0"])
check({"E":"+"}, ["ISO11612A1B1C1D0E1F1"]); check({"E":"+++"}, ["ISO11612A1B1C1D0E2F0"])
check({"F":"+"}, ["ISO11612A1B1C1D0E1F1"]); check({"D":"+"}, ["ISO11612A1B1C1D3E3F1"])
check({"E":"+++","F":"+"}, ["ISO11612A1B1C1D0E2F1"], msg='F1 exigé avec E2')
check({"CL2":"+","B":"+"}, ["ISO11611-CL2","ISO11612A1B1C1D0E0F0"])
# robustesse : toutes les paires de colonnes x intensités
err=0
for a,b in itertools.combinations(CLES,2):
    for va,vb in itertools.product(["+","+++"],repeat=2):
        try:
            ids,r=run({a:va,b:vb}); choisir_collections(r["normes"])
        except Exception as e: err+=1; print('EXC',a,b,e)
print('paires testées sans exception' if not err else f'{err} exceptions')
# collection : cohérence (couvre bien tout)
from collections_epi import COLLECTIONS, NORME_VERS_FAMILLE
bad=0
for _ in range(3000):
    g={k:random.choice(["+","+++"]) for k in random.sample(CLES,random.randint(1,5))}
    ids,r=run(g)
    c=r["collections"]
    req={}
    for n in r["normes"]:
        f,l=NORME_VERS_FAMILLE.get(n["id"],(None,0))
        if f: req[f]=max(req.get(f,0),l)
    for p in c["propositions"]:
        cov={}
        for nom in p["collections"]:
            col=next(x for x in COLLECTIONS if x["nom"]==nom)
            for f,l in col["couvre"].items(): cov[f]=max(cov.get(f,0),l)
        if any(cov.get(f,0)<l for f,l in req.items()): bad+=1; print('COUV KO',g,p)
    if req and not c["propositions"] and not c["alertes"]: bad+=1; print('SANS ALERTE',g)
    if set(r['normes'] and [n['id'] for n in r['normes']])-set(NORME_VERS_FAMILLE): print('norme sans famille', [n['id'] for n in r['normes']])
print('collections cohérentes' if not bad else f'{bad} problèmes')

# Tableau de la norme (soudage), chimique, haute visibilité, froid : décisions du 29/12/2026
def norm(g, annexe=(), chim=None):
    r = analyser_population({"population": "X", "grille": g, "chim": chim}, list(annexe))
    return [n["label"] for n in r["normes"]], " ".join(r["alertes"])
TIG, ETABLI, CONFINE = "Soudure_C1_Soudage_TIG", "Soudure_C1_Machines_soudage_etabli", "Soudure_C2_Machines_espaces_confines"
assert norm({"CL1": "+"}, [TIG, ETABLI])[0] == ["EN ISO 11611 classe 1"]
assert norm({"CL1": "+"}, [TIG, CONFINE])[0] == ["EN ISO 11611 classe 2"]
assert norm({"CL1": "+"}, ["Soudure_C2_Soudage_MAG", ETABLI])[0] == ["EN ISO 11611 classe 2"]
assert norm({"HVN": "+"})[0] == ["EN ISO 20471"]
assert norm({"CHIM": "+"})[0] == ["EN 13034 type 6 (chimique)"]
assert norm({"CHIM": "+"}, chim={"Z": "non"})[0] == [] and "FDS" in norm({"CHIM": "+"}, chim={"Z": "non"})[1]
assert norm({"CHIM": "+"}, chim={"AA": "oui"})[0] == []
assert "chambre négative" in norm({"EN342": "+", "EN14058": "+"})[1]
print("décisions du 29/12 : OK")

# Questionnaire visibilité : chaque ligne du document de Karine
from visibilite import TABLE
V = {("61", "passif"): "CL3", ("60", "passif"): "CL2", ("30", "passif"): "CL1"}
for (v, u), c in V.items():
    assert all(TABLE[f"{v}|{u}|{p}|{a}"] == c for p in ("jour", "nuit", "mixte") for a in ("oui", "non"))
for v in ("15", "30", "60"):
    assert TABLE[f"{v}|actif|mixte|non"] == TABLE[f"{v}|actif|nuit|non"] == "AMJN"
    assert TABLE[f"{v}|actif|jour|non"] == "FAIBLE" and TABLE[f"{v}|actif|jour|oui"] == "HSE"
assert TABLE["15|passif|nuit|non"] == "AMN" and TABLE["15|passif|mixte|non"] == "AMJN" and TABLE["15|passif|jour|non"] == "HSE"
assert TABLE["60|variable|jour|non"] == "CL2" and all(TABLE[f"61|actif|{p}|{a}"] == "CL3" for p in ("jour", "nuit", "mixte") for a in ("oui", "non")) and len(TABLE) == 72
def visi(v, u, p, a, **k):
    r = analyser_population({"population": "X", "grille": {k.pop("case", "HVN"): "+", "CHIM": "+"}, "visi": dict(vitesse=v, usager=u, periode=p, aggravant=a, **k)}, [])
    return [n["label"] for n in r["normes"]], [x["collections"] for x in r["collections"]["propositions"]], " ".join(r["alertes"])
assert visi("60", "passif", "jour", "non")[0][0] == "EN ISO 20471" and visi("60", "passif", "jour", "non")[1] == [["Delta HV multirisques"]]
assert visi("30", "actif", "jour", "non")[0] == ["EN 13034 type 6 (chimique)"]
assert visi("15", "passif", "jour", "non")[0][0] == "EN ISO 20471" and visi("15", "passif", "jour", "non", hse="CL1")[0][0] == "EN ISO 20471"
assert "17353" in visi("30", "actif", "nuit", "non")[0][0] and "Domaine routier" in visi("30", "actif", "nuit", "non", case="HVO")[2]
assert "sur la tenue complète" in " ".join(analyser_population({"population":"X","grille":{"HVN":"+"},"visi":dict(vitesse="30",usager="passif",periode="jour",aggravant="non")},[])["collections"]["alertes"])
print("questionnaire visibilité : OK")
