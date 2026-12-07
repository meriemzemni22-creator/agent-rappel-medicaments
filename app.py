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
                mot_de_passe_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS medicaments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                utilisateur_id INTEGER NOT NULL,
                nom TEXT NOT NULL,
                heure_prevue TEXT NOT NULL,
                frequence TEXT DEFAULT 'Tous les jours',
                created_at TEXT NOT NULL
            )
            """
        )


init_db()

HTML_PAGE = """
<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Sérénité AI — Assistant Santé & Rappel Médicaments</title>
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 100vh;
      font-family: "Segoe UI", Arial, sans-serif;
      background: linear-gradient(155deg, #dff2ee 0%, #eef7fa 50%, #e4f1ef 100%);
      color: #153b4d;
    }
    .page-cadre {
      max-width: 920px;
      margin: 0 auto;
      padding: 28px 18px 56px;
    }
    .ecran {
      display: none;
    }
    .ecran.actif {
      display: block;
    }

    /* 1. Grande page de présentation médicale */
    .hero-medical {
      background: linear-gradient(135deg, #0f6e68 0%, #165e75 60%, #1d4e6b 100%);
      color: #ffffff;
      border-radius: 26px;
      padding: 46px 34px;
      box-shadow: 0 20px 45px rgba(16, 78, 92, 0.18);
      border: 1px solid rgba(255, 255, 255, 0.22);
      min-height: 440px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }
    .entete-agent {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
      margin-bottom: 24px;
    }
    .nom-agent {
      display: inline-flex;
      align-items: center;
      gap: 10px;
      background: rgba(255, 255, 255, 0.16);
      padding: 8px 16px;
      border-radius: 999px;
      font-weight: 700;
      font-size: 15px;
      letter-spacing: 0.02em;
    }
    .point-sante {
      width: 10px;
      height: 10px;
      border-radius: 50%;
      background: #6ee7b7;
      box-shadow: 0 0 10px #6ee7b7;
    }
    .selecteur-ton {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 13px;
      background: rgba(255, 255, 255, 0.14);
      padding: 6px 12px;
      border-radius: 999px;
    }
    .selecteur-ton select {
      background: transparent;
      color: #ffffff;
      border: none;
      font-weight: 600;
      cursor: pointer;
    }
    .selecteur-ton select option {
      color: #153b4d;
      background: #ffffff;
    }
    .hero-medical h1 {
      margin: 0 0 14px;
      font-size: 36px;
      line-height: 1.2;
      font-weight: 700;
    }
    .phrase-motivante {
      margin: 0 0 14px;
      font-size: 19px;
      line-height: 1.55;
      color: #d1fae5;
      font-weight: 500;
      max-width: 680px;
    }
    .texte-accompagnement {
      margin: 0 0 28px;
      font-size: 15px;
      line-height: 1.65;
      color: rgba(255, 255, 255, 0.9);
      max-width: 660px;
    }
    .zone-commencer {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 14px;
    }
    .btn-commencer {
      background: #ffffff;
      color: #0f6e68;
      border: none;
      padding: 15px 30px;
      border-radius: 14px;
      font-size: 16px;
      font-weight: 700;
      cursor: pointer;
      box-shadow: 0 10px 24px rgba(0, 0, 0, 0.16);
    }
    .btn-commencer:hover {
      background: #f0fdfa;
    }
    .note-paix {
      font-size: 13px;
      color: rgba(255, 255, 255, 0.85);
    }

    /* Même thème médical sur les pages suivantes */
    .barre-haut {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
      margin-bottom: 18px;
    }
    .marque-medicale {
      font-size: 18px;
      font-weight: 700;
      color: #0f6e68;
    }
    .btn-retour {
      background: #ffffff;
      color: #165e75;
      border: 1px solid #bfe0e2;
      padding: 9px 15px;
      border-radius: 10px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
    }
    .grille-comptes {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
      gap: 18px;
    }
    .carte-medicale {
      background: rgba(255, 255, 255, 0.96);
      border: 1px solid #cbe4e2;
      border-radius: 20px;
      padding: 26px;
      box-shadow: 0 12px 30px rgba(19, 78, 92, 0.08);
      margin-bottom: 18px;
    }
    .carte-medicale h2 {
      margin: 0 0 8px;
      font-size: 22px;
      color: #134e5e;
    }
    .sous-titre {
      margin: 0 0 20px;
      font-size: 14px;
      color: #4f7282;
      line-height: 1.5;
    }
    .champ {
      margin-bottom: 14px;
    }
    label {
      display: block;
      font-size: 13px;
      font-weight: 600;
      color: #234e60;
      margin-bottom: 6px;
    }
    input, select {
      width: 100%;
      padding: 11px 13px;
      border-radius: 11px;
      border: 1px solid #c2dce0;
      background: #f8fcfd;
      color: #153b4d;
      font-size: 14px;
    }
    input:focus, select:focus {
      outline: none;
      border-color: #0f6e68;
      background: #ffffff;
    }
    .btn-action {
      width: 100%;
      background: linear-gradient(135deg, #0f6e68 0%, #165e75 100%);
      color: #ffffff;
      border: none;
      padding: 12px 18px;
      border-radius: 12px;
      font-size: 15px;
      font-weight: 600;
      cursor: pointer;
    }
    .btn-action-inline {
      background: linear-gradient(135deg, #0f6e68 0%, #165e75 100%);
      color: #ffffff;
      border: none;
      padding: 11px 20px;
      border-radius: 11px;
      font-size: 14px;
      font-weight: 600;
      cursor: pointer;
    }
    .erreur-msg {
      color: #b42318;
      background: #fef2f2;
      border: 1px solid #fecaca;
      border-radius: 10px;
      padding: 10px 12px;
      font-size: 13px;
      margin-bottom: 14px;
      display: none;
    }
    .erreur-msg.visible {
      display: block;
    }

    /* Médicaments */
    .bandeau-utilisateur {
      background: #e6f5f2;
      border: 1px solid #bce2dc;
      border-radius: 14px;
      padding: 14px 18px;
      margin-bottom: 18px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
      color: #11545c;
      font-size: 14px;
    }
    .ligne-form-med {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      gap: 12px;
      margin-bottom: 14px;
    }
    .element-med {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
      padding: 13px 16px;
      border-radius: 13px;
      border: 1px solid #dceeed;
      background: #f9fcfc;
      margin-bottom: 10px;
    }
    .badge-heure {
      background: #d5f0ea;
      color: #0e645e;
      font-weight: 700;
      padding: 5px 11px;
      border-radius: 8px;
      margin-right: 10px;
      font-size: 14px;
    }
    .btn-rappel {
      background: #e3f1f6;
      color: #13596e;
      border: 1px solid #b9dae5;
      padding: 8px 12px;
      border-radius: 9px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
    }
    .btn-suppr {
      background: #fdf0f0;
      color: #b42318;
      border: 1px solid #f3c6c6;
      padding: 8px 12px;
      border-radius: 9px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
    }

    /* Fenêtre d'alerte visuelle (sans son) */
    #voile-alerte {
      display: none;
      position: fixed;
      inset: 0;
      background: rgba(16, 56, 68, 0.48);
      align-items: center;
      justify-content: center;
      z-index: 999;
      padding: 16px;
    }
    #voile-alerte.visible {
      display: flex;
    }
    .boite-alerte {
      background: #ffffff;
      border: 1px solid #c9e4e1;
      border-radius: 20px;
      padding: 26px 24px;
      max-width: 420px;
      width: 100%;
      text-align: center;
      box-shadow: 0 20px 44px rgba(15, 55, 66, 0.24);
    }
  </style>
</head>
<body>
  <div class="page-cadre">

    <!-- ÉCRAN 1 : GRANDE PAGE DE PRÉSENTATION -->
    <section id="ecran-presentation" class="ecran actif">
      <div class="hero-medical">
        <div>
          <div class="entete-agent">
            <div class="nom-agent">
              <span class="point-sante"></span>
              <span>Sérénité AI • Assistant Santé</span>
            </div>
            <div class="selecteur-ton">
              <span>Mode apaisant :</span>
              <select id="selecteur-ton" onchange="changerTon()">
                <option value="doux">Calme &amp; Doux</option>
                <option value="essentiel">Clair &amp; Essentiel</option>
                <option value="nuit">Sérénité du soir</option>
              </select>
            </div>
          </div>

          <h1>Prendre soin de votre santé, jour après jour, en toute paix.</h1>
          <p id="phrase-motivante" class="phrase-motivante">
            Nous sommes là pour vous aider avec douceur et régularité : chaque petite prise compte pour votre bien-être.
          </p>
          <p id="texte-accompagnement" class="texte-accompagnement">
            <strong>Sérénité AI</strong> vous accompagne simplement pour organiser vos horaires de médicaments,
            retrouver votre espace personnel et garder l'esprit tranquille à chaque étape de la journée.
          </p>
        </div>

        <div class="zone-commencer">
          <button type="button" class="btn-commencer" onclick="allerEcran('compte')">
            Commencer
          </button>
          <span class="note-paix">Espace médical calme • Sans son • Rapide et clair</span>
        </div>
      </div>
    </section>

    <!-- ÉCRAN 2 : DONNÉES / CRÉATION DE COMPTE OU CONNEXION -->
    <section id="ecran-compte" class="ecran">
      <div class="barre-haut">
        <div class="marque-medicale">Sérénité AI • Votre espace patient</div>
        <button type="button" class="btn-retour" onclick="allerEcran('presentation')">Retour à la présentation</button>
      </div>

      <div class="grille-comptes">
        <!-- Nouveau compte -->
        <div class="carte-medicale">
          <h2>Créer un compte</h2>
          <p class="sous-titre">
            Entrez vos informations pour préparer votre suivi. Une fois le compte créé, vous passerez directement à vos médicaments.
          </p>
          <div id="err-inscription" class="erreur-msg"></div>

          <form id="form-inscription">
            <div class="champ">
              <label for="reg-nom">Nom</label>
              <input type="text" id="reg-nom" placeholder="Votre nom complet" required>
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
      <div class="barre-haut">
        <div class="marque-medicale">Sérénité AI • Mes médicaments</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button type="button" class="btn-retour" onclick="allerEcran('presentation')">Présentation</button>
          <button type="button" class="btn-retour" onclick="deconnexion()">Changer de compte</button>
        </div>
      </div>

      <div id="bandeau-utilisateur" class="bandeau-utilisateur">
        <span>Compte actif : <strong>—</strong></span>
      </div>

      <div class="carte-medicale">
        <h2>Vos médicaments et horaires</h2>
        <p class="sous-titre">
          Ajoutez vos médicaments et l'heure prévue. Ils sont classés automatiquement dans l'ordre de la journée.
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

        <div id="liste-medicaments" style="margin-top: 22px;"></div>
      </div>
    </section>

  </div>

  <!-- Alerte visuelle douce (sans cloche) -->
  <div id="voile-alerte">
    <div class="boite-alerte">
      <h3 id="titre-alerte">Rappel de prise</h3>
      <p id="texte-alerte"></p>
      <button type="button" class="btn-action-inline" onclick="fermerAlerte()">Confirmer</button>
    </div>
  </div>

  <script>
    let utilisateurActif = null;
    let medicamentsListe = [];
    let derniereAlerteCle = "";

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
        phrase.textContent = "Nous sommes là pour vous aider avec douceur et régularité : chaque petite prise compte pour votre bien-être.";
        accompagnement.innerHTML = "<strong>Sérénité AI</strong> vous accompagne simplement pour organiser vos horaires de médicaments, retrouver votre espace personnel et garder l'esprit tranquille à chaque étape de la journée.";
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
      const bandeau = document.getElementById("bandeau-utilisateur");
      if (utilisateurActif) {
        bandeau.innerHTML =
          "<span><strong>Patient :</strong> " + utilisateurActif.nom +
          (utilisateurActif.age ? " (" + utilisateurActif.age + " ans)" : "") +
          " • <strong>Sexe :</strong> " + (utilisateurActif.sexe || "") + "</span>" +
          "<span><strong>Total :</strong> " + medicamentsListe.length + " médicament(s)</span>";
      } else {
        bandeau.innerHTML = "<span>Compte actif : <strong>—</strong></span>";
      }

      const conteneur = document.getElementById("liste-medicaments");
      conteneur.innerHTML = "";
      if (!medicamentsListe.length) {
        conteneur.innerHTML = "<p class='sous-titre'>Aucun médicament enregistré pour le moment.</p>";
        return;
      }

      medicamentsListe.forEach(m => {
        const div = document.createElement("div");
        div.className = "element-med";
        div.innerHTML =
          "<div><span class='badge-heure'>" + m.heure_prevue + "</span><strong>" + m.nom + "</strong> <span class='sous-titre'>(" + m.frequence + ")</span></div>" +
          "<div style='display:flex;gap:8px;'>" +
            "<button type='button' class='btn-rappel' onclick='testerAlerte(" + m.id + ")'>Rappel</button>" +
            "<button type='button' class='btn-suppr' onclick='supprimerMed(" + m.id + ")'>Supprimer</button>" +
          "</div>";
        conteneur.appendChild(div);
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
      const mdp = document.getElementById("reg-mdp").value;
      const mdp2 = document.getElementById("reg-mdp2").value;

      if (mdp !== mdp2) {
        afficherErreur("err-inscription", "Les deux mots de passe ne correspondent pas.");
        return;
      }

      const res = await fetch("/api/inscription", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ nom, age, sexe, mot_de_passe: mdp })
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
      const frequence = document.getElementById("freq-med").value;

      const res = await fetch("/api/medicaments", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ nom, heure_prevue, frequence })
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
      await fetch("/api/medicaments/" + id, { method: "DELETE" });
      await chargerSessionEtMeds(false);
    }

    async function deconnexion() {
      await fetch("/api/deconnexion", { method: "POST" });
      utilisateurActif = null;
      medicamentsListe = [];
      rendreMedicaments();
      allerEcran("compte");
    }

    function testerAlerte(id) {
      const m = medicamentsListe.find(item => item.id === id);
      if (m) afficherAlerte(m);
    }

    function afficherAlerte(m) {
      const prenomOuNom = utilisateurActif && utilisateurActif.nom ? utilisateurActif.nom + ", " : "";
      document.getElementById("titre-alerte").textContent = "Rappel de prise • Sérénité AI";
      document.getElementById("texte-alerte").innerHTML =
        prenomOuNom + "il est <strong>" + m.heure_prevue + "</strong> : il est temps de prendre <strong>" + m.nom + "</strong>.";
      document.getElementById("voile-alerte").classList.add("visible");
    }

    function fermerAlerte() {
      document.getElementById("voile-alerte").classList.remove("visible");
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
            afficherAlerte(m);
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
            "SELECT id, nom, age, sexe FROM utilisateurs WHERE id = ?",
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
            INSERT INTO utilisateurs (nom, age, sexe, mot_de_passe_hash, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (nom, age, sexe, generate_password_hash(mdp), datetime.utcnow().isoformat()),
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
    freq = (data.get("frequence") or "Tous les jours").strip()

    if not nom or not heure:
        return jsonify({"ok": False, "erreur": "Veuillez renseigner le médicament et l'heure."}), 400

    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO medicaments (utilisateur_id, nom, heure_prevue, frequence, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, nom, heure, freq, datetime.utcnow().isoformat()),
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