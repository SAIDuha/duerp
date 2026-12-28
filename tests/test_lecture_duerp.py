"""Le même contenu présenté de 9 façons doit donner les mêmes métiers et les mêmes questions."""
import glob
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, ".."))
from declencheurs import DECLENCHEURS  # noqa: E402
from lecture_duerp import lire_duerp  # noqa: E402
from moteur import declenche, norm, questions_par_population  # noqa: E402

ATTENDU = {"atelier soudage": "CHZ", "quai logistique": "AEF", "maintenance": "NPRST", "bureaux": ""}
for f in sorted(glob.glob(os.path.join(ICI, "formats", "*.pdf"))):
    with open(f, "rb") as h:
        lignes, _ = lire_duerp(h.read())
    vu = {norm(p["population"]): "".join(q["id"] for q in p["questions"] if q["pertinente"]) for p in questions_par_population(lignes)}
    assert vu == ATTENDU, (os.path.basename(f), vu)
    print("OK", os.path.basename(f))

PHRASES = {
    "A": ["Déplacement à pied dans la cour, circulation de poids lourds", "Stationnement et circulation sur le site, accident de personne, voiture / camion", "Collecte des déchets en bord de route"],
    "C": ["Posture agenouillée pour pose de carrelage", "Travail au ras du sol"], "E": ["Entrée dans les chambres froides à -20°C"],
    "G": ["Travaux de plein air"], "H": ["Travaux par points chauds"], "M": ["Découpe métal, projection d'étincelles"],
    "N": ["Charge des engins | incendie, explosion", "Poussières de farine, risque d'explosion"],
    "R": ["Vérification des éléments électriques, choc électrique", "Travaux d'ordre électrique"], "U": ["Manipulation de métal liquide"],
    "Z": ["Produits d'entretien", "Application de peintures et vernis", "Produits phytosanitaires", "Huiles de coupe", "Colles et résines"]}
RIEN = ["Trajet domicile travail, accident de la route, voiture", "Travail sur écran, fatigue visuelle", "Harcèlement moral",
        "Installation électrique du site, électrocution", "Coupure avec un cutter", "Éclatement de pneu, explosion", "Mal de dos, manutention", "Opération en dehors de la power zone", "Chute, carrelage cassé",
        "Fumer près des archives, explosion / incendie"]
for q, ps in PHRASES.items():
    for p in ps:
        assert declenche(q, norm(p)), (q, p)
for p in RIEN:
    assert not [q for q in DECLENCHEURS if declenche(q, norm(p))], (p, [q for q in DECLENCHEURS if declenche(q, norm(p))])
print("OK mots")

# L'électricité « toute unité » ne va pas aux autres métiers quand un métier a déjà ses lignes
G = {"population": "Toute unité", "texte": "contact avec armoires électriques | électrocution", "page": 1}
B = {"population": "Bureaux", "texte": "travail sur écran", "page": 1}
M = {"population": "Maintenance", "texte": "intervenir sur l'armoire TGBT", "page": 1}
arc = lambda ls: ["R" in [q["id"] for q in p["questions"] if q["pertinente"]] for p in questions_par_population(ls)]
assert arc([B, M, G]) == [False, True] and arc([B, G]) == [True]
print("OK électricité générale")
