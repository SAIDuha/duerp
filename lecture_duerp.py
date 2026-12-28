"""Lecture complète d'un DUERP, quelle que soit sa présentation. Sans IA : même PDF = même résultat.

1. Tableaux avec une colonne « unité de travail » : moteur.lignes_depuis_tableaux (règles d'origine, inchangées).
2. Tout ce que cette première lecture laisse de côté :
   - tableaux sans colonne d'unité (l'unité est un titre au-dessus, ou une ligne « bandeau » dans le tableau) ;
   - en-tête placé bas ou intitulés inhabituels ;
   - tableaux sans bordures, texte simple rangé sous des titres.
3. Une ligne dont on ne connaît pas l'unité n'est pas jetée : elle s'applique à tous les métiers, avec "doute".

Les colonnes et paragraphes « mesures de prévention », « actions », « cotation » ne sont jamais lus.
"""
import io
import re
import statistics

import pdfplumber

from declencheurs import DECLENCHEURS
from moteur import H_EXCLU, H_TEXTE, H_UNITE, clean, declenche, lignes_depuis_tableaux, norm

L_UNITE = re.compile(H_UNITE.pattern + r"|\b(fonctions?|emplois?|equipes?|departements?|personnel concerne|salaries concernes)\b")
L_TEXTE = re.compile(H_TEXTE.pattern + r"|\b(causes?|pourquoi|ce qui peut|scenarios?|equipements?|familles?|categories?|facteurs?|effets?|identification|nature)\b")
L_EXCLU = re.compile(H_EXCLU.pattern + r"|\b(a faire|epi|protections?|preconisations?|recommandations?|pilotes?|cout|echeances?|g x f|risque residuel|existant\w*)\b"
                     r"|^(g|f|p|c|r|m|n|gp|gf|ip|no|num|numero|ref|reference)$")
PREFIXE_UNITE = re.compile(r"^\s*(?:\d+[.)\-]?\s*)*(?:unités?\s+de\s+travail|unités?|postes?\s+de\s+travail|postes?|métiers?|fonctions?|populations?|secteurs?|services?|groupe\s+homogène[^:]*)"
                           r"\s*(?:n\s*°?\s*\d+)?\s*[:–—-]\s*(.{2,80})$", re.I)
MESURES = re.compile(r"^(mesures?|moyens?|actions?|prevention|preconisations?|recommandations?|plan d actions?|protections?|epi)\b")
COUPE_MESURES = re.compile(r"[.;,]?\s*\b(mesures?(\s+de\s+(prévention|protection|maîtrise))?(\s+existantes?)?|moyens?\s+de\s+(prévention|maîtrise)|actions?(\s+à\s+\w+|\s+correctives?)?|prévention|EPI)\s*:.*$", re.I | re.S)
# chapitres du document qui ne décrivent pas les risques d'un métier
CHAPITRE_MUET = re.compile(r"\b(sommaire|table des matieres|methodologie|methode|glossaire|legende|cotation|grille d evaluation|criteres|plan d actions?|reglementa\w*|cadre legal|obligations?|bibliographie|signatures?|definitions?|lexique|historique|references)\b")
PAS_UNITE = re.compile(r"\b(duerp?|document unique|evaluation|introduction|preambule|presentation|entreprise|raison sociale|adresse|siret|date|mise a jour|maj|annexes?|page|conclusion|contexte|objet|"
                       r"risques?|dangers?|dommages?|situations?|gravite|frequence|observations?|commentaires?|consequences?|mesures?|prevention|actions?|identification|inventaire|resultats?|redacteur|version|total)\b")
PUCE = re.compile(r"^\s*([•▪◦●■\-–—*]|\d+[.)])\s+")


def _entete_large(cells):
    """(colonne unité ou None, colonnes de texte) | "muet" (que des colonnes à ignorer) | None (pas un en-tête)."""
    n = [norm(c) for c in cells]
    pleines = [i for i, c in enumerate(n) if c]
    if len(pleines) < 2 or any(len(n[i]) > 70 for i in pleines):
        return None
    ex = {i for i in pleines if L_EXCLU.search(n[i])}
    un = [i for i in pleines if i not in ex and L_UNITE.search(n[i])]
    tx = [i for i in pleines if i not in ex and i not in un and L_TEXTE.search(n[i])]
    connus = len(ex) + len(un) + len(tx)
    if connus < 2 or connus < 0.5 * len(pleines):
        return None
    if len(ex) == len(pleines):
        return "muet"
    iu = un[0] if un else None
    textes = [i for i in range(len(n)) if i not in ex and i != iu]   # un intitulé inconnu est lu : rien n'est perdu
    return (iu, textes) if textes else "muet"


def _est_bareme(rows):
    """Grille de cotation (1 = faible, 2 = moyen…), à ne pas prendre pour des risques."""
    t = norm(" ".join(c or "" for r in rows[:4] for c in r))
    return len(re.findall(r"\b(gravite|frequence|probabilite|criticite|cotation|faible|moyen|eleve|niveau|score)\b", t)) >= 3


class _Lecteur:
    def __init__(self):
        self.lignes, self.unite, self.muet = [], None, False
        self.colonnes = None      # tableau sans bordures en cours : [(x0, rôle)]
        self.entete = None        # dernier en-tête de tableau : (nb colonnes, résultat)
        self.prefixes = False     # le document écrit « Unité de travail : … »
        self.corps = 10.0
        self.dernier = None       # titre précédent : (ligne, est-ce un métier ?)

    def ajoute(self, texte, page, unite=None):
        texte = clean(re.sub(r"\(cid:\d+\)", " ", texte))
        n = norm(texte)
        if len(n) < 4 or re.fullmatch(r"(( |^)(document unique|duerp?|d|des?|evaluation|risques?|professionnels?))+", n):   # titre répété en pied de page
            return
        u = unite or self.unite
        ligne = {"population": u or "Toutes les unités", "texte": texte, "page": page}
        if not u:
            ligne["doute"] = True
        self.lignes.append(ligne)

    # ── tableaux ──
    def tableau(self, rows, page):
        rows = [[clean(c) for c in r] for r in rows]
        tete = debut = None
        for i, r in enumerate(rows[:10]):
            tete = _entete_large(r)
            if tete:
                debut = i + 1
                break
        nb = max((len(r) for r in rows), default=0)
        if tete:
            self.entete = (nb, tete)
        elif self.entete and self.entete[0] == nb:      # suite du tableau de la page précédente
            tete, debut = self.entete[1], 0
        elif _est_bareme(rows):
            return
        else:
            tete, debut = (None, list(range(nb))), 0
        if tete == "muet" or self.muet:
            return
        iu, textes = tete
        bandeau, derniere = None, None
        for r in rows[debut:]:
            pleines = [c for c in r if c]
            if len(pleines) == 1 and iu is None and nb > 1 and self.est_unite(pleines[0]):
                bandeau = _nom_unite(pleines[0])
                continue
            unite = (r[iu] if iu is not None and iu < len(r) else "") or None
            derniere = unite or derniere
            self.ajoute(" | ".join(r[i] for i in textes if i < len(r) and r[i]), page, derniere or bandeau)
        if bandeau:
            self.unite = bandeau                        # le tableau peut continuer page suivante

    def est_unite(self, t):
        n = norm(t)
        if PREFIXE_UNITE.match(t):
            return True
        return 2 < len(n) <= 60 and bool(re.search("[a-z]{3}", n)) and not PAS_UNITE.search(n) \
            and not CHAPITRE_MUET.search(n) and not t.rstrip().endswith((".", ";", ","))

    # ── titres et texte ──
    def titre(self, ligne):
        """Traite la ligne si c'est un titre. Renvoie True si elle a été consommée."""
        t = ligne["text"].strip()
        n = norm(t)
        avant, self.dernier = self.dernier, None
        if avant and abs(avant[0]["taille"] - ligne["taille"]) < .2 and avant[0]["gras"] == ligne["gras"] \
                and ligne["taille"] >= 1.12 * self.corps and 0 < ligne["top"] - avant[0]["top"] < 1.6 * ligne["haut"]:
            self.dernier = (ligne, avant[1])            # suite d'un titre écrit sur deux lignes
            if avant[1]:
                self.unite = clean(f"{self.unite} {t}")[:80]
            return True
        m = PREFIXE_UNITE.match(t)
        if m:
            self.unite, self.muet = _nom_unite(t), False
            return True
        gras = ligne["gras"]
        if not n or len(n) > 70 or not (ligne["taille"] >= 1.12 * self.corps or gras) or PUCE.match(t) and not gras:
            return False
        self.dernier = (ligne, False)
        if CHAPITRE_MUET.search(n):
            self.unite, self.muet = None, True
            return True
        if MESURES.match(n):
            self.muet = True
            return True
        if PAS_UNITE.search(n):
            self.muet = False
            # titre du document ou intitulé (« Risque identifié ») ; les autres sous-titres sont lus avec le texte
            return bool(re.search(r"\b(duerp?|document unique)\b", n)) or (len(n.split()) <= 3 and not any(declenche(q, n) for q in DECLENCHEURS))
        if not self.prefixes and self.est_unite(t):
            self.unite, self.muet = _nom_unite(t), False
            self.dernier = (ligne, True)
            return True
        return False

    def texte(self, lignes, page):
        bloc, precedent, unite_bloc = [], None, None

        def ferme():
            if bloc:
                t = " ".join(x["text"].strip() for x in bloc)
                t = COUPE_MESURES.sub("", PUCE.sub("", t))
                if not MESURES.match(norm(t)):
                    self.ajoute(t, page, unite_bloc)   # métier en cours au début du paragraphe, pas à la fin
                bloc.clear()

        i = 0
        while i < len(lignes):
            li = lignes[i]
            col = _colonnes(li)
            if col:
                ferme()
                self.colonnes = col
                i += 1
                continue
            avant = self.unite
            if self.titre(li):
                apres, self.unite = self.unite, avant
                ferme()
                self.unite = apres
                self.colonnes, precedent = None, None
                i += 1
                continue
            if self.colonnes:
                j = i
                while j < len(lignes) and not _colonnes(lignes[j]) and not (lignes[j]["taille"] >= 1.12 * self.corps):
                    j += 1
                if j > i:
                    self.sans_bordures(lignes[i:j], page)
                    i = j
                    continue
                self.colonnes = None
            n = norm(li["text"])
            if MESURES.match(n) and li["text"].rstrip().endswith(":"):
                ferme()
                self.muet = True
            elif self.muet and re.match(r"^(risques?|dangers?|situations?|activites?|taches?)\b", n):
                self.muet = False
            if self.muet:
                i += 1
                continue
            if precedent and (li["top"] - precedent["top"] > 1.45 * li["haut"] or PUCE.match(li["text"])):
                ferme()
            if not bloc:
                unite_bloc = self.unite
            bloc.append(li)
            precedent = li
            i += 1
        ferme()

    def sans_bordures(self, lignes, page):
        """Tableau sans traits verticaux : les mots sont rangés d'après la position des intitulés."""
        if self.colonnes == "muet":
            return
        ecarts = [b["top"] - a["top"] for a, b in zip(lignes, lignes[1:]) if b["top"] > a["top"]]
        petit = min(ecarts) if ecarts else 0
        rangees, cur = [], []
        for k, li in enumerate(lignes):
            if cur and li["top"] - lignes[k - 1]["top"] > 1.25 * petit:
                rangees.append(cur)
                cur = []
            cur.append(li)
        rangees.append(cur)
        if len(rangees) == 1 and len(lignes) > 6:     # interligne constant : une rangée par ligne
            rangees = [[x] for x in lignes]
        derniere = None
        for rg in rangees:
            cases = [[] for _ in self.colonnes]
            for li in rg:
                for w in li["mots"]:
                    k = max((c for c, (x0, _) in enumerate(self.colonnes) if w["x0"] >= x0 - 4), default=0)
                    cases[k].append(w["text"])
            u = clean(" ".join(" ".join(c) for c, (_, role) in zip(cases, self.colonnes) if role == "unite"))
            derniere = u or derniere
            self.ajoute(" | ".join(" ".join(c) for c, (_, role) in zip(cases, self.colonnes) if role == "texte" and c),
                        page, derniere)


def _nom_unite(t):
    m = PREFIXE_UNITE.match(t)
    return re.sub(r"^\s*(\d+[.)\-]?)+\s+", "", clean(m[1] if m else t)).strip(" :–—-")[:80]


def _colonnes(ligne):
    """Colonnes d'un en-tête de tableau sans bordures, d'après une ligne de texte ; None sinon."""
    seg = []
    for w in ligne["mots"]:
        if seg and w["x0"] - seg[-1][2] < 0.9 * ligne["haut"]:
            seg[-1][1] += " " + w["text"]
            seg[-1][2] = w["x1"]
        else:
            seg.append([w["x0"], w["text"], w["x1"]])
    if len(seg) < 3:
        return None
    r = _entete_large([s[1] for s in seg])
    if r is None:
        return None
    if r == "muet":
        return "muet"
    iu, textes = r
    return [(s[0], "unite" if i == iu else "texte" if i in textes else "ignore") for i, s in enumerate(seg)]


def _lignes_libres(page, bboxes):
    """Lignes de texte hors des tableaux, de haut en bas, avec taille et graisse."""
    def dehors(o):
        x, y = (o["x0"] + o["x1"]) / 2, (o["top"] + o["bottom"]) / 2
        return not any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b in bboxes)
    mots = [w for w in page.extract_words(extra_attrs=["fontname", "size"], use_text_flow=False, keep_blank_chars=False) if dehors(w)]
    lignes = []
    for w in sorted(mots, key=lambda w: (round(w["top"]), w["x0"])):
        if lignes and abs(w["top"] - lignes[-1][0]["top"]) < 3:
            lignes[-1].append(w)
        else:
            lignes.append([w])
    out = []
    for ms in lignes:
        ms.sort(key=lambda w: w["x0"])
        out.append({"text": " ".join(w["text"] for w in ms), "mots": ms, "top": ms[0]["top"],
                    "haut": statistics.median(w["bottom"] - w["top"] for w in ms),
                    "taille": statistics.median(w["size"] for w in ms),
                    "gras": all(re.search("bold|black|heavy|semibold", w["fontname"], re.I) for w in ms)})
    return out


def lire_duerp(data: bytes):
    """Renvoie (lignes, pages illisibles). Ligne : {population, texte, page[, doute]}."""
    suivi = {}
    base = lignes_depuis_tableaux(data, suivi)
    lec, illisibles = _Lecteur(), []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        contenu, tailles = [], []
        for pno, page in enumerate(pdf.pages, start=1):
            tabs = page.find_tables()
            libres = _lignes_libres(page, [t.bbox for t in tabs])
            if len(page.chars) < 20 and page.images:
                illisibles.append(pno)
            contenu.append((pno, tabs, libres))
            tailles += [x["taille"] for x in libres for _ in x["mots"]]
        if tailles:
            lec.corps = statistics.median(tailles)
        # en-têtes et pieds de page répétés : lus une fois au plus, jamais comme un titre
        vus = {}
        for _, _, libres in contenu:
            for t in {re.sub(r"\d+", "", norm(x["text"])) for x in libres}:
                vus[t] = vus.get(t, 0) + 1
        nbp = len(contenu)
        lec.prefixes = any(PREFIXE_UNITE.match(x["text"]) for _, _, libres in contenu for x in libres)
        for pno, tabs, libres in contenu:
            utiles = [x for x in libres if not (nbp > 2 and vus[re.sub(r"\d+", "", norm(x["text"]))] > max(2, nbp / 2)
                                                and not PREFIXE_UNITE.match(x["text"]) and not _colonnes(x))]
            items = [(t.bbox[1], 1, k, t) for k, t in enumerate(tabs)]
            y0 = 0.0
            for top, _, k, t in sorted(items, key=lambda x: x[:3]):
                lec.texte([x for x in utiles if y0 <= x["top"] < top], pno)
                if not suivi.get((pno, k)):
                    lec.tableau(t.extract(), pno)
                y0 = max(y0, top)
            lec.texte([x for x in utiles if x["top"] >= y0], pno)
    # la lecture d'origine d'abord : ses populations gardent leur ordre
    connues = {(norm(x["population"]), norm(x["texte"])) for x in base}
    return base + [x for x in lec.lignes if (norm(x["population"]), norm(x["texte"])) not in connues], illisibles
