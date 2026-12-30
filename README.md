# Outil DUERP — NETEXIAL

DUERP client → questions à poser → normes EPI indispensables.

## Lancer

```
pip install -r requirements.txt
python app.py
```

Puis ouvrir http://localhost:5000

## Trois cas

- **Le client a un DUERP** : on importe le PDF, l'outil propose les questions (étapes 1 à 4 ci-dessous).
- **Une étude des besoins déjà remplie à l'ordinateur** : on importe son PDF (`lecture_etude.py`), la grille, les
  coordonnées et l'annexe soudure se remplissent. Versions reconnues : NETEXIAL 2021 et Initial 2016. Les cases sont
  repérées par leur position (`modeles/plans_lecture.json`), donc un PDF « aplati » (imprimé en PDF) est lu aussi ;
  un scan est refusé. Si le client a mis « + » partout, l'outil demande ce que « + » veut dire. Les points à vérifier
  restent affichés en haut de la grille.
- **Pas de document** : on remplit dans l'outil la grille de la page 2 de l'« Étude des besoins client –
  Process EPI » (une ligne par fonction, intensité + / +++, risque prépondérant, annexe soudure).
  La grille est convertie en réponses A..AA (`grille_vers_reponses()` dans `formulaire.py`),
  puis les normes sont calculées par les mêmes règles que l'Excel V4_1.

Dans tous les cas, l'étape 3 donne les normes, la collection préconisée et le **PDF
« Étude des besoins client – Process EPI » rempli** (`modeles/Etude_besoins_client_EPI.pdf`) :
coordonnées, besoins, DUERP présenté oui/non, grille des risques (risque prépondérant entouré),
section 2 collections, section 4 EPI préconisés, annexe soudure. Les champs restent modifiables.

## Fonctionnement (cas avec DUERP)

1. **Lecture du DUERP** (`lecture_duerp.py`), sans IA : tableaux avec une colonne d'unité (`moteur.py`), puis tout le reste
   (unité en titre ou en bandeau, tableau sans bordures, texte simple). Une ligne sans métier connu s'applique à tous,
   avec la mention « à vérifier ». Une page scannée est signalée au commercial.
   **Relecture par Gemini** (facultative, coupée par défaut, réglage dans *Utilisateurs*) : Gemini propose des questions
   en plus, uniquement parmi celles de la liste. En cas de panne, l'analyse par mots suffit.
   Tests : `python tests/test_lecture_duerp.py`.
   **Fiches** (décisions du 29/12/2026) : chaque fonction a un bouton « Valider la fiche » (date, nom, fiche figée, « Modifier » pour la rouvrir).
   Si la fonction soude, il faut au moins une case dans chaque colonne du tableau ISO 11611 ; une seule case de classe 2 impose la classe 2.
   **Visibilité** (`visibilite.py`) : questionnaire de Karine (EN 17353, tableau A.1), obligatoire quand la visibilité est retenue.
   Il donne la classe ISO 20471, l'EN 17353 ou aucune norme ; les cas non tranchés demandent la décision du HSE du client.
2. **Questions** : une question n'est proposée que si une ligne du DUERP de cette population
   contient un mot-clé déclencheur (`declencheurs.py`). La ligne et le mot-clé sont affichés.
   Même DUERP = mêmes questions, sur tous les postes.
3. **Réponses** : c'est le client qui répond (Oui / Non / ?). Les questions de détail
   (B, D, I à L, V à Y, AA) s'affichent quand la question principale est à « Oui ».
4. **Normes** : `compute_norms()` dans `questions.py` reproduit à l'identique l'outil Excel
   « OUTIL_COMMERCIAL_V4_1.xlsm » (onglet QUESTIONNAIRE, colonnes cachées N à U, lignes 5 à 22,
   macro `Verification_Norme`) : pour chaque famille de normes, le niveau MINIMUM exigé, et les
   niveaux supérieurs qui conviennent aussi. Vérifié sur 89 jeux de réponses recalculés dans l'Excel.
   Les cas que l'Excel ne traite pas (meulage, ATEX, ESD, arc 4–7 kA, ATPV, classification
   ABCDEF, produits hors liste) donnent une alerte, jamais une norme ajoutée d'office.
   Une question sans réponse compte comme « Non », avec une alerte.

## Ajuster les règles

- **Quelles lignes déclenchent quelle question** → `declencheurs.py`
  (mots-clés « si » et exclusions « sauf », écrits sans accents).
- **Quelles normes pour quelles réponses** → `_decisions()` dans `questions.py`
  (une ligne par formule de l'Excel, avec la cellule d'origine en commentaire).

- **Quelles normes chaque collection couvre** → `collections_epi.py`
  (repris du tableau « Tableau_Recapitulatif_Normes_EPI_v2.xlsx » de Karine Marcouyau).
  La collection retenue est celle qui couvre toutes les normes exigées avec le moins de familles en plus
  (sinon 2 ou 3 collections portées ensemble).
- **Correspondance grille du formulaire → questions** → `grille_vers_reponses()` dans `formulaire.py`
  (ex. projection de fer « + » = petites projections E1, « +++ » = grosses projections E2).

## Comptes et dossiers enregistrés

- **Deux pages de connexion** :
  - `/login` : les **commerciaux** (page d'accueil de l'outil) ;
  - `/saidargospro` : les **administrateurs** (adresse modifiable avec `ADMIN_LOGIN_PATH`).
    Aucun lien n'y mène depuis la page des commerciaux. Un admin qui se connecte sur `/login`
    (ou un commercial sur l'adresse admin) reçoit simplement « e-mail ou mot de passe incorrect ».
- **Première installation** : tant qu'aucun compte n'existe, `/login` affiche « Bientôt disponible »
  et c'est sur l'adresse admin qu'on crée le premier administrateur (ou automatiquement avec
  `ADMIN_EMAIL` / `ADMIN_PASSWORD`).
- **Comptes commerciaux** : l'administrateur les crée dans *Mon compte → Gérer les comptes*.
  Un mot de passe temporaire s'affiche une seule fois ; le commercial choisit le sien à sa
  première connexion. Un compte peut être désactivé, réactivé, passé admin, ou son mot de
  passe réinitialisé.
- **Espace par commercial** : chacun ne voit que **ses** dossiers. Un administrateur peut cocher
  « Voir les dossiers de tous les commerciaux ».
- **Sauvegarde automatique** : un dossier est créé dès qu'il contient quelque chose (DUERP
  analysé ou premier métier saisi), puis enregistré à chaque modification (indicateur
  « Enregistré à hh:mm » en haut). On peut l'ouvrir, le dupliquer ou le supprimer depuis
  *Mes dossiers*. La date du dernier PDF généré est affichée.
- **Stockage** : un fichier SQLite `data/outil_epi.db` (+ `data/secret.key` pour les sessions).
  **Sauvegarder le dossier `data/`** suffit à sauvegarder tous les comptes et dossiers.
  Un dossier « supprimé » reste en base (récupérable).

Variables d'environnement utiles (facultatives) :

| Variable | Rôle |
|---|---|
| `OUTIL_EPI_DB` | chemin de la base (par défaut `data/outil_epi.db`) |
| `SECRET_KEY` | clé de session (sinon générée dans `data/secret.key`) |
| `SESSION_COOKIE_SECURE=1` | à mettre quand l'outil est servi en HTTPS |
| `GEMINI_API_KEY` | clé Gemini côté serveur (relecture des DUERP) |

Tests des règles : `python tests/test_regles.py`.

## Interface (v16, même famille que ZÉNITH / IDEA)

- Page de connexion publique (titre, carte de connexion, visuel animé).
- Application avec **sidebar NETEXIAL** : *Tableau de bord*, *Nouveau dossier*, *Mes dossiers*,
  et *Utilisateurs* pour les administrateurs ; compte en bas de la sidebar.
- **Tableau de bord** : dossiers du mois, 7 derniers jours, part des dossiers avec PDF, avec / sans DUERP,
  derniers dossiers, collection la plus préconisée, norme la plus exigée (admin : « Toute l'équipe »).
- L'adresse suit l'écran (`#tableau`, `#dossiers`, `#nouveau`, `#dossier-12`) : actualiser la page
  ou utiliser « précédent » ramène au même endroit.

## Déploiement sur Render

1. Mettre le dossier du projet dans un dépôt GitHub (le dossier `data/` est exclu par `.gitignore`).
2. Sur Render : **New + → Blueprint**, choisir le dépôt. Render lit `render.yaml` :
   service web Python, `gunicorn`, région Francfort, **disque persistant de 1 Go monté sur
   `/var/data`** (la base SQLite y est enregistrée).
3. Renseigner les variables demandées :
   - `GEMINI_API_KEY` (relecture des DUERP, facultative) ;
   - facultatif : `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NOM` pour créer le premier admin
     automatiquement. Sinon : ouvrir `https://<votre-app>.onrender.com/saidargospro`.
   `SECRET_KEY` est générée par Render, `SESSION_COOKIE_SECURE=1` (HTTPS) est déjà réglé.
4. Les commerciaux utilisent `https://<votre-app>.onrender.com/login`.

⚠️ **Le disque persistant exige une instance payante (Starter).** Sur l'offre gratuite, le
système de fichiers est effacé à chaque redéploiement / mise en veille : tous les comptes et
dossiers seraient perdus. Pour rester en gratuit, il faudrait une base externe (PostgreSQL).

Sauvegarde : Render fait des instantanés quotidiens du disque ; on peut aussi télécharger
`/var/data/outil_epi.db` depuis l'onglet *Shell* du service.

Le site est marqué « noindex » (pas de référencement Google) et `robots.txt` interdit l'exploration.

## Sauvegarde : ce qui protège la saisie (v24)

- Enregistrement automatique après chaque modification ; nouvel essai toutes les 5 s si la connexion coupe.
- Deux onglets ou deux personnes sur le même dossier : le serveur refuse d'écraser une version plus récente
  (colonne `version`), l'utilisateur choisit laquelle garder.
- Page fermée ou actualisée avant l'enregistrement : la saisie est gardée dans le navigateur et reprise à la réouverture.
- Session expirée : le dossier reste ouvert, on se reconnecte dans un autre onglet.
- Dates enregistrées en UTC et affichées à l'heure de Paris (`temps.py`). Une base plus ancienne est mise à niveau
  toute seule au démarrage.
- `GEMINI_MODEL` (facultatif) : impose un modèle Gemini. Sinon l'outil prend le premier disponible pour la clé.
- PDF : si tout ne tient pas dans les lignes du formulaire, une page « Annexe – Détail par métier » est ajoutée à la fin.
