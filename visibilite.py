"""Questionnaire visibilité (Karine Marcouyau, 29/12/2026) — « Grille QCM, EN 17353:2020, annexe A, tableau A.1 ».

Quatre critères, une seule réponse par critère -> niveau de visibilité exigé.
Les cas que le tableau ne tranche pas demandent une décision du HSE du client (code « HSE »).
"""
from itertools import product

CRITERES = [
    ("vitesse", "Vitesse des véhicules", [("15", "≤ 15 km/h"), ("30", "≤ 30 km/h"), ("60", "≤ 60 km/h"), ("61", "> 60 km/h")]),
    ("usager", "Type d'usager de la route", [("passif", "Passif"), ("actif", "Actif"),
                                             ("variable", "Variable selon le contexte (arrêt / déplacement, jour / nuit)")]),
    ("periode", "Période d'exposition", [("jour", "Jour uniquement"), ("nuit", "Nuit uniquement"),
                                         ("mixte", "Jour et nuit (mixte / continu)")]),
    ("aggravant", "Facteurs aggravants locaux", [("non", "Non (pas d'impact identifié)"),
                                                 ("oui", "Oui (météo, contraste, densité du trafic ou autre)")]),
]

TOUR = "Visibilité 360° de jour et de nuit, forme entourant le torse."
RESULTATS = {   # code -> titre, règle affichée, norme (id, libellé)
    "CL3": ("Risque élevé : EN ISO 20471 classe 3", TOUR, ("ISO20471-CL3", "EN ISO 20471 classe 3")),
    "CL2": ("Risque élevé : EN ISO 20471 classe 2", TOUR, ("ISO20471-CL2", "EN ISO 20471 classe 2")),
    "CL1": ("Risque élevé : EN ISO 20471 classe 1", TOUR, ("ISO20471-CL1", "EN ISO 20471 classe 1")),
    "AMJN": ("Risque modéré : visibilité améliorée (EN 17353), jour et nuit",
             "Visibilité 360°, mouvement si applicable, quantité et qualité adaptées de jour et de nuit.",
             ("EN17353", "EN 17353 (visibilité améliorée, jour et nuit)")),
    "AMN": ("Visibilité améliorée (EN 17353), nuit",
            "Visibilité de nuit à 360°, pas nécessairement EN ISO 20471, sans « gadgets ».",
            ("EN17353", "EN 17353 (visibilité améliorée, nuit)")),
    "FAIBLE": ("Risque faible : visualisation, aucune norme exigée",
               "Usage non signalant (décoration, style). À réévaluer en cas de travail de nuit ou de facteur aggravant.", None),
}
CHOIX_HSE = ["CL3", "CL2", "CL1", "AMJN", "AMN", "FAIBLE"]


def orienter(vitesse, usager, periode, aggravant):
    """Tableau A.1 + règles de priorité -> code de RESULTATS, ou « HSE » si le tableau ne tranche pas."""
    if usager in ("passif", "variable"):   # « variable » : la ligne la plus exigeante, donc celle de l'usager passif
        if vitesse != "15":
            return {"61": "CL3", "60": "CL2", "30": "CL1"}[vitesse]
        if periode == "jour":
            return "HSE"                   # limite signalée par le document : passif, ≤ 15 km/h, de jour
        return "AMN" if periode == "nuit" and usager == "passif" else "AMJN"
    if vitesse == "61":
        return "CL3"                       # absent du tableau : réponse de Karine du 29/12/2026
    if periode != "jour":
        return "AMJN"
    return "HSE" if aggravant == "oui" else "FAIBLE"   # escalade : pas de « risque faible » sans revue


_VALEURS = {c: [v for v, _ in choix] for c, _, choix in CRITERES}
TABLE = {"|".join(k): orienter(*k) for k in product(*_VALEURS.values())}   # les 72 combinaisons, aussi utilisées par la page


def decider(q):
    """q = {vitesse, usager, periode, aggravant, hse?} -> (code ou None si incomplet, décidé par le HSE ?)."""
    q = q if isinstance(q, dict) else {}
    code = TABLE.get("|".join(str(q.get(c)) for c in _VALEURS))
    if code == "HSE":
        return (q["hse"], True) if q.get("hse") in RESULTATS else (None, True)
    return code, False


def resume(q):
    """« ≤ 30 km/h, passif, jour uniquement, … » pour justifier la norme."""
    lib = [dict(choix)[q[c]] for c, _, choix in CRITERES if q.get(c) in _VALEURS[c] and c != "aggravant"]
    txt = ", ".join([lib[0]] + [x.split(" (")[0].lower() for x in lib[1:]]) if lib else ""
    return txt + (", facteurs aggravants" if q.get("aggravant") == "oui" else "")
