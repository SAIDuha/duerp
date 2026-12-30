"""Formulaire « Étude des besoins client – Process EPI » (V05/2021) :
  - la grille des risques par fonction (cas SANS DUERP : saisie directe dans l'outil) ;
  - conversion grille <-> réponses A..AA (pour réutiliser compute_norms, donc l'Excel V4_1) ;
  - choix des collections NETEXIAL (tableau récapitulatif de Karine) ;
  - remplissage du PDF officiel (modeles/Etude_besoins_client_EPI.pdf, champs nommés).
"""
import io
import os
from itertools import combinations

import pymupdf

from collections_epi import (COLLECTIONS, NIVEAUX_A_VERIFIER, NOMS_FAMILLES,
                             NORME_VERS_FAMILLE)
from questions import QUESTIONS, compute_norms
from temps import aujourdhui
from visibilite import RESULTATS, decider, resume

MODELE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "modeles", "Etude_besoins_client_EPI.pdf")
NB_LIGNES_PDF = 16      # lignes « Fonction » de la page 2
NB_LIGNES_EPI = 11      # lignes du tableau « EPI préconisés » de la page 3

# ───────────────────────── colonnes de la grille (page 2 du formulaire) ─────────────────────────
# clé, suffixe du champ PDF, libellé, groupe
COLONNES = [
    ("B", "Chaleur_convective_B", "Chaleur convective (B)", "Thermiques · ISO 11612"),
    ("C", "Chaleur_radiante_C", "Chaleur radiante (C)", "Thermiques · ISO 11612"),
    ("D", "Projection_alu_D", "Projection aluminium en fusion (D)", "Thermiques · ISO 11612"),
    ("E", "Projection_fer_E", "Projection de fer (E)", "Thermiques · ISO 11612"),
    ("F", "Chaleur_contact_F", "Chaleur de contact (F)", "Thermiques · ISO 11612"),
    ("CL1", "Soudure_CL1", "CL1", "Soudure · ISO 11611"),
    ("CL2", "Soudure_CL2", "CL2", "Soudure · ISO 11611"),
    ("EN342", "Froid_EN342", "-50 °C à +5 °C (EN 342)", "Froid"),
    ("EN14058", "Froid_EN14058", "-5 °C à +5 °C (EN 14058)", "Froid"),
    ("EN343", "Intemperies_EN343", "Intempéries (EN 343)", "Intempéries"),
    ("ARC", "Arc_electrique", "Arc électrique (IEC 61482-2)", "Électrique"),
    ("STAT", "Electricite_statique", "Électricité statique (EN 1149-5)", "Électrique"),
    ("CHIM", "Chimique_projection", "Petite projection de liquide (EN 13034-6)", "Chimique"),
    ("HVO", "Visibilite_O", "Domaine routier : O", "Non visibilité · ISO 20471"),
    ("HVN", "Visibilite_N", "Domaine routier : N", "Non visibilité · ISO 20471"),
    ("GEN", "Protection_genoux", "Protection genoux (EN 14404)", "Protection genoux"),
]
CLES = [c[0] for c in COLONNES]
SUFFIXE = {c[0]: c[1] for c in COLONNES}
LIBELLE = {c[0]: c[2] for c in COLONNES}

# annexe soudure (page 4) : clé = nom du champ PDF
ANNEXE_SOUDURE = [
    ("Soudure_C1_Soudage_gaz", "Soudage aux gaz", 1, "technique"),
    ("Soudure_C1_Soudage_TIG", "Soudage TIG", 1, "technique"),
    ("Soudure_C1_Soudage_MIG_courant_faible", "Soudage MIG (courant faible)", 1, "technique"),
    ("Soudure_C1_Microsoudage_plasma", "Microsoudage au plasma", 1, "technique"),
    ("Soudure_C1_Brasage", "Brasage", 1, "technique"),
    ("Soudure_C1_Soudage_points", "Soudage par points", 1, "technique"),
    ("Soudure_C1_Soudage_MMA_rutile", "Soudage MMA (électrode recouverte de rutile)", 1, "technique"),
    ("Soudure_C1_Machines_oxycoupage", "Appareils d'oxycoupage", 1, "machine"),
    ("Soudure_C1_Machines_decoupage_fusion_plasma", "Appareils de découpage par fusion plasma", 1, "machine"),
    ("Soudure_C1_Machines_soudage_electrique_resistance", "Appareils de soudage électrique avec résistance", 1, "machine"),
    ("Soudure_C1_Machines_projection_thermique", "Appareils pour projection thermique", 1, "machine"),
    ("Soudure_C1_Machines_soudage_etabli", "Soudage sur établi", 1, "machine"),
    ("Soudure_C2_Soudage_MIG_courant_eleve", "Soudage MIG (avec courant élevé)", 2, "technique"),
    ("Soudure_C2_Soudage_MAG", "Soudage MAG (avec CO2 ou mélange de gaz)", 2, "technique"),
    ("Soudure_C2_Soudage_arc_fil_fourre", "Soudage à l'arc au fil fourré auto-protégé", 2, "technique"),
    ("Soudure_C2_Decoupage_fusion_plasma", "Découpage par fusion plasma", 2, "technique"),
    ("Soudure_C2_Gougeage", "Gougeage", 2, "technique"),
    ("Soudure_C2_Oxycoupage", "Oxycoupage", 2, "technique"),
    ("Soudure_C2_Projection_thermique", "Projection thermique", 2, "technique"),
    ("Soudure_C2_Soudage_MMA_base_cellulose", "Soudage MMA (électrode de base ou recouverte de cellulose)", 2, "technique"),
    ("Soudure_C2_Machines_espaces_confines", "Dans des espaces confinés", 2, "machine"),
    ("Soudure_C2_Machines_soudage_hauteur", "En hauteur, au-dessus de la tête ou en positions inconfortables", 2, "machine"),
]
ANNEXE_CLES = {a[0] for a in ANNEXE_SOUDURE}
ANNEXE_C2 = {a[0] for a in ANNEXE_SOUDURE if a[2] == 2}


def classer_soudure(grille: dict, annexe: list) -> dict:
    """Tableau de la norme : une seule case de la classe 2 cochée impose la classe 2."""
    if _on(grille.get("CL1")) and any(a in ANNEXE_C2 for a in annexe):
        grille = {("CL2" if k == "CL1" else k): v for k, v in grille.items()}
    return grille


def _on(v) -> bool:
    return bool(v) and str(v).strip() not in ("", "0", "-")


# ───────────────────────── grille -> réponses A..AA ─────────────────────────

def grille_vers_reponses(grille: dict, annexe: list, chim: dict = None):
    """Une ligne de la grille -> réponses du questionnaire (oui / non).
    Renvoie (reponses, notes) ; notes = explications affichées dans « pourquoi » / alertes."""
    g = {k: (grille or {}).get(k, "") for k in CLES}
    r = {q["id"]: "non" for q in QUESTIONS}
    notes = []

    def oui(*ids):
        for i in ids:
            r[i] = "oui"

    # Thermiques (ISO 11612)
    if any(_on(g[k]) for k in ("B", "C", "D", "E", "F")):
        oui("U")
    if _on(g["D"]):
        oui("V")
    if _on(g["E"]):
        if g["E"].strip() == "+++":
            oui("X")
            notes.append("Projection de fer « +++ » : traitée comme grosses projections (E2).")
        else:
            oui("W")
            notes.append("Projection de fer « + » : traitée comme petites projections (E1).")
    if _on(g["F"]) and not _on(g["E"]) and not _on(g["D"]):
        oui("W")  # seul niveau de l'Excel qui inclut F1 sans grosses projections : A1 B1 C1 D0 E1 F1
        notes.append("Chaleur de contact (F) : niveau F1 exigé, la première référence qui l'inclut est E1 F1.")
    # Soudure (ISO 11611)
    if _on(g["CL1"]) or _on(g["CL2"]):
        oui("H")
        if _on(g["CL2"]):
            oui("J")
        else:
            oui("I")
        if "Soudure_C2_Machines_espaces_confines" in annexe:
            oui("K")
        if "Soudure_C2_Machines_soudage_hauteur" in annexe:
            oui("L")
        if _on(g["CL1"]) and not _on(g["CL2"]) and r["K"] + r["L"] != "nonnon":
            notes.append("Annexe soudure : espaces confinés ou soudage en hauteur cochés, la classe 2 est exigée.")
    # Froid / intempéries
    if _on(g["EN342"]):
        oui("E")
    if _on(g["EN14058"]):
        oui("F")
    if _on(g["EN343"]):
        oui("G")
    # Électrique
    if _on(g["ARC"]):
        oui("R")
    if _on(g["STAT"]):
        oui("O")
    # Chimique : mêmes questions que dans le cas avec DUERP (Z = petites projections, AA = produits hors liste)
    chim = chim or {}
    if _on(g["CHIM"]):
        if chim.get("Z") == "non":
            notes.append("Risque chimique coché, mais pas seulement de petites projections : l'EN 13034 type 6 n'est pas "
                         "retenue. Envoyer les FDS des produits à Patricia, Karine et Nicolas.")
        else:
            oui("Z")
            if chim.get("AA") == "oui":
                oui("AA")
                notes.append("Envoyer les FDS des produits à Patricia, Karine et Nicolas.")
    # Visibilité
    if _on(g["HVO"]) or _on(g["HVN"]):
        oui("A")
        if _on(g["HVO"]):
            oui("B")
    if _on(g["HVO"]) and _on(g["HVN"]):
        notes.append("Domaine routier coché à la fois O et N : traité comme O (domaine routier).")
    # Genoux
    if _on(g["GEN"]):
        oui("C")
    return r, notes


def reponses_vers_grille(rep: dict, annexe: list = ()):
    """Cas AVEC DUERP : réponses du questionnaire -> cases de la grille du formulaire (« X »)."""
    o = lambda i: rep.get(i) == "oui"  # noqa: E731
    g = {k: "" for k in CLES}
    if o("U"):
        g["B"] = g["C"] = "X"
        if o("V"):
            g["D"] = "X"
        if o("X"):
            g["E"] = "+++"
        elif o("W"):
            g["E"] = "+"
    if o("H"):
        cl2 = o("J") or o("K") or o("L")
        g["CL2" if cl2 else "CL1"] = "X"
    if o("E"):
        g["EN342"] = "X"
    if o("F"):
        g["EN14058"] = "X"
    if o("G"):
        g["EN343"] = "X"
    if o("R") or o("S") or o("T"):
        g["ARC"] = "X"
    if o("O") or o("N"):
        g["STAT"] = "X"
    if o("Z"):
        g["CHIM"] = "X"
    if o("A"):
        g["HVO" if o("B") else "HVN"] = "X"
    if o("C"):
        g["GEN"] = "X"
    return g


def annexe_depuis_reponses(reponses_pops):
    """Cas AVEC DUERP : seules les questions K (espaces confinés) et L (hauteur) se retrouvent dans l'annexe."""
    out = set()
    for rep in reponses_pops:
        if rep.get("H") == "oui" and rep.get("K") == "oui":
            out.add("Soudure_C2_Machines_espaces_confines")
        if rep.get("H") == "oui" and rep.get("L") == "oui":
            out.add("Soudure_C2_Machines_soudage_hauteur")
    return sorted(out)


# ───────────────────────── collections ─────────────────────────

def choisir_collections(normes: list):
    """Normes minimum exigées -> collection(s) qui couvrent TOUT, avec le moins de familles en plus.
    Essaie 1 collection, puis 2, puis 3 portées ensemble."""
    requis = {}
    for n in normes:
        fam, lvl = NORME_VERS_FAMILLE.get(n["id"], (None, 0))
        if fam:
            requis[fam] = max(requis.get(fam, 0), lvl)
    if not requis:
        return {"requis": [], "propositions": [], "alertes": []}

    def couverture(combo):
        c = {}
        for col in combo:
            for f, lv in col["couvre"].items():
                c[f] = max(c.get(f, 0), lv)
        return c

    propositions = []
    for k in (1, 2, 3):
        valides = []
        for combo in combinations(COLLECTIONS, k):
            cov = couverture(combo)
            if any(cov.get(f, 0) < lv for f, lv in requis.items()):
                continue
            # chaque collection doit apporter au moins une famille exigée
            if k > 1 and any(not any(f in requis for f in col["couvre"]) for col in combo):
                continue
            # pas de collection inutile : sans elle, la combinaison ne couvrirait plus tout
            if k > 1 and any(all(couverture([x for x in combo if x is not col]).get(f, 0) >= lv
                                 for f, lv in requis.items()) for col in combo):
                continue
            en_plus = sorted(f for f in cov if f not in requis)
            surplus = sum(lv - requis.get(f, 0) for f, lv in cov.items())  # ex. soudage classe 2 quand la classe 1 suffit
            valides.append(((len(en_plus), surplus), combo, en_plus))
        if valides:
            best = min(v[0] for v in valides)
            for _, combo, en_plus in [v for v in valides if v[0] == best][:4]:
                propositions.append({
                    "collections": [c["nom"] for c in combo],
                    "gammes": [c["gamme"] for c in combo],
                    "en_plus": [NOMS_FAMILLES[f] for f in en_plus],
                })
            break

    alertes = []
    if not propositions:
        manquent = [NOMS_FAMILLES[f] for f in requis
                    if not any(c["couvre"].get(f, 0) >= requis[f] for c in COLLECTIONS)]
        alertes.append("Aucune collection du tableau ne couvre toutes les normes exigées"
                       + (f" (aucune ne couvre : {', '.join(manquent)})" if manquent else "")
                       + ". À voir avec le marché textile.")
    verif = [NIVEAUX_A_VERIFIER[f] for f in requis if f in NIVEAUX_A_VERIFIER]
    if propositions and verif:
        alertes.append("Le tableau des collections ne précise pas " + ", ".join(verif)
                       + " : vérifier sur la fiche produit que la collection atteint le niveau minimum.")
    return {"requis": [NOMS_FAMILLES[f] + (" classe 2" if f == "SO" and lv == 2 else "")
                       for f, lv in requis.items()],
            "propositions": propositions, "alertes": alertes}


# ───────────────────────── calcul complet d'une population ─────────────────────────

# colonnes de la grille qui justifient chaque norme (préfixe de l'id de la norme)
_SOURCES = {"ISO20471": ("HVO", "HVN"), "EN14404": ("GEN",), "EN342": ("EN342",), "EN14058": ("EN14058",),
            "EN343": ("EN343",), "ISO11611": ("CL1", "CL2"), "ISO1149": ("STAT",), "IEC61482": ("ARC",),
            "EN13034": ("CHIM",), "ISO11612": ("B", "C", "D", "E", "F")}


def _ajuster_grille(res, g, annexe):
    """Cas sans DUERP : (1) chaleur de contact (F) => indice F1 obligatoire, même avec grosses projections ;
    (2) « pourquoi » exprimé avec les cases de la grille plutôt qu'avec les lettres des questions."""
    from questions import LIBELLES
    par_label = {v: k for k, v in LIBELLES.items()}
    for n in res["normes"]:
        if n["id"].startswith("ISO11612") and _on(g.get("F")) and n["id"].endswith("F0"):
            ids_aussi = [par_label[a] for a in n["aussi"] if a in par_label]
            mieux = next((i for i in ids_aussi if i.endswith(("F1", "F2", "F3"))), None)
            if mieux:
                n["aussi"] = [LIBELLES[i] for i in ids_aussi[ids_aussi.index(mieux) + 1:]]
                n["id"], n["label"] = mieux, LIBELLES[mieux]
        cles = next((v for pre, v in _SOURCES.items() if n["id"].startswith(pre)), ())
        cases = [f"{LIBELLE[k]} {g[k]}" for k in cles if _on(g.get(k))]
        pourquoi = ["Grille : " + ", ".join(cases)] if cases else []
        if n["id"].startswith("ISO11611") and any(a in ANNEXE_C2 for a in annexe):
            pourquoi.append("Annexe soudure : " + ", ".join(a[1] for a in ANNEXE_SOUDURE if a[0] in annexe and a[2] == 2))
        n["pourquoi"] = pourquoi or n["pourquoi"]


def _visibilite(res, q, route, notes):
    """Remplace la classe de l'Excel par le résultat du questionnaire visibilité (tableau A.1 de l'EN 17353)."""
    i = next((k for k, n in enumerate(res["normes"]) if n["id"].startswith("ISO20471")), None)
    if i is None:
        return
    n = res["normes"][i]
    code, hse = decider(q)
    if code is None:
        n.update(label="EN ISO 20471", niveau="classe à définir", aussi=[])
        notes.append("Visibilité : le tableau de la norme ne tranche pas ce cas, une décision du HSE du client est nécessaire."
                     if hse else "Visibilité : remplir le questionnaire pour connaître la norme et la classe.")
        return
    titre, _, norme = RESULTATS[code]
    pourquoi = [f"Questionnaire visibilité : {resume(q)}" + (" ; décidé par le HSE du client" if hse else "")]
    if code.startswith("CL"):   # « ne précise pas la classe, juste 20471 » (Karine, 29/12/2026) : la classe reste un repère à l'écran
        titre, norme = "Risque élevé : EN ISO 20471", (norme[0], "EN ISO 20471")
    res["visibilite"] = {"titre": titre, "pourquoi": pourquoi[0]}
    if route and not code.startswith("CL"):
        notes.append(f"Domaine routier coché, alors que le questionnaire donne « {titre} » : à confirmer avec Karine.")
    if norme is None:
        del res["normes"][i]
        notes.append(titre + ".")
        return
    n.update(id=norme[0], label=norme[1], aussi=[], pourquoi=pourquoi,
             famille="Haute visibilité" if code.startswith("CL") else "Visibilité améliorée")
    if code.startswith("CL"):
        n["niveau"] = "classe selon la tenue complète"
    if norme[0] == "EN17353":
        notes.append("EN 17353 : pas de collection, mais une liste d'articles homologués en cours de référencement (des bandes suffisent parfois). Voir avec Karine.")


def analyser_population(p: dict, annexe: list):
    """p = {population, reponses?} (avec DUERP) ou {population, grille, preponderant?} (sans DUERP)."""
    notes = []
    if "grille" in p:
        p = {**p, "grille": classer_soudure(p.get("grille") or {}, annexe)}
        reponses, notes = grille_vers_reponses(p["grille"], annexe, p.get("chim"))
    else:
        reponses = p.get("reponses", {})
    res = compute_norms(reponses)
    if "grille" in p:
        _ajuster_grille(res, p.get("grille") or {}, annexe)
        # en mode grille, chaque case vide est un vrai « non » : pas d'alerte « sans réponse »
        res["alertes"] = [a for a in res["alertes"] if not a.startswith("Questions sans réponse")]
        g = p.get("grille") or {}
        if _on(g.get("CL2")) and annexe and not any(a in ANNEXE_C2 for a in annexe):
            res["alertes"].append("Soudage classe 2 demandé, alors que le tableau de la norme ne donne que la classe 1 : à confirmer.")
    ids = {n["id"] for n in res["normes"]}
    if {"EN342", "EN14058"} <= ids:
        notes.append("Froid modéré et grand froid retenus ensemble : demander si le porteur travaille vraiment en chambre négative.")
    _visibilite(res, p.get("visi"), reponses.get("B") == "oui", notes)
    res["alertes"] = notes + res["alertes"]
    col = choisir_collections(res["normes"])
    col["note"] = ""   # remplace « rien de plus que l'exigé » quand ce n'est pas vrai
    if col["propositions"] and any(n["id"].startswith("ISO20471") for n in res["normes"]):
        col["alertes"].append("Haute visibilité : la classe dépend du haut, du bas et du besoin. À vérifier sur la tenue complète.")
    if any(n["id"] == "EN17353" for n in res["normes"]):
        col["note"] = "articles EN 17353 choisis à part"
        for x in col["propositions"]:
            x["collections"] = x["collections"] + ["articles EN 17353"]
            x["gammes"] = x["gammes"] + ["en cours de référencement"]
    return {"population": p.get("population", ""), **res, "collections": col, "reponses": reponses}


# ───────────────────────── PDF ─────────────────────────

def _champs(page, name):
    """Champs de la page portant ce nom. Le formulaire (387 champs) n'est parcouru qu'une fois par page."""
    index = getattr(page, "_index_champs", None)
    if index is None:
        index = {}
        for w in page.widgets():
            index.setdefault(w.field_name, []).append(w.xref)
        page._index_champs = index
    return [page.load_widget(x) for x in index.get(name, [])]


HELV = pymupdf.Font("helv")


def _largeur(texte, taille):
    return HELV.text_length(texte, fontsize=taille)   # accents, œ et apostrophes compris


MARGE = 7   # points perdus à gauche et à droite dans un champ du formulaire


def _lignes(texte, largeur, taille):
    """Découpe un texte en lignes de `largeur` points (Helvetica, coupure aux espaces)."""
    out, cur = [], ""
    for mot in texte.split():
        while _largeur(mot, taille) > largeur and len(mot) > 1:   # mot plus long que la ligne
            n = len(mot) - 1
            while n > 1 and _largeur(mot[:n], taille) > largeur:
                n -= 1
            if cur:
                out.append(cur)
                cur = ""
            out.append(mot[:n])
            mot = mot[n:]
        essai = f"{cur} {mot}" if cur else mot
        if _largeur(essai, taille) <= largeur:
            cur = essai
        else:
            out.append(cur)
            cur = mot
    return out + [cur] if cur else out


def _taille_qui_tient(texte, largeur, hauteur, maxi, mini):
    """(taille, nb de lignes) de la plus grande police qui tient dans la case, sinon None."""
    t = maxi
    while t >= mini:
        n = len(_lignes(texte, largeur - MARGE, t))
        if n <= 1 or 2.5 + n * 1.17 * t <= hauteur:
            return t, n
        t -= 0.25
    return None


def _set_text(page, name, value, maxi=None, mini=5):
    """Remplit un champ. Renvoie False si le texte ne tient pas en entier à l'affichage (il reste entier dans le champ)."""
    tient = True
    for w in _champs(page, name):
        if w is None:
            continue
        w.field_value = value or ""
        if name.startswith("Risques_") and not name.endswith("_Fonction"):
            w.text_fontsize = 9  # même taille pour toutes les cases de la grille (X, +, +++)
            w.update()
            break
        taille = maxi or w.text_fontsize or 9
        if value:
            r = _taille_qui_tient(value, w.rect.width, w.rect.height, taille, mini)
            tient = r is not None
            t, n = r or (mini, 1)
            if maxi or t != taille or n > 1:
                w.text_fontsize = t
            if n > 1:
                w.field_flags |= pymupdf.PDF_TX_FIELD_IS_MULTILINE
        w.update()
        break
    return tient


def _set_check(page, name, on_state):
    """Case à cocher (ou groupe de cases portant le même nom) : coche celle dont l'état « on » vaut on_state."""
    for w in _champs(page, name):
        if w.field_type in (pymupdf.PDF_WIDGET_TYPE_CHECKBOX, pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON):
            w.field_value = w.on_state() if (on_state is True or w.on_state() == on_state) else "Off"
            w.update()


def _court(label):
    """« EN ISO 11611 classe 2 » -> « ISO 11611 cl. 2 » (place limitée dans le tableau de la page 3)."""
    import re
    label = re.sub(r"\s*\(.*?\)", "", label).replace("EN ISO ", "ISO ")
    label = label.replace("classe ", "cl. ").replace("niveau ", "niv. ").replace(" type ", "-")
    return re.sub(r"A(\d) B(\d) C(\d) D(\d) E(\d) F(\d)", r"A\1B\2C\3D\4E\5F\6", label)


def _sur_plusieurs_champs(page, noms, texte, maxi=9, mini=6):
    """Répartit un texte sur des lignes de formulaire successives, même taille partout. False si ça ne tient pas."""
    champs = [_champs(page, n)[0] for n in noms]
    largeur = min(w.rect.width for w in champs) - MARGE
    t = maxi
    while t >= mini:
        lignes = _lignes(texte, largeur, t)
        if len(lignes) <= len(noms):
            for n, ligne in zip(noms, lignes + [""] * len(noms)):
                _set_text(page, n, ligne, maxi=t)
            return True
        t -= 0.25
    return False


def _remplir_grille(page, pops, debut):
    """Remplit les 16 lignes « Fonction » de la page 2 avec pops[debut:debut+16]."""
    for i in range(NB_LIGNES_PDF):
        ln = f"Risques_L{i + 1:02d}_"
        p = pops[debut + i] if debut + i < len(pops) else None
        _set_text(page, ln + "Fonction", p["population"] if p else "", mini=3.5)
        for k in CLES:
            _set_text(page, ln + SUFFIXE[k], (p["grille"].get(k, "") if p else "") or "")
        if p and p.get("preponderant") in SUFFIXE:
            # « entourer le risque prépondérant »
            for w in _champs(page, ln + SUFFIXE[p["preponderant"]]):
                r = pymupdf.Rect(w.rect) + (-1, -1, 1, 1)
                a = page.add_circle_annot(r)
                a.set_colors(stroke=(0.99, 0.38, 0))
                a.set_border(width=1.2)
                a.update()


def _annexe_detail(doc, pops, textes):
    """Page(s) ajoutée(s) à la fin quand tout ne tient pas dans le formulaire : rien n'est perdu."""
    marine, gris = (0.078, 0.106, 0.302), (0.76, 0.82, 0.92)
    police = HELV
    larg, haut = doc[0].rect.width, doc[0].rect.height
    cols = [(20, 165), (190, 165), (360, 215)]
    page = tw = None
    y = 0.0

    def nouvelle():
        nonlocal page, tw, y
        if page:
            tw.write_text(page)
        page = doc.new_page(width=larg, height=haut)
        page.draw_rect(pymupdf.Rect(0, 0, larg, 54), color=marine, fill=marine)
        titre = pymupdf.TextWriter(page.rect, color=(1, 1, 1))
        titre.append((20, 34), "Annexe – Détail par métier", font=police, fontsize=17)
        titre.write_text(page)
        tw = pymupdf.TextWriter(page.rect, color=marine)
        y = 78.0

    def rangee(cellules, taille=8.5, trait=True):
        nonlocal y
        blocs = [_lignes(c or "–", w, taille) for c, (_, w) in zip(cellules, cols)]
        h = max(len(b) for b in blocs) * taille * 1.25 + 7
        if y + h > haut - 30:
            nouvelle()
        for b, (x, _) in zip(blocs, cols):
            for k, ligne in enumerate(b):
                tw.append((x, y + k * taille * 1.25), ligne, font=police, fontsize=taille)
        y += h
        if trait:
            page.draw_line((20, y - taille - 1), (larg - 20, y - taille - 1), color=gris, width=.6)

    nouvelle()
    for nom, texte in textes:
        for k, ligne in enumerate(_lignes(f"{nom} : {texte}", larg - 45, 9)):
            if y > haut - 40:
                nouvelle()
            tw.append((20, y), ligne, font=police, fontsize=9)
            y += 12
        y += 6
    if textes:
        y += 8
    rangee(["MÉTIER", "COLLECTION PRÉCONISÉE", "NORMES MINIMUM"], 8)
    for p in pops:
        props = p["collections"]["propositions"]
        col = " ou ".join(" + ".join(x["collections"]) for x in props) if props \
            else _sans_collection(p)
        rangee([p["population"], col, ", ".join(_court(n["label"]) for n in p["normes"])])
    tw.write_text(page)


def _sans_collection(p):
    if p["normes"] and all(n["id"] == "EN17353" for n in p["normes"]):
        return "articles EN 17353 (en cours de référencement)"
    return "à définir (aucune collection ne couvre tout)" if p["normes"] else "pas d'EPI requis"


def _collections_section2(page, pops):
    """Section 2 (3 lignes) : métier par métier si c'est lisible, sinon regroupé par collection. False = voir l'annexe."""
    noms = [f"Collections_{i}" for i in (1, 2, 3)]
    detail, groupes = [], {}
    for p in pops:
        props = p["collections"]["propositions"]
        if props:
            alt = " ou ".join(" + ".join(x["collections"]) for x in props)
        else:
            alt = _sans_collection(p)
        detail.append(f"{p['population']} : {alt}")
        groupes.setdefault(alt, []).append(p["population"])
    if len(detail) <= 3 and all(_largeur(t, 7) < 550 for t in detail):   # une ligne par métier
        for n, t in zip(noms, detail + [""] * 3):
            _set_text(page, n, t)
        return True
    if _sur_plusieurs_champs(page, noms, " ; ".join(detail), mini=7):
        return True
    if _sur_plusieurs_champs(page, noms, " ; ".join(f"{a} : {', '.join(m)}" for a, m in groupes.items()), mini=6.5):
        return True
    suite = "Détail par métier : voir l'annexe en fin de document."
    court = " ; ".join(f"{a} ({len(m)} métier{'s' if len(m) > 1 else ''})" for a, m in groupes.items())
    if not _sur_plusieurs_champs(page, noms, f"{court}. {suite}", mini=6.5):
        _sur_plusieurs_champs(page, noms, suite)
    return False


def generer_pdf(dossier: dict) -> bytes:
    """dossier = {mode, fichier, infos{}, annexe[], populations:[résultat analyser_population + grille + preponderant]}."""
    infos = dossier.get("infos", {}) or {}
    pops = dossier["populations"]
    doc = pymupdf.open(MODELE)
    p1, p2, p3, p4 = doc[0], doc[1], doc[2], doc[3]

    # page 1 : coordonnées
    champs_p1 = ["Client_Societe", "Client_Adresse", "Client_Tel_1", "Client_CP", "Client_Ville", "Client_RCS",
                 "Client_Date", "Client_Tel_2", "Client_Fax", "Client_Interlocuteur", "Client_Fonction",
                 "Client_Mail", "Client_Tel_direct", "Netexial_Interlocuteur", "Netexial_Site", "Netexial_Tel"]
    textes = []   # textes du client trop longs pour leur ligne : repris en entier dans l'annexe
    for c in champs_p1:
        if not _set_text(p1, c, infos.get(c, "")):
            textes.append((c.split("_", 1)[1].replace("_", " "), infos[c]))

    # page 2 : besoins
    for c, lib in (("Besoins_Activite", "Activité du client"), ("Besoins_Dotation", "Dotation actuelle"),
                   ("Besoins_Raison", "Raison du changement")):
        if not _set_text(p2, c, infos.get(c, "")):
            textes.append((lib, infos[c]))
    determination = (infos.get("Besoins_Determination") or "").strip()
    if not determination and dossier.get("mode") == "duerp":
        determination = (f"Risques relevés dans le DUERP fourni par le client ({dossier.get('fichier', '')}), "
                         "confirmés par le client lors de l'entretien.")
    determination = " ".join(determination.split())
    if not _sur_plusieurs_champs(p2, ["Besoins_Determination_1", "Besoins_Determination_2"], determination):
        _set_text(p2, "Besoins_Determination_1", _lignes(determination, 550, 8)[0], maxi=8)
        _set_text(p2, "Besoins_Determination_2", "(suite dans l'annexe en fin de document)", maxi=8)
        textes.append(("Détermination du besoin", determination))
    duerp = dossier.get("mode") == "duerp" or infos.get("DUERP_presente") == "Oui"   # « Oui » repris d'une étude importée
    _set_check(p2, "DUERP_presente", "Oui" if duerp else "Non")
    if infos.get("Synthese_risques") in ("Oui", "Non"):
        _set_check(p2, "Synthese_risques", infos["Synthese_risques"])

    # grille des risques (16 lignes ; au-delà, pages 2 supplémentaires)
    _remplir_grille(p2, pops, 0)

    # section 2 : collections préconisées
    besoin_annexe = not _collections_section2(p2, pops)
    if not _sur_plusieurs_champs(p2, ["Accessoires_1", "Accessoires_2"], infos.get("Accessoires", "")):
        textes.append(("Accessoires complémentaires", infos["Accessoires"]))
        _set_text(p2, "Accessoires_1", "voir l'annexe en fin de document")

    # page 3 : EPI préconisés (désignation = fonction, collection et normes minimum)
    date = infos.get("Client_Date") or aujourdhui().strftime("%d/%m/%Y")
    groupes = {}  # fonctions qui ont la même collection et les mêmes normes = une seule ligne
    for p in pops:
        if not p["normes"]:
            continue
        props = p["collections"]["propositions"]
        col = " + ".join(props[0]["collections"]) if props else _sans_collection(p).split(" (")[0].replace("à définir", "collection à définir")
        normes = ", ".join(_court(n["label"]) for n in p["normes"])
        groupes.setdefault((col, normes), []).append(p["population"])
    lignes_epi = []
    for (col, normes), f in groupes.items():
        t = f"{col} — {', '.join(f)} ({normes})"
        if not _taille_qui_tient(t, 267, 15, 8, 5):   # trop de métiers pour une ligne : le détail est dans l'annexe
            t = f"{col} — {len(f)} métier{'s' if len(f) > 1 else ''}, voir annexe ({normes})"
            besoin_annexe = True
        lignes_epi.append(t)
    if len(lignes_epi) > NB_LIGNES_EPI:
        lignes_epi = lignes_epi[:NB_LIGNES_EPI - 1] + ["Autres métiers : voir l'annexe en fin de document"]
        besoin_annexe = True
    for i in range(NB_LIGNES_EPI):
        t = lignes_epi[i] if i < len(lignes_epi) else ""
        _set_text(p3, f"EPI_L{i + 1:02d}_Date", date if t else "")
        _set_text(p3, f"EPI_L{i + 1:02d}_Designation", t, maxi=8)

    # page 4 : annexe soudure
    soudeurs = {}   # fonctions qui ont coché les mêmes cases = une seule page
    for p in pops:
        if p.get("annexe"):
            soudeurs.setdefault(tuple(p["annexe"]), []).append(p["population"])

    def annexe_soudure(page, cases, noms):
        for nom, *_ in ANNEXE_SOUDURE:
            _set_check(page, nom, nom in cases)
        if len(soudeurs) > 1:
            tw = pymupdf.TextWriter(page.rect, color=(0.078, 0.106, 0.302))
            for k, ligne in enumerate(_lignes("Fonction : " + ", ".join(noms), 560, 9)[:2]):
                tw.append((15, 137 + 11 * k), ligne, font=HELV, fontsize=9)
            tw.write_text(page)

    groupes_s = list(soudeurs.items())
    annexe_soudure(p4, *(groupes_s[0] if groupes_s else ((), [])))
    nc = [p["population"] for p in pops if p.get("soudage_nc")]
    if nc:   # engagement du client : risque thermique sans soudage
        lignes = _lignes("[X] Non concerné par le soudage (risque thermique seulement) : " + ", ".join(nc), 545, 9)
        if len(lignes) > 4:
            textes.append(("Non concerné par le soudage (risque thermique seulement)", ", ".join(nc)))
            lignes = [f"[X] Non concerné par le soudage : {len(nc)} fonctions, voir l'annexe en fin de document."]
        tw = pymupdf.TextWriter(p4.rect, color=(0.078, 0.106, 0.302))
        for k, ligne in enumerate(lignes):
            tw.append((15, 772 + 12 * k), ligne, font=HELV, fontsize=9)
        tw.write_text(p4)
    for cases, noms in groupes_s[1:]:   # soudeurs aux conditions différentes : une page chacun, à la suite
        extra = pymupdf.open(MODELE)
        annexe_soudure(extra[3], cases, noms)
        extra.select([3])
        extra.bake()
        doc.insert_pdf(extra)

    # plus de 16 fonctions : pages « grille » supplémentaires, insérées après la page 2
    if len(pops) > NB_LIGNES_PDF:
        pos = 2
        for debut in range(NB_LIGNES_PDF, len(pops), NB_LIGNES_PDF):
            extra = pymupdf.open(MODELE)
            _remplir_grille(extra[1], pops, debut)
            extra.select([1])
            extra.bake()  # champs figés : évite les doublons de noms de champs
            doc.insert_pdf(extra, start_at=pos)
            pos += 1

    for p in pops:   # la justification de la visibilité n'a pas de place dans le formulaire : elle est gardée en annexe
        if p.get("visibilite"):
            textes.append((f"Visibilité, {p['population']}", f"{p['visibilite']['titre']}. {p['visibilite']['pourquoi']}."))
    if besoin_annexe or textes:
        _annexe_detail(doc, pops, textes)

    buf = io.BytesIO()
    doc.save(buf, garbage=3, deflate=True)
    return buf.getvalue()
