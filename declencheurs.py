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

VEHICULE = r"\b(vehicules?|voitures?|camions?|camionn?ettes?|pl|vl|poids lourds?|engins?|chariots? (elevateurs?|automoteurs?|de manutention)|caristes?|transpalettes?|gerbeurs?|routiers?|routes?|voirie|chaussee|trafic)\b"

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
            (r"\b(accidents? de personnes?|a pied|(salaries?|personnes?|operateurs?) au sol)\b", VEHICULE),
            # circulation de véhicules sur le site (mais pas la conduite ni le trajet domicile-travail)
            (r"^(?!.*\b(trajets?|domicile|accidents? de la route|conduite|conducteurs?|au volant|missions?|deplacements? pro\w*)\b).*\b(circulation|manoeuvres?|stationnement|croisement|flux)\b",
             VEHICULE),
            r"\b(bords? de (la )?(route|voie|chaussee)|chantiers? routiers?|domaine routier)\b",
            r"\b(travaux|travail|intervention|interventions|chantiers?) (sur|en bord de|au bord de|le long de) (la |les |une )?(voies?|routes?|chaussee|voirie|autoroutes?|rails?)\b",
        ],
    },
    # ── PG : travail à genoux ───────────────────────────────────────────
    "C": {"si": [r"\b(genoux?|agenouill\w*|accroupi\w*|(au )?ras du sol|positions? basses?|carreleurs?|(pose|poser) (de |du )?carrel(age|ages)|pos(e|eurs?) de sols?)\b"]},
    # ── FROID ───────────────────────────────────────────────────────────
    "E": {"si": [
        r"\b(congel\w*|surgel\w*)\b",
        (r"\b(froid|froide|froides|chambres?|temperatures?|entrepots?)\b", r"\bnegati\w*\b"),
        (r"\b(chambres? froides?|entrepots? frigorifiques?)\b", r"\b(18|2\d|3\d) ?(c|degres?)\b"),   # « -20°C » : le signe moins disparaît
    ]},
    "F": {
        "si": [r"\b(chambres? froides?|froid|froids|frigorifique\w*|refrigere\w*|basses? temperatures?|ambiance froide|zones? froides?)\b"],
        "sauf": [r"\b(eau froide|a froid|refrigerateurs?|frigo)\b"],
    },
    "G": {
        "si": [r"\b(intemperies?|pluies?|pluvieu\w*|neiges?|enneige\w*|verglas\w*|sols? geles?|grands? vents?|vents? forts?|tempetes?|orages?|meteo\w*|conditions? climatiques?|aleas? climatiques?|en exterieur|a l exterieur|travail exterieur|travaux exterieurs|hiver\w*|plein air|(?<!en )dehors|par tous les temps|espaces verts)\b"],
        "sauf": [r"\bgel hydro\w*\b"],
    },
    # ── SOUDURE / MEULAGE ───────────────────────────────────────────────
    "H": {"si": [r"\b(soudage|soudure|soudures|souder|soudeurs?|brasage|brasure|chalumeau|oxycoupage|decoupe plasma|(travaux|travail) (par|a|avec) points? chauds?|postes? a souder|(tig|mig|mig mag))\b"]},
    "M": {"si": [r"\b(meulage|meuleuses?|meuler|disqueuses?|ebavur\w*|tronconnage|tronconneuses? a (disque|metaux)|decoupe (de |du )?(metal|metaux|metallique)|tourets?)\b",
        r"^(?!.*\b(atex|statiques?)\b).*\b(etincelles?)\b"]},
    # ── ÉLECTROSTATIQUE / ATEX ──────────────────────────────────────────
    "N": {"si": [r"\b(atex|atmospheres? explosi\w*|zones? explosi\w*|poussieres? (combustibles?|explosi\w*|inflammables?)|gaz inflammables?|vapeurs? inflammables?)\b",
        # « incendie, explosion » : mais pas l'éclatement d'un pneu ou d'un appareil sous pression, ni une cigarette
        r"^(?!.*\b(pneus?|pneumatiques?|sous pression|air comprime|compresseurs?|bouteilles?|cigarettes?|fumer)\b).*\b(explosions?|explosi(f|fs|ve|ves|ble|bles))\b"]},
    "O": {"si": [r"\b(electricite statique|electrostati\w*|charges? statiques?|decharges? statiques?)\b"]},
    "P": {"si": [r"\b(atex|zones? a risque d explosion)\b"]},
    "Q": {"si": [r"\b(esd|composants? electroniques?|cartes? electroniques?|salles? blanches?)\b"]},
    # ── ARC ÉLECTRIQUE : travail SUR une installation électrique ────────
    "R": "ARC", "S": "ARC", "T": "ARC",
    # ── CHALEUR / FLAMMES ───────────────────────────────────────────────
    "U": {
        "si": [r"\b(flammes?|feu nu|chalumeau|points? chauds?|chaudieres?|chaufferies?|fonderies?|en fusion|coulees? de metal|rayonnement thermique|chaleur (radiante|rayonnante)|brulures? thermiques?|fours? industriels?|proximite (de |d un |des )?fours?|metal liquide|metaux liquides)\b"],
        "sauf": [r"\b(cigarettes?|fumer|micro ondes?|bouilloires?|cafetieres?|canicules?|coup de chaleur|deshydratation)\b"],
    },
    # ── CHIMIQUE ────────────────────────────────────────────────────────
    "Z": {"si": [r"\b(chimiques?|produits? dangereux|cmr|acides?|soude|soude caustique|solvants?|corrosi\w*|fds|fiches? de donnees de securite|produits? toxiques?|lessiviel\w*|detergents?|peroxyde|javel|hydrocarbures?|adblue|gasoil|"
                  r"produits? (d entretien|de nettoyage|menagers?|nettoyants?|inflammables?|irritants?|nocifs?|phyto\w*|de traitement|de desinfection)|"
                  r"desinfectants?|peintures?|vernis|laques?|colles?|resines?|encres?|huiles? (de coupe|minerales?|moteurs?|hydrauliques?|usagees?)|"
                  r"degraiss(ants?|age)|decap(ants?|age)|diluants?|phytosanitaires?|pesticides?|herbicides?|engrais|carburants?|essence|fioul|gazole|"
                  r"ammoniaque|chlore|electrolyte|acide de batteries?)\b"]},
}

ARC = {
    "si": [
        r"\b(arcs? electriques?|arc flash|courts? circuits?|sous tension|haute tension|habilitations? electriques?|electriciens?|(travaux|operations?) d ordre electrique|pieces? nues?)\b",
        # le risque électrique seul concerne tout le monde (prises, ordinateur) : il faut un travail sur l'installation
        (r"\b(chocs? electriques?|electrocutions?|electrisations?|risques? electriques?|brulures? electriques?)\b",
         r"\b(verifications?|interventions?|intervenir|travaux|maintenance|depannage|raccordements?|consignation|elements? electriques?|armoires? electriques?|coffrets?|tableaux? electriques?|tgbt)\b"),
        (r"\b(intervenir|intervention|interventions|travaux|travailler|operations?|maintenance|depannage|raccordement)\b",
         r"\b(tgbt|transformateurs?|armoires? electriques?|tableaux? electriques?|postes? electriques?|machines? electriques?|cellules? (ht|bt|hta)|installations? electriques? sous tension)\b"),
    ],
}

for _k, _v in list(DECLENCHEURS.items()):
    if _v == "ARC":
        DECLENCHEURS[_k] = ARC
