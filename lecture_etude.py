"""Lecture d'une « Étude des besoins client – Process EPI » déjà remplie à l'ordinateur.

Deux versions du formulaire sont reconnues : NETEXIAL V05/2021 et Initial V05/2016.
On ne se fie pas au nom des champs mais à leur POSITION sur la page (modeles/plans_lecture.json) :
le PDF est donc lisible même s'il a été « aplati » (imprimé en PDF, champs disparus)."""
import json
import os
import re
import statistics

import pymupdf

from formulaire import ANNEXE_CLES, CLES

with open(os.path.join(os.path.dirname(__file__), "modeles", "plans_lecture.json"), encoding="utf-8") as _f:
    PLANS = json.load(_f)
NOM_VERSION = {"2021": "formulaire NETEXIAL 2021", "2016": "ancien formulaire Initial 2016"}
SEUIL_MOTS = 0.6       # part des mots imprimés du formulaire à retrouver pour reconnaître une page
VIDES = {"", "-", "--", "/", "0", "non", "n", "no", "na", "n/a", "aucun", "neant", "néant", "ras"}
CHAMPS_INFOS = ["Client_Societe", "Client_Adresse", "Client_CP", "Client_Ville", "Client_RCS", "Client_Tel_1",
                "Client_Tel_2", "Client_Fax", "Client_Interlocuteur", "Client_Fonction", "Client_Mail",
                "Client_Tel_direct", "Besoins_Activite", "Besoins_Dotation", "Besoins_Raison"]
LIB = {"A": "flamme (A)", "BC": "chaleur (B-C)", "B": "chaleur convective (B)", "C": "chaleur radiante (C)",
       "D": "aluminium en fusion (D)", "E": "fer en fusion (E)", "F": "chaleur de contact (F)", "SOUD": "soudure",
       "CL1": "soudure CL1", "CL2": "soudure CL2", "EN342": "grand froid", "EN14058": "froid modéré",
       "EN343": "intempéries", "ARC": "arc électrique", "STAT": "électricité statique", "CHIM": "projection de liquide",
       "HVO": "visibilité O", "HVN": "visibilité N", "GEN": "genoux"}


class EtudeIllisible(ValueError):
    """Message destiné à l'utilisateur."""


def _reconnaitre(page):
    """(version, rôle, a, b, c, d) avec x' = a·x + b et y' = c·y + d ; None si ce n'est pas une page connue."""
    vus = {}
    for x0, y0, _x1, _y1, t, *_ in page.get_text("words"):
        vus.setdefault(t, []).append((x0, y0))
    meilleur = None
    for version, roles in PLANS.items():
        for role, plan in roles.items():
            paires = [(p, vus[t][0]) for t, p in plan["mots"].items() if len(vus.get(t, ())) == 1]
            if len(paires) < 8:
                continue
            (a, b), (c, d) = _droite(paires, 0), _droite(paires, 1)
            # seuls comptent les mots retrouvés À LEUR PLACE (les autres pages du dossier ont des mots en commun)
            en_place = sum(abs(a * u[0] + b - v[0]) < 6 and abs(c * u[1] + d - v[1]) < 6 for u, v in paires)
            score = en_place / len(plan["mots"])
            if score >= SEUIL_MOTS and .5 < a < 2 and .5 < c < 2 and (not meilleur or score > meilleur[0]):
                meilleur = (score, version, role, a, b, c, d)
    return meilleur and meilleur[1:]


def _droite(paires, i):
    """Échelle et décalage d'un axe (médianes : insensible aux quelques mots déplacés)."""
    pentes = [(v[i] - v2[i]) / (u[i] - u2[i]) for k, (u, v) in enumerate(paires)
              for u2, v2 in paires[k + 1:] if abs(u[i] - u2[i]) > 100]
    a = statistics.median(pentes) if pentes else 1.0
    return a, statistics.median(v[i] - a * u[i] for u, v in paires)


def _morceaux(page):
    """Textes imprimés, un par saisie : un nom trop long qui déborde sur la case voisine reste rattaché à sa case."""
    out = []
    for bloc in page.get_text("rawdict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE)["blocks"]:
        for ligne in bloc.get("lines", []):
            for span in ligne["spans"]:
                for ch in span["chars"]:
                    x0, y0, x1, y1 = ch["bbox"]
                    m = out[-1] if out else None
                    if m and abs(x0 - m["x1"]) < .8 * span["size"] and abs(y0 - m["y0"]) < 2:
                        m["t"] += ch["c"]
                        m["x1"] = x1
                    else:
                        out.append({"t": ch["c"], "x0": x0, "x1": x1, "y0": y0, "y1": y1, "l": x1 - x0})
    return [m for m in out if m["t"].strip()]


def _lire_page(page, plan, a, b, c, d):
    """{case: texte | True} pour les cases remplies. Cases à cocher : True."""
    cases = {k: pymupdf.Rect(a * r[0] + b, c * r[1] + d, a * r[2] + b, c * r[3] + d) for k, r in plan["cases"].items()}

    def case_de(rect):
        x, y = (rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2
        return next((k for k, r in cases.items() if r.x0 - 1 <= x <= r.x1 + 1 and r.y0 - 1 <= y <= r.y1 + 1), None)

    cochables = {k for k in cases if "=" in k or k in ANNEXE_CLES}
    if ("R1:SOUD" in cases):   # 2016 : la visibilité O / N est une case à cocher
        cochables |= {k for k in cases if k.endswith((":HVO", ":HVN"))}
    out, champs = {}, 0
    for w in page.widgets():
        k = case_de(w.rect)
        if not k:
            continue
        champs += 1
        if w.field_type in (pymupdf.PDF_WIDGET_TYPE_CHECKBOX, pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON):
            if w.field_value and w.field_value != "Off" and w.field_value in (True, w.on_state()):
                out[k] = True
        elif str(w.field_value or "").strip():
            out[k] = " ".join(str(w.field_value).split())
    for an in page.annots(types=[pymupdf.PDF_ANNOT_FREE_TEXT]) or []:   # texte ajouté par-dessus le formulaire
        k, t = case_de(an.rect), " ".join((an.info.get("content") or "").split())
        if k and t and k not in out:
            out[k] = True if k in cochables else t
    if not champs:   # PDF aplati : on lit ce qui est imprimé dans chaque case
        for m in _morceaux(page):
            k = case_de(pymupdf.Rect(m["x0"], m["y0"], m["x0"] + m["l"], m["y1"]))   # case où le texte commence
            if k and k not in cochables:
                out[k] = (out.get(k, "") + " " + " ".join(m["t"].split())).strip()
        pix = page.get_pixmap(dpi=144, colorspace=pymupdf.csGRAY)
        for k in cochables:
            r = cases[k]
            mx, my = r.width * .25, r.height * .25
            x0, x1 = int((r.x0 + mx) * 2), int((r.x1 - mx) * 2)
            y0, y1 = int((r.y0 + my) * 2), int((r.y1 - my) * 2)
            pts = [pix.samples[y * pix.stride + x] for y in range(max(0, y0), min(pix.height, y1))
                   for x in range(max(0, x0), min(pix.width, x1))]
            if pts and sum(v < 110 for v in pts) / len(pts) > .12:
                out[k] = True

    # risque prépondérant : cercle (annotation, ou dessin si le PDF est aplati) autour d'une case de la grille
    ronds = [an.rect for an in page.annots(types=[pymupdf.PDF_ANNOT_CIRCLE, pymupdf.PDF_ANNOT_INK]) or []]
    if not champs:
        ronds += [g["rect"] for g in page.get_drawings() if sum(i[0] == "c" for i in g["items"]) >= 4]
    for r in ronds:
        k = case_de(r)
        if k and k.startswith("R") and not k.endswith(":NOM") and r.width < 1.8 * cases[k].width + 12 and r.width > 10:
            out["PREP:" + k.split(":")[0]] = k.split(":")[1]
    return out


def _niveau(brut, k, compte):
    """Ce que le client a écrit -> 0 (rien), 1 (+), 2 (++), 3 (+++), None (incompréhensible)."""
    if brut is True:
        return 1
    t = brut.strip().lower().replace(" ", "").replace("＋", "+")
    if t in VIDES:
        return 0
    if re.fullmatch(r"\++", t):
        return min(3, len(t))
    if t in ("x", "xx", "xxx", "oui", "o", "ok", "✓", "✔", "✗", "●", "1"):
        compte["croix"] += 1
        return 1
    if t in ("mineur", "faible"):
        return 1
    if t in ("majeur", "fort"):
        return 3
    return None


def _ligne(nom, niv, prep, plus_ignores):
    """Niveaux lus -> ligne de la grille de l'outil (16 colonnes, « + » ou « +++ »)."""
    # si « + » veut dire « pas concerné », l'échelle du client est ++ (mineur) / +++ (majeur) ;
    # sinon « ++ » n'existe pas dans le formulaire : compté +++ par prudence
    conv = {1: "", 2: "+", 3: "+++"} if plus_ignores else {1: "+", 2: "+++", 3: "+++"}
    v = {k: (conv.get(n, "") if k not in ("HVO", "HVN") else ("+" if n == 1 else "+++") if n else "")
         for k, n in niv.items()}
    g = {k: v.get(k, "") for k in CLES}
    if v.get("BC"):
        g["B"] = g["C"] = v["BC"]
    if v.get("A"):   # la flamme (A) est comprise dans toute référence ISO 11612 : reportée en B
        if not any(g[k] for k in "BCDEF"):
            g["B"] = v["A"]
    if v.get("SOUD"):
        g["CL2" if v["SOUD"] == "+++" else "CL1"] = v["SOUD"]
    for haut, bas in (("HVO", "HVN"), ("CL2", "CL1")):
        if g[haut] and g[bas]:
            g[haut], g[bas] = max(g[haut], g[bas], key=len), ""
    g = {k: x for k, x in g.items() if x}
    p = {"A": "B", "BC": "B", "SOUD": "CL2" if "CL2" in g else "CL1"}.get(prep, prep)
    return {"population": nom, "grille": g, "preponderant": p if p in g and len(g) > 1 else ""}


def est_une_etude(data: bytes) -> bool:
    """Le PDF contient-il la grille de l'étude des besoins ? (importé par erreur à la place d'un DUERP)"""
    try:
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            return not doc.needs_pass and any((_reconnaitre(p) or (0, 0))[1] == "grille" for p in list(doc)[:6])
    except Exception:  # noqa: BLE001
        return False


def lire_etude(data: bytes, fichier: str = "") -> dict:
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception:  # noqa: BLE001
        raise EtudeIllisible("Ce fichier n'est pas un PDF lisible.") from None
    if doc.needs_pass:
        raise EtudeIllisible("Ce PDF est protégé par un mot de passe.")
    lus, grilles, version = {}, [], None
    for page in list(doc)[:60]:
        r = _reconnaitre(page)
        if not r:
            continue
        v, role, *pos = r
        contenu = _lire_page(page, PLANS[v][role], *pos)
        if role == "grille":
            version = version or v
            grilles.append(contenu)
        for k, x in contenu.items():
            if not re.match(r"(R\d+|PREP):", k):
                lus.setdefault(k, x)
    if not grilles:
        if sum(len(p.get_text().strip()) for p in list(doc)[:6]) < 200:
            raise EtudeIllisible("Ce PDF est un scan ou une photo : l'outil ne lit que les études remplies à l'ordinateur. "
                                 "Choisis « Pas de document » et recopie la grille.")
        raise EtudeIllisible("La grille des risques de l'étude des besoins n'a pas été trouvée dans ce PDF. "
                             "Si c'est un DUERP, choisis « Un DUERP ».")

    # ── grille ──
    notes, compte = [], {"croix": 0}
    lignes, incompris, sans_nom, vides = [], [], 0, []
    for c in grilles:
        for i in range(1, 17):
            brut = {k.split(":")[1]: x for k, x in c.items() if k.startswith(f"R{i}:")}
            nom = str(brut.pop("NOM", "")).strip()[:80]
            niv = {}
            for k, x in brut.items():
                n = _niveau(x, k, compte)
                if n is None:
                    incompris.append(f"{nom or 'ligne ' + str(i)}, {LIB[k]} : « {str(x)[:20]} »")
                elif n:
                    niv[k] = n
            if not nom and not niv:
                continue
            if not nom:
                sans_nom += 1
                nom = f"Fonction {len(lignes) + 1}"
            if not niv:
                vides.append(nom)
            lignes.append((nom, niv, c.get(f"PREP:R{i}")))
    if not lignes:
        raise EtudeIllisible("Le formulaire est bien reconnu, mais la grille des risques est vide.")

    # « + » mis partout : le client a rempli toutes les cases, le « + » ne désigne sans doute pas un vrai risque
    colonnes = [k.split(":")[1] for k in PLANS[version]["grille"]["cases"] if k.startswith("R1:")]
    colonnes = [k for k in colonnes if k not in ("NOM", "HVO", "HVN")]
    remplies = [sum(k in niv for k in colonnes) for _, niv, _ in lignes if niv]
    plus = sum(n == 1 for _, niv, _ in lignes for k, n in niv.items() if k in colonnes)
    doute = bool(remplies) and sum(remplies) >= .75 * len(colonnes) * len(remplies) and plus >= .5 * sum(remplies)

    # ancien formulaire, « Domaine routier : N » coché presque partout : sans doute « non », pas « visibilité hors route »
    nb_n = sum("HVN" in niv for _, niv, _ in lignes)
    n_partout = version == "2016" and nb_n >= 2 and nb_n >= .75 * len(lignes)

    def variante(ignorer):
        sans_n = ignorer and n_partout
        rows = [_ligne(nom, {k: v for k, v in niv.items() if not (sans_n and k == "HVN")}, prep, ignorer)
                for nom, niv, prep in lignes]
        n = list(notes)
        deux = [f"{nom} ({', '.join(LIB[k] for k, v in niv.items() if v == 2)})" for nom, niv, _ in lignes if 2 in niv.values()]
        if deux:
            n.append("Le client a écrit « ++ », qui n'existe pas dans le formulaire. Compté "
                     + ("« + » (mineur)" if ignorer else "« +++ » (majeur), par prudence") + " pour : " + " ; ".join(deux) + ".")
        if ignorer:
            n.append(f"Les « + » simples ({plus} cases) ont été ignorés : à confirmer avec le client.")
        if n_partout:
            n.append(f"Visibilité, domaine routier : « N » coché pour {nb_n} métiers sur {len(lignes)}. "
                     + ("Lu comme « non », donc aucune haute visibilité exigée. Si un métier circule près de chariots ou de "
                        "véhicules, cocher « Visibilité hors route »." if sans_n else
                        "Lu comme un risque de visibilité hors route : si le client voulait dire « non », le retirer."))
        soud = [r["population"] for r in rows if {"CL1", "CL2"} & set(r["grille"])]
        if soud and version == "2016":
            n.append("L'ancien formulaire n'a qu'une colonne soudure : « + » donne la classe 1, « +++ » la classe 2. À vérifier pour : "
                     + ", ".join(soud) + ".")
        if soud and not annexe:
            n.append("Soudure cochée, mais l'annexe soudure est vide : demander le type de soudage au client.")
        return {"rows": rows, "notes": n, "nb": sum(len(r["grille"]) for r in rows)}

    annexe = sorted(k for k in lus if k in ANNEXE_CLES)
    if compte["croix"]:
        notes.append(f"{compte['croix']} case(s) cochée(s) sans intensité : comptées « + » (mineur). "
                     "À préciser surtout pour la projection de fer (E).")
    if version == "2016" and any("A" in niv and not {"BC", "D", "E"} & set(niv) for _, niv, _ in lignes):
        notes.append("Flamme (A) : pas de colonne dans le formulaire actuel, reportée en chaleur convective (B).")
    if version == "2016":
        notes.append("L'ancien formulaire n'a pas de colonne « chaleur de contact (F) » : poser la question au client.")
    if incompris:
        notes.append("Case(s) non comprise(s), laissée(s) vide(s) : " + " ; ".join(incompris[:12]) + ".")
    if sans_nom:
        notes.append(f"{sans_nom} ligne(s) sans nom de fonction : à nommer.")
    if vides:
        notes.append("Aucun risque indiqué pour : " + ", ".join(vides) + ".")

    # ── coordonnées et besoins ──
    infos = {k: str(lus[k])[:300] for k in CHAMPS_INFOS if lus.get(k)}
    for k in ("Client_Tel_1", "Client_Tel_2"):   # étiquette voisine imprimée dans la zone (PDF aplati)
        if k in infos:
            infos[k] = re.sub(r"^Fax ?: ?", "", infos[k])
    infos = {k: v for k, v in infos.items() if v}
    if "Client_CP" in infos:   # une lettre par case dans l'ancien formulaire
        infos["Client_CP"] = infos["Client_CP"].replace(" ", "")
    if lus.get("Client_Societe_2"):
        infos["Client_Societe"] = (infos.get("Client_Societe", "") + " " + str(lus["Client_Societe_2"])).strip()[:300]
    det = " ".join(str(lus[k]) for k in ("Besoins_Determination_1", "Besoins_Determination_2") if lus.get(k))
    if det:
        infos["Besoins_Determination"] = det[:300]
    if lus.get("Accessoires_1"):
        infos["Accessoires"] = str(lus["Accessoires_1"])[:300]
    for champ in ("DUERP_presente", "Synthese_risques"):
        o, n = lus.get(champ + "=Oui"), lus.get(champ + "=Non")
        if bool(o) != bool(n):
            infos[champ] = "Oui" if o else "Non"
    if infos.get("DUERP_presente") == "Oui":
        notes.append("Le client indique avoir un DUERP : le demander, l'analyse sera plus précise.")

    out = {"fichier": fichier, "version": NOM_VERSION[version], "nb_metiers": len(lignes), "annexe": annexe,
           "infos": infos, "tout": variante(False), "doute": None}
    if doute:
        out["doute"] = {"plus": plus, "n_partout": n_partout, "sans_plus": variante(True)}
    return out
