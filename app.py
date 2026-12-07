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
<html lang="fr">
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
      position: relative;
      overflow: hidden;
    }
    .hero-haut {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
      margin-bottom: 20px;
    }
    .pill-ia {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: #e0f2fe;
      color: #0369a1;
      border: 1px solid #bae6fd;
      padding: 6px 14px;
      border-radius: 999px;
      font-size: 0.85em;
      font-weight: 700;
    }
    .point-actif {
      width: 9px;
      height: 9px;
      border-radius: 50%;
      background: #0d9488;
      box-shadow: 0 0 8px rgba(13, 148, 136, 0.7);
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
      margin: 0 0 26px;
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
      margin-bottom: 28px;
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
    .btn-commencer:hover {
      filter: brightness(1.04);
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

    .ligne-form-med {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
      gap: 12px;
      margin-bottom: 14px;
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
      max-width: 560px;
      width: 100%;
      max-height: 88vh;
      overflow-y: auto;
      box-shadow: 0 22px 48px rgba(12, 45, 72, 0.25);
    }
    .boite-modal.centre {
      max-width: 450px;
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
    .bloc-info-maladie h4 {
      margin: 0 0 6px;
      font-size: 1em;
      color: #0369a1;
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
          <span class="sous-marque">Soins &amp; Rappels Médicaux</span>
        </span>
      </div>

      <div class="barre-confort">
        <span>Texte :</span>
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
            <div class="pill-ia">
              <span class="point-actif"></span>
              <span>Sérénité AI • Assistant Santé Intelligent</span>
            </div>
            <div class="selecteur-ton">
              <span>Ambiance :</span>
              <select id="selecteur-ton" onchange="changerTon()">
                <option value="doux">Calme &amp; Doux</option>
                <option value="essentiel">Clair &amp; Essentiel</option>
                <option value="nuit">Sérénité du soir</option>
              </select>
            </div>
          </div>

          <h1>Votre santé, <span>notre priorité</span> au quotidien.</h1>
          <p id="phrase-motivante" class="phrase-motivante">
            Nous sommes là pour vous aider avec douceur et régularité : chaque prise à l'heure soutient votre bien-être.
          </p>
          <p id="texte-accompagnement" class="texte-accompagnement">
            <strong>Sérénité AI</strong> réunit un suivi clair des horaires de médicaments, des repères de repas,
            une fiche sur votre maladie et un bilan prêt pour votre médecin, dans un cadre apaisant et fiable.
          </p>
        </div>

        <div class="zone-commencer">
          <button type="button" class="btn-commencer" onclick="allerEcran('compte')">
            Commencer
          </button>
          <span class="note-paix">Espace médical professionnel • Sans son • Accompagnement clair</span>
        </div>

        <div class="grille-apercu-clinique">
          <div class="mini-carte-soin">
            <span class="icone-soin">🩺</span>
            <strong>Fiche Maladie</strong>
            <span>Repères clairs sur les symptômes, le traitement et les conseils liés à votre suivi.</span>
          </div>
          <div class="mini-carte-soin">
            <span class="icone-soin">⏰</span>
            <strong>Horaires &amp; Repas</strong>
            <span>Médicaments triés par heure, groupés par moment de la journée avec mention repas.</span>
          </div>
          <div class="mini-carte-soin">
            <span class="icone-soin">📋</span>
            <strong>Bilan Consultation</strong>
            <span>Un récapitulatif propre des prises et décalages à présenter à votre médecin.</span>
          </div>
        </div>
      </div>
    </section>

    <!-- ÉCRAN 2 : DONNÉES / CRÉATION DE COMPTE OU CONNEXION -->
    <section id="ecran-compte" class="ecran">
      <div class="barre-navigation-ecran">
        <div class="titre-section-courante">Sérénité AI • Espace Patient</div>
        <button type="button" class="btn-retour" onclick="allerEcran('presentation')">Retour à la présentation</button>
      </div>

      <div class="grille-comptes">
        <!-- Nouveau compte -->
        <div class="carte-medicale">
          <h2>Créer un compte</h2>
          <p class="sous-titre">
            Entrez vos données pour préparer votre suivi. Une fois le compte créé, vous passerez directement aux médicaments.
          </p>
          <div id="err-inscription" class="erreur-msg"></div>

          <form id="form-inscription">
            <div class="champ">
              <label for="reg-nom">Nom</label>
              <input type="text" id="reg-nom" placeholder="Votre nom" required>
            </div>
            <div class="champ">
              <label for="reg-age">Âge</label>
              <input type="text" id="reg-age" placeholder="Votre âge">
            </div>
            <div class="champ">
              <label for="reg-sexe">Sexe</label>
              <select id="reg-sexe">
                <option value="Femme">Femme</option>
                <option value="Homme">Homme</option>
              </select>
            </div>
            <div class="champ">
              <label for="reg-maladie">Maladie ou suivi principal</label>
              <input type="text" id="reg-maladie" placeholder="Ex. Diabète, Hypertension, Asthme...">
            </div>
            <div class="champ">
              <label for="reg-mdp">Mot de passe</label>
              <input type="password" id="reg-mdp" placeholder="Choisissez un mot de passe" required>
            </div>
            <div class="champ">
              <label for="reg-mdp2">Confirmer le mot de passe</label>
              <input type="password" id="reg-mdp2" placeholder="Saisissez le mot de passe une 2e fois" required>
            </div>
            <button type="submit" class="btn-action">Créer mon compte et continuer</button>
          </form>
        </div>

        <!-- Connexion si déjà un compte -->
        <div class="carte-medicale">
          <h2>Déjà un compte ?</h2>
          <p class="sous-titre">
            Si vous avez déjà un compte, entrez simplement votre nom et votre mot de passe pour accéder à vos médicaments.
          </p>
          <div id="err-connexion" class="erreur-msg"></div>

          <form id="form-connexion">
            <div class="champ">
              <label for="login-nom">Nom</label>
              <input type="text" id="login-nom" placeholder="Votre nom" required>
            </div>
            <div class="champ">
              <label for="login-mdp">Mot de passe</label>
              <input type="password" id="login-mdp" placeholder="Votre mot de passe" required>
            </div>
            <button type="submit" class="btn-action">Se connecter</button>
          </form>
        </div>
      </div>
    </section>

    <!-- ÉCRAN 3 : PAGE DES MÉDICAMENTS -->
    <section id="ecran-medicaments" class="ecran">
      <div class="barre-navigation-ecran">
        <div class="titre-section-courante">Sérénité AI • Planning des Médicaments</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button type="button" class="btn-retour" onclick="allerEcran('presentation')">Présentation</button>
          <button type="button" class="btn-retour" onclick="deconnexion()">Changer de compte</button>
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
            <span>Connaissez plus sur votre maladie</span>
          </button>
          <button type="button" class="btn-visite-medicale" onclick="ouvrirBilanConsultation()">
            <span>📋</span>
            <span>Bilan avant consultation médicale</span>
          </button>
        </div>
      </div>

      <div class="carte-medicale">
        <h2>Vos médicaments et horaires</h2>
        <p class="sous-titre">
          Ajoutez vos médicaments, l'heure prévue et le repère de repas. Ils sont triés par heure et regroupés par moment de la journée.
        </p>
        <div id="err-med" class="erreur-msg"></div>

        <form id="form-medicament">
          <div class="ligne-form-med">
            <div>
              <label for="nom-med">Nom du médicament</label>
              <input type="text" id="nom-med" placeholder="Ex. Paracétamol" required>
            </div>
            <div>
              <label for="heure-med">Heure prévue</label>
              <input type="time" id="heure-med" required>
            </div>
            <div>
              <label for="repas-med">Repère repas</label>
              <select id="repas-med">
                <option value="Sans consigne particulière">Sans consigne particulière</option>
                <option value="À jeun">À jeun</option>
                <option value="Pendant le repas">Pendant le repas</option>
                <option value="Après le repas">Après le repas</option>
              </select>
            </div>
            <div>
              <label for="freq-med">Fréquence</label>
              <select id="freq-med">
                <option value="Tous les jours">Tous les jours</option>
                <option value="Matin et soir">Matin et soir</option>
                <option value="Selon besoin">Selon besoin</option>
              </select>
            </div>
          </div>
          <button type="submit" class="btn-action-inline">Ajouter le médicament</button>
        </form>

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
        <p style="font-weight:700;color:#0c3b5e;">
          Avez-vous pris votre médicament ?
        </p>
        <div class="boutons-reponse">
          <button type="button" class="btn-oui" onclick="repondrePris(true)">Oui</button>
          <button type="button" class="btn-ecart" onclick="basculerPanneauEcart()">En avance / en retard</button>
          <button type="button" class="btn-non" onclick="repondrePris(false)">Non</button>
        </div>

        <div id="panneau-ecart" class="panneau-ecart">
          <label for="type-ecart">Précisez le décalage de prise :</label>
          <div class="ligne-ecart-champs">
            <select id="type-ecart">
              <option value="en avance">En avance</option>
              <option value="en retard">En retard</option>
            </select>
            <input type="number" id="minutes-ecart" min="1" max="360" placeholder="Minutes (ex. 15)">
            <button type="button" class="btn-action-inline" onclick="validerEcartPrise()">Valider</button>
          </div>
        </div>
      </div>

      <div id="zone-reponse-rappel" style="display:none;">
        <p id="message-reponse-rappel"></p>
        <div class="boutons-reponse">
          <button type="button" class="btn-action-inline" onclick="fermerRappel()">Fermer</button>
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
      <p style="font-size:0.8em;color:#64748b;margin-top:12px;">
        Ces informations sont là pour vous orienter et mieux échanger avec votre médecin ou pharmacien ; elles ne remplacent pas un avis médical personnalisé.
      </p>
      <div class="boutons-reponse">
        <button type="button" class="btn-action-inline" onclick="fermerFicheMaladie()">Fermer</button>
      </div>
    </div>
  </div>

  <!-- MODALE : BILAN AVANT CONSULTATION MÉDICALE -->
  <div id="voile-bilan" class="voile-modal">
    <div class="boite-modal">
      <h3>Bilan avant consultation médicale</h3>
      <p class="sous-titre" style="margin-bottom:12px;">
        Récapitulatif clair à présenter à votre médecin ou pharmacien lors de votre visite.
      </p>
      <div id="contenu-bilan-consultation" class="bloc-info-maladie"></div>
      <div class="boutons-reponse">
        <button type="button" class="btn-retour" onclick="window.print()">Imprimer / Enregistrer PDF</button>
        <button type="button" class="btn-action-inline" onclick="fermerBilanConsultation()">Fermer</button>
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
      const prefixe = sexe.startsWith("h") ? "Mr " : "Mme ";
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
      const phrase = document.getElementById("phrase-motivante");
      const accompagnement = document.getElementById("texte-accompagnement");
      if (ton === "essentiel") {
        phrase.textContent = "Nous sommes là pour vous aider : chaque prise à l'heure soutient votre santé en toute clarté.";
        accompagnement.innerHTML = "<strong>Sérénité AI</strong> organise vos horaires simplement afin que rien n'échappe à votre suivi quotidien.";
      } else if (ton === "nuit") {
        phrase.textContent = "Nous sommes là pour vous aider jusqu'au soir : terminez la journée l'esprit léger et apaisé.";
        accompagnement.innerHTML = "<strong>Sérénité AI</strong> veille sur vos rappels du matin comme du soir dans un cadre calme et reposant.";
      } else {
        phrase.textContent = "Nous sommes là pour vous aider avec douceur et régularité : chaque prise à l'heure soutient votre bien-être.";
        accompagnement.innerHTML = "<strong>Sérénité AI</strong> réunit un suivi clair des horaires de médicaments, des repères de repas, une fiche sur votre maladie et un bilan prêt pour votre médecin, dans un cadre apaisant et fiable.";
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
      const identiteEl = document.getElementById("texte-identite-patient");
      const compteurEl = document.getElementById("compteur-meds");

      if (utilisateurActif) {
        const nomCivilite = formaterCiviliteNom(utilisateurActif);
        identiteEl.innerHTML =
          "<strong>" + nomCivilite + "</strong>" +
          (utilisateurActif.age ? " • " + utilisateurActif.age + " ans" : "") +
          (utilisateurActif.maladie ? " • <em>" + utilisateurActif.maladie + "</em>" : "");
        compteurEl.innerHTML = "<strong>" + medicamentsListe.length + "</strong> médicament(s)";
      } else {
        identiteEl.innerHTML = "Patient : <strong>—</strong>";
        compteurEl.innerHTML = "<strong>0</strong> médicament(s)";
      }

      const conteneur = document.getElementById("groupes-moments");
      conteneur.innerHTML = "";
      if (!medicamentsListe.length) {
        conteneur.innerHTML = "<p class='sous-titre' style='margin-top:18px;'>Aucun médicament enregistré pour le moment.</p>";
        return;
      }

      const moments = [
        { cle: "Matin", titre: "🌅 Matin (05:00 – 11:59)" },
        { cle: "Midi", titre: "☀️ Midi & Après-midi (12:00 – 16:59)" },
        { cle: "Soir", titre: "🌆 Soir (17:00 – 21:59)" },
        { cle: "Nuit", titre: "🌙 Nuit (22:00 – 04:59)" }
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
            ? "<span class='badge-ecart'>Pris " + notesEcartParMed[m.id] + "</span>"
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
              "<button type='button' class='btn-rappel' onclick='testerRappel(" + m.id + ")'>Rappel</button>" +
              "<button type='button' class='btn-suppr' onclick='supprimerMed(" + m.id + ")'>Supprimer</button>" +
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
        entete + "il est <strong>" + m.heure_prevue + "</strong> : il est temps de prendre votre médicament <strong>" + m.nom + "</strong>" + infoRepas + ".";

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
      const civiliteNom = formaterCiviliteNom(utilisateurActif) || "vous";
      const medNom = rappelEnCours ? rappelEnCours.nom : "votre médicament";
      const medId = rappelEnCours ? rappelEnCours.id : null;
      const typeEcart = document.getElementById("type-ecart").value;
      const minsRaw = parseInt(document.getElementById("minutes-ecart").value, 10);
      const minsTexte = (!Number.isNaN(minsRaw) && minsRaw > 0) ? (" de " + minsRaw + " min") : "";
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
          "<strong>Noté " + civiliteNom + " !</strong> Vous avez pris <strong>" + medNom + "</strong> " + resumeCourt + ". " +
          "Merci de l'avoir précisé : cela aide à garder un suivi clair pour votre médecin.";
        msgEl.style.color = "#0369a1";
      } else {
        msgEl.innerHTML =
          "<strong>Prise enregistrée " + civiliteNom + ".</strong> Vous avez pris <strong>" + medNom + "</strong> " + resumeCourt + ". " +
          "L'essentiel est que la prise soit faite : essayons de rester au plus près de l'heure prévue la prochaine fois.";
        msgEl.style.color = "#92400e";
      }

      zoneRep.style.display = "block";
    }

    function repondrePris(aPris) {
      const civiliteNom = formaterCiviliteNom(utilisateurActif) || "vous";
      const medNom = rappelEnCours ? rappelEnCours.nom : "votre médicament";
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
          "<strong>Bravo " + civiliteNom + " !</strong> Vous avez pris <strong>" + medNom + "</strong>. " +
          "Chaque prise respectée renforce votre santé et montre votre belle régularité. Continuez ainsi, vous êtes sur la bonne voie !";
        msgEl.style.color = "#0f766e";
      } else {
        msgEl.innerHTML =
          "<strong>C'est dommage " + civiliteNom + "...</strong> Repousser ou oublier <strong>" + medNom + "</strong> " +
          "casse le rythme de votre traitement et affaiblit votre suivi. Ne laissez pas l'oubli prendre le dessus : " +
          "<strong>un autre rappel vous sera envoyé dans 5 minutes</strong>.";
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

    function ouvrirBilanConsultation() {
      const civiliteNom = formaterCiviliteNom(utilisateurActif) || "Non renseigné";
      const ageTxt = utilisateurActif && utilisateurActif.age ? utilisateurActif.age + " ans" : "Non renseigné";
      const maladieTxt = utilisateurActif && utilisateurActif.maladie ? utilisateurActif.maladie : "Non précisée";

      const lignesMeds = medicamentsListe.length
        ? medicamentsListe.map(m => {
            const repasTxt = m.repas && m.repas !== "Sans consigne particulière" ? " — <em>" + m.repas + "</em>" : "";
            const ecartTxt = notesEcartParMed[m.id] ? " — <strong>Pris " + notesEcartParMed[m.id] + "</strong>" : "";
            return "<div class='fiche-visite-ligne'><strong>" + m.heure_prevue + "</strong> • <strong>" + m.nom + "</strong> (" + m.frequence + ")" + repasTxt + ecartTxt + "</div>";
          }).join("")
        : "<div class='fiche-visite-ligne'>Aucun médicament enregistré.</div>";

      document.getElementById("contenu-bilan-consultation").innerHTML =
        "<div class='fiche-visite-ligne'><strong>Patient :</strong> " + civiliteNom + "</div>" +
        "<div class='fiche-visite-ligne'><strong>Âge :</strong> " + ageTxt + "</div>" +
        "<div class='fiche-visite-ligne'><strong>Suivi / Maladie :</strong> " + maladieTxt + "</div>" +
        "<div style='margin-top:10px;'><strong>Traitement planifié :</strong>" + lignesMeds + "</div>";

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