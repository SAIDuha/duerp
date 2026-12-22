"""Outil DUERP — NETEXIAL.

  1. Lecture du DUERP :
     - DUERP en tableau (cas normal) : lecture directe du tableau, SANS IA (moteur.py).
     - DUERP non tabulaire : Gemini le découpe en lignes « unité + risque », chaque ligne
       étant vérifiée mot pour mot dans le PDF (aucune ligne inventée ne passe).
  2. Choix des questions : règles fixes (declencheurs.py). Même DUERP = mêmes questions.
  3. Le client répond aux questions.
  4. Normes : règles fixes (questions.py) à partir des réponses du client.
  5. Collections NETEXIAL (collections_epi.py) + PDF « Étude des besoins client – Process EPI » (formulaire.py).

Cas SANS DUERP : le client décrit ses risques directement dans la grille du formulaire
(une ligne par fonction) ; la grille est convertie en réponses A..AA puis traitée pareil.

Comptes et dossiers (db.py) : chaque commercial a son espace et ne voit que ses dossiers ;
un administrateur gère les comptes et voit tous les dossiers. Les dossiers sont enregistrés
automatiquement (SQLite, data/outil_epi.db).
"""
import datetime as dt
import json
import os
import re
import secrets
import time
import unicodedata
from functools import wraps

import requests
from flask import (Flask, Response, abort, flash, g, jsonify, redirect, render_template, request,
                   session, url_for)

import db

from moteur import lignes_depuis_tableaux, norm, questions_par_population, texte_complet
from formulaire import (ANNEXE_CLES, ANNEXE_SOUDURE, CLES, COLONNES, analyser_population,
                        annexe_depuis_reponses, generer_pdf, reponses_vers_grille)
from questions import QUESTIONS

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024


def _secret_key():
    """Clé de session : variable SECRET_KEY, sinon générée une fois et gardée dans data/secret.key."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    chemin = os.path.join(db.DOSSIER_DATA, "secret.key")
    os.makedirs(db.DOSSIER_DATA, exist_ok=True)
    if not os.path.exists(chemin):
        with open(chemin, "w") as f:
            f.write(secrets.token_hex(32))
    with open(chemin) as f:
        return f.read().strip()


app.config.update(
    SECRET_KEY=_secret_key(),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE") == "1",   # à mettre à 1 derrière HTTPS
    PERMANENT_SESSION_LIFETIME=dt.timedelta(hours=12),
)
db.init()
if db.nb_users() == 0 and os.environ.get("ADMIN_EMAIL") and os.environ.get("ADMIN_PASSWORD"):
    try:
        db.creer_user(os.environ["ADMIN_EMAIL"], os.environ.get("ADMIN_NOM") or "Administrateur",
                      os.environ["ADMIN_PASSWORD"], "admin")
    except ValueError:
        pass   # déjà créé par un autre processus, ou valeurs invalides : création possible via l'adresse admin

# Derrière le proxy de Render : https et adresse IP réelle
from werkzeug.middleware.proxy_fix import ProxyFix  # noqa: E402
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

MODEL = "gemini-2.5-flash"
MIN_LIGNES_TABLEAU = 5  # en dessous, on considère que le tableau n'a pas été reconnu


# ───────────────────────── secours Gemini (DUERP non tabulaire) ─────────────────────────

def parse_json(txt: str):
    txt = re.sub(r"^```(?:json)?|```$", "", txt.strip(), flags=re.M).strip()
    return json.loads(txt)


def call_gemini(key: str, prompt: str):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    cfg = {
        "temperature": 0, "topP": 1, "topK": 1, "seed": 42,
        "responseMimeType": "application/json",
        "maxOutputTokens": 60000,
        "thinkingConfig": {"thinkingBudget": 0},
    }
    last = None
    for attempt in range(3):
        try:
            r = requests.post(url, headers={"x-goog-api-key": key},
                              json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": cfg},
                              timeout=300)
            if r.status_code in (429, 500, 503):
                raise RuntimeError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return parse_json(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        except requests.HTTPError as e:
            raise RuntimeError(f"Gemini a refusé la requête : {e.response.text[:300]}") from e
        except Exception as e:  # noqa: BLE001
            last = e
    raise RuntimeError(f"Gemini a échoué : {last}")


def citation_ok(cit: str, ntext: str) -> bool:
    segs = [norm(x) for x in re.split(r"\.\.\.|…", cit or "")]
    segs = [s for s in segs if len(s) >= 8]
    return bool(segs) and all(s in ntext for s in segs)


def lignes_par_gemini(key: str, text: str):
    """Gemini découpe le DUERP en lignes ; on ne garde que les lignes copiées mot pour mot."""
    prompt = f"""Voici un DUERP (Document Unique d'Évaluation des Risques Professionnels) qui n'est pas sous forme de tableau.
Découpe-le en lignes : une ligne par risque décrit.
- "unite" : l'unité de travail / le métier concerné, EXACTEMENT comme écrit dans le document.
- "texte" : la description de la situation et du risque, COPIÉE MOT POUR MOT depuis le document (un seul extrait continu, sans reformuler, sans corriger les fautes). N'inclus pas les mesures de prévention.
N'interprète rien, ne résume rien, n'ajoute rien.

Réponds uniquement en JSON : {{"lignes": [{{"unite": "", "texte": ""}}]}}

DUERP :
{text}
"""
    ntext = norm(text)
    res = call_gemini(key, prompt)
    lignes, rejetees = [], 0
    for l in res.get("lignes", []) or []:
        unite = (l.get("unite") or "").strip()
        texte = (l.get("texte") or "").strip()
        if not texte or not citation_ok(texte, ntext):
            rejetees += 1
            continue
        if not unite or norm(unite) not in ntext:
            unite = "Unité non précisée"
        lignes.append({"population": unite, "texte": texte, "page": None})
    return lignes, rejetees



# ───────────────────────── comptes, connexion, droits ─────────────────────────

# Connexion admin sur une adresse à part (pas de lien depuis la page des commerciaux).
ADMIN_PATH = "/" + (os.environ.get("ADMIN_LOGIN_PATH") or "saidargospro").strip("/")
PAGES_LIBRES = {"login", "login_admin", "static", "robots"}
ESSAIS = {}            # anti force brute : {email: [horodatages des échecs]}
ESSAIS_MAX, ESSAIS_FENETRE = 8, 15 * 60


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


def verifier_csrf():
    if request.form.get("csrf") != session.get("csrf"):
        abort(400, "Formulaire expiré, recharge la page.")


@app.before_request
def charger_utilisateur():
    g.user = None
    if request.endpoint == "static":
        return None
    if db.nb_users() == 0:   # pas encore de compte : seule l'adresse admin permet de créer le premier admin
        return None if request.endpoint in ("login", "login_admin", "robots") else redirect(url_for("login"))
    uid = session.get("uid")
    if uid:
        u = db.user(uid)
        if u and u["actif"]:
            g.user = u
        else:
            session.clear()
    if request.endpoint in PAGES_LIBRES:
        return None
    if not g.user:
        if request.path.startswith("/api/"):
            return jsonify(error="Session expirée : reconnecte-toi."), 401
        return redirect(url_for("login", next=request.path))
    if g.user["doit_changer_mdp"] and request.endpoint not in ("mot_de_passe", "logout"):
        if request.path.startswith("/api/"):
            return jsonify(error="Change d'abord ton mot de passe."), 403
        return redirect(url_for("mot_de_passe"))
    return None


def admin_requis(f):
    @wraps(f)
    def wrapper(*a, **k):
        if not g.user or g.user["role"] != "admin":
            abort(403)
        return f(*a, **k)
    return wrapper


def _ouvrir_session(u):
    session.clear()
    session.permanent = True
    session["uid"] = u["id"]
    session["role"] = u["role"]


def _connexion(role_attendu, page):
    """Formulaire de connexion commun. Un compte d'un autre rôle reçoit la même erreur qu'un mauvais
    mot de passe : la page des commerciaux ne révèle pas l'existence de l'accès admin (et inversement)."""
    erreur = None
    if request.method == "POST":
        verifier_csrf()
        email = (request.form.get("email") or "").strip().lower()
        now = time.time()
        recents = [t for t in ESSAIS.get(email, []) if now - t < ESSAIS_FENETRE]
        if len(recents) >= ESSAIS_MAX:
            erreur = "Trop d'essais. Réessaie dans 15 minutes."
        else:
            u = db.verifier(email, request.form.get("mdp"))
            if u and u["role"] == role_attendu:
                ESSAIS.pop(email, None)
                _ouvrir_session(u)
                suite = request.args.get("next") or ""
                return redirect(suite if suite.startswith("/") and not suite.startswith("//") else url_for("index"))
            ESSAIS[email] = recents + [now]
            erreur = "E-mail ou mot de passe incorrect."
    return render_template("compte.html", page=page, erreur=erreur)


@app.route("/login", methods=["GET", "POST"])
def login():
    """Connexion des commerciaux."""
    if db.nb_users() == 0:
        return render_template("compte.html", page="non_configure")
    if g.user:
        return redirect(url_for("index"))
    return _connexion("commercial", "login")


@app.route(ADMIN_PATH, methods=["GET", "POST"])
def login_admin():
    """Connexion des administrateurs (et création du premier compte admin à l'installation)."""
    if db.nb_users() == 0:
        erreur = None
        if request.method == "POST":
            verifier_csrf()
            try:
                if request.form.get("mdp") != request.form.get("mdp2"):
                    raise ValueError("Les deux mots de passe ne correspondent pas.")
                uid = db.creer_user(request.form.get("email"), request.form.get("nom"), request.form.get("mdp"), "admin")
                _ouvrir_session(db.user(uid))
                return redirect(url_for("index"))
            except ValueError as e:
                erreur = str(e)
        return render_template("compte.html", page="setup", erreur=erreur)
    if g.user:
        return redirect(url_for("index"))
    return _connexion("admin", "login_admin")


@app.route("/robots.txt")
def robots():
    return Response("User-agent: *\nDisallow: /\n", mimetype="text/plain")


@app.route("/logout", methods=["POST"])
def logout():
    verifier_csrf()
    admin = g.user and g.user["role"] == "admin"
    session.clear()
    return redirect(url_for("login_admin") if admin else url_for("login"))


@app.route("/mot-de-passe", methods=["GET", "POST"])
def mot_de_passe():
    erreur = None
    if request.method == "POST":
        verifier_csrf()
        try:
            if not db.verifier(g.user["email"], request.form.get("actuel")):
                raise ValueError("Mot de passe actuel incorrect.")
            if request.form.get("mdp") != request.form.get("mdp2"):
                raise ValueError("Les deux nouveaux mots de passe ne correspondent pas.")
            if request.form.get("mdp") == request.form.get("actuel"):
                raise ValueError("Choisis un mot de passe différent de l'actuel.")
            db.changer_mdp(g.user["id"], request.form.get("mdp"))
            flash("Mot de passe modifié.")
            return redirect(url_for("index"))
        except ValueError as e:
            erreur = str(e)
    return render_template("compte.html", page="mdp", erreur=erreur, force=bool(g.user["doit_changer_mdp"]))


@app.route("/admin", methods=["GET", "POST"])
@admin_requis
def admin():
    erreur, mdp_temp = None, None
    if request.method == "POST":
        verifier_csrf()
        action = request.form.get("action")
        try:
            if action == "creer":
                mdp_temp = secrets.token_urlsafe(9)
                db.creer_user(request.form.get("email"), request.form.get("nom"), mdp_temp,
                              request.form.get("role") or "commercial", doit_changer=True)
                mdp_temp = (request.form.get("email").strip().lower(), mdp_temp, request.form.get("role") or "commercial")
            else:
                uid = int(request.form.get("uid") or 0)
                cible = db.user(uid)
                if not cible:
                    raise ValueError("Compte introuvable.")
                retire_admin = (action == "role" and request.form.get("role") != "admin") or action == "desactiver"
                if cible["role"] == "admin" and cible["actif"] and retire_admin and db.nb_admins_actifs() <= 1:
                    raise ValueError("Impossible : il doit rester au moins un administrateur actif.")
                if action == "role":
                    db.modifier_user(uid, role=request.form.get("role"))
                elif action == "desactiver":
                    db.modifier_user(uid, actif=False)
                elif action == "activer":
                    db.modifier_user(uid, actif=True)
                elif action == "reinit":
                    mdp_temp = (cible["email"], secrets.token_urlsafe(9), cible["role"])
                    db.changer_mdp(uid, mdp_temp[1], doit_changer=True)
                else:
                    raise ValueError("Action inconnue.")
        except ValueError as e:
            erreur, mdp_temp = str(e), None
    return render_template("compte.html", page="admin", erreur=erreur, mdp_temp=mdp_temp,
                           users=db.liste_users(), actif="comptes")


@app.context_processor
def variables_communes():
    return {"annee": dt.date.today().year}


JOURS = ["lun", "mar", "mer", "jeu", "ven", "sam", "dim"]


def _populations_du_dossier(etat):
    """État enregistré -> données pour _dossier() (normes + collections de chaque métier)."""
    if etat.get("mode") == "grille":
        pops = [{"population": r.get("population"), "grille": r.get("grille"), "preponderant": r.get("preponderant")}
                for r in (etat.get("rows") or []) if isinstance(r, dict)]
        return {"mode": "grille", "annexe": etat.get("annexe") or [], "populations": pops}
    data, ans = etat.get("data") or {}, etat.get("ans") or []
    pops = [{"population": p.get("population"), "reponses": ans[i] if i < len(ans) else {}}
            for i, p in enumerate(data.get("populations") or []) if isinstance(p, dict)]
    return {"mode": "duerp", "populations": pops}


@app.route("/api/stats")
def stats():
    from collections import Counter
    tous = request.args.get("tous") == "1" and g.user["role"] == "admin"
    rows = db.dossiers_pour_stats(None if tous else g.user["id"])
    auj = dt.date.today()
    jours = [auj - dt.timedelta(days=k) for k in range(6, -1, -1)]
    par_jour = Counter((r["cree_le"] or "")[:10] for r in rows)
    normes, collections, metiers = Counter(), Counter(), 0
    for r in rows:
        if not isinstance(r["etat"], dict):
            continue
        try:
            _, _, pops = _dossier(_populations_du_dossier(r["etat"]))
        except Exception:  # noqa: BLE001 — un dossier abîmé ne doit pas casser le tableau de bord
            continue
        for p in pops:
            if not str(p.get("population") or "").strip() or p["population"] == "Fonction sans nom":
                continue
            metiers += 1
            normes.update(n["label"] for n in p["normes"])
            props = p["collections"]["propositions"]
            if props:
                collections[" + ".join(props[0]["collections"])] += 1
    return jsonify(
        total=len(rows),
        mois=sum(1 for r in rows if (r["cree_le"] or "").startswith(auj.strftime("%Y-%m"))),
        avec_pdf=sum(1 for r in rows if r["pdf_le"]),
        avec_duerp=sum(1 for r in rows if r["mode"] == "duerp"),
        sans_duerp=sum(1 for r in rows if r["mode"] == "grille"),
        metiers=metiers,
        semaine=[{"jour": JOURS[j.weekday()], "n": par_jour.get(j.isoformat(), 0), "auj": j == auj} for j in jours],
        normes=[{"nom": k, "n": v} for k, v in normes.most_common(3)],
        collections=[{"nom": k, "n": v} for k, v in collections.most_common(3)],
        derniers=[{k: r[k] for k in ("id", "client", "mode", "modifie_le", "commercial")} for r in rows[:5]],
    )


@app.route("/api/me")
def me():
    u = g.user
    return jsonify(id=u["id"], nom=u["nom"], email=u["email"], admin=u["role"] == "admin")


# ───────────────────────── dossiers enregistrés ─────────────────────────

def _dossier_autorise(did):
    d = db.dossier(did)
    if not d or (d["user_id"] != g.user["id"] and g.user["role"] != "admin"):
        abort(404)
    return d


def _etat_requete():
    data = request.get_json(force=True, silent=True) or {}
    etat = data.get("etat")
    if not isinstance(etat, dict):
        abort(400, "État de dossier manquant.")
    return etat


@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
def erreur_api(e):
    if request.path.startswith("/api/"):
        return jsonify(error=getattr(e, "description", "Erreur")), e.code
    return e


@app.route("/api/dossiers", methods=["GET"])
def dossiers_liste():
    tous = request.args.get("tous") == "1" and g.user["role"] == "admin"
    return jsonify(db.liste_dossiers(None if tous else g.user["id"]))


@app.route("/api/dossiers", methods=["POST"])
def dossiers_creer():
    try:
        did = db.creer_dossier(g.user["id"], _etat_requete())
    except ValueError as e:
        return jsonify(error=str(e)), 400
    d = db.dossier(did)
    return jsonify(id=did, modifie_le=d["modifie_le"]), 201


@app.route("/api/dossiers/<int:did>", methods=["GET"])
def dossiers_lire(did):
    d = _dossier_autorise(did)
    return jsonify(d)


@app.route("/api/dossiers/<int:did>", methods=["PUT"])
def dossiers_maj(did):
    _dossier_autorise(did)
    try:
        t = db.maj_dossier(did, _etat_requete())
    except ValueError as e:
        return jsonify(error=str(e)), 400
    return jsonify(id=did, modifie_le=t)


@app.route("/api/dossiers/<int:did>", methods=["DELETE"])
def dossiers_supprimer(did):
    _dossier_autorise(did)
    db.supprimer_dossier(did)
    return jsonify(ok=True)


@app.route("/api/dossiers/<int:did>/dupliquer", methods=["POST"])
def dossiers_dupliquer(did):
    d = _dossier_autorise(did)
    etat = d["etat"]
    infos = dict(etat.get("infos") or {})
    if infos.get("Client_Societe"):
        infos["Client_Societe"] = (infos["Client_Societe"] + " (copie)")[:120]
    etat["infos"] = infos
    nid = db.creer_dossier(g.user["id"], etat)       # la copie appartient à celui qui duplique
    return jsonify(id=nid), 201


# ───────────────────────── outil ─────────────────────────

@app.route("/")
def index():
    return render_template("index.html", questions=QUESTIONS, colonnes=COLONNES, annexe=ANNEXE_SOUDURE,
                           user=g.user)


@app.route("/api/analyse", methods=["POST"])
def analyse():
    f = request.files.get("duerp")
    if not f:
        return jsonify(error="Aucun PDF reçu."), 400
    data = f.read()
    try:
        lignes = lignes_depuis_tableaux(data)
        mode, rejetees = "tableau", 0
        if len(lignes) < MIN_LIGNES_TABLEAU:
            key = request.form.get("api_key") or os.environ.get("GEMINI_API_KEY", "")
            if not key:
                return jsonify(error="Ce DUERP n'est pas un tableau lisible automatiquement : "
                                     "renseigne la clé API Gemini pour qu'il soit découpé en lignes."), 400
            text = texte_complet(data)
            if len(text.strip()) < 200:
                return jsonify(error="PDF sans texte exploitable (scan ?). OCR non géré."), 400
            lignes, rejetees = lignes_par_gemini(key, text)
            mode = "ia"
            if not lignes:
                return jsonify(error="Aucune ligne de risque exploitable n'a été trouvée dans ce DUERP."), 422
    except Exception as e:  # noqa: BLE001
        return jsonify(error=str(e)), 500

    populations = questions_par_population(lignes)
    return jsonify({
        "fichier": f.filename,
        "mode": mode,
        "nb_lignes": len(lignes),
        "lignes_rejetees": rejetees,
        "populations": populations,
    })


def _dossier(data):
    """Recalcule normes + collections pour chaque population (mode « duerp » ou « grille »)."""
    mode = data.get("mode", "duerp")
    if mode == "grille":
        annexe = [a for a in (data.get("annexe") or []) if isinstance(a, str) and a in ANNEXE_CLES]
    else:
        annexe = annexe_depuis_reponses([p.get("reponses", {}) for p in data.get("populations", [])
                                         if isinstance(p, dict) and isinstance(p.get("reponses"), dict)])
    out = []
    pops = data.get("populations") if isinstance(data.get("populations"), list) else []
    for p in pops[:200]:
        if not isinstance(p, dict):
            continue
        if mode == "grille":
            g = p.get("grille") if isinstance(p.get("grille"), dict) else {}
            g = {k: v for k, v in g.items() if k in CLES and v in ("+", "+++")}   # valeurs autorisées seulement
            prep = p.get("preponderant") if isinstance(p.get("preponderant"), str) and p["preponderant"] in g else None
            p = {"population": str(p.get("population") or "").strip()[:80] or "Fonction sans nom",
                 "grille": g, "preponderant": prep}
        else:
            rep = p.get("reponses") if isinstance(p.get("reponses"), dict) else {}
            p = {"population": str(p.get("population") or "")[:80],
                 "reponses": {k: v for k, v in rep.items() if v in ("oui", "non", "inconnu")}}
        res = analyser_population(p, annexe)
        res["grille"] = p["grille"] if mode == "grille" else reponses_vers_grille(res["reponses"])
        res["preponderant"] = p.get("preponderant") if mode == "grille" else None
        out.append(res)
    return mode, annexe, out


@app.route("/api/normes", methods=["POST"])
def normes():
    _, _, out = _dossier(request.get_json(force=True))
    return jsonify(out)


@app.route("/api/pdf", methods=["POST"])
def pdf():
    data = request.get_json(force=True)
    mode, annexe, pops = _dossier(data)
    if not pops:
        return jsonify(error="Aucune fonction à mettre dans le formulaire."), 400
    infos = data.get("infos") if isinstance(data.get("infos"), dict) else {}
    infos = {str(k): str(v)[:300] for k, v in infos.items()}
    data["infos"] = infos
    did = data.get("dossier_id")
    if isinstance(did, int):
        _dossier_autorise(did)
        db.marquer_pdf(did)
    contenu = generer_pdf({"mode": mode, "fichier": str(data.get("fichier", ""))[:120], "infos": infos,
                           "annexe": annexe, "populations": pops})
    nom = re.sub(r"[^\w\- ]+", "", (data.get("infos", {}).get("Client_Societe") or data.get("fichier") or "client")
                 .replace(".pdf", "")).strip()
    nom = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode()  # en-tête HTTP : ASCII seulement
    nom = re.sub(r"[^\w-]+", "_", nom).strip("_") or "client"
    return Response(contenu, mimetype="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="Etude_besoins_EPI_{nom}.pdf"'})


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1", port=5000)
