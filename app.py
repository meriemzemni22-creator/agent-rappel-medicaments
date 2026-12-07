from datetime import datetime
import os
import sqlite3
from flask import Flask, jsonify, render_template_string, request, session
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "serenite-ai-cle-secrete-2026")
SQLITE_PATH = os.environ.get("SQLITE_PATH", "medicaments.db")


def get_db():
    conn = sqlite3.connect(SQLITE_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS utilisateurs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nom TEXT NOT NULL UNIQUE,
                age TEXT DEFAULT '',
                sexe TEXT DEFAULT 'Femme',
                maladie TEXT DEFAULT '',
                mot_de_passe_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        colonnes_u = [
            row["name"]
            for row in conn.execute("PRAGMA table_info(utilisateurs)").fetchall()
        ]
        if "maladie" not in colonnes_u:
            conn.execute(
                "ALTER TABLE utilisateurs ADD COLUMN maladie TEXT DEFAULT ''"
            )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS medicaments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                utilisateur_id INTEGER NOT NULL,
                nom TEXT NOT NULL,
                heure_prevue TEXT NOT NULL,
                frequence TEXT DEFAULT 'Tous les jours',
                repas TEXT DEFAULT 'Sans consigne particulière',
                created_at TEXT NOT NULL
            )
            """
        )
        colonnes_m = [
            row["name"]
            for row in conn.execute("PRAGMA table_info(medicaments)").fetchall()
        ]
        if "repas" not in colonnes_m:
            conn.execute(
                "ALTER TABLE medicaments ADD COLUMN repas TEXT DEFAULT 'Sans consigne particulière'"
            )


init_db()

HTML_PAGE = """
<!doctype html>
<html lang="fr" dir="ltr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Sérénité AI — Clinique & Rappel Médicaments</title>
  <style>
    :root {
      --taille-base: 15px;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 100vh;
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: var(--taille-base);
      background: linear-gradient(180deg, #e0f2fe 0%, #f4f9fd 48%, #ebf5fc 100%);
      color: #0f2942;
    }
    .page-cadre {
      max-width: 980px;
      margin: 0 auto;
      padding: 22px 18px 56px;
    }
    .ecran {
      display: none;
    }
    .ecran.actif {
      display: block;
    }

    /* Barre haute clinique + confort visuel */
    .barre-clinique {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
      background: rgba(255, 255, 255, 0.92);
      border: 1px solid #cde3f5;
      border-radius: 16px;
      padding: 12px 18px;
      margin-bottom: 20px;
      box-shadow: 0 6px 20px rgba(2, 132, 199, 0.07);
    }
    .marque-clinique {
      display: inline-flex;
      align-items: center;
      gap: 10px;
      font-size: 1.12em;
      font-weight: 800;
      color: #0369a1;
    }
    .croix-badge {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 32px;
      height: 32px;
      border-radius: 10px;
      background: linear-gradient(135deg, #0284c7 0%, #0d9488 100%);
      color: #ffffff;
      font-weight: 800;
      font-size: 16px;
    }
    .sous-marque {
      display: block;
      font-size: 0.72em;
      font-weight: 600;
      color: #4b7294;
    }
    .barre-confort {
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 0.85em;
      color: #365f82;
    }
    .btn-zoom {
      background: #f0f9ff;
      color: #0369a1;
      border: 1px solid #bae6fd;
      border-radius: 8px;
      padding: 5px 10px;
      font-weight: 700;
      font-size: 0.9em;
      cursor: pointer;
    }
    .btn-zoom:hover {
      background: #e0f2fe;
    }

    /* 1. Page de présentation clinique & IA apaisante */
    .hero-clinique {
      background: linear-gradient(125deg, #ffffff 0%, #e8f4fd 58%, #d7ecfa 100%);
      border: 1px solid #c5e0f5;
      border-radius: 26px;
      padding: 38px 32px;
      box-shadow: 0 18px 42px rgba(3, 105, 161, 0.11);
    }
    .hero-haut {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      flex-wrap: wrap;
      gap: 14px;
      margin-bottom: 20px;
    }
    .bloc-identite-langue {
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 10px;
    }
    .pill-ia {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: #e0f2fe;
      color: #0369a1;
      border: 1px solid #bae6fd;
      padding: 7px 15px;
      border-radius: 999px;
      font-size: 0.92em;
      font-weight: 700;
    }
    .point-actif {
      width: 9px;
      height: 9px;
      border-radius: 50%;
      background: #0d9488;
      box-shadow: 0 0 8px rgba(13, 148, 136, 0.7);
    }
    .boite-langue-sous-nom {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: #ffffff;
      border: 1px solid #93c5fd;
      color: #0c3b5e;
      padding: 7px 13px;
      border-radius: 12px;
      font-size: 0.88em;
      font-weight: 700;
      box-shadow: 0 4px 12px rgba(2, 132, 199, 0.08);
    }
    .boite-langue-sous-nom select {
      width: auto;
      padding: 4px 8px;
      border-radius: 8px;
      border: 1px solid #bae6fd;
      background: #f0f9ff;
      color: #0369a1;
      font-weight: 700;
      font-size: 0.95em;
      cursor: pointer;
    }
    .selecteur-ton {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: #ffffff;
      border: 1px solid #cce3f5;
      color: #1e496e;
      padding: 6px 12px;
      border-radius: 999px;
      font-size: 0.85em;
      font-weight: 600;
    }
    .selecteur-ton select {
      border: none;
      background: transparent;
      color: #0369a1;
      font-weight: 700;
      width: auto;
      padding: 2px 4px;
      cursor: pointer;
    }
    .hero-clinique h1 {
      margin: 0 0 12px;
      font-size: 2.3em;
      line-height: 1.18;
      color: #0c2d48;
      font-weight: 800;
      max-width: 720px;
    }
    .hero-clinique h1 span {
      color: #0284c7;
    }
    .phrase-motivante {
      margin: 0 0 12px;
      font-size: 1.18em;
      line-height: 1.55;
      color: #0f5f6e;
      font-weight: 600;
      max-width: 720px;
    }
    .texte-accompagnement {
      margin: 0 0 24px;
      font-size: 1em;
      line-height: 1.65;
      color: #3c6180;
      max-width: 700px;
    }
    .zone-commencer {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 14px;
      margin-bottom: 26px;
    }
    .btn-commencer {
      background: linear-gradient(135deg, #0284c7 0%, #0369a1 100%);
      color: #ffffff;
      border: none;
      padding: 15px 32px;
      border-radius: 14px;
      font-size: 1.05em;
      font-weight: 700;
      cursor: pointer;
      box-shadow: 0 12px 24px rgba(2, 132, 199, 0.25);
    }
    .note-paix {
      font-size: 0.88em;
      color: #486e8e;
      font-weight: 500;
    }
    .grille-apercu-clinique {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      gap: 14px;
    }
    .mini-carte-soin {
      background: rgba(255, 255, 255, 0.92);
      border: 1px solid #d4e8f7;
      border-radius: 16px;
      padding: 16px;
      box-shadow: 0 6px 18px rgba(15, 41, 66, 0.05);
    }
    .mini-carte-soin .icone-soin {
      font-size: 20px;
      margin-bottom: 6px;
      display: block;
    }
    .mini-carte-soin strong {
      display: block;
      color: #0c3b5e;
      font-size: 0.98em;
      margin-bottom: 4px;
    }
    .mini-carte-soin span {
      font-size: 0.86em;
      color: #527796;
      line-height: 1.45;
      display: block;
    }

    /* Navigation interne */
    .barre-navigation-ecran {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
      margin-bottom: 16px;
    }
    .titre-section-courante {
      font-size: 1.15em;
      font-weight: 700;
      color: #0369a1;
    }
    .btn-retour {
      background: #ffffff;
      color: #0369a1;
      border: 1px solid #bae6fd;
      padding: 9px 15px;
      border-radius: 10px;
      font-size: 0.9em;
      font-weight: 600;
      cursor: pointer;
    }
    .btn-retour:hover {
      background: #f0f9ff;
    }

    /* Cartes médicales compte & médicaments */
    .grille-comptes {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
      gap: 18px;
    }
    .carte-medicale {
      background: #ffffff;
      border: 1px solid #cfe4f5;
      border-radius: 20px;
      padding: 26px;
      box-shadow: 0 12px 30px rgba(3, 105, 161, 0.08);
      margin-bottom: 18px;
    }
    .carte-medicale h2 {
      margin: 0 0 8px;
      font-size: 1.38em;
      color: #0c3b5e;
    }
    .sous-titre {
      margin: 0 0 18px;
      font-size: 0.94em;
      color: #527796;
      line-height: 1.5;
    }
    .champ {
      margin-bottom: 14px;
    }
    label {
      display: block;
      font-size: 0.88em;
      font-weight: 700;
      color: #1e496e;
      margin-bottom: 6px;
    }
    input, select {
      width: 100%;
      padding: 11px 13px;
      border-radius: 11px;
      border: 1px solid #c5dff3;
      background: #f8fcff;
      color: #0f2942;
      font-size: 0.96em;
    }
    input:focus, select:focus {
      outline: none;
      border-color: #0284c7;
      background: #ffffff;
      box-shadow: 0 0 0 3px rgba(2, 132, 199, 0.12);
    }
    .btn-action {
      width: 100%;
      background: linear-gradient(135deg, #0284c7 0%, #0369a1 100%);
      color: #ffffff;
      border: none;
      padding: 12px 18px;
      border-radius: 12px;
      font-size: 1em;
      font-weight: 700;
      cursor: pointer;
    }
    .btn-action-inline {
      background: linear-gradient(135deg, #0284c7 0%, #0369a1 100%);
      color: #ffffff;
      border: none;
      padding: 11px 20px;
      border-radius: 11px;
      font-size: 0.95em;
      font-weight: 700;
      cursor: pointer;
    }
    .erreur-msg {
      color: #b42318;
      background: #fef2f2;
      border: 1px solid #fecaca;
      border-radius: 10px;
      padding: 10px 12px;
      font-size: 0.88em;
      margin-bottom: 14px;
      display: none;
    }
    .erreur-msg.visible {
      display: block;
    }

    /* Bandeau patient + actions sous le nom */
    .bandeau-utilisateur {
      background: linear-gradient(135deg, #e0f2fe 0%, #e6f7f5 100%);
      border: 1px solid #bae6fd;
      border-radius: 18px;
      padding: 18px 20px;
      margin-bottom: 18px;
      color: #0c3b5e;
    }
    .ligne-nom-patient {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
    }
    .actions-sous-nom {
      margin-top: 12px;
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
    }
    .btn-maladie-sous-nom {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: #ffffff;
      color: #0369a1;
      border: 1px solid #93c5fd;
      padding: 8px 14px;
      border-radius: 10px;
      font-size: 0.88em;
      font-weight: 700;
      cursor: pointer;
      box-shadow: 0 4px 12px rgba(2, 132, 199, 0.08);
    }
    .btn-visite-medicale {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: #f0fdf9;
      color: #0f766e;
      border: 1px solid #99f6e4;
      padding: 8px 14px;
      border-radius: 10px;
      font-size: 0.88em;
      font-weight: 700;
      cursor: pointer;
    }
    .btn-secourisme {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: #fff7ed;
      color: #c2410c;
      border: 1px solid #fdba74;
      padding: 8px 14px;
      border-radius: 10px;
      font-size: 0.88em;
      font-weight: 700;
      cursor: pointer;
    }

    .ligne-form-med {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
      gap: 12px;
      margin-bottom: 14px;
    }

    .encadre-nb {
      margin-top: 16px;
      padding: 12px 15px;
      border-radius: 12px;
      background: #fffbeb;
      border: 1px solid #fcd34d;
      color: #78350f;
      font-size: 0.9em;
      line-height: 1.5;
    }

    /* Groupes par moment de la journée */
    .groupe-moment {
      margin-top: 20px;
      border: 1px solid #d5e9f7;
      background: #f7fbff;
      border-radius: 16px;
      padding: 15px 16px;
    }
    .titre-moment {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin: 0 0 12px;
      font-size: 1.04em;
      font-weight: 700;
      color: #0c3b5e;
      border-bottom: 1px solid #dfeef9;
      padding-bottom: 8px;
    }
    .element-med {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
      padding: 12px 14px;
      border-radius: 12px;
      border: 1px solid #e0effa;
      background: #ffffff;
      margin-bottom: 10px;
    }
    .element-med:last-child {
      margin-bottom: 0;
    }
    .badge-heure {
      background: #e0f2fe;
      color: #0369a1;
      font-weight: 800;
      padding: 5px 11px;
      border-radius: 8px;
      margin-right: 10px;
      font-size: 0.92em;
    }
    .badge-repas {
      display: inline-block;
      margin-left: 6px;
      background: #f0fdf9;
      color: #0f766e;
      border: 1px solid #99f6e4;
      padding: 3px 9px;
      border-radius: 999px;
      font-size: 0.8em;
      font-weight: 600;
    }
    .badge-ecart {
      display: inline-block;
      margin-left: 6px;
      background: #fef3c7;
      color: #92400e;
      border: 1px solid #fcd34d;
      padding: 3px 9px;
      border-radius: 999px;
      font-size: 0.8em;
      font-weight: 600;
    }
    .btn-rappel {
      background: #e0f2fe;
      color: #0369a1;
      border: 1px solid #bae6fd;
      padding: 8px 12px;
      border-radius: 9px;
      font-size: 0.86em;
      font-weight: 700;
      cursor: pointer;
    }
    .btn-suppr {
      background: #fef2f2;
      color: #b42318;
      border: 1px solid #fecaca;
      padding: 8px 12px;
      border-radius: 9px;
      font-size: 0.86em;
      font-weight: 600;
      cursor: pointer;
    }

    /* Fenêtres modales */
    .voile-modal {
      display: none;
      position: fixed;
      inset: 0;
      background: rgba(12, 45, 72, 0.52);
      align-items: center;
      justify-content: center;
      z-index: 999;
      padding: 16px;
    }
    .voile-modal.visible {
      display: flex;
    }
    .boite-modal {
      background: #ffffff;
      border: 1px solid #cce4f6;
      border-radius: 22px;
      padding: 26px 24px;
      max-width: 580px;
      width: 100%;
      max-height: 88vh;
      overflow-y: auto;
      box-shadow: 0 22px 48px rgba(12, 45, 72, 0.25);
    }
    .boite-modal.centre {
      max-width: 460px;
      text-align: center;
    }
    .boite-modal h3 {
      margin: 0 0 10px;
      color: #0c3b5e;
    }
    .boite-modal p {
      margin: 0 0 14px;
      color: #365f82;
      line-height: 1.55;
    }
    .boutons-reponse {
      display: flex;
      justify-content: center;
      gap: 10px;
      flex-wrap: wrap;
      margin-top: 14px;
    }
    .btn-oui {
      background: #0d9488;
      color: #ffffff;
      border: none;
      padding: 10px 18px;
      border-radius: 11px;
      font-size: 0.92em;
      font-weight: 700;
      cursor: pointer;
    }
    .btn-ecart {
      background: #fef3c7;
      color: #92400e;
      border: 1px solid #fcd34d;
      padding: 10px 16px;
      border-radius: 11px;
      font-size: 0.9em;
      font-weight: 700;
      cursor: pointer;
    }
    .btn-non {
      background: #fee2e2;
      color: #991b1b;
      border: 1px solid #fca5a5;
      padding: 10px 18px;
      border-radius: 11px;
      font-size: 0.92em;
      font-weight: 700;
      cursor: pointer;
    }
    .panneau-ecart {
      display: none;
      margin-top: 14px;
      padding: 14px;
      border-radius: 12px;
      background: #fffbeb;
      border: 1px solid #fde68a;
      text-align: left;
    }
    .panneau-ecart.visible {
      display: block;
    }
    .ligne-ecart-champs {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      margin-top: 8px;
    }
    .ligne-ecart-champs select,
    .ligne-ecart-champs input {
      width: auto;
      flex: 1 1 110px;
      padding: 8px 10px;
      font-size: 0.9em;
    }
    .bloc-info-maladie {
      background: #f0f9ff;
      border: 1px solid #cde6f8;
      border-radius: 12px;
      padding: 14px 16px;
      margin-bottom: 12px;
    }
    .bloc-info-maladie.secourisme {
      background: #fff7ed;
      border-color: #fed7aa;
    }
    .bloc-info-maladie h4 {
      margin: 0 0 6px;
      font-size: 1em;
      color: #0369a1;
    }
    .bloc-info-maladie.secourisme h4 {
      color: #c2410c;
    }
    .bloc-info-maladie ul {
      margin: 0;
      padding-left: 18px;
      color: #1e496e;
      font-size: 0.92em;
      line-height: 1.55;
    }
    .fiche-visite-ligne {
      padding: 8px 0;
      border-bottom: 1px solid #dbeefa;
      font-size: 0.94em;
    }
    .fiche-visite-ligne:last-child {
      border-bottom: none;
    }
  </style>
</head>
<body>
  <div class="page-cadre">

    <!-- Barre clinique supérieure -->
    <div class="barre-clinique">
      <div class="marque-clinique">
        <span class="croix-badge">+</span>
        <span>
          Sérénité AI
          <span id="sous-marque-txt" class="sous-marque">Soins &amp; Rappels Médicaux</span>
        </span>
      </div>

      <div class="barre-confort">
        <span id="label-texte-zoom">Texte :</span>
        <button type="button" class="btn-zoom" onclick="ajusterTaille(-1)">A-</button>
        <button type="button" class="btn-zoom" onclick="ajusterTaille(0)">A</button>
        <button type="button" class="btn-zoom" onclick="ajusterTaille(1)">A+</button>
      </div>
    </div>

    <!-- ÉCRAN 1 : GRANDE PAGE DE PRÉSENTATION CLINIQUE -->
    <section id="ecran-presentation" class="ecran actif">
      <div class="hero-clinique">
        <div>
          <div class="hero-haut">
            <div class="bloc-identite-langue">
              <div class="pill-ia">
                <span class="point-actif"></span>
                <span id="badge-agent-nom">Sérénité AI • Assistant Santé Intelligent</span>
              </div>

              <div class="boite-langue-sous-nom">
                <span>🌐</span>
                <label for="selecteur-langue" id="label-langue" style="margin:0;display:inline;">Langue souhaitée :</label>
                <select id="selecteur-langue" onchange="changerLangue()">
                  <option value="fr">Français</option>
                  <option value="ar">العربية (Arabe)</option>
                  <option value="en">English (Anglais)</option>
                  <option value="zh">中文 (Chinois)</option>
                  <option value="ru">Русский (Russe)</option>
                  <option value="de">Deutsch (Allemand)</option>
                  <option value="es">Español (Espagnol)</option>
                  <option value="it">Italiano (Italien)</option>
                </select>
              </div>
            </div>

            <div class="selecteur-ton">
              <span id="label-ambiance">Ambiance :</span>
              <select id="selecteur-ton" onchange="changerTon()">
                <option value="doux">Calme &amp; Doux</option>
                <option value="essentiel">Clair &amp; Essentiel</option>
                <option value="nuit">Sérénité du soir</option>
              </select>
            </div>
          </div>

          <h1 id="hero-titre">Votre santé, <span>notre priorité</span> au quotidien.</h1>
          <p id="phrase-motivante" class="phrase-motivante"></p>
          <p id="texte-accompagnement" class="texte-accompagnement"></p>
        </div>

        <div class="zone-commencer">
          <button type="button" id="btn-commencer-txt" class="btn-commencer" onclick="allerEcran('compte')">
            Commencer
          </button>
          <span id="note-paix-txt" class="note-paix">Espace médical professionnel • Sans son • Accompagnement clair</span>
        </div>

        <div class="grille-apercu-clinique">
          <div class="mini-carte-soin">
            <span class="icone-soin">🩺</span>
            <strong id="carte1-titre">Fiche Maladie</strong>
            <span id="carte1-desc">Repères clairs sur les symptômes, le traitement et les conseils liés à votre suivi.</span>
          </div>
          <div class="mini-carte-soin">
            <span class="icone-soin">⏰</span>
            <strong id="carte2-titre">Horaires &amp; Repas</strong>
            <span id="carte2-desc">Médicaments triés par heure, groupés par moment de la journée avec mention repas.</span>
          </div>
          <div class="mini-carte-soin">
            <span class="icone-soin">📋</span>
            <strong id="carte3-titre">Bilan Consultation</strong>
            <span id="carte3-desc">Un récapitulatif propre des prises et décalages à présenter à votre médecin.</span>
          </div>
        </div>
      </div>
    </section>

    <!-- ÉCRAN 2 : DONNÉES / CRÉATION DE COMPTE OU CONNEXION -->
    <section id="ecran-compte" class="ecran">
      <div class="barre-navigation-ecran">
        <div id="titre-ecran-compte" class="titre-section-courante">Sérénité AI • Espace Patient</div>
        <button type="button" id="btn-retour-pres" class="btn-retour" onclick="allerEcran('presentation')">Retour à la présentation</button>
      </div>

      <div class="grille-comptes">
        <!-- Nouveau compte -->
        <div class="carte-medicale">
          <h2 id="titre-creer-compte">Créer un compte</h2>
          <p id="sous-titre-creer-compte" class="sous-titre">
            Entrez vos données pour préparer votre suivi. Une fois le compte créé, vous passerez directement aux médicaments.
          </p>
          <div id="err-inscription" class="erreur-msg"></div>

          <form id="form-inscription">
            <div class="champ">
              <label for="reg-nom" id="lbl-reg-nom">Nom</label>
              <input type="text" id="reg-nom" placeholder="Votre nom" required>
            </div>
            <div class="champ">
              <label for="reg-age" id="lbl-reg-age">Âge</label>
              <input type="text" id="reg-age" placeholder="Votre âge">
            </div>
            <div class="champ">
              <label for="reg-sexe" id="lbl-reg-sexe">Sexe</label>
              <select id="reg-sexe">
                <option value="Femme" id="opt-femme">Femme</option>
                <option value="Homme" id="opt-homme">Homme</option>
              </select>
            </div>
            <div class="champ">
              <label for="reg-maladie" id="lbl-reg-maladie">Maladie ou suivi principal</label>
              <input type="text" id="reg-maladie" placeholder="Ex. Diabète, Hypertension, Asthme...">
            </div>
            <div class="champ">
              <label for="reg-mdp" id="lbl-reg-mdp">Mot de passe</label>
              <input type="password" id="reg-mdp" placeholder="Choisissez un mot de passe" required>
            </div>
            <div class="champ">
              <label for="reg-mdp2" id="lbl-reg-mdp2">Confirmer le mot de passe</label>
              <input type="password" id="reg-mdp2" placeholder="Saisissez le mot de passe une 2e fois" required>
            </div>
            <button type="submit" id="btn-creer-compte" class="btn-action">Créer mon compte et continuer</button>
          </form>
        </div>

        <!-- Connexion si déjà un compte -->
        <div class="carte-medicale">
          <h2 id="titre-deja-compte">Déjà un compte ?</h2>
          <p id="sous-titre-deja-compte" class="sous-titre">
            Si vous avez déjà un compte, entrez simplement votre nom et votre mot de passe pour accéder à vos médicaments.
          </p>
          <div id="err-connexion" class="erreur-msg"></div>

          <form id="form-connexion">
            <div class="champ">
              <label for="login-nom" id="lbl-login-nom">Nom</label>
              <input type="text" id="login-nom" placeholder="Votre nom" required>
            </div>
            <div class="champ">
              <label for="login-mdp" id="lbl-login-mdp">Mot de passe</label>
              <input type="password" id="login-mdp" placeholder="Votre mot de passe" required>
            </div>
            <button type="submit" id="btn-connexion" class="btn-action">Se connecter</button>
          </form>
        </div>
      </div>
    </section>

    <!-- ÉCRAN 3 : PAGE DES MÉDICAMENTS -->
    <section id="ecran-medicaments" class="ecran">
      <div class="barre-navigation-ecran">
        <div id="titre-ecran-meds" class="titre-section-courante">Sérénité AI • Planning des Médicaments</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button type="button" id="btn-nav-pres" class="btn-retour" onclick="allerEcran('presentation')">Présentation</button>
          <button type="button" id="btn-changer-compte" class="btn-retour" onclick="deconnexion()">Changer de compte</button>
        </div>
      </div>

      <div id="bandeau-utilisateur" class="bandeau-utilisateur">
        <div class="ligne-nom-patient">
          <span id="texte-identite-patient">Patient : <strong>—</strong></span>
          <span id="compteur-meds"><strong>0</strong> médicament(s)</span>
        </div>
        <div class="actions-sous-nom">
          <button type="button" class="btn-maladie-sous-nom" onclick="ouvrirFicheMaladie()">
            <span>🩺</span>
            <span id="btn-fiche-maladie-txt">Connaissez plus sur votre maladie</span>
          </button>
          <button type="button" class="btn-visite-medicale" onclick="ouvrirBilanConsultation()">
            <span>📋</span>
            <span id="btn-bilan-txt">Bilan avant consultation médicale</span>
          </button>
          <button type="button" class="btn-secourisme" onclick="ouvrirSecourisme()">
            <span>🚑</span>
            <span id="btn-secourisme-txt">Secourisme &amp; douleur forte</span>
          </button>
        </div>
      </div>

      <div class="carte-medicale">
        <h2 id="titre-vos-meds">Vos médicaments et horaires</h2>
        <p id="sous-titre-vos-meds" class="sous-titre">
          Ajoutez vos médicaments, l'heure prévue et le repère de repas. Ils sont triés par heure et regroupés par moment de la journée.
        </p>
        <div id="err-med" class="erreur-msg"></div>

        <form id="form-medicament">
          <div class="ligne-form-med">
            <div>
              <label for="nom-med" id="lbl-nom-med">Nom du médicament</label>
              <input type="text" id="nom-med" placeholder="Ex. Paracétamol" required>
            </div>
            <div>
              <label for="heure-med" id="lbl-heure-med">Heure prévue</label>
              <input type="time" id="heure-med" required>
            </div>
            <div>
              <label for="repas-med" id="lbl-repas-med">Repère repas</label>
              <select id="repas-med">
                <option value="Sans consigne particulière" id="opt-repas-aucun">Sans consigne particulière</option>
                <option value="À jeun" id="opt-repas-jeun">À jeun</option>
                <option value="Pendant le repas" id="opt-repas-pendant">Pendant le repas</option>
                <option value="Après le repas" id="opt-repas-apres">Après le repas</option>
              </select>
            </div>
            <div>
              <label for="freq-med" id="lbl-freq-med">Fréquence</label>
              <select id="freq-med">
                <option value="Tous les jours" id="opt-freq-tous">Tous les jours</option>
                <option value="Matin et soir" id="opt-freq-matin-soir">Matin et soir</option>
                <option value="Selon besoin" id="opt-freq-besoin">Selon besoin</option>
              </select>
            </div>
          </div>
          <button type="submit" id="btn-ajouter-med" class="btn-action-inline">Ajouter le médicament</button>
        </form>

        <div id="encadre-nb-meds" class="encadre-nb"></div>
        <div id="groupes-moments"></div>
      </div>
    </section>

  </div>

  <!-- MODALE DE RAPPEL AVEC QUESTION OUI / EN AVANCE OU EN RETARD / NON -->
  <div id="voile-rappel" class="voile-modal">
    <div class="boite-modal centre">
      <h3 id="titre-rappel">Rappel de prise</h3>
      <p id="texte-rappel"></p>

      <div id="zone-question-rappel">
        <p id="question-prise-txt" style="font-weight:700;color:#0c3b5e;">
          Avez-vous pris votre médicament ?
        </p>
        <div class="boutons-reponse">
          <button type="button" id="btn-rep-oui" class="btn-oui" onclick="repondrePris(true)">Oui</button>
          <button type="button" id="btn-rep-ecart" class="btn-ecart" onclick="basculerPanneauEcart()">En avance / en retard</button>
          <button type="button" id="btn-rep-non" class="btn-non" onclick="repondrePris(false)">Non</button>
        </div>

        <div id="panneau-ecart" class="panneau-ecart">
          <label for="type-ecart" id="lbl-ecart-detail">Précisez le décalage de prise :</label>
          <div class="ligne-ecart-champs">
            <select id="type-ecart">
              <option value="en avance" id="opt-ecart-avance">En avance</option>
              <option value="en retard" id="opt-ecart-retard">En retard</option>
            </select>
            <input type="number" id="minutes-ecart" min="1" max="360" placeholder="Minutes (ex. 15)">
            <button type="button" id="btn-valider-ecart" class="btn-action-inline" onclick="validerEcartPrise()">Valider</button>
          </div>
        </div>
      </div>

      <div id="zone-reponse-rappel" style="display:none;">
        <p id="message-reponse-rappel"></p>
        <p id="nb-dans-rappel" class="encadre-nb" style="margin-top:10px;text-align:left;"></p>
        <div class="boutons-reponse">
          <button type="button" id="btn-fermer-rappel" class="btn-action-inline" onclick="fermerRappel()">Fermer</button>
        </div>
      </div>
    </div>
  </div>

  <!-- MODALE : CONNAISSEZ PLUS SUR VOTRE MALADIE -->
  <div id="voile-maladie" class="voile-modal">
    <div class="boite-modal">
      <h3 id="titre-fiche-maladie">Informations sur votre maladie</h3>
      <p id="intro-fiche-maladie"></p>
      <div id="contenu-fiche-maladie"></div>
      <div class="boutons-reponse">
        <button type="button" id="btn-fermer-maladie" class="btn-action-inline" onclick="fermerFicheMaladie()">Fermer</button>
      </div>
    </div>
  </div>

  <!-- MODALE : BILAN AVANT CONSULTATION MÉDICALE -->
  <div id="voile-bilan" class="voile-modal">
    <div class="boite-modal">
      <h3 id="titre-bilan-modal">Bilan avant consultation médicale</h3>
      <p id="sous-titre-bilan-modal" class="sous-titre" style="margin-bottom:12px;">
        Récapitulatif clair à présenter à votre médecin ou pharmacien lors de votre visite.
      </p>
      <div id="contenu-bilan-consultation" class="bloc-info-maladie"></div>
      <div class="boutons-reponse">
        <button type="button" id="btn-imprimer-bilan" class="btn-retour" onclick="window.print()">Imprimer / Enregistrer PDF</button>
        <button type="button" id="btn-fermer-bilan" class="btn-action-inline" onclick="fermerBilanConsultation()">Fermer</button>
      </div>
    </div>
  </div>

  <!-- MODALE : SECOURISME & DOULEUR INSUPPORTABLE -->
  <div id="voile-secourisme" class="voile-modal">
    <div class="boite-modal">
      <h3 id="titre-secourisme-modal">Secourisme &amp; douleur insupportable</h3>
      <p id="intro-secourisme-modal"></p>
      <div id="contenu-secourisme-modal"></div>
      <div class="boutons-reponse">
        <button type="button" id="btn-fermer-secourisme" class="btn-action-inline" onclick="fermerSecourisme()">Fermer</button>
      </div>
    </div>
  </div>

  <script>
    let utilisateurActif = null;
    let medicamentsListe = [];
    let derniereAlerteCle = "";
    let rappelEnCours = null;
    let minuteursReport = {};
    let notesEcartParMed = {};
    let niveauTaille = 0;
    let langueActuelle = "fr";

    const TRADUCTIONS = {
      fr: {
        dir: "ltr",
        sousMarque: "Soins & Rappels Médicaux",
        texteZoom: "Texte :",
        agentNom: "Sérénité AI • Assistant Santé Intelligent",
        labelLangue: "Langue souhaitée :",
        labelAmbiance: "Ambiance :",
        tonDoux: "Calme & Doux",
        tonEssentiel: "Clair & Essentiel",
        tonNuit: "Sérénité du soir",
        heroTitreHtml: "Votre santé, <span>notre priorité</span> au quotidien.",
        phraseDouce: "Nous sommes là pour vous aider avec douceur et régularité : chaque prise à l'heure soutient votre bien-être.",
        phraseEssentielle: "Nous sommes là pour vous aider : chaque prise à l'heure soutient votre santé en toute clarté.",
        phraseNuit: "Nous sommes là pour vous aider jusqu'au soir : terminez la journée l'esprit léger et apaisé.",
        accompDouxHtml: "<strong>Sérénité AI</strong> réunit un suivi clair des horaires de médicaments, des repères de repas, une fiche sur votre maladie et un bilan prêt pour votre médecin, dans un cadre apaisant et fiable.",
        accompEssentielHtml: "<strong>Sérénité AI</strong> organise vos horaires simplement afin que rien n'échappe à votre suivi quotidien.",
        accompNuitHtml: "<strong>Sérénité AI</strong> veille sur vos rappels du matin comme du soir dans un cadre calme et reposant.",
        commencer: "Commencer",
        notePaix: "Espace médical professionnel • Sans son • Accompagnement clair",
        carte1Titre: "Fiche Maladie",
        carte1Desc: "Repères clairs sur les symptômes, le traitement et les conseils liés à votre suivi.",
        carte2Titre: "Horaires & Repas",
        carte2Desc: "Médicaments triés par heure, groupés par moment de la journée avec mention repas.",
        carte3Titre: "Bilan Consultation",
        carte3Desc: "Un récapitulatif propre des prises et décalages à présenter à votre médecin.",
        titreEcranCompte: "Sérénité AI • Espace Patient",
        retourPres: "Retour à la présentation",
        titreCreerCompte: "Créer un compte",
        sousTitreCreer: "Entrez vos données pour préparer votre suivi. Une fois le compte créé, vous passerez directement aux médicaments.",
        lblNom: "Nom",
        phNom: "Votre nom",
        lblAge: "Âge",
        phAge: "Votre âge",
        lblSexe: "Sexe",
        femme: "Femme",
        homme: "Homme",
        lblMaladie: "Maladie ou suivi principal",
        phMaladie: "Ex. Diabète, Hypertension, Asthme...",
        lblMdp: "Mot de passe",
        phMdp: "Choisissez un mot de passe",
        lblMdp2: "Confirmer le mot de passe",
        phMdp2: "Saisissez le mot de passe une 2e fois",
        btnCreerCompte: "Créer mon compte et continuer",
        titreDejaCompte: "Déjà un compte ?",
        sousTitreDeja: "Si vous avez déjà un compte, entrez simplement votre nom et votre mot de passe pour accéder à vos médicaments.",
        phLoginMdp: "Votre mot de passe",
        btnConnexion: "Se connecter",
        titreEcranMeds: "Sérénité AI • Planning des Médicaments",
        btnPres: "Présentation",
        btnChangerCompte: "Changer de compte",
        btnFicheMaladie: "Connaissez plus sur votre maladie",
        btnBilan: "Bilan avant consultation médicale",
        btnSecourisme: "Secourisme & douleur forte",
        titreVosMeds: "Vos médicaments et horaires",
        sousTitreVosMeds: "Ajoutez vos médicaments, l'heure prévue et le repère de repas. Ils sont triés par heure et regroupés par moment de la journée.",
        lblNomMed: "Nom du médicament",
        phNomMed: "Ex. Paracétamol",
        lblHeureMed: "Heure prévue",
        lblRepasMed: "Repère repas",
        repasAucun: "Sans consigne particulière",
        repasJeun: "À jeun",
        repasPendant: "Pendant le repas",
        repasApres: "Après le repas",
        lblFreqMed: "Fréquence",
        freqTous: "Tous les jours",
        freqMatinSoir: "Matin et soir",
        freqBesoin: "Selon besoin",
        btnAjouterMed: "Ajouter le médicament",
        nbEffetsIndesirables: "NB : dans le cas d'un effet indésirable de ce médicament, il faut contacter votre pharmacien ou votre médecin immédiatement.",
        momentMatin: "🌅 Matin (05:00 – 11:59)",
        momentMidi: "☀️ Midi & Après-midi (12:00 – 16:59)",
        momentSoir: "🌆 Soir (17:00 – 21:59)",
        momentNuit: "🌙 Nuit (22:00 – 04:59)",
        btnRappel: "Rappel",
        btnSuppr: "Supprimer",
        aucunMed: "Aucun médicament enregistré pour le moment.",
        questionPrise: "Avez-vous pris votre médicament ?",
        btnOui: "Oui",
        btnEcart: "En avance / en retard",
        btnNon: "Non",
        lblEcartDetail: "Précisez le décalage de prise :",
        optAvance: "En avance",
        optRetard: "En retard",
        phMinutes: "Minutes (ex. 15)",
        btnValider: "Valider",
        btnFermer: "Fermer",
        titreBilanModal: "Bilan avant consultation médicale",
        sousTitreBilanModal: "Récapitulatif clair à présenter à votre médecin ou pharmacien lors de votre visite.",
        btnImprimer: "Imprimer / Enregistrer PDF",
        titreSecourismeModal: "Secourisme & douleur insupportable"
      },
      ar: {
        dir: "rtl",
        sousMarque: "رعاية وتذكير طبي",
        texteZoom: "الخط:",
        agentNom: "Sérénité AI • مساعد صحي ذكي",
        labelLangue: "اللغة المطلوبة:",
        labelAmbiance: "الأجواء:",
        tonDoux: "هادئ ولطيف",
        tonEssentiel: "واضح وأساسي",
        tonNuit: "سكينة المساء",
        heroTitreHtml: "صحتكم <span>أولويتنا</span> كل يوم.",
        phraseDouce: "نحن هنا لمساعدتكم بلطف وانتظام: كل جرعة في وقتها تدعم راحتكم وصحتكم.",
        phraseEssentielle: "نحن هنا لمساعدتكم: كل جرعة في وقتها تدعم صحتكم بوضوح واطمئنان.",
        phraseNuit: "نحن هنا لمساعدتكم حتى المساء: اختتموا يومكم براحة بال وهدوء.",
        accompDouxHtml: "يجمع <strong>Sérénité AI</strong> بين تنظيم مواعيد الأدوية، وتنبيهات الوجبات، وملف المرض، وملخص الزيارة الطبية في بيئة طبية مريحة.",
        accompEssentielHtml: "ينظم <strong>Sérénité AI</strong> مواعيدكم ببساطة حتى لا يفوتكم أي موعد علاجي.",
        accompNuitHtml: "يسهر <strong>Sérénité AI</strong> على تذكيركم صباحاً ومساءً في أجواء هادئة ومريحة.",
        commencer: "ابدأ الآن",
        notePaix: "فضاء طبي هادئ • بدون صوت • مرافقة واضحة",
        carte1Titre: "معلومات المرض",
        carte1Desc: "إرشادات واضحة حول الأعراض والعلاج والنصائح المرتبطة بحالتكم.",
        carte2Titre: "المواعيد والوجبات",
        carte2Desc: "أدوية مرتبة حسب الساعة ومقسمة حسب فترات اليوم مع توضيح علاقتها بالوجبات.",
        carte3Titre: "ملخص الاستشارة",
        carte3Desc: "ملخص منظم للجرعات وأي تقديم أو تأخير لعرضه على الطبيب.",
        titreEcranCompte: "Sérénité AI • مساحة المريض",
        retourPres: "العودة إلى المقدمة",
        titreCreerCompte: "إنشاء حساب",
        sousTitreCreer: "أدخل بياناتكم لبدء المتابعة. بعد إنشاء الحساب ستنتقلون مباشرة إلى صفحة الأدوية.",
        lblNom: "الاسم",
        phNom: "أدخل اسمكم",
        lblAge: "العمر",
        phAge: "أدخل العمر",
        lblSexe: "الجنس",
        femme: "أنثى",
        homme: "ذكر",
        lblMaladie: "المرض أو المتابعة الرئيسية",
        phMaladie: "مثال: السكري، الضغط، الربو...",
        lblMdp: "كلمة المرور",
        phMdp: "اختر كلمة مرور",
        lblMdp2: "تأكيد كلمة المرور",
        phMdp2: "أعد إدخال كلمة المرور للمرة الثانية",
        btnCreerCompte: "إنشاء الحساب والمتابعة",
        titreDejaCompte: "لديكم حساب بالفعل؟",
        sousTitreDeja: "إذا كان لديكم حساب سابق، يكفي إدخال الاسم وكلمة المرور للوصول إلى أدويتكم.",
        phLoginMdp: "كلمة المرور",
        btnConnexion: "تسجيل الدخول",
        titreEcranMeds: "Sérénité AI • جدول الأدوية",
        btnPres: "المقدمة",
        btnChangerCompte: "تبديل الحساب",
        btnFicheMaladie: "تعرف أكثر على مرضك",
        btnBilan: "ملخص قبل الاستشارة الطبية",
        btnSecourisme: "الإسعاف والألم الشديد",
        titreVosMeds: "أدويتكم ومواعيدها",
        sousTitreVosMeds: "أضيفوا الدواء والوقت المحدد والوجبة. يتم ترتيبها حسب الساعة وتقسيمها حسب وقت اليوم.",
        lblNomMed: "اسم الدواء",
        phNomMed: "مثال: باراسيتامول",
        lblHeureMed: "الوقت المحدد",
        lblRepasMed: "علاقة الوجبة",
        repasAucun: "بدون تعليمات خاصة",
        repasJeun: "على الريق",
        repasPendant: "أثناء الأكل",
        repasApres: "بعد الأكل",
        lblFreqMed: "التكرار",
        freqTous: "كل يوم",
        freqMatinSoir: "صباحاً ومساءً",
        freqBesoin: "عند اللزوم",
        btnAjouterMed: "إضافة الدواء",
        nbEffetsIndesirables: "تنبيه (NB): في حال ظهور أي عرض جانبي لهذا الدواء، يجب التواصل مع الصيدلي أو الطبيب فوراً.",
        momentMatin: "🌅 الصباح (05:00 – 11:59)",
        momentMidi: "☀️ الظهيرة وبعد الظهر (12:00 – 16:59)",
        momentSoir: "🌆 المساء (17:00 – 21:59)",
        momentNuit: "🌙 الليل (22:00 – 04:59)",
        btnRappel: "تذكير",
        btnSuppr: "حذف",
        aucunMed: "لا توجد أدوية مسجلة حالياً.",
        questionPrise: "هل تناولتم دواءكم؟",
        btnOui: "نعم",
        btnEcart: "مبكراً / متأخراً",
        btnNon: "لا",
        lblEcartDetail: "حدد فرق التوقيت:",
        optAvance: "مبكراً",
        optRetard: "متأخراً",
        phMinutes: "دقائق (مثال: 15)",
        btnValider: "تأكيد",
        btnFermer: "إغلاق",
        titreBilanModal: "ملخص قبل الاستشارة الطبية",
        sousTitreBilanModal: "ملخص واضح لعرضه على الطبيب أو الصيدلي أثناء الموعد.",
        btnImprimer: "طباعة / حفظ PDF",
        titreSecourismeModal: "الإسعاف والألم الشديد"
      },
      en: {
        dir: "ltr",
        sousMarque: "Clinical Care & Medication Reminders",
        texteZoom: "Text:",
        agentNom: "Sérénité AI • Smart Health Assistant",
        labelLangue: "Preferred language:",
        labelAmbiance: "Mood:",
        tonDoux: "Calm & Gentle",
        tonEssentiel: "Clear & Essential",
        tonNuit: "Evening Serenity",
        heroTitreHtml: "Your health, <span>our priority</span> every day.",
        phraseDouce: "We are here to help you with care and consistency: every on-time dose supports your well-being.",
        phraseEssentielle: "We are here to help you: every dose on time supports your health clearly and reliably.",
        phraseNuit: "We are here to help you through the evening: end your day with a calm, peaceful mind.",
        accompDouxHtml: "<strong>Sérénité AI</strong> brings together clear medication schedules, meal cues, a condition guide, and a doctor visit summary in a calm clinical space.",
        accompEssentielHtml: "<strong>Sérénité AI</strong> organizes your schedule simply so nothing is missed.",
        accompNuitHtml: "<strong>Sérénité AI</strong> supports your morning and evening reminders in a peaceful setting.",
        commencer: "Get Started",
        notePaix: "Calm clinical workspace • No sound • Clear guidance",
        carte1Titre: "Condition Guide",
        carte1Desc: "Clear notes on symptoms, treatment, and daily advice for your condition.",
        carte2Titre: "Times & Meals",
        carte2Desc: "Medications sorted by time, grouped by time of day with meal guidance.",
        carte3Titre: "Visit Summary",
        carte3Desc: "A clean summary of doses and timing shifts to share with your doctor.",
        titreEcranCompte: "Sérénité AI • Patient Space",
        retourPres: "Back to presentation",
        titreCreerCompte: "Create an account",
        sousTitreCreer: "Enter your details to set up your care plan. Once created, you will go straight to medications.",
        lblNom: "Name",
        phNom: "Your name",
        lblAge: "Age",
        phAge: "Your age",
        lblSexe: "Sex",
        femme: "Female",
        homme: "Male",
        lblMaladie: "Condition or main follow-up",
        phMaladie: "e.g. Diabetes, Hypertension, Asthma...",
        lblMdp: "Password",
        phMdp: "Choose a password",
        lblMdp2: "Confirm password",
        phMdp2: "Enter your password a second time",
        btnCreerCompte: "Create account and continue",
        titreDejaCompte: "Already have an account?",
        sousTitreDeja: "If you already have an account, just enter your name and password to view your medications.",
        phLoginMdp: "Your password",
        btnConnexion: "Sign in",
        titreEcranMeds: "Sérénité AI • Medication Schedule",
        btnPres: "Presentation",
        btnChangerCompte: "Switch account",
        btnFicheMaladie: "Learn more about your condition",
        btnBilan: "Pre-visit medical summary",
        btnSecourisme: "First aid & severe pain",
        titreVosMeds: "Your medications and times",
        sousTitreVosMeds: "Add your medications, scheduled time, and meal cue. Sorted by time and grouped by time of day.",
        lblNomMed: "Medication name",
        phNomMed: "e.g. Paracetamol",
        lblHeureMed: "Scheduled time",
        lblRepasMed: "Meal cue",
        repasAucun: "No special meal instruction",
        repasJeun: "On an empty stomach",
        repasPendant: "With meal",
        repasApres: "After meal",
        lblFreqMed: "Frequency",
        freqTous: "Every day",
        freqMatinSoir: "Morning and evening",
        freqBesoin: "As needed",
        btnAjouterMed: "Add medication",
        nbEffetsIndesirables: "NB: if you experience any side effect from this medication, contact your pharmacist or doctor immediately.",
        momentMatin: "🌅 Morning (05:00 – 11:59)",
        momentMidi: "☀️ Midday & Afternoon (12:00 – 16:59)",
        momentSoir: "🌆 Evening (17:00 – 21:59)",
        momentNuit: "🌙 Night (22:00 – 04:59)",
        btnRappel: "Reminder",
        btnSuppr: "Delete",
        aucunMed: "No medications scheduled yet.",
        questionPrise: "Did you take your medication?",
        btnOui: "Yes",
        btnEcart: "Early / late",
        btnNon: "No",
        lblEcartDetail: "Specify timing difference:",
        optAvance: "Early",
        optRetard: "Late",
        phMinutes: "Minutes (e.g. 15)",
        btnValider: "Confirm",
        btnFermer: "Close",
        titreBilanModal: "Pre-visit medical summary",
        sousTitreBilanModal: "Clear summary to show your doctor or pharmacist during your visit.",
        btnImprimer: "Print / Save PDF",
        titreSecourismeModal: "First aid & severe pain"
      },
      zh: {
        dir: "ltr",
        sousMarque: "医疗关怀与用药提醒",
        texteZoom: "字体：",
        agentNom: "Sérénité AI • 智能健康助手",
        labelLangue: "首选语言：",
        labelAmbiance: "氛围：",
        tonDoux: "平静柔和",
        tonEssentiel: "清晰简洁",
        tonNuit: "晚间宁静",
        heroTitreHtml: "您的健康，<span>我们每天的优先事项</span>。",
        phraseDouce: "我们在这里温和而规律地为您提供帮助：每一次按时服药都在守护您的健康。",
        phraseEssentielle: "我们在这里为您提供帮助：每一次按时服药都能清晰稳妥地支持您的健康。",
        phraseNuit: "我们陪伴您直到夜晚：让您在平静安心中结束一天。",
        accompDouxHtml: "<strong>Sérénité AI</strong> 将用药时间安排、用餐提示、疾病指南和就诊总结整合在平静专业的医疗空间中。",
        accompEssentielHtml: "<strong>Sérénité AI</strong> 简明地安排您的时间，让日常护理井然有序。",
        accompNuitHtml: "<strong>Sérénité AI</strong> 在安静舒适的氛围中守护您的早晚提醒。",
        commencer: "开始使用",
        notePaix: "宁静医疗空间 • 无提示音 • 清晰陪伴",
        carte1Titre: "疾病指南",
        carte1Desc: "清晰了解与您病情相关的症状、治疗方式与日常建议。",
        carte2Titre: "时间与用餐",
        carte2Desc: "按时间排序，按时段分组，并标注用餐提示。",
        carte3Titre: "就诊总结",
        carte3Desc: "整理服药与时间偏差记录，方便向医生展示。",
        titreEcranCompte: "Sérénité AI • 患者专区",
        retourPres: "返回介绍页",
        titreCreerCompte: "创建账户",
        sousTitreCreer: "填写您的信息以建立随访档案，创建后将直接进入用药页面。",
        lblNom: "姓名",
        phNom: "您的姓名",
        lblAge: "年龄",
        phAge: "您的年龄",
        lblSexe: "性别",
        femme: "女",
        homme: "男",
        lblMaladie: "疾病或主要随访项目",
        phMaladie: "例如：糖尿病、高血压、哮喘...",
        lblMdp: "密码",
        phMdp: "设置密码",
        lblMdp2: "确认密码",
        phMdp2: "请再次输入密码",
        btnCreerCompte: "创建账户并继续",
        titreDejaCompte: "已有账户？",
        sousTitreDeja: "如果您已有账户，只需输入姓名和密码即可查看您的药物。",
        phLoginMdp: "您的密码",
        btnConnexion: "登录",
        titreEcranMeds: "Sérénité AI • 用药计划",
        btnPres: "介绍页",
        btnChangerCompte: "切换账户",
        btnFicheMaladie: "了解更多关于您的疾病",
        btnBilan: "就诊前健康总结",
        btnSecourisme: "急救与剧烈疼痛",
        titreVosMeds: "您的药物与时间",
        sousTitreVosMeds: "添加药物、预计时间和用餐提示，系统会按时间排序并按时段分组。",
        lblNomMed: "药物名称",
        phNomMed: "例如：对乙酰氨基酚",
        lblHeureMed: "预计时间",
        lblRepasMed: "用餐提示",
        repasAucun: "无特殊用餐要求",
        repasJeun: "空腹",
        repasPendant: "随餐",
        repasApres: "饭后",
        lblFreqMed: "频率",
        freqTous: "每天",
        freqMatinSoir: "早晚",
        freqBesoin: "按需",
        btnAjouterMed: "添加药物",
        nbEffetsIndesirables: "注意（NB）：如出现本药物的任何不良反应，请立即联系您的药师或医生。",
        momentMatin: "🌅 早晨 (05:00 – 11:59)",
        momentMidi: "☀️ 中午与下午 (12:00 – 16:59)",
        momentSoir: "🌆 傍晚 (17:00 – 21:59)",
        momentNuit: "🌙 夜间 (22:00 – 04:59)",
        btnRappel: "提醒",
        btnSuppr: "删除",
        aucunMed: "暂无已记录的药物。",
        questionPrise: "您是否已服用药物？",
        btnOui: "是",
        btnEcart: "提前 / 推迟",
        btnNon: "否",
        lblEcartDetail: "请说明时间偏差：",
        optAvance: "提前",
        optRetard: "推迟",
        phMinutes: "分钟（例如 15）",
        btnValider: "确认",
        btnFermer: "关闭",
        titreBilanModal: "就诊前健康总结",
        sousTitreBilanModal: "就诊时可向医生或药师出示的清晰摘要。",
        btnImprimer: "打印 / 保存 PDF",
        titreSecourismeModal: "急救与剧烈疼痛"
      },
      ru: {
        dir: "ltr",
        sousMarque: "Медицинская забота и напоминания",
        texteZoom: "Текст:",
        agentNom: "Sérénité AI • Умный помощник здоровья",
        labelLangue: "Выбранный язык:",
        labelAmbiance: "Настрой:",
        tonDoux: "Спокойный и мягкий",
        tonEssentiel: "Ясный и лаконичный",
        tonNuit: "Вечернее спокойствие",
        heroTitreHtml: "Ваше здоровье — <span>наш приоритет</span> каждый день.",
        phraseDouce: "Мы рядом, чтобы помогать вам бережно и регулярно: каждый приём вовремя поддерживает ваше самочувствие.",
        phraseEssentielle: "Мы рядом, чтобы помогать вам: каждый приём лекарства вовремя поддерживает ваше здоровье.",
        phraseNuit: "Мы рядом до самого вечера: завершайте день спокойно и без лишней тревоги.",
        accompDouxHtml: "<strong>Sérénité AI</strong> объединяет расписание приёма лекарств, отметки о еде, памятку о заболевании и отчёт для врача в спокойной медицинской среде.",
        accompEssentielHtml: "<strong>Sérénité AI</strong> удобно упорядочивает расписание, чтобы ничего не забывалось.",
        accompNuitHtml: "<strong>Sérénité AI</strong> бережно напоминает об утренних и вечерних приёмах.",
        commencer: "Начать",
        notePaix: "Спокойный медицинский формат • Без звука • Чёткие подсказки",
        carte1Titre: "О заболевании",
        carte1Desc: "Понятные сведения о симптомах, лечении и повседневных рекомендациях.",
        carte2Titre: "Время и приём пищи",
        carte2Desc: "Лекарства отсортированы по времени и сгруппированы по частям дня с учётом еды.",
        carte3Titre: "Отчёт к приёму врача",
        carte3Desc: "Удобная сводка приёмов и отклонений по времени для визита к врачу.",
        titreEcranCompte: "Sérénité AI • Кабинет пациента",
        retourPres: "Назад к представлению",
        titreCreerCompte: "Создать аккаунт",
        sousTitreCreer: "Введите данные для ведения дневника. После создания аккаунта вы сразу перейдёте к лекарствам.",
        lblNom: "Имя",
        phNom: "Ваше имя",
        lblAge: "Возраст",
        phAge: "Ваш возраст",
        lblSexe: "Пол",
        femme: "Женский",
        homme: "Мужской",
        lblMaladie: "Заболевание или основное наблюдение",
        phMaladie: "Напр.: диабет, гипертония, астма...",
        lblMdp: "Пароль",
        phMdp: "Придумайте пароль",
        lblMdp2: "Подтвердите пароль",
        phMdp2: "Введите пароль второй раз",
        btnCreerCompte: "Создать аккаунт и продолжить",
        titreDejaCompte: "Уже есть аккаунт?",
        sousTitreDeja: "Если аккаунт уже создан, просто введите имя и пароль для доступа к списку лекарств.",
        phLoginMdp: "Ваш пароль",
        btnConnexion: "Войти",
        titreEcranMeds: "Sérénité AI • График лекарств",
        btnPres: "Представление",
        btnChangerCompte: "Сменить аккаунт",
        btnFicheMaladie: "Узнайте больше о вашем заболевании",
        btnBilan: "Отчёт перед визитом к врачу",
        btnSecourisme: "Первая помощь и сильная боль",
        titreVosMeds: "Ваши лекарства и время приёма",
        sousTitreVosMeds: "Добавляйте лекарства, время и связь с едой. Они сортируются по времени и делятся по частям дня.",
        lblNomMed: "Название лекарства",
        phNomMed: "Напр.: Парацетамол",
        lblHeureMed: "Время приёма",
        lblRepasMed: "Приём пищи",
        repasAucun: "Без особых указаний",
        repasJeun: "Натощак",
        repasPendant: "Во время еды",
        repasApres: "После еды",
        lblFreqMed: "Периодичность",
        freqTous: "Каждый день",
        freqMatinSoir: "Утром и вечером",
        freqBesoin: "По необходимости",
        btnAjouterMed: "Добавить лекарство",
        nbEffetsIndesirables: "NB: при возникновении побочного эффекта от этого препарата необходимо немедленно обратиться к фармацевту или врачу.",
        momentMatin: "🌅 Утро (05:00 – 11:59)",
        momentMidi: "☀️ День (12:00 – 16:59)",
        momentSoir: "🌆 Вечер (17:00 – 21:59)",
        momentNuit: "🌙 Ночь (22:00 – 04:59)",
        btnRappel: "Напомнить",
        btnSuppr: "Удалить",
        aucunMed: "Лекарства пока не добавлены.",
        questionPrise: "Вы приняли лекарство?",
        btnOui: "Да",
        btnEcart: "Раньше / позже",
        btnNon: "Нет",
        lblEcartDetail: "Укажите отклонение по времени:",
        optAvance: "Раньше",
        optRetard: "Позже",
        phMinutes: "Минуты (напр. 15)",
        btnValider: "Подтвердить",
        btnFermer: "Закрыть",
        titreBilanModal: "Отчёт перед визитом к врачу",
        sousTitreBilanModal: "Наглядная сводка, которую удобно показать врачу или фармацевту.",
        btnImprimer: "Печать / Сохранить PDF",
        titreSecourismeModal: "Первая помощь и сильная боль"
      },
      de: {
        dir: "ltr",
        sousMarque: "Klinische Pflege & Medikamentenerinnerung",
        texteZoom: "Text:",
        agentNom: "Sérénité AI • Intelligenter Gesundheitsassistent",
        labelLangue: "Gewünschte Sprache:",
        labelAmbiance: "Stimmung:",
        tonDoux: "Ruhig & Sanft",
        tonEssentiel: "Klar & Wesentlich",
        tonNuit: "Abendruhe",
        heroTitreHtml: "Ihre Gesundheit, <span>unsere Priorität</span> jeden Tag.",
        phraseDouce: "Wir sind für Sie da, um Sie sanft und regelmäßig zu unterstützen: Jede pünktliche Einnahme stärkt Ihr Wohlbefinden.",
        phraseEssentielle: "Wir sind für Sie da: Jede pünktliche Einnahme unterstützt Ihre Gesundheit klar und zuverlässig.",
        phraseNuit: "Wir begleiten Sie bis zum Abend: Beenden Sie den Tag ruhig und gelassen.",
        accompDouxHtml: "<strong>Sérénité AI</strong> vereint klare Einnahmezeiten, Mahlzeitenhinweise, Krankheitsinfos und einen Arztbericht in einer ruhigen medizinischen Umgebung.",
        accompEssentielHtml: "<strong>Sérénité AI</strong> ordnet Ihre Zeiten übersichtlich, damit nichts untergeht.",
        accompNuitHtml: "<strong>Sérénité AI</strong> begleitet Ihre Erinnerungen am Morgen und Abend in aller Ruhe.",
        commencer: "Starten",
        notePaix: "Ruhige medizinische Oberfläche • Ohne Ton • Klare Begleitung",
        carte1Titre: "Krankheitsinfo",
        carte1Desc: "Klare Hinweise zu Symptomen, Behandlung und Tipps rund um Ihre Erkrankung.",
        carte2Titre: "Zeiten & Mahlzeiten",
        carte2Desc: "Nach Uhrzeit sortiert, nach Tageszeit gegliedert und mit Mahlzeitenhinweis.",
        carte3Titre: "Arztbesuch-Bericht",
        carte3Desc: "Eine übersichtliche Zusammenfassung für Ihren Arzt oder Apotheker.",
        titreEcranCompte: "Sérénité AI • Patientenbereich",
        retourPres: "Zurück zur Vorstellung",
        titreCreerCompte: "Konto erstellen",
        sousTitreCreer: "Geben Sie Ihre Daten ein. Nach dem Erstellen des Kontos gelangen Sie direkt zu den Medikamenten.",
        lblNom: "Name",
        phNom: "Ihr Name",
        lblAge: "Alter",
        phAge: "Ihr Alter",
        lblSexe: "Geschlecht",
        femme: "Weiblich",
        homme: "Männlich",
        lblMaladie: "Erkrankung oder Hauptbehandlung",
        phMaladie: "z. B. Diabetes, Bluthochdruck, Asthma...",
        lblMdp: "Passwort",
        phMdp: "Passwort wählen",
        lblMdp2: "Passwort bestätigen",
        phMdp2: "Passwort ein zweites Mal eingeben",
        btnCreerCompte: "Konto erstellen und weiter",
        titreDejaCompte: "Schon ein Konto?",
        sousTitreDeja: "Wenn Sie bereits ein Konto haben, geben Sie einfach Ihren Namen und Ihr Passwort ein.",
        phLoginMdp: "Ihr Passwort",
        btnConnexion: "Anmelden",
        titreEcranMeds: "Sérénité AI • Medikamentenplan",
        btnPres: "Vorstellung",
        btnChangerCompte: "Konto wechseln",
        btnFicheMaladie: "Mehr über Ihre Krankheit erfahren",
        btnBilan: "Bericht vor dem Arztbesuch",
        btnSecourisme: "Erste Hilfe & starke Schmerzen",
        titreVosMeds: "Ihre Medikamente und Zeiten",
        sousTitreVosMeds: "Fügen Sie Medikament, Uhrzeit und Mahlzeitenhinweis hinzu. Sortiert nach Uhrzeit und Tageszeit.",
        lblNomMed: "Name des Medikaments",
        phNomMed: "z. B. Paracetamol",
        lblHeureMed: "Geplante Uhrzeit",
        lblRepasMed: "Mahlzeitenhinweis",
        repasAucun: "Keine besondere Vorgabe",
        repasJeun: "Nüchtern",
        repasPendant: "Zu den Mahlzeiten",
        repasApres: "Nach den Mahlzeiten",
        lblFreqMed: "Häufigkeit",
        freqTous: "Täglich",
        freqMatinSoir: "Morgens und abends",
        freqBesoin: "Bei Bedarf",
        btnAjouterMed: "Medikament hinzufügen",
        nbEffetsIndesirables: "NB: Bei einer Nebenwirkung dieses Medikaments müssen Sie sofort Ihren Apotheker oder Arzt kontaktieren.",
        momentMatin: "🌅 Morgen (05:00 – 11:59)",
        momentMidi: "☀️ Mittag & Nachmittag (12:00 – 16:59)",
        momentSoir: "🌆 Abend (17:00 – 21:59)",
        momentNuit: "🌙 Nacht (22:00 – 04:59)",
        btnRappel: "Erinnerung",
        btnSuppr: "Löschen",
        aucunMed: "Noch keine Medikamente eingetragen.",
        questionPrise: "Haben Sie Ihr Medikament eingenommen?",
        btnOui: "Ja",
        btnEcart: "Früher / später",
        btnNon: "Nein",
        lblEcartDetail: "Zeitabweichung angeben:",
        optAvance: "Früher",
        optRetard: "Später",
        phMinutes: "Minuten (z. B. 15)",
        btnValider: "Bestätigen",
        btnFermer: "Schließen",
        titreBilanModal: "Bericht vor dem Arztbesuch",
        sousTitreBilanModal: "Klare Übersicht für Ihren Arzt oder Apotheker beim Termin.",
        btnImprimer: "Drucken / PDF speichern",
        titreSecourismeModal: "Erste Hilfe & starke Schmerzen"
      },
      es: {
        dir: "ltr",
        sousMarque: "Atención Clínica y Recordatorios",
        texteZoom: "Texto:",
        agentNom: "Sérénité AI • Asistente de Salud Inteligente",
        labelLangue: "Idioma deseado:",
        labelAmbiance: "Ambiente:",
        tonDoux: "Calma y Suavidad",
        tonEssentiel: "Claro y Esencial",
        tonNuit: "Serenidad Nocturna",
        heroTitreHtml: "Su salud, <span>nuestra prioridad</span> cada día.",
        phraseDouce: "Estamos aquí para ayudarle con dulzura y constancia: cada toma a su hora apoya su bienestar.",
        phraseEssentielle: "Estamos aquí para ayudarle: cada toma a tiempo apoya su salud con claridad.",
        phraseNuit: "Estamos aquí hasta la noche: termine el día con calma y tranquilidad.",
        accompDouxHtml: "<strong>Sérénité AI</strong> reúne horarios de medicación, pautas con comidas, guía de su enfermedad y un resumen médico en un entorno tranquilo.",
        accompEssentielHtml: "<strong>Sérénité AI</strong> organiza sus horarios de forma sencilla para no olvidar ninguna toma.",
        accompNuitHtml: "<strong>Sérénité AI</strong> acompaña sus recordatorios de mañana y noche en paz.",
        commencer: "Comenzar",
        notePaix: "Entorno médico sereno • Sin sonido • Acompañamiento claro",
        carte1Titre: "Guía de Enfermedad",
        carte1Desc: "Puntos claros sobre síntomas, tratamiento y consejos para su seguimiento.",
        carte2Titre: "Horas y Comidas",
        carte2Desc: "Medicamentos ordenados por hora, agrupados por momento del día y con pauta de comida.",
        carte3Titre: "Resumen para Consulta",
        carte3Desc: "Un resumen claro de tomas y desfases para mostrar a su médico.",
        titreEcranCompte: "Sérénité AI • Espacio del Paciente",
        retourPres: "Volver a la presentación",
        titreCreerCompte: "Crear una cuenta",
        sousTitreCreer: "Introduzca sus datos para preparar su seguimiento. Al crear la cuenta pasará directo a medicamentos.",
        lblNom: "Nombre",
        phNom: "Su nombre",
        lblAge: "Edad",
        phAge: "Su edad",
        lblSexe: "Sexo",
        femme: "Mujer",
        homme: "Hombre",
        lblMaladie: "Enfermedad o seguimiento principal",
        phMaladie: "Ej. Diabetes, Hipertensión, Asma...",
        lblMdp: "Contraseña",
        phMdp: "Elija una contraseña",
        lblMdp2: "Confirmar contraseña",
        phMdp2: "Escriba la contraseña por segunda vez",
        btnCreerCompte: "Crear cuenta y continuar",
        titreDejaCompte: "¿Ya tiene una cuenta?",
        sousTitreDeja: "Si ya tiene una cuenta, escriba solo su nombre y contraseña para ver sus medicamentos.",
        phLoginMdp: "Su contraseña",
        btnConnexion: "Iniciar sesión",
        titreEcranMeds: "Sérénité AI • Plan de Medicamentos",
        btnPres: "Presentación",
        btnChangerCompte: "Cambiar de cuenta",
        btnFicheMaladie: "Conozca más sobre su enfermedad",
        btnBilan: "Resumen antes de consulta médica",
        btnSecourisme: "Primeros auxilios y dolor fuerte",
        titreVosMeds: "Sus medicamentos y horarios",
        sousTitreVosMeds: "Añada el medicamento, la hora prevista y la pauta con comidas. Ordenados por hora y momento del día.",
        lblNomMed: "Nombre del medicamento",
        phNomMed: "Ej. Paracetamol",
        lblHeureMed: "Hora prevista",
        lblRepasMed: "Pauta con comidas",
        repasAucun: "Sin indicación especial",
        repasJeun: "En ayunas",
        repasPendant: "Durante la comida",
        repasApres: "Después de comer",
        lblFreqMed: "Frecuencia",
        freqTous: "Todos los días",
        freqMatinSoir: "Mañana y noche",
        freqBesoin: "Según necesidad",
        btnAjouterMed: "Añadir medicamento",
        nbEffetsIndesirables: "NB: en caso de un efecto adverso de este medicamento, debe contactar a su farmacéutico o médico de inmediato.",
        momentMatin: "🌅 Mañana (05:00 – 11:59)",
        momentMidi: "☀️ Mediodía y Tarde (12:00 – 16:59)",
        momentSoir: "🌆 Tarde-noche (17:00 – 21:59)",
        momentNuit: "🌙 Noche (22:00 – 04:59)",
        btnRappel: "Recordar",
        btnSuppr: "Eliminar",
        aucunMed: "No hay medicamentos registrados todavía.",
        questionPrise: "¿Tomó su medicamento?",
        btnOui: "Sí",
        btnEcart: "Adelantado / retrasado",
        btnNon: "No",
        lblEcartDetail: "Indique el desfase horario:",
        optAvance: "En avance",
        optRetard: "En retraso",
        phMinutes: "Minutos (ej. 15)",
        btnValider: "Validar",
        btnFermer: "Cerrar",
        titreBilanModal: "Resumen antes de consulta médica",
        sousTitreBilanModal: "Resumen claro para presentar a su médico o farmacéutico en su visita.",
        btnImprimer: "Imprimir / Guardar PDF",
        titreSecourismeModal: "Primeros auxilios y dolor fuerte"
      },
      it: {
        dir: "ltr",
        sousMarque: "Cura Clinica & Promemoria Farmaci",
        texteZoom: "Testo:",
        agentNom: "Sérénité AI • Assistente Salute Intelligente",
        labelLangue: "Lingua desiderata:",
        labelAmbiance: "Atmosfera:",
        tonDoux: "Calmo & Dolce",
        tonEssentiel: "Chiaro & Essenziale",
        tonNuit: "Serenità della sera",
        heroTitreHtml: "La sua salute, <span>la nostra priorità</span> ogni giorno.",
        phraseDouce: "Siamo qui per aiutarla con dolcezza e regolarità: ogni assunzione all'ora giusta sostiene il suo benessere.",
        phraseEssentielle: "Siamo qui per aiutarla: ogni assunzione puntuale sostiene la sua salute con chiarezza.",
        phraseNuit: "Siamo qui fino a sera: concluda la giornata con calma e serenità.",
        accompDouxHtml: "<strong>Sérénité AI</strong> riunisce orari dei farmaci, indicazioni sui pasti, scheda malattia e bilancio per la visita in un ambiente calmo e affidabile.",
        accompEssentielHtml: "<strong>Sérénité AI</strong> organizza gli orari con semplicità affinché nulla venga dimenticato.",
        accompNuitHtml: "<strong>Sérénité AI</strong> accompagna i promemoria del mattino e della sera con tranquillità.",
        commencer: "Inizia",
        notePaix: "Spazio medico calmo • Senza audio • Supporto chiaro",
        carte1Titre: "Scheda Malattia",
        carte1Desc: "Indicazioni chiare su sintomi, cura e consigli legati al suo percorso.",
        carte2Titre: "Orari & Pasti",
        carte2Desc: "Farmaci ordinati per ora, raggruppati per momento della giornata e pasto.",
        carte3Titre: "Bilancio Visita",
        carte3Desc: "Un riepilogo chiaro delle assunzioni e degli scostamenti da mostrare al medico.",
        titreEcranCompte: "Sérénité AI • Spazio Paziente",
        retourPres: "Torna alla presentazione",
        titreCreerCompte: "Crea un account",
        sousTitreCreer: "Inserisca i suoi dati per preparare il percorso. Una volta creato l'account passerà subito ai farmaci.",
        lblNom: "Nome",
        phNom: "Il suo nome",
        lblAge: "Età",
        phAge: "La sua età",
        lblSexe: "Sesso",
        femme: "Donna",
        homme: "Uomo",
        lblMaladie: "Malattia o controllo principale",
        phMaladie: "Es. Diabete, Ipertensione, Asma...",
        lblMdp: "Password",
        phMdp: "Scelga una password",
        lblMdp2: "Conferma password",
        phMdp2: "Inserisca la password una seconda volta",
        btnCreerCompte: "Crea account e continua",
        titreDejaCompte: "Ha già un account?",
        sousTitreDeja: "Se ha già un account, inserisca solo nome e password per accedere ai suoi farmaci.",
        phLoginMdp: "La sua password",
        btnConnexion: "Accedi",
        titreEcranMeds: "Sérénité AI • Piano Farmaci",
        btnPres: "Presentazione",
        btnChangerCompte: "Cambia account",
        btnFicheMaladie: "Scopra di più sulla sua malattia",
        btnBilan: "Bilancio prima della visita medica",
        btnSecourisme: "Primo soccorso & dolore forte",
        titreVosMeds: "I suoi farmaci e orari",
        sousTitreVosMeds: "Aggiunga farmaco, ora prevista e indicazione pasto. Ordinati per ora e momento della giornata.",
        lblNomMed: "Nome del farmaco",
        phNomMed: "Es. Paracetamolo",
        lblHeureMed: "Ora prevista",
        lblRepasMed: "Indicazione pasto",
        repasAucun: "Nessuna indicazione particolare",
        repasJeun: "A digiuno",
        repasPendant: "Durante il pasto",
        repasApres: "Dopo il pasto",
        lblFreqMed: "Frequenza",
        freqTous: "Tutti i giorni",
        freqMatinSoir: "Mattina e sera",
        freqBesoin: "Al bisogno",
        btnAjouterMed: "Aggiungi farmaco",
        nbEffetsIndesirables: "NB: in caso di un effetto indesiderato di questo farmaco, deve contattare immediatamente il farmacista o il medico.",
        momentMatin: "🌅 Mattina (05:00 – 11:59)",
        momentMidi: "☀️ Mezzogiorno & Pomeriggio (12:00 – 16:59)",
        momentSoir: "🌆 Sera (17:00 – 21:59)",
        momentNuit: "🌙 Notte (22:00 – 04:59)",
        btnRappel: "Promemoria",
        btnSuppr: "Elimina",
        aucunMed: "Nessun farmaco registrato al momento.",
        questionPrise: "Ha preso il farmaco?",
        btnOui: "Sì",
        btnEcart: "In anticipo / in ritardo",
        btnNon: "No",
        lblEcartDetail: "Specifichi lo scostamento:",
        optAvance: "In anticipo",
        optRetard: "In ritardo",
        phMinutes: "Minuti (es. 15)",
        btnValider: "Conferma",
        btnFermer: "Chiudi",
        titreBilanModal: "Bilancio prima della visita medica",
        sousTitreBilanModal: "Riepilogo chiaro da mostrare al medico o al farmacista durante la visita.",
        btnImprimer: "Stampa / Salva PDF",
        titreSecourismeModal: "Primo soccorso & dolore forte"
      }
    };

    function T() {
      return TRADUCTIONS[langueActuelle] || TRADUCTIONS.fr;
    }

    function changerLangue() {
      langueActuelle = document.getElementById("selecteur-langue").value || "fr";
      const t = T();
      document.documentElement.lang = langueActuelle;
      document.documentElement.dir = t.dir;

      document.getElementById("sous-marque-txt").textContent = t.sousMarque;
      document.getElementById("label-texte-zoom").textContent = t.texteZoom;
      document.getElementById("badge-agent-nom").textContent = t.agentNom;
      document.getElementById("label-langue").textContent = t.labelLangue;
      document.getElementById("label-ambiance").textContent = t.labelAmbiance;

      const selTon = document.getElementById("selecteur-ton");
      selTon.options[0].text = t.tonDoux;
      selTon.options[1].text = t.tonEssentiel;
      selTon.options[2].text = t.tonNuit;

      document.getElementById("hero-titre").innerHTML = t.heroTitreHtml;
      document.getElementById("btn-commencer-txt").textContent = t.commencer;
      document.getElementById("note-paix-txt").textContent = t.notePaix;

      document.getElementById("carte1-titre").textContent = t.carte1Titre;
      document.getElementById("carte1-desc").textContent = t.carte1Desc;
      document.getElementById("carte2-titre").textContent = t.carte2Titre;
      document.getElementById("carte2-desc").textContent = t.carte2Desc;
      document.getElementById("carte3-titre").textContent = t.carte3Titre;
      document.getElementById("carte3-desc").textContent = t.carte3Desc;

      document.getElementById("titre-ecran-compte").textContent = t.titreEcranCompte;
      document.getElementById("btn-retour-pres").textContent = t.retourPres;
      document.getElementById("titre-creer-compte").textContent = t.titreCreerCompte;
      document.getElementById("sous-titre-creer-compte").textContent = t.sousTitreCreer;
      document.getElementById("lbl-reg-nom").textContent = t.lblNom;
      document.getElementById("reg-nom").placeholder = t.phNom;
      document.getElementById("lbl-reg-age").textContent = t.lblAge;
      document.getElementById("reg-age").placeholder = t.phAge;
      document.getElementById("lbl-reg-sexe").textContent = t.lblSexe;
      document.getElementById("opt-femme").text = t.femme;
      document.getElementById("opt-homme").text = t.homme;
      document.getElementById("lbl-reg-maladie").textContent = t.lblMaladie;
      document.getElementById("reg-maladie").placeholder = t.phMaladie;
      document.getElementById("lbl-reg-mdp").textContent = t.lblMdp;
      document.getElementById("reg-mdp").placeholder = t.phMdp;
      document.getElementById("lbl-reg-mdp2").textContent = t.lblMdp2;
      document.getElementById("reg-mdp2").placeholder = t.phMdp2;
      document.getElementById("btn-creer-compte").textContent = t.btnCreerCompte;

      document.getElementById("titre-deja-compte").textContent = t.titreDejaCompte;
      document.getElementById("sous-titre-deja-compte").textContent = t.sousTitreDeja;
      document.getElementById("lbl-login-nom").textContent = t.lblNom;
      document.getElementById("login-nom").placeholder = t.phNom;
      document.getElementById("lbl-login-mdp").textContent = t.lblMdp;
      document.getElementById("login-mdp").placeholder = t.phLoginMdp;
      document.getElementById("btn-connexion").textContent = t.btnConnexion;

      document.getElementById("titre-ecran-meds").textContent = t.titreEcranMeds;
      document.getElementById("btn-nav-pres").textContent = t.btnPres;
      document.getElementById("btn-changer-compte").textContent = t.btnChangerCompte;
      document.getElementById("btn-fiche-maladie-txt").textContent = t.btnFicheMaladie;
      document.getElementById("btn-bilan-txt").textContent = t.btnBilan;
      document.getElementById("btn-secourisme-txt").textContent = t.btnSecourisme;

      document.getElementById("titre-vos-meds").textContent = t.titreVosMeds;
      document.getElementById("sous-titre-vos-meds").textContent = t.sousTitreVosMeds;
      document.getElementById("lbl-nom-med").textContent = t.lblNomMed;
      document.getElementById("nom-med").placeholder = t.phNomMed;
      document.getElementById("lbl-heure-med").textContent = t.lblHeureMed;
      document.getElementById("lbl-repas-med").textContent = t.lblRepasMed;
      document.getElementById("opt-repas-aucun").text = t.repasAucun;
      document.getElementById("opt-repas-jeun").text = t.repasJeun;
      document.getElementById("opt-repas-pendant").text = t.repasPendant;
      document.getElementById("opt-repas-apres").text = t.repasApres;
      document.getElementById("lbl-freq-med").textContent = t.lblFreqMed;
      document.getElementById("opt-freq-tous").text = t.freqTous;
      document.getElementById("opt-freq-matin-soir").text = t.freqMatinSoir;
      document.getElementById("opt-freq-besoin").text = t.freqBesoin;
      document.getElementById("btn-ajouter-med").textContent = t.btnAjouterMed;

      document.getElementById("encadre-nb-meds").textContent = t.nbEffetsIndesirables;
      document.getElementById("nb-dans-rappel").textContent = t.nbEffetsIndesirables;

      document.getElementById("question-prise-txt").textContent = t.questionPrise;
      document.getElementById("btn-rep-oui").textContent = t.btnOui;
      document.getElementById("btn-rep-ecart").textContent = t.btnEcart;
      document.getElementById("btn-rep-non").textContent = t.btnNon;
      document.getElementById("lbl-ecart-detail").textContent = t.lblEcartDetail;
      document.getElementById("opt-ecart-avance").text = t.optAvance;
      document.getElementById("opt-ecart-retard").text = t.optRetard;
      document.getElementById("minutes-ecart").placeholder = t.phMinutes;
      document.getElementById("btn-valider-ecart").textContent = t.btnValider;
      document.getElementById("btn-fermer-rappel").textContent = t.btnFermer;

      document.getElementById("btn-fermer-maladie").textContent = t.btnFermer;
      document.getElementById("titre-bilan-modal").textContent = t.titreBilanModal;
      document.getElementById("sous-titre-bilan-modal").textContent = t.sousTitreBilanModal;
      document.getElementById("btn-imprimer-bilan").textContent = t.btnImprimer;
      document.getElementById("btn-fermer-bilan").textContent = t.btnFermer;
      document.getElementById("titre-secourisme-modal").textContent = t.titreSecourismeModal;
      document.getElementById("btn-fermer-secourisme").textContent = t.btnFermer;

      changerTon();
      rendreMedicaments();
    }

    function ajusterTaille(delta) {
      if (delta === 0) {
        niveauTaille = 0;
      } else {
        niveauTaille = Math.max(-2, Math.min(4, niveauTaille + delta));
      }
      const px = 15 + niveauTaille * 1.5;
      document.documentElement.style.setProperty("--taille-base", px + "px");
    }

    function formaterCiviliteNom(user) {
      if (!user || !user.nom) return "";
      const sexe = (user.sexe || "").toLowerCase();
      const prefixe = sexe.startsWith("h") || sexe.startsWith("m") ? "Mr " : "Mme ";
      return prefixe + user.nom;
    }

    function determinerMomentJournee(heureStr) {
      if (!heureStr || !heureStr.includes(":")) return "Matin";
      const h = parseInt(heureStr.split(":")[0], 10);
      if (Number.isNaN(h)) return "Matin";
      if (h >= 5 && h < 12) return "Matin";
      if (h >= 12 && h < 17) return "Midi";
      if (h >= 17 && h < 22) return "Soir";
      return "Nuit";
    }

    function changerTon() {
      const ton = document.getElementById("selecteur-ton").value;
      const t = T();
      const phrase = document.getElementById("phrase-motivante");
      const accompagnement = document.getElementById("texte-accompagnement");
      if (ton === "essentiel") {
        phrase.textContent = t.phraseEssentielle;
        accompagnement.innerHTML = t.accompEssentielHtml;
      } else if (ton === "nuit") {
        phrase.textContent = t.phraseNuit;
        accompagnement.innerHTML = t.accompNuitHtml;
      } else {
        phrase.textContent = t.phraseDouce;
        accompagnement.innerHTML = t.accompDouxHtml;
      }
    }

    function allerEcran(nom) {
      ["presentation", "compte", "medicaments"].forEach(cle => {
        document.getElementById("ecran-" + cle).classList.toggle("actif", cle === nom);
      });
    }

    function afficherErreur(id, texte) {
      const el = document.getElementById(id);
      if (!texte) {
        el.textContent = "";
        el.classList.remove("visible");
      } else {
        el.textContent = texte;
        el.classList.add("visible");
      }
    }

    function rendreMedicaments() {
      const t = T();
      const identiteEl = document.getElementById("texte-identite-patient");
      const compteurEl = document.getElementById("compteur-meds");

      if (utilisateurActif) {
        const nomCivilite = formaterCiviliteNom(utilisateurActif);
        identiteEl.innerHTML =
          "<strong>" + nomCivilite + "</strong>" +
          (utilisateurActif.age ? " • " + utilisateurActif.age : "") +
          (utilisateurActif.maladie ? " • <em>" + utilisateurActif.maladie + "</em>" : "");
        compteurEl.innerHTML = "<strong>" + medicamentsListe.length + "</strong>";
      } else {
        identiteEl.innerHTML = "<strong>—</strong>";
        compteurEl.innerHTML = "<strong>0</strong>";
      }

      const conteneur = document.getElementById("groupes-moments");
      conteneur.innerHTML = "";
      if (!medicamentsListe.length) {
        conteneur.innerHTML = "<p class='sous-titre' style='margin-top:18px;'>" + t.aucunMed + "</p>";
        return;
      }

      const moments = [
        { cle: "Matin", titre: t.momentMatin },
        { cle: "Midi", titre: t.momentMidi },
        { cle: "Soir", titre: t.momentSoir },
        { cle: "Nuit", titre: t.momentNuit }
      ];

      moments.forEach(grp => {
        const items = medicamentsListe.filter(m => determinerMomentJournee(m.heure_prevue) === grp.cle);
        if (!items.length) return;

        const bloc = document.createElement("div");
        bloc.className = "groupe-moment";
        bloc.innerHTML =
          "<div class='titre-moment'><span>" + grp.titre + "</span><span>" + items.length + "</span></div>";

        items.forEach(m => {
          const repasLabel = m.repas && m.repas !== "Sans consigne particulière"
            ? "<span class='badge-repas'>" + m.repas + "</span>"
            : "";
          const ecartLabel = notesEcartParMed[m.id]
            ? "<span class='badge-ecart'>" + notesEcartParMed[m.id] + "</span>"
            : "";
          const div = document.createElement("div");
          div.className = "element-med";
          div.innerHTML =
            "<div>" +
              "<span class='badge-heure'>" + m.heure_prevue + "</span>" +
              "<strong>" + m.nom + "</strong>" +
              repasLabel +
              ecartLabel +
              " <span class='sous-titre'>(" + m.frequence + ")</span>" +
            "</div>" +
            "<div style='display:flex;gap:8px;'>" +
              "<button type='button' class='btn-rappel' onclick='testerRappel(" + m.id + ")'>" + t.btnRappel + "</button>" +
              "<button type='button' class='btn-suppr' onclick='supprimerMed(" + m.id + ")'>" + t.btnSuppr + "</button>" +
            "</div>";
          bloc.appendChild(div);
        });

        conteneur.appendChild(bloc);
      });
    }

    async function chargerSessionEtMeds(basculerSiConnecte = false) {
      const res = await fetch("/api/etat");
      const data = await res.json();
      utilisateurActif = data.utilisateur;
      medicamentsListe = data.medicaments || [];
      rendreMedicaments();
      if (basculerSiConnecte && utilisateurActif) {
        allerEcran("medicaments");
      }
    }

    document.getElementById("form-inscription").addEventListener("submit", async function(e) {
      e.preventDefault();
      afficherErreur("err-inscription", "");
      const nom = document.getElementById("reg-nom").value.trim();
      const age = document.getElementById("reg-age").value.trim();
      const sexe = document.getElementById("reg-sexe").value;
      const maladie = document.getElementById("reg-maladie").value.trim();
      const mdp = document.getElementById("reg-mdp").value;
      const mdp2 = document.getElementById("reg-mdp2").value;

      if (mdp !== mdp2) {
        afficherErreur("err-inscription", "Les deux mots de passe ne correspondent pas.");
        return;
      }

      const res = await fetch("/api/inscription", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ nom, age, sexe, maladie, mot_de_passe: mdp })
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        afficherErreur("err-inscription", data.erreur || "Impossible de créer le compte.");
        return;
      }

      document.getElementById("form-inscription").reset();
      await chargerSessionEtMeds(true);
    });

    document.getElementById("form-connexion").addEventListener("submit", async function(e) {
      e.preventDefault();
      afficherErreur("err-connexion", "");
      const nom = document.getElementById("login-nom").value.trim();
      const mdp = document.getElementById("login-mdp").value;

      const res = await fetch("/api/connexion", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ nom, mot_de_passe: mdp })
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        afficherErreur("err-connexion", data.erreur || "Nom ou mot de passe incorrect.");
        return;
      }

      document.getElementById("form-connexion").reset();
      await chargerSessionEtMeds(true);
    });

    document.getElementById("form-medicament").addEventListener("submit", async function(e) {
      e.preventDefault();
      afficherErreur("err-med", "");
      const nom = document.getElementById("nom-med").value.trim();
      const heure_prevue = document.getElementById("heure-med").value;
      const repas = document.getElementById("repas-med").value;
      const frequence = document.getElementById("freq-med").value;

      const res = await fetch("/api/medicaments", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ nom, heure_prevue, repas, frequence })
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        afficherErreur("err-med", data.erreur || "Impossible d'ajouter le médicament.");
        return;
      }

      document.getElementById("form-medicament").reset();
      await chargerSessionEtMeds(false);
    });

    async function supprimerMed(id) {
      if (minuteursReport[id]) {
        clearTimeout(minuteursReport[id]);
        delete minuteursReport[id];
      }
      delete notesEcartParMed[id];
      await fetch("/api/medicaments/" + id, { method: "DELETE" });
      await chargerSessionEtMeds(false);
    }

    async function deconnexion() {
      Object.values(minuteursReport).forEach(t => clearTimeout(t));
      minuteursReport = {};
      notesEcartParMed = {};
      await fetch("/api/deconnexion", { method: "POST" });
      utilisateurActif = null;
      medicamentsListe = [];
      rendreMedicaments();
      allerEcran("compte");
    }

    function testerRappel(id) {
      const m = medicamentsListe.find(item => item.id === id);
      if (m) ouvrirRappel(m, false);
    }

    function ouvrirRappel(m, estRappelDeSuivi5Min) {
      rappelEnCours = m;
      const civiliteNom = formaterCiviliteNom(utilisateurActif);
      const entete = civiliteNom ? ("<strong>" + civiliteNom + "</strong>, ") : "";
      const infoRepas = m.repas && m.repas !== "Sans consigne particulière"
        ? " (" + m.repas + ")"
        : "";

      document.getElementById("titre-rappel").textContent = estRappelDeSuivi5Min
        ? "Nouveau rappel (5 min après)"
        : "Rappel de prise • Sérénité AI";

      document.getElementById("texte-rappel").innerHTML =
        entete + "<strong>" + m.heure_prevue + "</strong> • <strong>" + m.nom + "</strong>" + infoRepas + ".";

      document.getElementById("panneau-ecart").classList.remove("visible");
      document.getElementById("minutes-ecart").value = "";
      document.getElementById("zone-question-rappel").style.display = "block";
      document.getElementById("zone-reponse-rappel").style.display = "none";
      document.getElementById("voile-rappel").classList.add("visible");
    }

    function basculerPanneauEcart() {
      document.getElementById("panneau-ecart").classList.toggle("visible");
    }

    function validerEcartPrise() {
      const civiliteNom = formaterCiviliteNom(utilisateurActif) || "";
      const medNom = rappelEnCours ? rappelEnCours.nom : "";
      const medId = rappelEnCours ? rappelEnCours.id : null;
      const typeEcart = document.getElementById("type-ecart").value;
      const minsRaw = parseInt(document.getElementById("minutes-ecart").value, 10);
      const minsTexte = (!Number.isNaN(minsRaw) && minsRaw > 0) ? (" " + minsRaw + " min") : "";
      const resumeCourt = typeEcart + minsTexte;

      if (medId) {
        if (minuteursReport[medId]) {
          clearTimeout(minuteursReport[medId]);
          delete minuteursReport[medId];
        }
        notesEcartParMed[medId] = resumeCourt;
        rendreMedicaments();
      }

      document.getElementById("zone-question-rappel").style.display = "none";
      const zoneRep = document.getElementById("zone-reponse-rappel");
      const msgEl = document.getElementById("message-reponse-rappel");

      if (typeEcart === "en avance") {
        msgEl.innerHTML =
          "<strong>" + civiliteNom + "</strong> — <strong>" + medNom + "</strong> (" + resumeCourt + ").";
        msgEl.style.color = "#0369a1";
      } else {
        msgEl.innerHTML =
          "<strong>" + civiliteNom + "</strong> — <strong>" + medNom + "</strong> (" + resumeCourt + ").";
        msgEl.style.color = "#92400e";
      }

      zoneRep.style.display = "block";
    }

    function repondrePris(aPris) {
      const civiliteNom = formaterCiviliteNom(utilisateurActif) || "";
      const medNom = rappelEnCours ? rappelEnCours.nom : "";
      const medId = rappelEnCours ? rappelEnCours.id : null;

      document.getElementById("zone-question-rappel").style.display = "none";
      const zoneRep = document.getElementById("zone-reponse-rappel");
      const msgEl = document.getElementById("message-reponse-rappel");

      if (aPris) {
        if (medId && minuteursReport[medId]) {
          clearTimeout(minuteursReport[medId]);
          delete minuteursReport[medId];
        }
        if (medId && notesEcartParMed[medId]) {
          delete notesEcartParMed[medId];
          rendreMedicaments();
        }
        msgEl.innerHTML =
          "<strong>Bravo " + civiliteNom + " !</strong> <strong>" + medNom + "</strong> — chaque prise à l'heure renforce votre santé et votre régularité.";
        msgEl.style.color = "#0f766e";
      } else {
        msgEl.innerHTML =
          "<strong>" + civiliteNom + "</strong> — oubli ou report pour <strong>" + medNom + "</strong> : repousser la prise affaiblit votre suivi. Nouveau rappel dans 5 minutes.";
        msgEl.style.color = "#991b1b";

        if (rappelEnCours) {
          const copieMed = { ...rappelEnCours };
          if (minuteursReport[copieMed.id]) {
            clearTimeout(minuteursReport[copieMed.id]);
          }
          minuteursReport[copieMed.id] = setTimeout(() => {
            ouvrirRappel(copieMed, true);
          }, 5 * 60 * 1000);
        }
      }

      zoneRep.style.display = "block";
    }

    function fermerRappel() {
      document.getElementById("voile-rappel").classList.remove("visible");
      rappelEnCours = null;
    }

    function genererInfosMaladie(maladieBrute) {
      const texte = (maladieBrute || "").trim();
      const m = texte.toLowerCase();

      if (!texte) {
        return {
          titre: "Connaissez plus sur votre santé",
          intro: "Aucune maladie précise n'a été saisie sur votre profil. Voici un guide général pour mieux suivre votre traitement.",
          blocs: [
            {
              titre: "Symptômes et signaux à observer",
              items: [
                "Notez toute apparition ou changement de symptômes (fatigue inhabituelle, douleur, gêne).",
                "Observez si certains signes reviennent à des moments précis de la journée."
              ]
            },
            {
              titre: "Comment être traité et suivi",
              items: [
                "Suivez strictement l'ordonnance et les doses indiquées par votre médecin.",
                "N'arrêtez ni ne modifiez un traitement sans avis médical."
              ]
            },
            {
              titre: "Conseils quotidiens",
              items: [
                "Gardez une routine régulière (hydratation, sommeil, repas équilibrés).",
                "Préparez vos remarques avant chaque consultation médicale."
              ]
            }
          ]
        };
      }

      if (m.includes("diab")) {
        return {
          titre: "Comprendre : " + texte,
          intro: "Le diabète correspond à un taux de sucre (glycémie) dans le sang trop élevé de façon durable, nécessitant un suivi régulier.",
          blocs: [
            {
              titre: "Symptômes fréquents",
              items: [
                "Soif importante et envies d'uriner plus fréquentes.",
                "Fatigue persistante, vision parfois trouble ou cicatrisation plus lente.",
                "En cas de baisse de sucre : tremblements, sueurs froides, vertiges ou faim soudaine."
              ]
            },
            {
              titre: "Comment être traité",
              items: [
                "Traitements médicamenteux ou insuline prescrits selon le type de diabète.",
                "Surveillance régulière de la glycémie selon les consignes médicales."
              ]
            },
            {
              titre: "Conseils quotidiens & prévention",
              items: [
                "Privilégiez des repas équilibrés à heures régulières (fibres, légumes, glucides maîtrisés).",
                "Marchez ou bougez régulièrement selon vos capacités.",
                "Surveillez vos pieds chaque jour et gardez toujours de quoi corriger une hypoglycémie."
              ]
            }
          ]
        };
      }

      if (m.includes("tension") || m.includes("hypertension") || m.includes("cardio") || m.includes("coeur") || m.includes("cœur")) {
        return {
          titre: "Comprendre : " + texte,
          intro: "L'hypertension artérielle et les troubles cardiovasculaires demandent une régularité attentive dans la prise des médicaments.",
          blocs: [
            {
              titre: "Symptômes et signaux d'alerte",
              items: [
                "Souvent silencieuse au quotidien, d'où l'importance de ne pas négliger le traitement.",
                "Peut parfois s'accompagner de maux de tête, vertiges, bourdonnements d'oreilles ou essoufflement."
              ]
            },
            {
              titre: "Comment être traité",
              items: [
                "Prise régulière des médicaments antihypertenseurs ou protecteurs cardiovasculaires.",
                "Contrôle périodique de la tension artérielle au repos."
              ]
            },
            {
              titre: "Conseils quotidiens & prévention",
              items: [
                "Réduisez l'excès de sel dans l'alimentation et limitez les plats très salés.",
                "Gérez le stress par des moments de calme et de respiration.",
                "Évitez le tabac et maintenez une activité physique douce et régulière."
              ]
            }
          ]
        };
      }

      if (m.includes("asthm") || m.includes("respir") || m.includes("bronch")) {
        return {
          titre: "Comprendre : " + texte,
          intro: "Les troubles respiratoires comme l'asthme traduisent une sensibilité ou une inflammation des bronches.",
          blocs: [
            {
              titre: "Symptômes fréquents",
              items: [
                "Essoufflement, sensation d'oppression ou sifflements dans la poitrine.",
                "Toux, souvent plus présente la nuit, au réveil ou à l'effort."
              ]
            },
            {
              titre: "Comment être traité",
              items: [
                "Traitement de fond régulier pour apaiser l'inflammation des bronches.",
                "Traitement de secours à garder accessible si prescrit par le médecin."
              ]
            },
            {
              titre: "Conseils quotidiens & prévention",
              items: [
                "Identifiez et limitez vos déclencheurs (poussière, fumée, air froid, allergènes, efforts intenses).",
                "Vérifiez la bonne technique d'inhalation avec votre médecin ou pharmacien."
              ]
            }
          ]
        };
      }

      return {
        titre: "Comprendre : " + texte,
        intro: "Voici les repères essentiels pour mieux comprendre « " + texte + " » et organiser votre suivi au quotidien.",
        blocs: [
          {
            titre: "Symptômes à surveiller",
            items: [
              "Repérez les manifestations habituelles liées à « " + texte + " » et leur intensité.",
              "Consultez rapidement si un symptôme s'aggrave ou devient inhabituel."
            ]
          },
          {
            titre: "Comment être traité",
            items: [
              "Respectez les horaires et doses de vos médicaments prescrits pour « " + texte + " ».",
              "Faites le point régulièrement avec votre médecin sur l'efficacité et la tolérance du traitement."
            ]
          },
          {
            titre: "Conseils quotidiens & accompagnement",
            items: [
              "Adoptez un rythme stable (sommeil réparateur, bonne hydratation, pauses).",
              "Gardez un suivi clair de vos prises pour en parler lors de votre visite médicale."
            ]
          }
        ]
      };
    }

    function genererSecourismeDouleur(maladieBrute) {
      const texte = (maladieBrute || "").trim();
      const m = texte.toLowerCase();

      const regleGenerale = {
        titre: "Réflexes immédiats face à une douleur insupportable",
        items: [
          "Asseyez-vous ou allongez-vous dans une position confortable et calme, desserrez les vêtements serrés.",
          "Respirez lentement et régulièrement sans forcer, et ne restez pas seul(e) si la douleur est intense.",
          "Ne prenez pas de dose supplémentaire de médicament sans vérifier votre ordonnance ou l'avis d'un professionnel.",
          "En cas de douleur brutale, très forte, qui s'aggrave ou s'accompagne de malaise, essoufflement ou confusion : contactez immédiatement les secours médicaux d'urgence ou rendez-vous aux urgences."
        ]
      };

      if (m.includes("diab")) {
        return {
          titre: "Secourisme & douleur forte — Diabète (" + texte + ")",
          intro: "En cas de douleur forte ou de malaise chez une personne diabétique, agissez calmement et surveillez les signes métaboliques.",
          blocs: [
            {
              titre: "Quoi faire avant d'aller au médecin",
              items: [
                "Vérifiez votre glycémie si vous disposez d'un lecteur, et notez l'heure ainsi que l'intensité de la douleur.",
                "En cas de signes d'hypoglycémie (tremblements, sueurs froides, vertiges) : prenez un resucrage rapide selon votre protocole habituel si vous êtes conscient(e).",
                "Hydratez-vous par petites gorgées d'eau si vous n'avez pas de nausées ni de vomissements."
              ]
            },
            regleGenerale
          ]
        };
      }

      if (m.includes("tension") || m.includes("hypertension") || m.includes("cardio") || m.includes("coeur") || m.includes("cœur")) {
        return {
          titre: "Secourisme & douleur forte — Cœur / Tension (" + texte + ")",
          intro: "Une douleur thoracique, une douleur irradiant vers le bras, la mâchoire ou le dos, ou un mal de tête soudain et violent exigent une vigilance maximale.",
          blocs: [
            {
              titre: "Quoi faire avant d'aller au médecin",
              items: [
                "Cessez immédiatement tout effort physique et mettez-vous au repos assis ou semi-allongé.",
                "Si vous avez une prescription médicale d'urgence (par exemple un spray/comprimé prescrit par votre cardiologue), appliquez uniquement ce qui vous a été indiqué.",
                "Appelez sans attendre les secours d'urgence si la douleur est thoracique, oppressante ou associée à un essoufflement."
              ]
            },
            regleGenerale
          ]
        };
      }

      if (m.includes("asthm") || m.includes("respir") || m.includes("bronch")) {
        return {
          titre: "Secourisme & douleur forte — Respiration / Asthme (" + texte + ")",
          intro: "Si une douleur thoracique ou une gêne respiratoire devient intense, priorité au calme et à la respiration.",
          blocs: [
            {
              titre: "Quoi faire avant d'aller au médecin",
              items: [
                "Asseyez-vous droit (légèrement penché en avant) plutôt que couché à plat pour faciliter la respiration.",
                "Utilisez votre inhalateur de secours si votre médecin vous l'a prescrit pour ce cas, et éloignez-vous de la fumée, poussière ou air froid.",
                "Demandez de l'aide urgente si vous peinez à parler ou si l'essoufflement ne s'améliore pas."
              ]
            },
            regleGenerale
          ]
        };
      }

      const suffixe = texte ? (" — " + texte) : "";
      return {
        titre: "Secourisme & douleur insupportable" + suffixe,
        intro: "Voici les gestes prudents à adopter en attendant un médecin ou un service d'urgence.",
        blocs: [
          {
            titre: "Gestes adaptés avant la consultation",
            items: [
              "Installez-vous dans un endroit calme, notez où se situe la douleur, quand elle a commencé et ce qui la modifie.",
              "Évitez de conduire vous-même si la douleur est très forte, si vous avez des vertiges ou si vous prenez des médicaments sédatifs."
            ]
          },
          regleGenerale
        ]
      };
    }

    function ouvrirFicheMaladie() {
      const maladie = utilisateurActif ? utilisateurActif.maladie : "";
      const civiliteNom = formaterCiviliteNom(utilisateurActif);
      const infos = genererInfosMaladie(maladie);

      document.getElementById("titre-fiche-maladie").textContent = infos.titre;
      document.getElementById("intro-fiche-maladie").innerHTML =
        (civiliteNom ? "<strong>" + civiliteNom + "</strong> — " : "") + infos.intro;

      const conteneur = document.getElementById("contenu-fiche-maladie");
      conteneur.innerHTML = infos.blocs.map(b =>
        "<div class='bloc-info-maladie'><h4>" + b.titre + "</h4><ul>" +
        b.items.map(it => "<li>" + it + "</li>").join("") +
        "</ul></div>"
      ).join("");

      document.getElementById("voile-maladie").classList.add("visible");
    }

    function fermerFicheMaladie() {
      document.getElementById("voile-maladie").classList.remove("visible");
    }

    function ouvrirSecourisme() {
      const maladie = utilisateurActif ? utilisateurActif.maladie : "";
      const civiliteNom = formaterCiviliteNom(utilisateurActif);
      const infos = genererSecourismeDouleur(maladie);

      document.getElementById("titre-secourisme-modal").textContent = infos.titre;
      document.getElementById("intro-secourisme-modal").innerHTML =
        (civiliteNom ? "<strong>" + civiliteNom + "</strong> — " : "") + infos.intro;

      const conteneur = document.getElementById("contenu-secourisme-modal");
      conteneur.innerHTML = infos.blocs.map(b =>
        "<div class='bloc-info-maladie secourisme'><h4>" + b.titre + "</h4><ul>" +
        b.items.map(it => "<li>" + it + "</li>").join("") +
        "</ul></div>"
      ).join("");

      document.getElementById("voile-secourisme").classList.add("visible");
    }

    function fermerSecourisme() {
      document.getElementById("voile-secourisme").classList.remove("visible");
    }

    function ouvrirBilanConsultation() {
      const civiliteNom = formaterCiviliteNom(utilisateurActif) || "—";
      const ageTxt = utilisateurActif && utilisateurActif.age ? utilisateurActif.age : "—";
      const maladieTxt = utilisateurActif && utilisateurActif.maladie ? utilisateurActif.maladie : "—";

      const lignesMeds = medicamentsListe.length
        ? medicamentsListe.map(m => {
            const repasTxt = m.repas && m.repas !== "Sans consigne particulière" ? " — <em>" + m.repas + "</em>" : "";
            const ecartTxt = notesEcartParMed[m.id] ? " — <strong>" + notesEcartParMed[m.id] + "</strong>" : "";
            return "<div class='fiche-visite-ligne'><strong>" + m.heure_prevue + "</strong> • <strong>" + m.nom + "</strong> (" + m.frequence + ")" + repasTxt + ecartTxt + "</div>";
          }).join("")
        : "<div class='fiche-visite-ligne'>" + T().aucunMed + "</div>";

      document.getElementById("contenu-bilan-consultation").innerHTML =
        "<div class='fiche-visite-ligne'><strong>" + civiliteNom + "</strong></div>" +
        "<div class='fiche-visite-ligne'>" + T().lblAge + " : " + ageTxt + "</div>" +
        "<div class='fiche-visite-ligne'>" + T().lblMaladie + " : " + maladieTxt + "</div>" +
        "<div style='margin-top:10px;'>" + lignesMeds + "</div>";

      document.getElementById("voile-bilan").classList.add("visible");
    }

    function fermerBilanConsultation() {
      document.getElementById("voile-bilan").classList.remove("visible");
    }

    function verifierHeure() {
      if (!utilisateurActif) return;
      const maintenant = new Date();
      const hh = String(maintenant.getHours()).padStart(2, "0");
      const mm = String(maintenant.getMinutes()).padStart(2, "0");
      const heureActuelle = hh + ":" + mm;
      for (const m of medicamentsListe) {
        if (m.heure_prevue === heureActuelle) {
          const cle = m.id + "-" + heureActuelle;
          if (derniereAlerteCle !== cle) {
            derniereAlerteCle = cle;
            ouvrirRappel(m, false);
            break;
          }
        }
      }
    }

    changerLangue();
    chargerSessionEtMeds(false);
    setInterval(verifierHeure, 15000);
  </script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(HTML_PAGE)


@app.route("/api/etat")
def api_etat():
    user_id = session.get("utilisateur_id")
    if not user_id:
        return jsonify({"utilisateur": None, "medicaments": []})

    with get_db() as conn:
        user = conn.execute(
            "SELECT id, nom, age, sexe, maladie FROM utilisateurs WHERE id = ?",
            (user_id,),
        ).fetchone()
        if not user:
            session.pop("utilisateur_id", None)
            return jsonify({"utilisateur": None, "medicaments": []})

        meds = conn.execute(
            "SELECT * FROM medicaments WHERE utilisateur_id = ? ORDER BY heure_prevue ASC, id ASC",
            (user_id,),
        ).fetchall()

    return jsonify({
        "utilisateur": dict(user),
        "medicaments": [dict(m) for m in meds],
    })


@app.route("/api/inscription", methods=["POST"])
def api_inscription():
    data = request.get_json(force=True) or {}
    nom = (data.get("nom") or "").strip()
    age = (data.get("age") or "").strip()
    sexe = (data.get("sexe") or "Femme").strip()
    maladie = (data.get("maladie") or "").strip()
    mdp = data.get("mot_de_passe") or ""

    if not nom or not mdp:
        return jsonify({"ok": False, "erreur": "Le nom et le mot de passe sont obligatoires."}), 400

    with get_db() as conn:
        existant = conn.execute(
            "SELECT id FROM utilisateurs WHERE LOWER(nom) = LOWER(?)",
            (nom,),
        ).fetchone()
        if existant:
            return jsonify({"ok": False, "erreur": "Ce nom a déjà un compte. Connectez-vous à droite."}), 400

        cur = conn.execute(
            """
            INSERT INTO utilisateurs (nom, age, sexe, maladie, mot_de_passe_hash, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (nom, age, sexe, maladie, generate_password_hash(mdp), datetime.utcnow().isoformat()),
        )
        session["utilisateur_id"] = cur.lastrowid

    return jsonify({"ok": True})


@app.route("/api/connexion", methods=["POST"])
def api_connexion():
    data = request.get_json(force=True) or {}
    nom = (data.get("nom") or "").strip()
    mdp = data.get("mot_de_passe") or ""

    if not nom or not mdp:
        return jsonify({"ok": False, "erreur": "Veuillez entrer votre nom et votre mot de passe."}), 400

    with get_db() as conn:
        user = conn.execute(
            "SELECT id, nom, mot_de_passe_hash FROM utilisateurs WHERE LOWER(nom) = LOWER(?)",
            (nom,),
        ).fetchone()

    if not user or not check_password_hash(user["mot_de_passe_hash"], mdp):
        return jsonify({"ok": False, "erreur": "Nom ou mot de passe incorrect."}), 401

    session["utilisateur_id"] = user["id"]
    return jsonify({"ok": True})


@app.route("/api/deconnexion", methods=["POST"])
def api_deconnexion():
    session.pop("utilisateur_id", None)
    return jsonify({"ok": True})


@app.route("/api/medicaments", methods=["POST"])
def api_medicaments():
    user_id = session.get("utilisateur_id")
    if not user_id:
        return jsonify({"ok": False, "erreur": "Veuillez d'abord créer un compte ou vous connecter."}), 401

    data = request.get_json(force=True) or {}
    nom = (data.get("nom") or "").strip()
    heure = (data.get("heure_prevue") or "").strip()
    repas = (data.get("repas") or "Sans consigne particulière").strip()
    freq = (data.get("frequence") or "Tous les jours").strip()

    if not nom or not heure:
        return jsonify({"ok": False, "erreur": "Veuillez renseigner le médicament et l'heure."}), 400

    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO medicaments (utilisateur_id, nom, heure_prevue, frequence, repas, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, nom, heure, freq, repas, datetime.utcnow().isoformat()),
        )

    return jsonify({"ok": True})


@app.route("/api/medicaments/<int:med_id>", methods=["DELETE"])
def api_supprimer_medicament(med_id):
    user_id = session.get("utilisateur_id")
    if not user_id:
        return jsonify({"ok": False}), 401

    with get_db() as conn:
        conn.execute(
            "DELETE FROM medicaments WHERE id = ? AND utilisateur_id = ?",
            (med_id, user_id),
        )
    return jsonify({"ok": True})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)