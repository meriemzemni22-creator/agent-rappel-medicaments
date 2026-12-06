from contextlib import contextmanager
from datetime import datetime
import os
import sqlite3
import threading
import time
from urllib.parse import urlparse

from flask import Flask, jsonify, redirect, render_template_string, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
except ImportError:
    psycopg2 = None
    RealDictCursor = None

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-key-change-in-production")

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
SQLITE_PATH = os.environ.get("SQLITE_PATH", "medicaments.db")


def est_postgres() -> bool:
    return bool(DATABASE_URL and (DATABASE_URL.startswith("postgres://") or DATABASE_URL.startswith("postgresql://")))


class CurseurAdaptatif:
    def __init__(self, cur, postgres: bool):
        self._cur = cur
        self._postgres = postgres

    def _adapter_sql(self, sql: str) -> str:
        if self._postgres:
            return sql.replace("?", "%s")
        return sql

    def execute(self, sql: str, params=()):
        adapte = self._adapter_sql(sql)
        if self._postgres:
            self._cur.execute(adapte, params)
        else:
            self._cur.execute(adapte, params)
        return self

    @property
    def lastrowid(self):
        return getattr(self._cur, "lastrowid", None)

    def fetchone(self):
        row = self._cur.fetchone()
        if row is None:
            return None
        return dict(row) if not isinstance(row, dict) else row

    def fetchall(self):
        rows = self._cur.fetchall()
        return [dict(r) if not isinstance(r, dict) else r for r in rows]


class ConnexionAdaptative:
    def __init__(self, conn, postgres: bool):
        self._conn = conn
        self._postgres = postgres

    def execute(self, sql: str, params=()):
        cur = self._conn.cursor(cursor_factory=RealDictCursor) if self._postgres else self._conn.cursor()
        adap = CurseurAdaptatif(cur, self._postgres)
        return adap.execute(sql, params)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


@contextmanager
def get_connection():
    if est_postgres():
        if psycopg2 is None:
            raise RuntimeError("psycopg2-binary n'est pas installé pour PostgreSQL.")
        parsed = urlparse(DATABASE_URL)
        conn = psycopg2.connect(
            dbname=parsed.path.lstrip("/"),
            user=parsed.username,
            password=parsed.password,
            host=parsed.hostname,
            port=parsed.port or 5432,
        )
        adap = ConnexionAdaptative(conn, True)
        try:
            yield adap
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    else:
        conn = sqlite3.connect(SQLITE_PATH, timeout=30)
        conn.row_factory = sqlite3.Row
        adap = ConnexionAdaptative(conn, False)
        try:
            yield adap
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def init_tables_profils():
    pg = est_postgres()
    pk_type = "SERIAL PRIMARY KEY" if pg else "INTEGER PRIMARY KEY AUTOINCREMENT"

    with get_connection() as conn:
        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS patients_profils (
                id {pk_type},
                nom TEXT NOT NULL DEFAULT '',
                age TEXT NOT NULL DEFAULT '',
                genre TEXT NOT NULL DEFAULT 'Homme',
                maladie TEXT NOT NULL DEFAULT '',
                mot_de_passe_hash TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )
            """
        )
        if not pg:
            colonnes = [
                row["name"]
                for row in conn.execute("PRAGMA table_info(patients_profils)").fetchall()
            ]
            if "mot_de_passe_hash" not in colonnes:
                conn.execute(
                    """
                    ALTER TABLE patients_profils
                    ADD COLUMN mot_de_passe_hash TEXT NOT NULL DEFAULT ''
                    """
                )
            if "genre" not in colonnes:
                conn.execute(
                    """
                    ALTER TABLE patients_profils
                    ADD COLUMN genre TEXT NOT NULL DEFAULT 'Homme'
                    """
                )

        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS patients_medicaments (
                id {pk_type},
                profil_id INTEGER NOT NULL,
                nom TEXT NOT NULL,
                heure_prevue TEXT NOT NULL,
                frequence TEXT NOT NULL DEFAULT 'Tous les jours',
                actif INTEGER NOT NULL DEFAULT 1,
                FOREIGN KEY (profil_id) REFERENCES patients_profils(id)
            )
            """
        )
        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS patients_prises (
                id {pk_type},
                profil_id INTEGER NOT NULL,
                medicament_id INTEGER NOT NULL,
                nom_medicament TEXT NOT NULL,
                date_prise TEXT NOT NULL,
                heure_prevue TEXT NOT NULL,
                statut TEXT NOT NULL DEFAULT 'en_attente',
                rappel_envoye INTEGER NOT NULL DEFAULT 0,
                notifie_a TEXT NOT NULL,
                FOREIGN KEY (profil_id) REFERENCES patients_profils(id)
            )
            """
        )


def formater_civilite(genre: str, nom: str) -> str:
    nom_propre = (nom or "").strip()
    titre = "Mme" if (genre or "").strip().lower() == "femme" else "Mr"
    return f"{titre} {nom_propre}".strip()


def lire_profil_par_id(profil_id: int) -> dict | None:
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, nom, age, genre, maladie, mot_de_passe_hash FROM patients_profils WHERE id = ?",
            (profil_id,),
        ).fetchone()


def trouver_profil_par_nom(nom: str) -> dict | None:
    nom_nettoye = (nom or "").strip().lower()
    if not nom_nettoye:
        return None
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT id, nom, age, genre, maladie, mot_de_passe_hash
            FROM patients_profils
            WHERE LOWER(TRIM(nom)) = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (nom_nettoye,),
        ).fetchone()


def creer_profil(nom: str, age: str, genre: str, maladie: str, mot_de_passe: str) -> int:
    maintenant = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    mdp_hash = generate_password_hash(mot_de_passe)
    genre_valide = "Femme" if genre == "Femme" else "Homme"
    with get_connection() as conn:
        if est_postgres():
            row = conn.execute(
                """
                INSERT INTO patients_profils (nom, age, genre, maladie, mot_de_passe_hash, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                RETURNING id
                """,
                (nom, age, genre_valide, maladie, mdp_hash, maintenant),
            ).fetchone()
            return int(row["id"])
        cur = conn.execute(
            """
            INSERT INTO patients_profils (nom, age, genre, maladie, mot_de_passe_hash, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (nom, age, genre_valide, maladie, mdp_hash, maintenant),
        )
        return int(cur.lastrowid)


def mettre_a_jour_profil(profil_id: int, nom: str, age: str, genre: str, maladie: str, mot_de_passe: str = ""):
    genre_valide = "Femme" if genre == "Femme" else "Homme"
    with get_connection() as conn:
        if mot_de_passe:
            mdp_hash = generate_password_hash(mot_de_passe)
            conn.execute(
                """
                UPDATE patients_profils
                SET nom = ?, age = ?, genre = ?, maladie = ?, mot_de_passe_hash = ?
                WHERE id = ?
                """,
                (nom, age, genre_valide, maladie, mdp_hash, profil_id),
            )
        else:
            conn.execute(
                """
                UPDATE patients_profils
                SET nom = ?, age = ?, genre = ?, maladie = ?
                WHERE id = ?
                """,
                (nom, age, genre_valide, maladie, profil_id),
            )


def reecrire_mot_de_passe_par_nom(nom: str, nouveau_mdp: str) -> int | None:
    profil = trouver_profil_par_nom(nom)
    if not profil:
        return None
    mdp_hash = generate_password_hash(nouveau_mdp)
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE patients_profils
            SET mot_de_passe_hash = ?
            WHERE id = ?
            """,
            (mdp_hash, profil["id"]),
        )
    return int(profil["id"])


def ajouter_medicament_profil(profil_id: int, nom: str, heure: str, frequence: str):
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO patients_medicaments (profil_id, nom, heure_prevue, frequence, actif)
            VALUES (?, ?, ?, ?, 1)
            """,
            (profil_id, nom, heure, frequence),
        )


def lister_medicaments_profil(profil_id: int):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT id, nom, heure_prevue, frequence
            FROM patients_medicaments
            WHERE profil_id = ? AND actif = 1
            ORDER BY heure_prevue ASC, id ASC
            """,
            (profil_id,),
        ).fetchall()


def lister_historique_profil(profil_id: int):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT id, date_prise, heure_prevue, nom_medicament, statut, rappel_envoye
            FROM patients_prises
            WHERE profil_id = ?
            ORDER BY id DESC
            LIMIT 30
            """,
            (profil_id,),
        ).fetchall()


def verifier_prises_du_moment():
    maintenant = datetime.now()
    date_auj = maintenant.strftime("%Y-%m-%d")
    heure_actuelle = maintenant.strftime("%H:%M")
    horodatage = maintenant.strftime("%Y-%m-%d %H:%M:%S")

    with get_connection() as conn:
        meds = conn.execute(
            """
            SELECT id, profil_id, nom, heure_prevue
            FROM patients_medicaments
            WHERE actif = 1 AND heure_prevue = ?
            """,
            (heure_actuelle,),
        ).fetchall()

        for med in meds:
            deja = conn.execute(
                """
                SELECT id FROM patients_prises
                WHERE profil_id = ? AND medicament_id = ? AND date_prise = ? AND heure_prevue = ?
                """,
                (med["profil_id"], med["id"], date_auj, med["heure_prevue"]),
            ).fetchone()
            if not deja:
                conn.execute(
                    """
                    INSERT INTO patients_prises
                    (profil_id, medicament_id, nom_medicament, date_prise, heure_prevue, statut, rappel_envoye, notifie_a)
                    VALUES (?, ?, ?, ?, ?, 'en_attente', 0, ?)
                    """,
                    (med["profil_id"], med["id"], med["nom"], date_auj, med["heure_prevue"], horodatage),
                )


def boucle_surveillance():
    while True:
        try:
            verifier_prises_du_moment()
        except Exception:
            pass
        time.sleep(10)


init_tables_profils()
threading.Thread(target=boucle_surveillance, daemon=True).start()

HTML_TEMPLATE = """
<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Agent Autonome de Rappel de Médicaments</title>
  <style>
    :root {
      --sante-bg: #f2f8f6;
      --sante-surface: #ffffff;
      --sante-primaire: #0f766e;
      --sante-primaire-fonce: #115e59;
      --sante-doux: #e6f4f1;
      --sante-bord: #cbe5df;
      --texte-principal: #132a2e;
      --texte-secondaire: #4b6569;
      --succes: #15803d;
      --erreur-bg: #fef2f2;
      --erreur-bord: #fecaca;
      --erreur-texte: #b91c1c;
    }

    * { box-sizing: border-box; }

    body {
      margin: 0;
      font-family: "Segoe UI", system-ui, Arial, sans-serif;
      background: var(--sante-bg);
      color: var(--texte-principal);
    }

    .ecran { display: none; }
    .ecran.actif { display: block; }

    #ecran-accueil.actif {
      min-height: 100vh;
      width: 100%;
      display: flex;
      align-items: center;
      justify-content: center;
      text-align: center;
      padding: 36px 22px;
      background:
        radial-gradient(circle at top right, rgba(20, 184, 166, 0.16), transparent 45%),
        radial-gradient(circle at bottom left, rgba(15, 118, 110, 0.12), transparent 50%),
        linear-gradient(180deg, #f5fbf9 0%, #e7f3ef 100%);
    }

    .carte-accueil {
      max-width: 780px;
      background: var(--sante-surface);
      border: 1px solid var(--sante-bord);
      border-radius: 24px;
      padding: 46px 32px;
      box-shadow: 0 16px 40px rgba(15, 118, 110, 0.09);
    }

    .badge-sante {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: var(--sante-doux);
      color: var(--sante-primaire-fonce);
      border: 1px solid var(--sante-bord);
      padding: 7px 14px;
      border-radius: 999px;
      font-size: 0.9rem;
      font-weight: 600;
      margin-bottom: 18px;
    }

    .croix-sante {
      width: 18px;
      height: 18px;
      border-radius: 5px;
      background: var(--sante-primaire);
      color: #ffffff;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      font-size: 0.85rem;
      font-weight: 700;
    }

    .message-aide {
      font-size: 1.15rem;
      line-height: 1.65;
      color: var(--sante-primaire-fonce);
      margin: 0 0 18px 0;
      font-weight: 500;
    }

    .carte-accueil h1 {
      font-size: clamp(2rem, 4.6vw, 3.2rem);
      line-height: 1.18;
      margin: 0 0 30px 0;
      color: var(--texte-principal);
    }

    .btn-sante {
      background: var(--sante-primaire);
      color: #ffffff;
      border: none;
      padding: 13px 24px;
      font-size: 1rem;
      font-weight: 600;
      border-radius: 12px;
      cursor: pointer;
      transition: background 0.15s ease, transform 0.15s ease;
    }

    .btn-sante:hover {
      background: var(--sante-primaire-fonce);
      transform: translateY(-1px);
    }

    .btn-doux {
      background: var(--sante-doux);
      color: var(--sante-primaire-fonce);
      border: 1px solid var(--sante-bord);
      padding: 10px 16px;
      font-size: 0.95rem;
      font-weight: 600;
      border-radius: 10px;
      cursor: pointer;
    }

    .btn-doux:hover {
      background: #d5ece7;
    }

    .centre-page {
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 28px 18px;
    }

    .carte-profil {
      width: 100%;
      max-width: 600px;
      background: var(--sante-surface);
      border: 1px solid var(--sante-bord);
      border-radius: 20px;
      padding: 32px 26px;
      box-shadow: 0 10px 28px rgba(15, 118, 110, 0.07);
    }

    .carte-profil h2 {
      margin: 0 0 8px 0;
      color: var(--sante-primaire-fonce);
    }

    .texte-aide {
      margin: 0 0 18px 0;
      color: var(--texte-secondaire);
      font-size: 0.96rem;
      line-height: 1.5;
    }

    .message-erreur {
      background: var(--erreur-bg);
      border: 1px solid var(--erreur-bord);
      color: var(--erreur-texte);
      padding: 11px 14px;
      border-radius: 10px;
      margin-bottom: 16px;
      font-size: 0.94rem;
      font-weight: 600;
    }

    .bloc-acces {
      background: var(--sante-bg);
      border: 1px solid var(--sante-bord);
      border-radius: 14px;
      padding: 16px;
      margin-bottom: 20px;
    }

    .bloc-acces h3 {
      margin: 0 0 10px 0;
      font-size: 1rem;
      color: var(--sante-primaire-fonce);
    }

    .grille-2 {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 10px;
      margin-bottom: 12px;
    }

    .bloc-acces input {
      width: 100%;
      padding: 10px 12px;
      border: 1px solid var(--sante-bord);
      border-radius: 9px;
      font-size: 0.95rem;
      background: #ffffff;
      color: var(--texte-principal);
    }

    .lien-action-texte {
      background: none;
      border: none;
      padding: 0;
      color: var(--sante-primaire);
      font-weight: 600;
      font-size: 0.92rem;
      cursor: pointer;
      text-decoration: underline;
    }

    .panneau-reecrire {
      display: none;
      margin-top: 14px;
      padding-top: 14px;
      border-top: 1px dashed var(--sante-bord);
    }

    .panneau-reecrire.ouvert {
      display: block;
    }

    .champ {
      margin-bottom: 15px;
    }

    .champ label {
      display: block;
      font-weight: 600;
      margin-bottom: 6px;
      font-size: 0.94rem;
    }

    .champ input,
    .champ select {
      width: 100%;
      padding: 11px 14px;
      border: 1px solid var(--sante-bord);
      border-radius: 10px;
      font-size: 1rem;
      background: #f9fcfa;
      color: var(--texte-principal);
    }

    .champ input:focus,
    .champ select:focus {
      outline: none;
      border-color: var(--sante-primaire);
      background: #ffffff;
    }

    .barre-actions {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      margin-top: 20px;
    }

    .espace-contenu {
      max-width: 960px;
      margin: 0 auto;
      padding: 32px 18px 50px 18px;
    }

    .entete-suivi {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin-bottom: 20px;
    }

    .entete-suivi h2 {
      margin: 0;
      color: var(--sante-primaire-fonce);
    }

    .encart-patient {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      background: var(--sante-doux);
      border: 1px solid var(--sante-bord);
      color: var(--sante-primaire-fonce);
      padding: 12px 16px;
      border-radius: 12px;
      margin-bottom: 20px;
      font-size: 0.96rem;
    }

    .btn-maladie-info {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      background: #ffffff;
      color: var(--sante-primaire-fonce);
      border: 1px solid var(--sante-primaire);
      padding: 7px 13px;
      border-radius: 999px;
      font-size: 0.88rem;
      font-weight: 700;
      cursor: pointer;
      transition: all 0.15s ease;
    }

    .btn-maladie-info:hover {
      background: var(--sante-primaire);
      color: #ffffff;
    }

    .carte {
      background: var(--sante-surface);
      border: 1px solid var(--sante-bord);
      border-radius: 18px;
      padding: 22px;
      margin-bottom: 20px;
      box-shadow: 0 6px 20px rgba(15, 118, 110, 0.05);
    }

    .carte h3 {
      margin: 0 0 14px 0;
      color: var(--texte-principal);
    }

    .form-med {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
    }

    .form-med input {
      flex: 1 1 180px;
      padding: 10px 13px;
      border: 1px solid var(--sante-bord);
      border-radius: 10px;
      font-size: 0.96rem;
      background: #f9fcfa;
      color: var(--texte-principal);
    }

    .btn-confirmer {
      background: var(--succes);
      color: #ffffff;
      border: none;
      padding: 7px 14px;
      border-radius: 8px;
      font-weight: 600;
      cursor: pointer;
    }

    .btn-confirmer:hover {
      background: #166534;
    }

    table {
      width: 100%;
      border-collapse: collapse;
    }

    th, td {
      padding: 10px 8px;
      border-bottom: 1px solid #e6f0ed;
      text-align: left;
    }

    th {
      color: var(--texte-secondaire);
      font-size: 0.9rem;
    }

    .voile-maladie {
      display: none;
      position: fixed;
      inset: 0;
      background: rgba(19, 42, 46, 0.54);
      backdrop-filter: blur(2px);
      align-items: center;
      justify-content: center;
      padding: 18px;
      z-index: 2100;
    }

    .voile-maladie.visible {
      display: flex;
    }

    .boite-maladie {
      width: 100%;
      max-width: 620px;
      max-height: 88vh;
      overflow-y: auto;
      background: var(--sante-surface);
      border: 2px solid var(--sante-bord);
      border-radius: 22px;
      padding: 26px;
      box-shadow: 0 24px 54px rgba(15, 118, 110, 0.24);
    }

    .entete-maladie {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 12px;
      margin-bottom: 16px;
    }

    .entete-maladie h4 {
      margin: 4px 0 0 0;
      font-size: 1.3rem;
      color: var(--sante-primaire-fonce);
    }

    .section-maladie {
      background: var(--sante-bg);
      border: 1px solid var(--sante-bord);
      border-radius: 14px;
      padding: 14px 16px;
      margin-bottom: 14px;
    }

    .section-maladie h5 {
      margin: 0 0 8px 0;
      font-size: 0.98rem;
      color: var(--sante-primaire-fonce);
    }

    .section-maladie p {
      margin: 0;
      line-height: 1.55;
      color: var(--texte-principal);
      font-size: 0.95rem;
    }

    .section-maladie ul {
      margin: 0;
      padding-left: 18px;
      line-height: 1.6;
      color: var(--texte-principal);
      font-size: 0.95rem;
    }

    .note-medicale-bas {
      font-size: 0.84rem;
      color: var(--texte-secondaire);
      margin: 10px 0 18px 0;
      line-height: 1.45;
    }

    .voile-alerte {
      display: none;
      position: fixed;
      inset: 0;
      background: rgba(19, 42, 46, 0.52);
      backdrop-filter: blur(2px);
      align-items: center;
      justify-content: center;
      padding: 18px;
      z-index: 2000;
    }

    .voile-alerte.visible {
      display: flex;
    }

    .boite-alerte {
      width: 100%;
      max-width: 460px;
      background: var(--sante-surface);
      border: 2px solid var(--sante-bord);
      border-radius: 20px;
      padding: 24px;
      box-shadow: 0 22px 48px rgba(15, 118, 110, 0.22);
    }

    .entete-alerte {
      display: flex;
      align-items: center;
      gap: 12px;
      margin-bottom: 14px;
    }

    .icone-alerte-sante {
      width: 42px;
      height: 42px;
      border-radius: 12px;
      background: var(--sante-doux);
      border: 1px solid var(--sante-bord);
      color: var(--sante-primaire);
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 1.3rem;
      font-weight: 700;
      flex-shrink: 0;
    }

    .entete-alerte h4 {
      margin: 0;
      font-size: 1.12rem;
      color: var(--sante-primaire-fonce);
    }

    .message-alerte {
      background: var(--sante-bg);
      border: 1px solid var(--sante-bord);
      border-radius: 12px;
      padding: 14px;
      margin-bottom: 20px;
      line-height: 1.55;
      color: var(--texte-principal);
    }

    .message-retour-oui {
      background: #e6f7ed;
      border: 1px solid #a7f3d0;
      color: #065f46;
      border-radius: 12px;
      padding: 14px;
      margin-bottom: 20px;
      line-height: 1.6;
      font-weight: 500;
    }

    .message-retour-non {
      background: #f0f9ff;
      border: 1px solid #bae6fd;
      color: #0c4a6e;
      border-radius: 12px;
      padding: 14px;
      margin-bottom: 20px;
      line-height: 1.6;
      font-weight: 500;
    }

    .boutons-alerte {
      display: flex;
      justify-content: flex-end;
      gap: 10px;
    }

    .btn-non-alerte {
      background: #f1f5f9;
      color: #334155;
      border: 1px solid #cbd5e1;
      padding: 10px 18px;
      border-radius: 10px;
      font-weight: 600;
      cursor: pointer;
    }

    .btn-oui-alerte {
      background: var(--sante-primaire);
      color: #ffffff;
      border: none;
      padding: 10px 20px;
      border-radius: 10px;
      font-weight: 600;
      cursor: pointer;
    }

    .btn-oui-alerte:hover {
      background: var(--sante-primaire-fonce);
    }
  </style>
</head>
<body>

  <section id="ecran-accueil" class="ecran actif">
    <div class="carte-accueil">
      <div class="badge-sante">
        <span class="croix-sante">+</span>
        <span>Espace Santé &amp; Organisation Médicamenteuse</span>
      </div>
      <p class="message-aide">
        Nous sommes ici pour vous aider à vous organiser au quotidien, structurer votre traitement et suivre vos prises en toute sérénité.
      </p>
      <h1>Agent Autonome de Rappel de Médicaments</h1>
      <button type="button" class="btn-sante" onclick="allerProfil()">
        Commencer
      </button>
    </div>
  </section>

  <section id="ecran-profil" class="ecran">
    <div class="centre-page">
      <div class="carte-profil">
        <div class="badge-sante">
          <span class="croix-sante">+</span>
          <span>Étape 1 • Identification &amp; Profil</span>
        </div>
        <h2>Profil et mot de passe</h2>
        <p class="texte-aide">
          Connectez-vous avec votre nom et votre mot de passe, réécrivez votre mot de passe deux fois si besoin, ou créez un nouveau profil.
        </p>

        {% if erreur_mdp %}
        <div class="message-erreur">{{ erreur_mdp }}</div>
        {% endif %}

        {% if not profil %}
        <div class="bloc-acces">
          <h3>Déjà inscrit ? Se connecter</h3>
          <form method="post" action="/connexion">
            <div class="grille-2">
              <input type="text" name="nom" placeholder="Votre nom" required>
              <input type="password" name="mot_de_passe" placeholder="Votre mot de passe" required>
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
              <button type="button" class="lien-action-texte" onclick="basculerReecriture()">
                Réécrire le mot de passe (2 fois)
              </button>
              <button type="submit" class="btn-sante" style="padding:9px 18px; font-size:0.95rem;">
                Se connecter
              </button>
            </div>
          </form>

          <div id="panneau-reecrire" class="panneau-reecrire {{ 'ouvert' if ouvrir_reecrire else '' }}">
            <form method="post" action="/reecrire-mot-de-passe">
              <div style="font-size:0.9rem; font-weight:600; margin-bottom:8px; color:var(--sante-primaire-fonce);">
                Réécrire le mot de passe (saisir deux fois) :
              </div>
              <div class="champ" style="margin-bottom:10px;">
                <input type="text" name="nom" placeholder="Nom du profil" required>
              </div>
              <div class="grille-2">
                <input type="password" name="nouveau_mot_de_passe" placeholder="Nouveau mot de passe (1re fois)" required>
                <input type="password" name="confirmation_nouveau_mdp" placeholder="Confirmer le mot de passe (2e fois)" required>
              </div>
              <div style="display:flex; justify-content:flex-end;">
                <button type="submit" class="btn-doux" style="padding:8px 14px; font-size:0.9rem;">
                  Enregistrer le nouveau mot de passe
                </button>
              </div>
            </form>
          </div>
        </div>
        {% endif %}

        {% set genre_courant = 'Homme' if (mode_nouveau or not profil) else (profil['genre'] or 'Homme') %}

        <form method="post" action="/profil">
          <input type="hidden" name="mode_creation" value="{{ '1' if (mode_nouveau or not profil) else '0' }}">

          <div class="champ">
            <label for="nom">Votre nom</label>
            <input id="nom" type="text" name="nom" value="{{ '' if (mode_nouveau or not profil) else profil['nom'] }}" placeholder="Ex. Meriem" required>
          </div>

          <div class="champ">
            <label for="genre">Genre</label>
            <select id="genre" name="genre" required>
              <option value="Homme" {{ 'selected' if genre_courant == 'Homme' else '' }}>Homme</option>
              <option value="Femme" {{ 'selected' if genre_courant == 'Femme' else '' }}>Femme</option>
            </select>
          </div>

          <div class="champ">
            <label for="age">Votre âge</label>
            <input id="age" type="number" name="age" min="1" max="125" value="{{ '' if (mode_nouveau or not profil) else profil['age'] }}" placeholder="Ex. 24" required>
          </div>

          <div class="champ">
            <label for="maladie">Votre maladie / suivi</label>
            <input id="maladie" type="text" name="maladie" value="{{ '' if (mode_nouveau or not profil) else profil['maladie'] }}" placeholder="Ex. Grippe, asthme, allergie..." required>
          </div>

          <div class="champ">
            <label for="mot_de_passe">
              {{ 'Mot de passe (1re saisie)' if (mode_nouveau or not profil) else 'Nouveau mot de passe (1re saisie, optionnel)' }}
            </label>
            <input
              id="mot_de_passe"
              type="password"
              name="mot_de_passe"
              placeholder="{{ 'Entrez votre mot de passe' if (mode_nouveau or not profil) else 'Laisser vide pour garder le mot de passe actuel' }}"
              {{ 'required' if (mode_nouveau or not profil) else '' }}
            >
          </div>

          <div class="champ">
            <label for="confirmation_mot_de_passe">
              {{ 'Confirmer le mot de passe (2e saisie)' if (mode_nouveau or not profil) else 'Confirmer le nouveau mot de passe (2e saisie)' }}
            </label>
            <input
              id="confirmation_mot_de_passe"
              type="password"
              name="confirmation_mot_de_passe"
              placeholder="{{ 'Réécrivez le même mot de passe' if (mode_nouveau or not profil) else 'Réécrivez le nouveau mot de passe' }}"
              {{ 'required' if (mode_nouveau or not profil) else '' }}
            >
          </div>

          <div class="barre-actions">
            <button type="button" class="btn-doux" onclick="allerAccueil()">Accueil</button>
            <div style="display:flex; gap:10px; flex-wrap:wrap;">
              <a href="/?etape=profil&nouveau=1" style="text-decoration:none;">
                <button type="button" class="btn-doux">+ Nouvelle personne</button>
              </a>
              <button type="submit" class="btn-sante">
                {{ 'Créer mon profil' if (mode_nouveau or not profil) else 'Enregistrer et continuer' }}
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  </section>

  <section id="ecran-medicaments" class="ecran">
    <div class="espace-contenu">
      <div class="entete-suivi">
        <div>
          <div class="badge-sante" style="margin-bottom:8px;">
            <span class="croix-sante">+</span>
            <span>Étape 2 • Planning &amp; Médicaments</span>
          </div>
          <h2>Ajout de médicaments et suivi</h2>
        </div>
        <div style="display:flex; gap:10px; flex-wrap:wrap;">
          <button type="button" class="btn-doux" onclick="allerProfil()">Mon profil</button>
          <a href="/deconnexion" style="text-decoration:none;">
            <button type="button" class="btn-doux">Changer de personne</button>
          </a>
          <button type="button" class="btn-doux" onclick="allerAccueil()">Accueil</button>
        </div>
      </div>

      {% if profil %}
      <div class="encart-patient">
        <div>
          <strong>Patient :</strong> {{ civilite_patient }} &nbsp;|&nbsp;
          <strong>Genre :</strong> {{ profil['genre'] or '—' }} &nbsp;|&nbsp;
          <strong>Âge :</strong> {{ profil['age'] or '—' }} &nbsp;|&nbsp;
          <strong>Maladie :</strong> {{ profil['maladie'] or '—' }}
        </div>
        {% if profil['maladie'] %}
        <button type="button" class="btn-maladie-info" onclick="ouvrirFicheMaladie()">
          <span>🩺</span>
          <span>Connaître plus sur ma maladie</span>
        </button>
        {% endif %}
      </div>
      {% endif %}

      <div class="carte">
        <h3>Ajouter un médicament</h3>
        <form method="post" action="/ajouter" class="form-med">
          <input type="text" name="nom" placeholder="Nom du médicament (ex. Doliprane)" required>
          <input type="text" name="heure" placeholder="Heure HH:MM (ex. 14:30)" pattern="[0-2][0-9]:[0-5][0-9]" required>
          <input type="text" name="frequence" placeholder="Fréquence (ex. Tous les jours)" value="Tous les jours">
          <button type="submit" class="btn-sante">Ajouter le médicament</button>
        </form>
      </div>

      <div class="carte">
        <h3>Médicaments actifs</h3>
        <table>
          <tr><th>ID</th><th>Nom</th><th>Heure prévue</th><th>Fréquence</th></tr>
          {% for m in medicaments %}
          <tr>
            <td>#{{ m['id'] }}</td>
            <td>{{ m['nom'] }}</td>
            <td>{{ m['heure_prevue'] }}</td>
            <td>{{ m['frequence'] }}</td>
          </tr>
          {% else %}
          <tr><td colspan="4">Aucun médicament actif.</td></tr>
          {% endfor %}
        </table>
      </div>

      <div class="carte">
        <h3>Historique récent des prises</h3>
        <table>
          <tr><th>Date</th><th>Heure</th><th>Médicament</th><th>Statut</th><th>Rappel</th><th>Action</th></tr>
          {% for h in historique %}
          <tr>
            <td>{{ h['date_prise'] }}</td>
            <td>{{ h['heure_prevue'] }}</td>
            <td>{{ h['nom_medicament'] }}</td>
            <td><strong>{{ h['statut'] }}</strong></td>
            <td>{{ 'Oui' if h['rappel_envoye'] else 'Non' }}</td>
            <td>
              {% if h['statut'] == 'en_attente' %}
              <form method="post" action="/confirmer/{{ h['id'] }}" style="display:inline;">
                <button type="submit" class="btn-confirmer">Confirmer</button>
              </form>
              {% else %}
              —
              {% endif %}
            </td>
          </tr>
          {% else %}
          <tr><td colspan="6">Aucune prise enregistrée.</td></tr>
          {% endfor %}
        </table>
      </div>
    </div>
  </section>

  <div id="voile-maladie" class="voile-maladie" role="dialog" aria-modal="true" aria-labelledby="titre-maladie">
    <div class="boite-maladie">
      <div class="entete-maladie">
        <div>
          <div class="badge-sante" style="margin-bottom:6px;">
            <span class="croix-sante">+</span>
            <span>Fiche Santé Personnalisée</span>
          </div>
          <h4 id="titre-maladie">Connaître plus sur ma maladie</h4>
        </div>
        <button type="button" class="btn-doux" onclick="fermerFicheMaladie()">Fermer</button>
      </div>

      <div class="section-maladie">
        <h5>À propos de votre maladie</h5>
        <p id="maladie-resume"></p>
      </div>

      <div class="section-maladie">
        <h5>Symptômes fréquents à surveiller</h5>
        <ul id="maladie-symptomes"></ul>
      </div>

      <div class="section-maladie">
        <h5>Solutions et pistes d'accompagnement</h5>
        <ul id="maladie-solutions"></ul>
      </div>

      <div class="section-maladie">
        <h5>Conseils pratiques au quotidien</h5>
        <ul id="maladie-conseils"></ul>
      </div>

      <p class="note-medicale-bas">
        Ces informations sont fournies à titre éducatif et d'organisation quotidienne : elles ne remplacent pas l'avis d'un médecin ou d'un pharmacien, surtout en cas d'aggravation des symptômes.
      </p>

      <div style="display:flex; justify-content:flex-end;">
        <button type="button" class="btn-sante" onclick="fermerFicheMaladie()">Compris</button>
      </div>
    </div>
  </div>

  <div id="voile-alerte" class="voile-alerte" role="dialog" aria-modal="true" aria-labelledby="titre-alerte">
    <div class="boite-alerte">
      <div class="entete-alerte">
        <div class="icone-alerte-sante">+</div>
        <h4 id="titre-alerte">Heure de prendre votre médicament</h4>
      </div>
      <div id="texte-alerte" class="message-alerte"></div>
      <div id="boutons-question" class="boutons-alerte">
        <button type="button" class="btn-non-alerte" onclick="repondreAlerte('non')">Non</button>
        <button type="button" class="btn-oui-alerte" onclick="repondreAlerte('oui')">Oui</button>
      </div>
      <div id="bouton-continuer" class="boutons-alerte" style="display:none;">
        <button type="button" class="btn-oui-alerte" onclick="finaliserReponseAlerte()">Continuer</button>
      </div>
    </div>
  </div>

  <script>
    const params = new URLSearchParams(window.location.search);
    const forcerProfil = {{ 'true' if forcer_profil else 'false' }};
    const civilitePatient = {{ civilite_patient | tojson }};
    const maladiePatient = {{ (profil['maladie'] if profil else '') | tojson }};
    let alerteCourante = null;ringBellTimes(3, 850);

    let choixEnAttente = null;
    const alertesIgnorees = new Set();
let bellAudioCtx = null;
let bellRepeatTimer = null;

function playBellSound() {
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) return;

  if (!bellAudioCtx) {
    bellAudioCtx = new AudioCtx();
  }
  if (bellAudioCtx.state === "suspended") {
    bellAudioCtx.resume();
  }

  const now = bellAudioCtx.currentTime;
  const partials = [
    { freq: 587.33, gain: 0.30, decay: 1.9 },
    { freq: 1174.66, gain: 0.15, decay: 1.3 },
    { freq: 1760.0, gain: 0.09, decay: 0.8 },
    { freq: 2489.02, gain: 0.05, decay: 0.45 }
  ];

  partials.forEach((p) => {
    const osc = bellAudioCtx.createOscillator();
    const gain = bellAudioCtx.createGain();

    osc.type = "sine";
    osc.frequency.setValueAtTime(p.freq, now);

    gain.gain.setValueAtTime(0.0001, now);
    gain.gain.exponentialRampToValueAtTime(p.gain, now + 0.015);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + p.decay);

    osc.connect(gain);
    gain.connect(bellAudioCtx.destination);

    osc.start(now);
    osc.stop(now + p.decay + 0.05);
  });
}

function ringBellTimes(times = 3, intervalMs = 850) {
  stopBell();
  playBellSound();
  let count = 1;
  bellRepeatTimer = setInterval(() => {
    if (count >= times) {
      clearInterval(bellRepeatTimer);
      bellRepeatTimer = null;
      return;
    }
    playBellSound();
    count++;
  }, intervalMs);
}

function stopBell() {
  if (bellRepeatTimer) {
    clearInterval(bellRepeatTimer);
    bellRepeatTimer = null;
  }
}

    const BASE_MALADIES = [
      {
        cles: ["grippe", "état grippal", "etat grippal", "influenza"],
        titre: "Grippe",
        resume: "La grippe est une infection respiratoire virale fréquente qui apparaît souvent de manière assez soudaine et demande du repos ainsi qu'un bon suivi des symptômes.",
        symptomes: [
          "Fièvre ou sensation de frissons et courbatures généralisées",
          "Fatigue importante et maux de tête",
          "Toux sèche, mal de gorge ou nez bouché / qui coule"
        ],
        solutions: [
          "Respecter les prescriptions médicales et les horaires de prise indiqués pour votre traitement",
          "Privilégier le repos afin d'aider l'organisme à récupérer",
          "Consulter un professionnel de santé si la fièvre persiste, remonte ou s'accompagne d'une gêne respiratoire"
        ],
        conseils: [
          "Boire régulièrement de l'eau, des tisanes ou des bouillons pour éviter la déshydratation",
          "Aérer la pièce chaque jour et garder une température intérieure confortable",
          "Limiter les contacts proches tant que les symptômes sont actifs et se laver fréquemment les mains"
        ]
      },
      {
        cles: ["asthme", "essoufflement", "bronchospasme"],
        titre: "Asthme",
        resume: "L'asthme est une affection respiratoire caractérisée par une sensibilité et une inflammation des bronches pouvant provoquer des épisodes de gêne respiratoire.",
        symptomes: [
          "Essoufflement ou sensation d'oppression dans la poitrine",
          "Respiration parfois sifflante, surtout à l'expiration",
          "Toux, parfois plus présente la nuit, au réveil ou après un effort"
        ],
        solutions: [
          "Suivre fidèlement le plan d'action et les traitements prescrits par votre médecin",
          "Identifier et éviter les déclencheurs connus (poussière, fumée, air froid, pollens, effort intense)",
          "Demander rapidement un avis médical si les symptômes deviennent fréquents ou moins bien contrôlés"
        ],
        conseils: [
          "Garder vos médicaments et rappels organisés à heures régulières",
          "Adopter un échauffement progressif avant toute activité physique",
          "Noter les moments où surviennent les gênes pour en parler lors de vos consultations"
        ]
      },
      {
        cles: ["allergie", "allergies", "rhinite", "urticaire", "pollen"],
        titre: "Allergie",
        resume: "Une allergie correspond à une réaction excessive du système immunitaire face à une substance habituellement inoffensive (allergène) comme le pollen, les acariens ou certains aliments.",
        symptomes: [
          "Éternuements, nez qui coule ou démangeaisons nasales / oculaires",
          "Rougeurs, démangeaisons cutanées ou plaques selon l'allergène",
          "Gêne respiratoire légère à modérée chez certaines personnes sensibles"
        ],
        solutions: [
          "Identifier l'allergène responsable avec un professionnel de santé et limiter l'exposition",
          "Respecter le traitement prescrit selon les recommandations médicales",
          "Consulter en urgence en cas de gonflement du visage/cou ou de difficulté à respirer"
        ],
        conseils: [
          "Se rincer le visage et changer de vêtements après une exposition extérieure prolongée",
          "Maintenir un environnement propre et bien aéré aux moments adaptés",
          "Conserver les traitements conseillés à portée de main lors des périodes sensibles"
        ]
      },
      {
        cles: ["diabete", "diabète", "glycemie", "glycémie"],
        titre: "Diabète",
        resume: "Le diabète se caractérise par une régulation particulière du taux de sucre dans le sang (glycémie) qui nécessite un suivi régulier de l'alimentation, de l'activité et des prises.",
        symptomes: [
          "Soif inhabituelle ou envies d'uriner plus fréquentes",
          "Fatigue ou baisse d'énergie au cours de la journée",
          "Variations de la glycémie à surveiller selon le suivi médical"
        ],
        solutions: [
          "Respecter scrupuleusement les horaires de traitement et les contrôles recommandés",
          "Équilibrer les repas en associant fibres, légumes et apports adaptés à votre suivi",
          "Faire un point régulier avec votre médecin pour ajuster si nécessaire"
        ],
        conseils: [
          "Éviter de sauter des repas sans consigne médicale préalable",
          "Pratiquer une activité physique douce et régulière selon vos capacités",
          "Surveiller vos pieds au quotidien et garder une source de sucre rapide en cas de besoin"
        ]
      },
      {
        cles: ["hypertension", "tension", "pression arterielle", "pression artérielle"],
        titre: "Hypertension",
        resume: "L'hypertension correspond à une pression artérielle durablement élevée au niveau des artères, souvent silencieuse au quotidien mais importante à suivre sur le long terme.",
        symptomes: [
          "Souvent aucun symptôme visible au quotidien",
          "Parfois maux de tête, vertiges ou sensation de fatigue",
          "Nécessite des mesures régulières de tension pour être évaluée"
        ],
        solutions: [
          "Prendre le traitement prescrit chaque jour à heure fixe sans l'interrompre sans avis médical",
          "Réduire progressivement l'excès de sel dans l'alimentation",
          "Suivre régulièrement sa tension selon les consignes du médecin"
        ],
        conseils: [
          "Favoriser une alimentation riche en fruits, légumes et eau",
          "Intégrer une marche ou activité physique adaptée à votre rythme",
          "Limiter l'excès de caféine, d'alcool et le tabac, et gérer le stress quotidien"
        ]
      },
      {
        cles: ["migraine", "migraines", "cephalee", "céphalée", "mal de tete", "mal de tête"],
        titre: "Migraine",
        resume: "La migraine se manifeste par des épisodes de maux de tête souvent pulsatiles, parfois accompagnés d'une sensibilité à la lumière, au bruit ou de nausées.",
        symptomes: [
          "Douleur pulsatile à la tête, souvent d'un seul côté ou diffuse",
          "Sensibilité accrue à la lumière (photophobie) ou au bruit",
          "Parfois nausées ou besoin de s'isoler dans le calme"
        ],
        solutions: [
          "Suivre les recommandations de votre médecin pour le traitement de crise ou de fond",
          "Repérer les facteurs déclencheurs (manque de sommeil, déshydratation, stress, jeûne)",
          "Consulter si les crises changent de forme, deviennent plus fréquentes ou intenses"
        ],
        conseils: [
          "Garder des horaires de sommeil et de repas réguliers",
          "S'hydrater suffisamment tout au long de la journée",
          "Se reposer dans un endroit calme et peu éclairé dès les premiers signes"
        ]
      }
    ];

    function normaliserTexte(txt) {
      return (txt || "")
        .toLowerCase()
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .trim();
    }

    function construireContenuMaladie(maladieBrute) {
      const propre = (maladieBrute || "").trim() || "votre maladie";
      const norm = normaliserTexte(propre);

      for (const item of BASE_MALADIES) {
        for (const cle of item.cles) {
          if (norm.includes(normaliserTexte(cle))) {
            return {
              titre: propre.charAt(0).toUpperCase() + propre.slice(1),
              resume: item.resume,
              symptomes: item.symptomes,
              solutions: item.solutions,
              conseils: item.conseils
            };
          }
        }
      }

      const nomAffichage = propre.charAt(0).toUpperCase() + propre.slice(1);
      return {
        titre: nomAffichage,
        resume:
          "Vous avez indiqué « " + nomAffichage + " » comme motif de suivi. " +
          "Un suivi régulier de vos prises et une bonne observation de votre ressenti aident à mieux accompagner cette situation au quotidien.",
        symptomes: [
          "Apparition ou évolution de signes liés à « " + nomAffichage + " » au fil de la journée",
          "Fatigue inhabituelle, inconfort ou gêne fonctionnelle à noter",
          "Tout symptôme nouveau ou qui s'intensifie mérite d'être signalé à un professionnel de santé"
        ],
        solutions: [
          "Respecter les horaires et consignes de prise définis avec votre médecin ou pharmacien",
          "Utiliser l'historique des prises pour vérifier votre régularité jour après jour",
          "Demander un avis médical personnalisé pour adapter les solutions à « " + nomAffichage + " »"
        ],
        conseils: [
          "Maintenir une bonne hydratation et un rythme de repos équilibré",
          "Noter vos observations (heures, ressentis, déclencheurs) pour vos prochains rendez-vous",
          "Éviter l'automédication non encadrée et demander conseil en cas de doute"
        ]
      };
    }

    function ouvrirFicheMaladie() {
      const donnees = construireContenuMaladie(maladiePatient);
      document.getElementById("titre-maladie").textContent = donnees.titre;
      document.getElementById("maladie-resume").textContent = donnees.resume;

      const ulSymptomes = document.getElementById("maladie-symptomes");
      ulSymptomes.innerHTML = donnees.symptomes.map(s => "<li>" + s + "</li>").join("");

      const ulSolutions = document.getElementById("maladie-solutions");
      ulSolutions.innerHTML = donnees.solutions.map(s => "<li>" + s + "</li>").join("");

      const ulConseils = document.getElementById("maladie-conseils");
      ulConseils.innerHTML = donnees.conseils.map(c => "<li>" + c + "</li>").join("");

      document.getElementById("voile-maladie").classList.add("visible");
    }

    function fermerFicheMaladie() {
      document.getElementById("voile-maladie").classList.remove("visible");
    }

    function masquerTousLesEcrans() {
      document.getElementById("ecran-accueil").classList.remove("actif");
      document.getElementById("ecran-profil").classList.remove("actif");
      document.getElementById("ecran-medicaments").classList.remove("actif");
    }

    function allerAccueil() {
      masquerTousLesEcrans();
      document.getElementById("ecran-accueil").classList.add("actif");
      window.scrollTo(0, 0);
    }

    function allerProfil() {
      masquerTousLesEcrans();
      document.getElementById("ecran-profil").classList.add("actif");
      window.scrollTo(0, 0);
    }

    function allerMedicaments() {
      masquerTousLesEcrans();
      document.getElementById("ecran-medicaments").classList.add("actif");
      window.scrollTo(0, 0);
    }

    function basculerReecriture() {
      const panneau = document.getElementById("panneau-reecrire");
      if (panneau) {
        panneau.classList.toggle("ouvert");
      }
    }

    if (forcerProfil || params.get("etape") === "profil") {
      allerProfil();
    } else if (params.get("etape") === "medicaments") {
      allerMedicaments();
    } else {
      allerAccueil();
    }

    function afficherAlerte(prise) {
      alerteCourante = prise;
      choixEnAttente = null;
      const destinataire = prise.civilite || civilitePatient || "";
      const entetePerso = destinataire ? ("<strong>" + destinataire + "</strong>, ") : "";
      const zoneTexte = document.getElementById("texte-alerte");
      zoneTexte.className = "message-alerte";
      zoneTexte.innerHTML =
        entetePerso + "il est <strong>" + prise.heure_prevue +
        "</strong> : il est temps de prendre <strong>'" + prise.nom_medicament +
        "'</strong>.<br><br>Confirmez-vous avoir pris ce médicament ?";

      document.getElementById("titre-alerte").textContent = "Heure de prendre votre médicament";
      document.getElementById("boutons-question").style.display = "flex";
      document.getElementById("bouton-continuer").style.display = "none";
      document.getElementById("voile-alerte").classList.add("visible");ringBellTimes(3, 850);
    }

    function fermerAlerte() {
      document.getElementById("voile-alerte").classList.remove("visible");stopBell();
      alerteCourante = null;
      choixEnAttente = null;
    }

    function repondreAlerte(choix) {
      if (!alerteCourante) return;
      choixEnAttente = choix;
      const destinataire = alerteCourante.civilite || civilitePatient || "";
      const salutation = destinataire ? ("<strong>" + destinataire + "</strong>, ") : "";
      const med = "<strong>" + alerteCourante.nom_medicament + "</strong>";
      const zoneTexte = document.getElementById("texte-alerte");

      document.getElementById("boutons-question").style.display = "none";
      document.getElementById("bouton-continuer").style.display = "flex";

      if (choix === "oui") {
        document.getElementById("titre-alerte").textContent = "Bravo et belle régularité !";
        zoneTexte.className = "message-retour-oui";
        zoneTexte.innerHTML =
          salutation + "bravo d'avoir pris " + med + " à l'heure ! " +
          "Chaque prise régulière est un pas concret vers votre santé et votre bien-être. Continuez ainsi !";
      } else {
        document.getElementById("titre-alerte").textContent = "On garde le cap ensemble";
        zoneTexte.className = "message-retour-non";
        zoneTexte.innerHTML =
          salutation + "aucun souci si vous n'avez pas encore pris " + med + ". " +
          "Prenez-le dès que possible et gardez votre rythme en douceur, votre suivi reste attentif à vous.";
      }
    }

    async function finaliserReponseAlerte() {
      if (!alerteCourante || !choixEnAttente) {
        fermerAlerte();
        return;
      }
      const id = alerteCourante.id;
      const choix = choixEnAttente;
      fermerAlerte();

      if (choix === "oui") {
        await fetch("/api/confirmer/" + id, { method: "POST" });
        window.location.href = "/?etape=medicaments";
      } else {
        alertesIgnorees.add(id);
      }
    }

    async function verifierAlertes() {
      if (alerteCourante !== null) return;
      try {
        const res = await fetch("/api/alertes");
        if (!res.ok) return;
        const data = await res.json();
        if (data.alerte && !alertesIgnorees.has(data.alerte.id)) {
          afficherAlerte(data.alerte);
        }
      } catch (e) {
        // Ignore les erreurs réseau temporaires
      }
    }

    verifierAlertes();
    setInterval(verifierAlertes, 5000);
  </script>
</body>
</html>
"""


def get_profil_authentifie_id() -> int | None:
    pid = session.get("profil_authentifie_id")
    if pid and lire_profil_par_id(int(pid)):
        return int(pid)
    return None


@app.route("/")
def index():
    try:
        verifier_prises_du_moment()
    except Exception:
        pass

    etape = request.args.get("etape")
    mode_nouveau = request.args.get("nouveau") == "1"
    ouvrir_reecrire = request.args.get("reecrire") == "1"
    erreur_mdp = session.pop("erreur_mdp", None)

    if mode_nouveau:
        session.pop("profil_authentifie_id", None)

    pid = get_profil_authentifie_id()
    profil = lire_profil_par_id(pid) if pid else None

    if etape == "medicaments" and not pid:
        etape = "profil"
        erreur_mdp = erreur_mdp or "Veuillez vous connecter avec votre nom et votre mot de passe."

    medicaments = lister_medicaments_profil(pid) if pid else []
    historique = lister_historique_profil(pid) if pid else []
    forcer_profil = bool(erreur_mdp or mode_nouveau or ouvrir_reecrire)
    civilite_patient = formater_civilite(profil["genre"], profil["nom"]) if profil else ""

    return render_template_string(
        HTML_TEMPLATE,
        profil=profil,
        civilite_patient=civilite_patient,
        medicaments=medicaments,
        historique=historique,
        mode_nouveau=mode_nouveau,
        erreur_mdp=erreur_mdp,
        forcer_profil=forcer_profil,
        ouvrir_reecrire=ouvrir_reecrire,
    )


@app.route("/connexion", methods=["POST"])
def connexion():
    nom = request.form.get("nom", "").strip()
    mdp = request.form.get("mot_de_passe", "")
    profil = trouver_profil_par_nom(nom)

    if profil and profil.get("mot_de_passe_hash") and check_password_hash(profil["mot_de_passe_hash"], mdp):
        session["profil_authentifie_id"] = int(profil["id"])
        return redirect(url_for("index", etape="medicaments"))

    session.pop("profil_authentifie_id", None)
    session["erreur_mdp"] = "Nom ou mot de passe incorrect."
    return redirect(url_for("index", etape="profil"))


@app.route("/reecrire-mot-de-passe", methods=["POST"])
def reecrire_mot_de_passe():
    nom = request.form.get("nom", "").strip()
    nouveau_mdp = request.form.get("nouveau_mot_de_passe", "")
    confirmation_mdp = request.form.get("confirmation_nouveau_mdp", "")

    if not nom or not nouveau_mdp or not confirmation_mdp:
        session["erreur_mdp"] = "Veuillez saisir le nom et réécrire le nouveau mot de passe deux fois."
        return redirect(url_for("index", etape="profil", reecrire="1"))

    if nouveau_mdp != confirmation_mdp:
        session["erreur_mdp"] = "Les deux saisies du nouveau mot de passe ne correspondent pas."
        return redirect(url_for("index", etape="profil", reecrire="1"))

    pid = reecrire_mot_de_passe_par_nom(nom, nouveau_mdp)
    if not pid:
        session["erreur_mdp"] = "Aucun profil trouvé avec ce nom."
        return redirect(url_for("index", etape="profil", reecrire="1"))

    session["profil_authentifie_id"] = pid
    return redirect(url_for("index", etape="medicaments"))


@app.route("/deconnexion")
def deconnexion():
    session.pop("profil_authentifie_id", None)
    return redirect(url_for("index", etape="profil", nouveau="1"))


@app.route("/profil", methods=["POST"])
def profil():
    nom = request.form.get("nom", "").strip()
    age = request.form.get("age", "").strip()
    genre = request.form.get("genre", "Homme").strip()
    maladie = request.form.get("maladie", "").strip()
    mdp = request.form.get("mot_de_passe", "")
    confirmation_mdp = request.form.get("confirmation_mot_de_passe", "")
    mode_creation = request.form.get("mode_creation") == "1"

    pid = get_profil_authentifie_id()
    if mode_creation or not pid:
        if not mdp or not confirmation_mdp:
            session["erreur_mdp"] = "Veuillez saisir votre mot de passe deux fois pour créer un profil."
            return redirect(url_for("index", etape="profil", nouveau="1"))
        if mdp != confirmation_mdp:
            session["erreur_mdp"] = "Les deux mots de passe saisis ne correspondent pas."
            return redirect(url_for("index", etape="profil", nouveau="1"))
        nouveau_id = creer_profil(nom, age, genre, maladie, mdp)
        session["profil_authentifie_id"] = nouveau_id
    else:
        if mdp or confirmation_mdp:
            if mdp != confirmation_mdp:
                session["erreur_mdp"] = "Les deux saisies du nouveau mot de passe ne correspondent pas."
                return redirect(url_for("index", etape="profil"))
        mettre_a_jour_profil(pid, nom, age, genre, maladie, mdp)

    return redirect(url_for("index", etape="medicaments"))


@app.route("/ajouter", methods=["POST"])
def ajouter():
    pid = get_profil_authentifie_id()
    if not pid:
        session["erreur_mdp"] = "Veuillez vous connecter avec votre mot de passe."
        return redirect(url_for("index", etape="profil"))

    nom = request.form.get("nom", "").strip()
    heure = request.form.get("heure", "").strip()
    frequence = request.form.get("frequence", "").strip() or "Tous les jours"
    try:
        datetime.strptime(heure, "%H:%M")
        if nom and len(heure) == 5:
            ajouter_medicament_profil(pid, nom, heure, frequence)
    except ValueError:
        pass
    return redirect(url_for("index", etape="medicaments"))


@app.route("/confirmer/<int:prise_id>", methods=["POST"])
def confirmer(prise_id: int):
    pid = get_profil_authentifie_id()
    if pid:
        with get_connection() as conn:
            conn.execute(
                """
                UPDATE patients_prises
                SET statut = 'confirme'
                WHERE id = ? AND profil_id = ?
                """,
                (prise_id, pid),
            )
    return redirect(url_for("index", etape="medicaments"))


@app.route("/api/alertes")
def api_alertes():
    try:
        verifier_prises_du_moment()
    except Exception:
        pass

    pid = get_profil_authentifie_id()
    if not pid:
        return jsonify({"alerte": None})
    profil = lire_profil_par_id(pid)
    civilite = formater_civilite(profil["genre"], profil["nom"]) if profil else ""
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT id, nom_medicament, heure_prevue
            FROM patients_prises
            WHERE profil_id = ? AND statut = 'en_attente'
            ORDER BY id DESC
            LIMIT 1
            """,
            (pid,),
        ).fetchone()
    if not row:
        return jsonify({"alerte": None})
    return jsonify(
        {
            "alerte": {
                "id": row["id"],
                "nom_medicament": row["nom_medicament"],
                "heure_prevue": row["heure_prevue"],
                "civilite": civilite,
            }
        }
    )


@app.route("/api/confirmer/<int:prise_id>", methods=["POST"])
def api_confirmer(prise_id: int):
    pid = get_profil_authentifie_id()
    if not pid:
        return jsonify({"ok": False}), 401
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE patients_prises
            SET statut = 'confirme'
            WHERE id = ? AND profil_id = ?
            """,
            (prise_id, pid),
        )
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)