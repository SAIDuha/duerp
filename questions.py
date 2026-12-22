"""Questionnaire client (A..AA) + règles questions -> normes.

Les règles de compute_norms() reproduisent À L'IDENTIQUE l'outil Excel NETEXIAL
« OUTIL_COMMERCIAL_V4_1.xlsm » (onglet QUESTIONNAIRE, colonnes cachées N à U,
lignes 5 à 22, et macro VBA Verification_Norme) :
  - chaque norme a une formule de décision : X (acceptée), 0 (non), ERR (incohérent) ;
  - les normes sont regroupées par famille (HV, PG, FR1, FR2, FR3, SO, EL, ARC, CH, CI) ;
  - dans chaque famille, la PREMIÈRE norme acceptée (ordre des lignes) donne le
    niveau MINIMUM exigé ; les autres normes acceptées de la famille sont des
    niveaux supérieurs qui conviennent aussi.
Les lignes 23 à 26 de l'Excel (Alpha / Delta / MULTI / « Contactez R&D ») ne sont
pas branchées dans l'Excel : elles sont reprises ici uniquement sous forme d'alertes.
"""

# gate = id de la question « porte » : si sa réponse est "non", la question est masquée
QUESTIONS = [
    # HV
    {"id": "A", "cat": "HV", "gate": None, "text": "Y-a-t-il des risques de Non Visibilité ?"},
    {"id": "B", "cat": "HV", "gate": "A", "text": "Travaillez-vous sur le domaine routier ?"},
    # PG
    {"id": "C", "cat": "PG", "gate": None, "text": "Le porteur se met-il à genoux ?"},
    {"id": "D", "cat": "PG", "gate": "C", "text": "Le porteur travaille-t-il sur sol irrégulier ?"},
    # FROID
    {"id": "E", "cat": "FROID", "gate": None, "text": "Le porteur travaille-t-il dans des zones froides < -5°C ?"},
    {"id": "F", "cat": "FROID", "gate": None, "text": "Le porteur travaille-t-il dans des zones froides > -5°C ?"},
    {"id": "G", "cat": "FROID", "gate": None, "text": "Le porteur a-t-il besoin d'une protection contre les intempéries ?"},
    # SOUDURE
    {"id": "H", "cat": "SOUDURE", "gate": None, "text": "Le porteur a-t-il à effectuer du soudage ?"},
    {"id": "I", "cat": "SOUDURE", "gate": "H", "text": "Le porteur subit-il des projections et gouttelettes légères ?"},
    {"id": "J", "cat": "SOUDURE", "gate": "H", "text": "Le porteur subit-il des projections et gouttelettes importantes ?"},
    {"id": "K", "cat": "SOUDURE", "gate": "H", "text": "Travaille-t-il dans des espaces confinés ?"},
    {"id": "L", "cat": "SOUDURE", "gate": "H", "text": "Soude-t-il en hauteur, au-dessus de la tête ou en positions inconfortables ?"},
    # MEULAGE
    {"id": "M", "cat": "MEULAGE", "gate": None, "text": "Le porteur est-il mené à effectuer des opérations de meulage ?"},
    # ELECTROSTATIQUE
    {"id": "N", "cat": "ELECTROSTATIQUE", "gate": None, "text": "Le porteur travaille-t-il dans une atmosphère explosible ?"},
    {"id": "O", "cat": "ELECTROSTATIQUE", "gate": None, "text": "Votre activité nécessite-t-elle la dissipation de l'électricité statique ?"},
    {"id": "P", "cat": "ELECTROSTATIQUE", "gate": None, "text": "Le porteur évolue-t-il dans des zones ATEX ?"},
    {"id": "Q", "cat": "ELECTROSTATIQUE", "gate": None, "text": "Le porteur nécessite-t-il une protection ESD ?"},
    # ARC
    {"id": "R", "cat": "ARC", "gate": None, "text": "Le porteur doit-il être protégé contre les dangers thermiques d'un arc électrique > 4 kA ?"},
    {"id": "S", "cat": "ARC", "gate": None, "text": "Le porteur doit-il être protégé contre les dangers thermiques d'un arc électrique 4 kA < x < 7 kA ?"},
    {"id": "T", "cat": "ARC", "gate": None, "text": "Le client réclame-t-il un EPI ATPV ?"},
    # CHALEUR
    {"id": "U", "cat": "CHALEUR", "gate": None, "text": "Le porteur est-il en contact avec des flammes ou des sources de chaleur ?"},
    {"id": "V", "cat": "CHALEUR", "gate": "U", "text": "Le porteur est-il en contact avec de l'aluminium en fusion ?"},
    {"id": "W", "cat": "CHALEUR", "gate": "U", "text": "Le porteur est-il en contact avec du fer en fusion en petites projections ?"},
    {"id": "X", "cat": "CHALEUR", "gate": "U", "text": "Le porteur est-il en contact avec du fer en fusion en grosses projections ?"},
    {"id": "Y", "cat": "CHALEUR", "gate": "U", "text": "Le client réclame-t-il une classification ABCDEF spécifique ?"},
    # CHIMIQUE
    {"id": "Z", "cat": "CHIMIQUE", "gate": None, "text": "Le porteur est-il soumis à des risques nécessitant une protection chimique ? (petites projections légères)"},
    {"id": "AA", "cat": "CHIMIQUE", "gate": "Z", "text": "Les produits utilisés sont-ils hors de la liste suivante : acide sulfurique 30 %, soude 10 %, o-xylène, butane ?"},
]

QUESTION_IDS = [q["id"] for q in QUESTIONS]

# ───────────────── catalogue des normes de l'Excel (colonne P) ─────────────────
LIBELLES = {
    "ISO20471-CL1": "EN ISO 20471 classe 1",
    "ISO20471-CL2": "EN ISO 20471 classe 2",
    "ISO20471-CL3": "EN ISO 20471 classe 3",
    "EN14404-N0": "EN 14404 niveau 0",
    "EN14404-N1": "EN 14404 niveau 1",
    "EN342": "EN 342 (froid < -5 °C)",
    "EN14058": "EN 14058 (froid > -5 °C)",
    "EN343": "EN 343 (intempéries)",
    "ISO11611-CL1": "EN ISO 11611 classe 1",
    "ISO11611-CL2": "EN ISO 11611 classe 2",
    "ISO1149-5": "EN 1149-5 (électrostatique)",
    "IEC61482-2": "IEC 61482-2 (arc électrique)",
    "ISO11612A1B1C1D0E0F0": "EN ISO 11612 A1 B1 C1 D0 E0 F0",
    "ISO11612A1B1C1D0E1F1": "EN ISO 11612 A1 B1 C1 D0 E1 F1",
    "ISO11612A1B1C1D0E2F0": "EN ISO 11612 A1 B1 C1 D0 E2 F0",
    "ISO11612A1B1C1D0E2F1": "EN ISO 11612 A1 B1 C1 D0 E2 F1",
    "ISO11612A1B1C1D3E3F1": "EN ISO 11612 A1 B1 C1 D3 E3 F1",
    "EN13034-6": "EN 13034 type 6 (chimique)",
}

FAMILLES = {  # code famille Excel (colonne N) -> (nom affiché, questions concernées)
    "HV": ("Haute visibilité", "AB"),
    "PG": ("Protection des genoux", "CD"),
    "FR1": ("Froid", "E"),
    "FR2": ("Fraîcheur", "F"),
    "FR3": ("Intempéries", "G"),
    "SO": ("Soudage", "HIJKL"),
    "EL": ("Électrostatique", "NO"),
    "ARC": ("Arc électrique", "RST"),
    "CH": ("Chaleur / flamme", "UVWX"),
    "CI": ("Chimique", ["Z", "AA"]),
}


def _decisions(v):
    """Formules de la colonne O (« DEC ») de l'Excel, lignes 5 à 22, dans l'ordre.
    v[id] vaut 1 (oui) ou 0. Renvoie [(famille, norme, niveau Q, décision)]."""
    L6 = f"A{v['A']}B{v['B']}"
    L9 = f"C{v['C']}D{v['D']}"
    L16 = f"H{v['H']}I{v['I']}J{v['J']}"
    L20 = f"K{v['K']}L{v['L']}"
    L24 = f"N{v['N']}O{v['O']}"
    L29 = f"R{v['R']}S{v['S']}T{v['T']}"
    L33 = f"U{v['U']}V{v['V']}W{v['W']}X{v['X']}"
    L39 = f"Z{v['Z']}AA{v['AA']}"

    def hv(xs):  # O5 / O6 / O7
        return "X" if L6 in xs else ("ERR" if L6 == "A0B1" else 0)

    def pg(xs):  # O8 / O9
        return "X" if L9 in xs else ("ERR" if L9 == "C0D1" else 0)

    so_cl1_cond = L16 == "H1I1J0" and L20 == "K0L0"
    so_cl2_cond = L16 in ("H1I0J1", "H1I1J1") or L20 in ("K1L0", "K1L1", "K0L1")
    if so_cl1_cond:
        o13, o14 = "X", 0
    elif so_cl2_cond:
        o13, o14 = 0, "X"
    elif L16 == "H1I0J0":
        o13 = o14 = "ERR"
    else:
        o13 = o14 = 0

    return [
        ("HV", "ISO20471-CL1", 1, hv(("A1B0",))),                       # O5
        ("HV", "ISO20471-CL2", 2, hv(("A1B0",))),                       # O6
        ("HV", "ISO20471-CL3", 3, hv(("A1B0", "A1B1"))),                # O7
        ("PG", "EN14404-N0", 1, pg(("C1D0",))),                         # O8
        ("PG", "EN14404-N1", 2, pg(("C1D1", "C1D0"))),                  # O9
        ("FR1", "EN342", 1, "X" if v["E"] else 0),                      # O10
        ("FR2", "EN14058", 1, "X" if v["F"] else 0),                    # O11
        ("FR3", "EN343", 1, "X" if v["G"] else 0),                      # O12
        ("SO", "ISO11611-CL1", 1, o13),                                 # O13
        ("SO", "ISO11611-CL2", 2, o14),                                 # O14
        ("EL", "ISO1149-5", 1, "X" if L24 in ("N1O1", "N1O0", "N0O1") else 0),   # O15
        ("ARC", "IEC61482-2", 1, "X" if L29 == "R1S0T0" else 0),        # O16
        ("CH", "ISO11612A1B1C1D0E0F0", 1, "X" if L33 == "U1V0W0X0" else 0),                                   # O17
        ("CH", "ISO11612A1B1C1D0E1F1", 2, "X" if L33 in ("U1V0W1X0", "U1V0W0X0") else 0),                     # O18
        ("CH", "ISO11612A1B1C1D0E2F0", 3, "X" if L33 in ("U1V0W0X1", "U1V0W1X1", "U1V0W0X0") else 0),         # O19
        ("CH", "ISO11612A1B1C1D0E2F1", 4, "X" if L33 in ("U1V0W1X1", "U1V0W0X1", "U1V0W0X0") else 0),         # O20
        ("CH", "ISO11612A1B1C1D3E3F1", 5, "X" if L33 in ("U1V1W1X0", "U1V1W0X1", "U1V1W0X0", "U1V1W1X1",
                                                        "U1V0W1X1", "U1V0W0X1", "U1V0W0X0") else 0),          # O21
        ("CI", "EN13034-6", 1, "X" if L39 == "Z1AA0" else ("ERR" if L39 == "Z0AA1" else 0)),                 # O22
    ]


def code_niveaux(answers: dict) -> str:
    """Code à 10 chiffres de la macro Verification_Norme (niveau minimum par famille, 0 = rien).
    Un vêtement convient si, pour chaque famille, son niveau est >= à ce code."""
    v = _valeurs(answers)
    out = []
    for fam in FAMILLES:
        lvl = next((q for f, _, q, d in _decisions(v) if f == fam and d == "X"), 0)
        out.append(str(lvl))
    return "".join(out)


def _valeurs(answers: dict) -> dict:
    a = dict(answers)
    for q in QUESTIONS:  # une question de détail dont la question principale est à « non » vaut non
        if q["gate"] and a.get(q["gate"]) == "non":
            a[q["id"]] = "non"
    return {q["id"]: 1 if a.get(q["id"]) == "oui" else 0 for q in QUESTIONS}


def compute_norms(answers: dict) -> dict:
    """answers : {id: 'oui'|'non'|'inconnu'} -> normes (niveau minimum par famille) + alertes."""
    v = _valeurs(answers)
    dec = _decisions(v)
    normes, alertes = [], []

    def rep(ids):
        return ", ".join(f"{i} {'oui' if v[i] else 'non'}" for i in ids)

    for fam, (nom, ids) in FAMILLES.items():
        lignes = [(n, q, d) for f, n, q, d in dec if f == fam]
        if any(d == "ERR" for _, _, d in lignes):
            if fam == "SO":
                alertes.append("Soudage : aucune projection indiquée (I légères ou J importantes) — à préciser pour choisir la classe EN ISO 11611.")
            else:
                alertes.append(f"{nom} : réponses incohérentes ({rep(ids)}), à corriger avec le client.")
            continue
        acceptees = [n for n, _, d in lignes if d == "X"]
        if not acceptees:
            continue
        mini, autres = acceptees[0], acceptees[1:]
        normes.append({"id": mini, "famille": nom, "label": LIBELLES[mini], "niveau": "minimum exigé",
                       "aussi": [LIBELLES[x] for x in autres],
                       "pourquoi": [f"Réponses : {rep(ids)}"]})

    # cas que l'Excel ne convertit pas en norme -> alertes (rien n'est ajouté automatiquement)
    if v["M"]:
        alertes.append("Meulage (M) : l'Excel ne retient pas de norme ; il oriente vers la gamme Alpha.")
    if v["P"]:
        alertes.append("Zones ATEX (P) : l'Excel ne retient pas de norme ; il oriente vers la gamme multirisques (MULTI).")
    if v["Q"]:
        alertes.append("Protection ESD (Q) : cas non couvert — l'Excel indique « Contactez le département R&D et Marketing ».")
    if v["S"]:
        alertes.append("Arc électrique 4–7 kA (S) : cas non couvert — l'Excel indique « Contactez le département R&D et Marketing ».")
    if v["T"]:
        alertes.append("EPI ATPV demandé (T) : non traité par l'Excel, à voir avec le département R&D et Marketing.")
    if v["R"] and (v["S"] or v["T"]):
        alertes.append("Arc électrique : avec S ou T à « oui », l'Excel ne retient pas IEC 61482-2. À valider avec R&D.")
    if v["Y"]:
        alertes.append("Classification ABCDEF spécifique demandée (Y) : non traitée par l'Excel, reprendre l'exigence exacte du client.")
    if v["Z"] and v["AA"]:
        alertes.append("Produits chimiques hors liste testée (AA) : l'Excel ne retient pas EN 13034, étude au cas par cas avec R&D.")

    a = dict(answers)
    for q in QUESTIONS:
        if q["gate"] and a.get(q["gate"]) == "non":
            a[q["id"]] = "non"
    inconnues = [q["id"] for q in QUESTIONS if a.get(q["id"]) == "inconnu"]
    if inconnues:
        alertes.append("Questions sans réponse (traitées comme « non ») : " + ", ".join(inconnues))

    return {"normes": normes, "alertes": alertes, "code": code_niveaux(answers)}
