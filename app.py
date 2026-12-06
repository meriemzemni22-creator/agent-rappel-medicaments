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
    body { font-family: Arial, sans-serif; max-width: 720px; margin: 30px auto; padding: 0 16px; background: #f6f8fa; color: #1f2328; }
    .card { background: #fff; border: 1px solid #d0d7de; border-radius: 8px; padding: 16px; margin-bottom: 16px; }
    .row { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 10px; }
    input, select, button { padding: 8px 10px; border-radius: 6px; border: 1px solid #c6cdd5; font-size: 14px; }
    button { background: #1f883d; color: #fff; border: none; cursor: pointer; font-weight: bold; }
    button.secondary { background: #57606a; }
    .med-item { display: flex; justify-content: space-between; align-items: center; padding: 8px 0; border-bottom: 1px solid #eef2f6; }
    #voile-alerte { display: none; position: fixed; inset: 0; background: rgba(0,0,0,0.55); align-items: center; justify-content: center; z-index: 999; }
    #voile-alerte.visible { display: flex; }
    .boite-alerte { background: #fff; padding: 22px; border-radius: 10px; max-width: 420px; width: 90%; text-align: center; }
  </style>
</head>
<body>
  <h2>Rappel de médicaments</h2>

  <div class="card">
    <h3>1. Profil patient</h3>
    <form id="form-profil">
      <div class="row">
        <input type="text" id="nom-patient" placeholder="Nom du patient" required>
        <input type="text" id="age-patient" placeholder="Âge" style="width: 90px;">
        <select id="genre-patient">
          <option value="Homme">Homme</option>
          <option value="Femme">Femme</option>
        </select>
        <input type="text" id="maladie-patient" placeholder="Maladie / note">
        <button type="submit">Enregistrer profil</button>
      </div>
    </form>
    <div id="info-profil">Aucun profil enregistré.</div>
  </div>

  <div class="card">
    <h3>2. Ajouter un médicament</h3>
    <form id="form-med">
      <div class="row">
        <input type="text" id="nom-med" placeholder="Nom du médicament" required>
        <input type="time" id="heure-med" required>
        <select id="freq-med">
          <option value="Tous les jours">Tous les jours</option>
          <option value="Matin et soir">Matin et soir</option>
          <option value="Selon besoin">Selon besoin</option>
        </select>
        <button type="submit">Ajouter</button>
      </div>
    </form>
    <div id="liste-meds"></div>
  </div>

  <div id="voile-alerte">
    <div class="boite-alerte">
      <h3 id="titre-alerte">Rappel de prise</h3>
      <p id="texte-alerte"></p>
      <button type="button" onclick="fermerAlerte()">Confirmer / Fermer</button>
    </div>
  </div>

  <script>
    let profilActif = null;
    let derniereAlerteCle = "";

    async function chargerDonnees() {
      const res = await fetch("/api/etat");
      const data = await res.json();
      profilActif = data.profil;
      const info = document.getElementById("info-profil");
      if (profilActif) {
        info.textContent = "Profil : " + profilActif.nom +
          (profilActif.age ? " (" + profilActif.age + " ans)" : "") +
          (profilActif.maladie ? " — " + profilActif.maladie : "");
      } else {
        info.textContent = "Aucun profil enregistré.";
      }

      const liste = document.getElementById("liste-meds");
      liste.innerHTML = "";
      (data.medicaments || []).forEach(m => {
        const div = document.createElement("div");
        div.className = "med-item";
        div.innerHTML =
          "<span><strong>" + m.nom + "</strong> à " + m.heure_prevue + " (" + m.frequence + ")</span>" +
          "<button type='button' class='secondary' onclick='afficherAlerte(" + JSON.stringify(JSON.stringify(m)) + ")'>Tester alerte</button>";
        liste.appendChild(div);
      });
    }

    document.getElementById("form-profil").addEventListener("submit", async function(e) {
      e.preventDefault();
      const payload = {
        nom: document.getElementById("nom-patient").value.trim(),
        age: document.getElementById("age-patient").value.trim(),
        genre: document.getElementById("genre-patient").value,
        maladie: document.getElementById("maladie-patient").value.trim()
      };
      await fetch("/api/profil", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      await chargerDonnees();
    });

    document.getElementById("form-med").addEventListener("submit", async function(e) {
      e.preventDefault();
      const payload = {
        nom: document.getElementById("nom-med").value.trim(),
        heure_prevue: document.getElementById("heure-med").value,
        frequence: document.getElementById("freq-med").value
      };
      await fetch("/api/medicaments", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      document.getElementById("form-med").reset();
      await chargerDonnees();
    });

    function afficherAlerte(medJson) {
      const m = typeof medJson === "string" ? JSON.parse(medJson) : medJson;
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
      const res = await fetch("/api/etat");
      const data = await res.json();
      const maintenant = new Date();
      const hh = String(maintenant.getHours()).padStart(2, "0");
      const mm = String(maintenant.getMinutes()).padStart(2, "0");
      const heureActuelle = hh + ":" + mm;
      for (const m of (data.medicaments || [])) {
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
        meds = conn.execute("SELECT * FROM medicaments ORDER BY id DESC").fetchall()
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


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)