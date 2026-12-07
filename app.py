
from datetime import datetime
import os
import sqlite3
from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)
SQLITE_PATH = os.environ.get("SQLITE_PATH", "medicaments.db")


def get_db():
    conn = sqlite3.connect(SQLITE_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS profils (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nom TEXT NOT NULL,
                age TEXT DEFAULT '',
                genre TEXT DEFAULT 'Homme',
                maladie TEXT DEFAULT '',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS medicaments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                profil_id INTEGER NOT NULL,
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
  <title>Rappel Médicaments</title>
  <style>
    body { font-family: Arial, sans-serif; max-width: 720px; margin: 24px auto; padding: 0 16px; background: #f6f8fa; color: #1f2328; }
    .nav { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; }
    .nav button { background: #eaeef2; color: #1f2328; border: 1px solid #d0d7de; padding: 8px 14px; border-radius: 6px; cursor: pointer; font-weight: bold; }
    .nav button.actif { background: #1f883d; color: #fff; border-color: #1f883d; }
    .card { background: #fff; border: 1px solid #d0d7de; border-radius: 8px; padding: 18px; margin-bottom: 16px; display: none; }
    .card.visible { display: block; }
    .row { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 12px; }
    input, select, button { padding: 8px 10px; border-radius: 6px; border: 1px solid #c6cdd5; font-size: 14px; }
    button.primaire { background: #1f883d; color: #fff; border: none; cursor: pointer; font-weight: bold; }
    button.secondaire { background: #57606a; color: #fff; border: none; cursor: pointer; }
    button.supprimer { background: #cf222e; color: #fff; border: none; cursor: pointer; }
    .med-item { display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 10px 0; border-bottom: 1px solid #eef2f6; }
    .med-actions { display: flex; gap: 6px; }
    .resume-box { background: #f6f8fa; border: 1px solid #d8dee4; border-radius: 6px; padding: 12px; margin-top: 10px; }
    #voile-alerte { display: none; position: fixed; inset: 0; background: rgba(0,0,0,0.55); align-items: center; justify-content: center; z-index: 999; }
    #voile-alerte.visible { display: flex; }
    .boite-alerte { background: #fff; padding: 22px; border-radius: 10px; max-width: 420px; width: 90%; text-align: center; }
  </style>
</head>
<body>
  <h2>Rappel de médicaments</h2>

  <div class="nav">
    <button type="button" id="tab-accueil" class="actif" onclick="allerEtape('accueil')">Accueil</button>
    <button type="button" id="tab-profil" onclick="allerEtape('profil')">Profil</button>
    <button type="button" id="tab-medicaments" onclick="allerEtape('medicaments')">Médicaments</button>
  </div>

  <!-- Étape 1 : Accueil -->
  <section id="etape-accueil" class="card visible">
    <h3>Page d'accueil</h3>
    <p>Bienvenue sur votre espace de suivi des prises de médicaments.</p>
    <div id="resume-accueil" class="resume-box">Chargement...</div>
    <div class="row" style="margin-top: 14px;">
      <button type="button" class="primaire" onclick="allerEtape('profil')">Gérer le profil</button>
      <button type="button" class="secondaire" onclick="allerEtape('medicaments')">Voir / ajouter des médicaments</button>
    </div>
  </section>

  <!-- Étape 2 : Profil -->
  <section id="etape-profil" class="card">
    <h3>Profil patient</h3>
    <form id="form-profil">
      <div class="row">
        <input type="text" id="nom-patient" placeholder="Nom du patient" required>
        <input type="text" id="age-patient" placeholder="Âge" style="width: 90px;">
        <select id="genre-patient">
          <option value="Homme">Homme</option>
          <option value="Femme">Femme</option>
        </select>
        <input type="text" id="maladie-patient" placeholder="Maladie / note">
        <button type="submit" class="primaire">Enregistrer le profil</button>
      </div>
    </form>
    <div id="info-profil" class="resume-box">Aucun profil enregistré.</div>
  </section>

  <!-- Étape 3 : Médicaments -->
  <section id="etape-medicaments" class="card">
    <h3>Médicaments (triés par heure)</h3>
    <form id="form-med">
      <div class="row">
        <input type="text" id="nom-med" placeholder="Nom du médicament" required>
        <input type="time" id="heure-med" required>
        <select id="freq-med">
          <option value="Tous les jours">Tous les jours</option>
          <option value="Matin et soir">Matin et soir</option>
          <option value="Selon besoin">Selon besoin</option>
        </select>
        <button type="submit" class="primaire">Ajouter</button>
      </div>
    </form>
    <div id="liste-meds"></div>
  </section>

  <!-- Fenêtre d'alerte visuelle (sans son) -->
  <div id="voile-alerte">
    <div class="boite-alerte">
      <h3 id="titre-alerte">Rappel de prise</h3>
      <p id="texte-alerte"></p>
      <button type="button" class="primaire" onclick="fermerAlerte()">Confirmer / Fermer</button>
    </div>
  </div>

  <script>
    let etapeCourante = "accueil";
    let profilActif = null;
    let medicamentsListe = [];
    let derniereAlerteCle = "";

    function allerEtape(etape) {
      etapeCourante = etape;
      ["accueil", "profil", "medicaments"].forEach(nom => {
        document.getElementById("etape-" + nom).classList.toggle("visible", nom === etape);
        document.getElementById("tab-" + nom).classList.toggle("actif", nom === etape);
      });
    }

    function rendreAffichage() {
      const infoProfil = document.getElementById("info-profil");
      if (profilActif) {
        infoProfil.innerHTML =
          "<strong>Patient :</strong> " + profilActif.nom +
          (profilActif.age ? " (" + profilActif.age + " ans)" : "") +
          " — <strong>Genre :</strong> " + (profilActif.genre || "Homme") +
          (profilActif.maladie ? "<br><strong>Note / Maladie :</strong> " + profilActif.maladie : "");
      } else {
        infoProfil.textContent = "Aucun profil enregistré pour le moment.";
      }

      const resumeAccueil = document.getElementById("resume-accueil");
      const nbMeds = medicamentsListe.length;
      const prochainMed = nbMeds > 0 ? medicamentsListe[0] : null;
      resumeAccueil.innerHTML =
        "<strong>Profil actif :</strong> " + (profilActif ? profilActif.nom : "Non défini") + "<br>" +
        "<strong>Nombre de médicaments :</strong> " + nbMeds + "<br>" +
        "<strong>Prochaine heure prévue :</strong> " + (prochainMed ? (prochainMed.heure_prevue + " — " + prochainMed.nom) : "Aucun médicament");

      const liste = document.getElementById("liste-meds");
      liste.innerHTML = "";
      if (nbMeds === 0) {
        liste.innerHTML = "<p>Aucun médicament enregistré.</p>";
        return;
      }

      medicamentsListe.forEach(m => {
        const div = document.createElement("div");
        div.className = "med-item";
        div.innerHTML =
          "<span><strong>" + m.heure_prevue + "</strong> — <strong>" + m.nom + "</strong> (" + m.frequence + ")</span>" +
          "<div class='med-actions'>" +
            "<button type='button' class='secondaire' onclick='testerAlerte(" + m.id + ")'>Tester</button>" +
            "<button type='button' class='supprimer' onclick='supprimerMed(" + m.id + ")'>Supprimer</button>" +
          "</div>";
        liste.appendChild(div);
      });
    }

    async function chargerDonnees() {
      const res = await fetch("/api/etat");
      const data = await res.json();
      profilActif = data.profil;
      medicamentsListe = data.medicaments || [];
      rendreAffichage();
    }

    document.getElementById("form-profil").addEventListener("submit", async function(e) {
      e.preventDefault();
      const payload = {
        nom: document.getElementById("nom-patient").value.trim(),
        age: document.getElementById("age-patient").value.trim(),
        genre: document.getElementById("genre-patient").value,
        maladie: document.getElementById("maladie-patient").value.trim()
      };
      const res = await fetch("/api/profil", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      if (res.ok) {
        await chargerDonnees();
        allerEtape("profil");
      }
    });

    document.getElementById("form-med").addEventListener("submit", async function(e) {
      e.preventDefault();
      const payload = {
        nom: document.getElementById("nom-med").value.trim(),
        heure_prevue: document.getElementById("heure-med").value,
        frequence: document.getElementById("freq-med").value
      };
      const res = await fetch("/api/medicaments", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      if (res.ok) {
        document.getElementById("form-med").reset();
        await chargerDonnees();
        allerEtape("medicaments");
      }
    });

    async function supprimerMed(id) {
      await fetch("/api/medicaments/" + id, { method: "DELETE" });
      await chargerDonnees();
      allerEtape("medicaments");
    }

    function testerAlerte(id) {
      const m = medicamentsListe.find(item => item.id === id);
      if (m) afficherAlerte(m);
    }

    function afficherAlerte(m) {
      const nomDest = profilActif && profilActif.nom ? profilActif.nom + ", " : "";
      document.getElementById("titre-alerte").textContent = "Heure de prendre votre médicament";
      document.getElementById("texte-alerte").innerHTML =
        nomDest + "il est <strong>" + m.heure_prevue + "</strong> : prenez <strong>" + m.nom + "</strong>.";
      document.getElementById("voile-alerte").classList.add("visible");
    }

    function fermerAlerte() {
      document.getElementById("voile-alerte").classList.remove("visible");
    }

    async function verifierHeure() {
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

    chargerDonnees();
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
    with get_db() as conn:
        profil = conn.execute("SELECT * FROM profils ORDER BY id DESC LIMIT 1").fetchone()
        meds = conn.execute(
            "SELECT * FROM medicaments ORDER BY heure_prevue ASC, id ASC"
        ).fetchall()
    return jsonify({
        "profil": dict(profil) if profil else None,
        "medicaments": [dict(m) for m in meds],
    })


@app.route("/api/profil", methods=["POST"])
def api_profil():
    data = request.get_json(force=True) or {}
    nom = (data.get("nom") or "").strip()
    if not nom:
        return jsonify({"ok": False, "erreur": "Nom requis"}), 400
    with get_db() as conn:
        conn.execute(
            "INSERT INTO profils (nom, age, genre, maladie, created_at) VALUES (?, ?, ?, ?, ?)",
            (
                nom,
                (data.get("age") or "").strip(),
                (data.get("genre") or "Homme").strip(),
                (data.get("maladie") or "").strip(),
                datetime.utcnow().isoformat(),
            ),
        )
    return jsonify({"ok": True})


@app.route("/api/medicaments", methods=["POST"])
def api_medicaments():
    data = request.get_json(force=True) or {}
    nom = (data.get("nom") or "").strip()
    heure = (data.get("heure_prevue") or "").strip()
    if not nom or not heure:
        return jsonify({"ok": False, "erreur": "Nom et heure requis"}), 400
    with get_db() as conn:
        profil = conn.execute("SELECT id FROM profils ORDER BY id DESC LIMIT 1").fetchone()
        profil_id = profil["id"] if profil else 0
        conn.execute(
            "INSERT INTO medicaments (profil_id, nom, heure_prevue, frequence, created_at) VALUES (?, ?, ?, ?, ?)",
            (
                profil_id,
                nom,
                heure,
                (data.get("frequence") or "Tous les jours").strip(),
                datetime.utcnow().isoformat(),
            ),
        )
    return jsonify({"ok": True})


@app.route("/api/medicaments/<int:med_id>", methods=["DELETE"])
def api_supprimer_medicament(med_id):
    with get_db() as conn:
        conn.execute("DELETE FROM medicaments WHERE id = ?", (med_id,))
    return jsonify({"ok": True})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)