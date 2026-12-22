"""Règles de déclenchement des questions — FICHIER À AJUSTER PAR NETEXIAL.

Pour chaque question principale, une ligne du DUERP déclenche la question si :
  - au moins UNE des alternatives de "si" correspond à la ligne ;
    (une alternative peut être une expression seule, ou un tuple d'expressions
     qui doivent TOUTES être présentes dans la même ligne) ;
  - et AUCUNE expression de "sauf" n'est présente dans la ligne.

Les expressions s'appliquent au texte NORMALISÉ de la ligne :
minuscules, sans accents, ponctuation remplacée par des espaces.
=> écrire les mots sans accents ("verglas", "chaudiere", "pieton").
\\b = début / fin de mot ; \\w* = suite du mot ; s? = « s » facultatif.

Seules les colonnes qui décrivent le risque sont lues (unité, risque, situation,
conséquences), jamais les colonnes « mesures de prévention » ou « actions ».

Les questions de détail (B, D, I à L, V à Y, AA) n'ont pas de règle :
elles s'affichent quand la question principale reçoit la réponse « oui ».
"""

VEHICULE = r"\b(vehicules?|voitures?|camions?|camionn?ettes?|pl|vl|poids lourds?|engins?|chariots? elevateurs?|routiers?|routes?|voirie|chaussee|trafic)\b"

DECLENCHEURS = {
    # ── HV : piéton exposé à des véhicules ──────────────────────────────
    "A": {
        "si": [
            (r"\bpietons?\b", VEHICULE),
            (r"\bco ?activite\b", VEHICULE),
            r"\b(chocs?|heurts?|collisions?|renverse\w*|ecrase\w*|percute\w*) (\w+ ){0,3}(vehicules?|voitures?|camions?|engins?|chariots? elevateurs?)\b",
            (r"\brecul\w*\b", VEHICULE),
            (r"\b(ecrase\w*|heurts?|collisions?|renverse\w*)\b", VEHICULE),
            (r"\b(visibilite|balisage|gilets?)\b", VEHICULE),
            (r"\b(risques? routiers?|voie publique|voirie|chaussee|bord de (la )?route|sur route|trafic|circulation routiere)\b",
             r"\b(collisions?|heurts?|pietons?|a pied)\b"),
            r"\b(travaux|travail|intervention|interventions|chantiers?) (sur|en bord de|au bord de|le long de) (la |les |une )?(voies?|routes?|chaussee|voirie|autoroutes?|rails?)\b",
        ],
    },
    # ── PG : travail à genoux ───────────────────────────────────────────
    "C": {"si": [r"\b(genoux?|agenouill\w*|accroupi\w*)\b"]},
    # ── FROID ───────────────────────────────────────────────────────────
    "E": {"si": [
        r"\b(congel\w*|surgel\w*)\b",
        (r"\b(froid|froide|froides|chambres?|temperatures?|entrepots?)\b", r"\bnegati\w*\b"),
    ]},
    "F": {
        "si": [r"\b(chambres? froides?|froid|froids|frigorifique\w*|refrigere\w*|basses? temperatures?|ambiance froide|zones? froides?)\b"],
        "sauf": [r"\b(eau froide|a froid|refrigerateurs?|frigo)\b"],
    },
    "G": {
        "si": [r"\b(intemperies?|pluies?|pluvieu\w*|neiges?|enneige\w*|verglas\w*|sols? geles?|grands? vents?|vents? forts?|tempetes?|orages?|meteo\w*|conditions? climatiques?|aleas? climatiques?|en exterieur|a l exterieur|travail exterieur|travaux exterieurs|hiver\w*)\b"],
        "sauf": [r"\bgel hydro\w*\b"],
    },
    # ── SOUDURE / MEULAGE ───────────────────────────────────────────────
    "H": {"si": [r"\b(soudage|soudure|soudures|souder|soudeurs?|brasage|brasure|chalumeau|oxycoupage|decoupe plasma)\b"]},
    "M": {"si": [r"\b(meulage|meuleuses?|meuler|disqueuses?|ebavur\w*|tronconnage)\b"]},
    # ── ÉLECTROSTATIQUE / ATEX ──────────────────────────────────────────
    "N": {"si": [r"\b(atex|atmospheres? explosi\w*|zones? explosi\w*|poussieres? (combustibles?|explosi\w*|inflammables?)|gaz inflammables?|vapeurs? inflammables?)\b"]},
    "O": {"si": [r"\b(electricite statique|electrostati\w*|charges? statiques?|decharges? statiques?)\b"]},
    "P": {"si": [r"\b(atex|zones? a risque d explosion)\b"]},
    "Q": {"si": [r"\b(esd|composants? electroniques?|cartes? electroniques?|salles? blanches?)\b"]},
    # ── ARC ÉLECTRIQUE : travail SUR une installation électrique ────────
    "R": "ARC", "S": "ARC", "T": "ARC",
    # ── CHALEUR / FLAMMES ───────────────────────────────────────────────
    "U": {
        "si": [r"\b(flammes?|feu nu|chalumeau|points? chauds?|chaudieres?|chaufferies?|fonderies?|en fusion|coulees? de metal|rayonnement thermique|chaleur (radiante|rayonnante)|brulures? thermiques?|fours? industriels?)\b"],
        "sauf": [r"\b(cigarettes?|fumer|micro ondes?|bouilloires?|cafetieres?|canicules?|coup de chaleur|deshydratation)\b"],
    },
    # ── CHIMIQUE ────────────────────────────────────────────────────────
    "Z": {"si": [r"\b(chimiques?|produits? dangereux|cmr|acides?|soude|soude caustique|solvants?|corrosi\w*|fds|fiches? de donnees de securite|produits? toxiques?|lessiviel\w*|detergents?|peroxyde|javel|hydrocarbures?|adblue|gasoil)\b"]},
}

ARC = {
    "si": [
        r"\b(arcs? electriques?|arc flash|courts? circuits?|sous tension|haute tension|habilitations? electriques?)\b",
        (r"\b(intervenir|intervention|interventions|travaux|travailler|operations?|maintenance|depannage|raccordement)\b",
         r"\b(tgbt|transformateurs?|armoires? electriques?|tableaux? electriques?|postes? electriques?|machines? electriques?|cellules? (ht|bt|hta)|installations? electriques? sous tension)\b"),
    ],
}

for _k, _v in list(DECLENCHEURS.items()):
    if _v == "ARC":
        DECLENCHEURS[_k] = ARC
