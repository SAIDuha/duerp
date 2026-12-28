"""Moteur déterministe : PDF -> lignes du DUERP -> questions à poser.

Même PDF = même résultat, sur n'importe quel ordinateur (aucun hasard, aucune IA).
"""
import io
import re
import unicodedata

import pdfplumber

try:
    import pymupdf as fitz  # PyMuPDF récent
except ImportError:  # anciennes versions
    import fitz

from declencheurs import DECLENCHEURS
from questions import QUESTIONS


def norm(s: str) -> str:
    """minuscules, sans accents, sans ponctuation, espaces uniques."""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


# ───────────────────────── lecture du tableau ─────────────────────────

H_UNITE = re.compile(r"\b(unites? de travail|unites?|zones?|postes? de travail|metiers?|groupes? homogenes?|geh|ghe|populations?|services?|secteurs?|ateliers?|lieux?)\b")
H_TEXTE = re.compile(r"\b(risques?|dangers?|situations?|descriptions?|consequences?|dommages?|activites?|taches?|operations?|phenomenes?|sources?|expositions?|evenements?|materiels?|produits?)\b")
H_EXCLU = re.compile(r"\b(maitrise|prevention|mesures?|actions?|moyens?|responsables?|delais?|dates?|etat|avancement|frequences?|gravites?|cotation|niveau|brut|residuel|criticite|probabilite|realisation|commentaires?|observations?|efficacite|priorite|score|note)\b")


def _detect_header(cells):
    """Renvoie (i_unite, [i_textes]) si la ligne est une ligne d'en-tête, sinon None.
    Une ligne d'en-tête = au moins 50 % de cellules courtes qui sont des intitulés de colonne
    (certains PDF coupent les intitulés en morceaux : « Fréqu ence », « Sco re »)."""
    n = [norm(c) for c in cells]
    pleines = [c for c in n if c]
    intitules = [c for c in pleines if len(c) <= 60 and (H_UNITE.search(c) or H_TEXTE.search(c) or H_EXCLU.search(c))]
    if len(pleines) < 3 or len(intitules) < 3 or len(intitules) < 0.5 * len(pleines):
        return None
    unite = next((i for i, c in enumerate(n) if c and H_UNITE.search(c) and not H_EXCLU.search(c)), None)
    textes = [i for i, c in enumerate(n) if c and i != unite and H_TEXTE.search(c) and not H_EXCLU.search(c)]
    if unite is None or not textes:
        return None
    return unite, textes


def _dans(bbox, plage, tol=4):
    """Le centre horizontal de la cellule est-il dans la plage (x0, x1) d'une colonne d'en-tête ?"""
    xc = (bbox[0] + bbox[2]) / 2
    return plage[0] - tol <= xc <= plage[1] + tol


def lignes_depuis_tableaux(data: bytes, suivi=None):
    """Lit les tableaux du PDF (pdfplumber, sans IA, résultat identique partout).
    Les colonnes sont rattachées à l'en-tête par leur POSITION sur la page, ce qui supporte
    les pages suivantes sans en-tête ou avec un nombre de colonnes différent.
    Renvoie [{population, texte, page}] ou [] si aucun tableau exploitable.
    suivi (facultatif) reçoit {(page, n° de tableau): nb de lignes lues}."""
    lignes, plage_u, plages_t, derniere_unite = [], None, None, ""
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for pno, page in enumerate(pdf.pages, start=1):
            for n_tab, tab in enumerate(page.find_tables()):
                derniere_unite = ""  # une cellule fusionnée ne déborde pas d'un tableau à l'autre
                for i_row, (row, raw) in enumerate(zip(tab.rows, tab.extract())):
                    cells = [(bb, clean(t)) for bb, t in zip(row.cells, raw)]
                    # l'en-tête est en haut du tableau (après un éventuel titre) : on ne le cherche pas plus bas,
                    # sinon une ligne de données comme « Distribution / Service | risque… » pourrait être prise pour lui
                    head = _detect_header([t for _, t in cells]) if i_row < 3 else None
                    if head:
                        iu, its = head
                        if cells[iu][0] is None or any(cells[i][0] is None for i in its):
                            continue
                        plage_u = (cells[iu][0][0], cells[iu][0][2])
                        plages_t = [(cells[i][0][0], cells[i][0][2]) for i in its]
                        continue
                    if plage_u is None:
                        continue  # pas encore d'en-tête reconnu
                    unite = next((t for bb, t in cells if bb and t and _dans(bb, plage_u)), "")
                    textes = [t for bb, t in cells if bb and t and not _dans(bb, plage_u)
                              and any(_dans(bb, p) for p in plages_t)]
                    unite = unite or derniere_unite  # cellule fusionnée : on reprend l'unité du dessus
                    texte = " | ".join(textes)
                    if not unite or not texte:
                        continue
                    derniere_unite = unite
                    lignes.append({"population": unite, "texte": texte, "page": pno})
                    if suivi is not None:
                        suivi[(pno, n_tab)] = suivi.get((pno, n_tab), 0) + 1
    return lignes


def texte_complet(data: bytes) -> str:
    doc = fitz.open(stream=data, filetype="pdf")
    return "\n".join(f"--- page {i+1} ---\n{p.get_text()}" for i, p in enumerate(doc))


# ───────────────────────── règles ─────────────────────────

_COMPILED = {}
for qid, regle in DECLENCHEURS.items():
    alts = []
    for alt in regle["si"]:
        alts.append(tuple(re.compile(x) for x in (alt if isinstance(alt, tuple) else (alt,))))
    _COMPILED[qid] = (alts, [re.compile(x) for x in regle.get("sauf", [])])


def declenche(qid: str, texte_norm: str):
    """Renvoie le mot-clé qui déclenche la question, ou None."""
    alts, sauf = _COMPILED[qid]
    if any(s.search(texte_norm) for s in sauf):
        return None
    for alt in alts:
        found = [rx.search(texte_norm) for rx in alt]
        if all(found):
            # règles « ^(?!…) » : on n'affiche que le mot trouvé, pas toute la ligne
            return " + ".join(m.group(m.lastindex) if m.re.pattern.startswith("^") and m.lastindex else m.group(0) for m in found)
    return None


# Unités qui désignent TOUT le personnel : ce ne sont pas des populations,
# leurs risques s'appliquent à chaque population du DUERP.
UNITES_COMMUNES = re.compile(
    r"^(toutes? (les )?unites?( de travail)?|toutes? (les )?unites? de travail|tous (les )?services|"
    r"tous (les )?postes|tous (les )?salaries|tout le personnel|ensemble du personnel|"
    r"ensemble des (unites|salaries|services|postes)|commun|communs|general|generale|site)$"
)


def questions_par_population(lignes, propositions=None):
    """Regroupe les lignes par population (ordre du DUERP) et applique les règles.
    Les lignes d'une unité « Toute unité » (et équivalents) sont ajoutées à chaque population.
    propositions = {n° de ligne: {questions}} trouvées par la relecture Gemini.
    Une question est « a_verifier » si elle ne repose que sur Gemini ou sur une ligne sans métier connu."""
    propositions = propositions or {}
    lignes = [dict(l, ia=propositions.get(i, ())) for i, l in enumerate(lignes)]
    pops, ordre, communes = {}, [], []
    for l in lignes:
        k = norm(l["population"])
        if UNITES_COMMUNES.match(k):
            communes.append(l)
            continue
        if k not in pops:
            pops[k] = {"population": l["population"], "lignes": []}
            ordre.append(k)
        pops[k]["lignes"].append(l)

    if not ordre and communes:  # DUERP sans aucune autre unité : on garde la population commune
        nom = "Tous les métiers" if communes[0].get("doute") else communes[0]["population"]
        pops["_"] = {"population": nom, "lignes": communes}
        ordre, communes = ["_"], []

    # Arc électrique : si un métier a déjà ses propres lignes (la maintenance), le risque électrique général
    # (« toute unité : contact avec une armoire ») n'est pas demandé à tous les autres métiers.
    propre = {q: any(declenche(q, norm(l["texte"])) for k in ordre for l in pops[k]["lignes"]) for q in "RST"}

    out = []
    for k in ordre:
        p = pops[k]
        toutes = [(l, False) for l in p["lignes"]] + [(l, True) for l in communes]
        questions = []
        for q in QUESTIONS:
            preuves = []
            if q["id"] in _COMPILED:
                for l, commune in toutes:  # lignes propres d'abord, puis lignes communes
                    if commune and propre.get(q["id"]) and not l.get("doute"):
                        continue
                    # l["texte"] ne contient pas le nom de l'unité (une unité « Extérieur » ne déclenche donc pas « en extérieur »)
                    mot = declenche(q["id"], norm(l["texte"]))
                    ia = q["id"] in l["ia"]
                    if mot or ia:
                        preuves.append({"texte": l["texte"][:300], "page": l["page"], "mot": mot,
                                        "commune": commune, "ia": ia, "doute": not mot or bool(l.get("doute"))})
            preuves.sort(key=lambda x: x["doute"])   # les preuves sûres d'abord (ordre du DUERP conservé)
            questions.append({
                "a_verifier": bool(preuves) and preuves[0]["doute"],
                "id": q["id"],
                "pertinente": bool(preuves),
                "preuves": preuves[:3],
                "nb_preuves": len(preuves),
            })
        out.append({"population": p["population"], "nb_lignes": len(p["lignes"]),
                    "nb_lignes_communes": len(communes), "questions": questions})
    return out
