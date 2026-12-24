"""Aller-retour : grille -> PDF officiel -> import. La grille relue doit être identique (PDF à champs et PDF aplati)."""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("OUTIL_EPI_DB", "/tmp/test_lecture.db")
import pymupdf  # noqa: E402

import app  # noqa: E402
from formulaire import CLES, generer_pdf  # noqa: E402
from lecture_etude import lire_etude  # noqa: E402

random.seed(1)
for n in (1, 7, 20):
    pops = []
    for i in range(n):
        ks = random.sample([k for k in CLES if k not in ("HVN", "CL1")], random.randint(1, 5))
        pops.append({"population": f"Métier {i + 1}", "grille": {k: random.choice(["+", "+++"]) for k in ks},
                     "preponderant": ks[0] if len(ks) > 1 else ""})
    mode, annexe, res = app._dossier({"mode": "grille", "annexe": ["Soudure_C2_Soudage_MAG"], "populations": pops})
    pdf = generer_pdf({"mode": mode, "fichier": "", "infos": {"Client_Societe": "ACME"}, "annexe": annexe, "populations": res})
    plat = pymupdf.open(stream=pdf)
    plat.bake()
    for contenu in (pdf, plat.tobytes()):
        lu = lire_etude(contenu)
        assert lu["tout"]["rows"] == pops, "grille relue différente"
        soude = any("CL2" in p["grille"] for p in pops)   # sans soudeur, l'annexe soudure reste vide
        assert lu["annexe"] == (["Soudure_C2_Soudage_MAG"] if soude else [])
        assert lu["infos"]["Client_Societe"] == "ACME"
    print(n, "métiers : aller-retour identique")
