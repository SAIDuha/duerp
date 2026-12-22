"""Base de données de l'outil (SQLite, un seul fichier : data/outil_epi.db).

Tables :
  users    : comptes des commerciaux (et administrateurs)
  dossiers : un dossier client = l'état complet de l'outil (mode, réponses ou grille, coordonnées…)

Aucune installation : SQLite est fourni avec Python. Chemin modifiable avec la variable
d'environnement OUTIL_EPI_DB.
"""
import datetime as dt
import json
import os
import sqlite3

from werkzeug.security import check_password_hash, generate_password_hash

DOSSIER_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
CHEMIN_DB = os.environ.get("OUTIL_EPI_DB") or os.path.join(DOSSIER_DATA, "outil_epi.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    email       TEXT NOT NULL UNIQUE COLLATE NOCASE,
    nom         TEXT NOT NULL,
    pwd_hash    TEXT NOT NULL,
    role        TEXT NOT NULL DEFAULT 'commercial' CHECK (role IN ('commercial', 'admin')),
    actif       INTEGER NOT NULL DEFAULT 1,
    doit_changer_mdp INTEGER NOT NULL DEFAULT 0,
    cree_le     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS dossiers (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    client      TEXT NOT NULL DEFAULT '',
    mode        TEXT NOT NULL CHECK (mode IN ('duerp', 'grille')),
    nb_metiers  INTEGER NOT NULL DEFAULT 0,
    pdf_le      TEXT,
    etat        TEXT NOT NULL,          -- JSON : état complet de l'outil
    cree_le     TEXT NOT NULL,
    modifie_le  TEXT NOT NULL,
    supprime    INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_dossiers_user ON dossiers(user_id, supprime, modifie_le);
"""

TAILLE_MAX_ETAT = 5 * 1024 * 1024   # 5 Mo par dossier (un DUERP analysé fait en général < 500 Ko)


def maintenant():
    return dt.datetime.now().isoformat(timespec="seconds")


def connexion():
    os.makedirs(os.path.dirname(CHEMIN_DB), exist_ok=True)
    c = sqlite3.connect(CHEMIN_DB, timeout=15)   # plusieurs processus gunicorn : on attend au lieu d'échouer
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    return c


def init():
    import time
    for essai in range(10):          # plusieurs processus qui démarrent ensemble : on réessaie
        try:
            with connexion() as c:
                c.execute("PRAGMA journal_mode=WAL")      # lectures et écritures en parallèle
                c.executescript(SCHEMA)
            return
        except sqlite3.OperationalError:
            if essai == 9:
                raise
            time.sleep(0.5)


# ───────────────────────── comptes ─────────────────────────

def nb_users():
    with connexion() as c:
        return c.execute("SELECT COUNT(*) FROM users").fetchone()[0]


def creer_user(email, nom, mdp, role="commercial", doit_changer=False):
    email = (email or "").strip().lower()
    nom = (nom or "").strip()
    if not email or "@" not in email:
        raise ValueError("Adresse e-mail invalide.")
    if not nom:
        raise ValueError("Le nom est obligatoire.")
    if len(mdp or "") < 8:
        raise ValueError("Le mot de passe doit faire au moins 8 caractères.")
    if role not in ("commercial", "admin"):
        raise ValueError("Rôle inconnu.")
    try:
        with connexion() as c:
            cur = c.execute(
                "INSERT INTO users (email, nom, pwd_hash, role, doit_changer_mdp, cree_le) VALUES (?, ?, ?, ?, ?, ?)",
                (email, nom, generate_password_hash(mdp), role, int(doit_changer), maintenant()))
            return cur.lastrowid
    except sqlite3.IntegrityError:
        raise ValueError("Un compte existe déjà avec cette adresse e-mail.") from None


def user(uid):
    with connexion() as c:
        r = c.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        return dict(r) if r else None


def verifier(email, mdp):
    """Renvoie le compte si l'e-mail et le mot de passe sont bons et le compte actif, sinon None."""
    with connexion() as c:
        r = c.execute("SELECT * FROM users WHERE email = ?", ((email or "").strip().lower(),)).fetchone()
    if r and r["actif"] and check_password_hash(r["pwd_hash"], mdp or ""):
        return dict(r)
    return None


def changer_mdp(uid, mdp, doit_changer=False):
    if len(mdp or "") < 8:
        raise ValueError("Le mot de passe doit faire au moins 8 caractères.")
    with connexion() as c:
        c.execute("UPDATE users SET pwd_hash = ?, doit_changer_mdp = ? WHERE id = ?",
                  (generate_password_hash(mdp), int(doit_changer), uid))


def liste_users():
    with connexion() as c:
        rows = c.execute("""
            SELECT u.id, u.email, u.nom, u.role, u.actif, u.cree_le,
                   (SELECT COUNT(*) FROM dossiers d WHERE d.user_id = u.id AND d.supprime = 0) AS nb_dossiers
            FROM users u ORDER BY u.nom COLLATE NOCASE""").fetchall()
        return [dict(r) for r in rows]


def modifier_user(uid, *, role=None, actif=None):
    with connexion() as c:
        if role is not None:
            if role not in ("commercial", "admin"):
                raise ValueError("Rôle inconnu.")
            c.execute("UPDATE users SET role = ? WHERE id = ?", (role, uid))
        if actif is not None:
            c.execute("UPDATE users SET actif = ? WHERE id = ?", (int(bool(actif)), uid))


def nb_admins_actifs():
    with connexion() as c:
        return c.execute("SELECT COUNT(*) FROM users WHERE role = 'admin' AND actif = 1").fetchone()[0]


# ───────────────────────── dossiers ─────────────────────────

def _resume(etat):
    """Champs affichés dans la liste, tirés de l'état de l'outil."""
    infos = etat.get("infos") or {}
    mode = etat.get("mode") if etat.get("mode") in ("duerp", "grille") else "grille"
    if mode == "grille":
        metiers = [r for r in (etat.get("rows") or []) if isinstance(r, dict)]
    else:
        metiers = ((etat.get("data") or {}).get("populations") or [])
    client = str(infos.get("Client_Societe") or "").strip()
    if not client and mode == "duerp":
        client = str((etat.get("data") or {}).get("fichier") or "").replace(".pdf", "")
    return mode, client[:120], len(metiers)


def _serialiser(etat):
    if not isinstance(etat, dict):
        raise ValueError("État de dossier invalide.")
    txt = json.dumps(etat, ensure_ascii=False)
    if len(txt.encode()) > TAILLE_MAX_ETAT:
        raise ValueError("Dossier trop volumineux.")
    return txt


def creer_dossier(uid, etat):
    mode, client, nb = _resume(etat)
    t = maintenant()
    with connexion() as c:
        cur = c.execute(
            "INSERT INTO dossiers (user_id, client, mode, nb_metiers, etat, cree_le, modifie_le) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (uid, client, mode, nb, _serialiser(etat), t, t))
        return cur.lastrowid


def dossier(did):
    with connexion() as c:
        r = c.execute("""SELECT d.*, u.nom AS commercial FROM dossiers d JOIN users u ON u.id = d.user_id
                         WHERE d.id = ? AND d.supprime = 0""", (did,)).fetchone()
    if not r:
        return None
    d = dict(r)
    d["etat"] = json.loads(d["etat"])
    return d


def maj_dossier(did, etat, pdf=False):
    mode, client, nb = _resume(etat)
    t = maintenant()
    with connexion() as c:
        c.execute("UPDATE dossiers SET client = ?, mode = ?, nb_metiers = ?, etat = ?, modifie_le = ?"
                  + (", pdf_le = ?" if pdf else "") + " WHERE id = ?",
                  (client, mode, nb, _serialiser(etat), t) + ((t,) if pdf else ()) + (did,))
    return t


def marquer_pdf(did):
    with connexion() as c:
        c.execute("UPDATE dossiers SET pdf_le = ? WHERE id = ?", (maintenant(), did))


def supprimer_dossier(did):
    """Suppression « douce » : le dossier disparaît de l'outil mais reste en base (récupérable par un admin)."""
    with connexion() as c:
        c.execute("UPDATE dossiers SET supprime = 1, modifie_le = ? WHERE id = ?", (maintenant(), did))


def liste_dossiers(uid=None):
    """uid = None : tous les dossiers (administrateur)."""
    sql = """SELECT d.id, d.client, d.mode, d.nb_metiers, d.pdf_le, d.cree_le, d.modifie_le,
                    d.user_id, u.nom AS commercial
             FROM dossiers d JOIN users u ON u.id = d.user_id WHERE d.supprime = 0"""
    args = ()
    if uid is not None:
        sql += " AND d.user_id = ?"
        args = (uid,)
    sql += " ORDER BY d.modifie_le DESC, d.id DESC"
    with connexion() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]


def dossiers_pour_stats(uid=None, limite=500):
    """Dossiers (avec leur état) pour le tableau de bord : les plus récents d'abord."""
    sql = """SELECT d.id, d.client, d.mode, d.nb_metiers, d.pdf_le, d.cree_le, d.modifie_le, d.etat,
                    u.nom AS commercial
             FROM dossiers d JOIN users u ON u.id = d.user_id WHERE d.supprime = 0"""
    args = ()
    if uid is not None:
        sql += " AND d.user_id = ?"
        args = (uid,)
    sql += " ORDER BY d.modifie_le DESC LIMIT ?"
    with connexion() as c:
        rows = [dict(r) for r in c.execute(sql, args + (limite,)).fetchall()]
    for r in rows:
        try:
            r["etat"] = json.loads(r["etat"])
        except ValueError:
            r["etat"] = {}
    return rows
