"""Collections NETEXIAL et normes couvertes — FICHIER À METTRE À JOUR PAR NETEXIAL.

Source : « Tableau_Recapitulatif_Normes_EPI_v2.xlsx » (Karine Marcouyau, 09/12/2026),
onglet « Normes par Collection ».

Familles (mêmes codes que questions.FAMILLES, sauf le froid regroupé) :
  CH   = ISO 11612 (risque thermique)
  SO   = ISO 11611 soudage : 1 = classe 1, 2 = classe 2
  CI   = EN 13034-6 (liquides chimiques)
  EL   = EN 1149-5 (électricité statique)
  ARC  = IEC 61482-2 (arc électrique)
  HV   = ISO 20471 (haute visibilité) : la classe obtenue dépend du haut et du bas portés ensemble (Karine, 29/12/2026)
  FROID = EN 342 / EN 14058 (le tableau ne distingue pas les deux)
  FR3  = EN 343 (intempéries)
  PG   = EN 14404 (protection genoux)

Le tableau ne donne PAS les niveaux (classe HV, indices ISO 11612, niveau EN 14404) :
ils sont à vérifier sur la fiche produit (l'outil le signale).
"""

COLLECTIONS = [
    # gamme, collection, familles couvertes
    {"gamme": "Soudage", "nom": "Alpha soudage Classe 1", "couvre": {"CH": 1, "SO": 1}},
    {"gamme": "Soudage", "nom": "Delta soudage Classe 1", "couvre": {"CH": 1, "SO": 1, "EL": 1, "ARC": 1, "PG": 1}},
    {"gamme": "Soudage", "nom": "Delta soudage Classe 2", "couvre": {"CH": 1, "SO": 2, "EL": 1, "ARC": 1, "PG": 1}},
    {"gamme": "Soudage", "nom": "Marlan", "couvre": {"CH": 1, "SO": 1}},
    {"gamme": "Multirisques", "nom": "Alpha multirisques 245 & 350", "couvre": {"CH": 1, "SO": 1, "CI": 1, "EL": 1, "ARC": 1, "PG": 1}},
    {"gamme": "Multirisques", "nom": "Alpha Nomex", "couvre": {"CH": 1, "SO": 1, "CI": 1, "EL": 1, "ARC": 1}},
    {"gamme": "Multirisques", "nom": "Streetwear Protect", "couvre": {"CH": 1, "SO": 1, "CI": 1, "EL": 1, "ARC": 1, "PG": 1}},
    {"gamme": "Multirisques", "nom": "Delta multirisques", "couvre": {"CH": 1, "SO": 1, "CI": 1, "EL": 1, "ARC": 1, "PG": 1}},
    # listée deux fois dans le tableau (Multirisques et Haute visibilité) : une seule entrée ici
    {"gamme": "Multirisques / Haute visibilité", "nom": "Delta HV multirisques", "couvre": {"CH": 1, "SO": 1, "CI": 1, "EL": 1, "ARC": 1, "HV": 1, "PG": 1}},
    {"gamme": "Multirisques", "nom": "Chemises multirisques", "couvre": {"CH": 1, "CI": 1, "EL": 1}},
    {"gamme": "Haute visibilité", "nom": "Delta HV", "couvre": {"HV": 1}},
    {"gamme": "Haute visibilité", "nom": "Illum' in", "couvre": {"HV": 1, "FROID": 1, "FR3": 1}},
    {"gamme": "Haute visibilité", "nom": "Softshell", "couvre": {"HV": 1}},
    {"gamme": "Chimique", "nom": "Alpha risques chimiques", "couvre": {"CI": 1}},
    {"gamme": "Froid", "nom": "Pro' Tec", "couvre": {"FROID": 1}},
]

NOMS_FAMILLES = {
    "CH": "ISO 11612", "SO": "ISO 11611", "CI": "EN 13034-6", "EL": "EN 1149-5", "ARC": "IEC 61482-2",
    "HV": "ISO 20471", "FROID": "EN 342 / EN 14058", "FR3": "EN 343", "PG": "EN 14404",
}

# norme minimum (id de questions.LIBELLES) -> (famille du tableau des collections, niveau)
NORME_VERS_FAMILLE = {
    "ISO20471-CL1": ("HV", 1), "ISO20471-CL2": ("HV", 1), "ISO20471-CL3": ("HV", 1),
    "EN14404-N0": ("PG", 1), "EN14404-N1": ("PG", 1),
    "EN342": ("FROID", 1), "EN14058": ("FROID", 1), "EN343": ("FR3", 1),
    "ISO11611-CL1": ("SO", 1), "ISO11611-CL2": ("SO", 2),
    "ISO1149-5": ("EL", 1), "IEC61482-2": ("ARC", 1), "EN13034-6": ("CI", 1),
}
for _n in ("ISO11612A1B1C1D0E0F0", "ISO11612A1B1C1D0E1F1", "ISO11612A1B1C1D0E2F0",
           "ISO11612A1B1C1D0E2F1", "ISO11612A1B1C1D3E3F1"):
    NORME_VERS_FAMILLE[_n] = ("CH", 1)

# niveaux que le tableau des collections ne précise pas
NIVEAUX_A_VERIFIER = {
    "CH": "les indices ISO 11612 (A, B, C, D, E, F)",
    "PG": "le niveau EN 14404", "FROID": "EN 342 ou EN 14058",
}
