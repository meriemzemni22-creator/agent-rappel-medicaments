import sqlite3
from datetime import datetime

DB_NAME = "medicaments.db"


def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS medicaments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nom TEXT NOT NULL,
                heure_prevue TEXT NOT NULL,
                frequence TEXT NOT NULL,
                actif INTEGER DEFAULT 1
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS historique_prises (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                medicament_id INTEGER NOT NULL,
                nom_medicament TEXT NOT NULL,
                date_prise TEXT NOT NULL,
                heure_prevue TEXT NOT NULL,
                statut TEXT NOT NULL,
                rappel_envoye INTEGER DEFAULT 0,
                date_mise_a_jour TEXT NOT NULL,
                FOREIGN KEY (medicament_id) REFERENCES medicaments (id)
            )
        """)
        conn.commit()


def ajouter_medicament(nom: str, heure_prevue: str, frequence: str):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO medicaments (nom, heure_prevue, frequence, actif) VALUES (?, ?, ?, 1)",
            (nom.strip(), heure_prevue.strip(), frequence.strip()),
        )
        conn.commit()


def lister_medicaments_actifs():
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM medicaments WHERE actif = 1 ORDER BY heure_prevue ASC"
        ).fetchall()


def prise_deja_enregistree(medicament_id: int, date_str: str, heure_prevue: str) -> bool:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT id FROM historique_prises
            WHERE medicament_id = ? AND date_prise = ? AND heure_prevue = ?
            """,
            (medicament_id, date_str, heure_prevue),
        ).fetchone()
        return row is not None


def creer_prise_en_attente(medicament_id: int, nom_medicament: str, date_str: str, heure_prevue: str) -> int:
    maintenant = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO historique_prises
            (medicament_id, nom_medicament, date_prise, heure_prevue, statut, rappel_envoye, date_mise_a_jour)
            VALUES (?, ?, ?, ?, 'en_attente', 0, ?)
            """,
            (medicament_id, nom_medicament, date_str, heure_prevue, maintenant),
        )
        conn.commit()
        return cur.lastrowid


def mettre_a_jour_statut_prise(prise_id: int, statut: str, rappel_envoye: int | None = None):
    maintenant = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        if rappel_envoye is not None:
            conn.execute(
                """
                UPDATE historique_prises
                SET statut = ?, rappel_envoye = ?, date_mise_a_jour = ?
                WHERE id = ?
                """,
                (statut, rappel_envoye, maintenant, prise_id),
            )
        else:
            conn.execute(
                """
                UPDATE historique_prises
                SET statut = ?, date_mise_a_jour = ?
                WHERE id = ?
                """,
                (statut, maintenant, prise_id),
            )
        conn.commit()


def recuperer_prises_en_attente(date_str: str):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT * FROM historique_prises
            WHERE date_prise = ? AND statut = 'en_attente'
            """,
            (date_str,),
        ).fetchall()


def afficher_historique():
    with get_connection() as conn:
        lignes = conn.execute(
            "SELECT * FROM historique_prises ORDER BY id DESC LIMIT 30"
        ).fetchall()
    if not lignes:
        print("\nAucune prise enregistrée dans l'historique pour le moment.")
        return
    print("\n=== HISTORIQUE DES PRISES (30 dernières) ===")
    for r in lignes:
        rappel_txt = "Oui" if r["rappel_envoye"] else "Non"
        print(
            f"[{r['date_prise']} | Prévu {r['heure_prevue']}] "
            f"{r['nom_medicament']} -> Statut : {r['statut']} | Rappel : {rappel_txt} "
            f"(MAJ : {r['date_mise_a_jour']})"
        )