
import threading
from datetime import datetime
import tkinter as tk
from tkinter import messagebox

from database import (
    creer_prise_en_attente,
    lister_medicaments_actifs,
    mettre_a_jour_statut_prise,
    prise_deja_enregistree,
    recuperer_prises_en_attente,
)


class AgentMedicaments:
    def __init__(self, delai_rappel_secondes: int = 120, intervalle_verification: int = 15):
        self.delai_rappel_secondes = delai_rappel_secondes
        self.intervalle_verification = intervalle_verification
        self.stop_event = threading.Event()
        self.thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def _demander_confirmation(self, titre: str, message: str) -> bool:
        with self._lock:
            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            try:
                reponse = messagebox.askyesno(titre, message, parent=root)
            finally:
                root.destroy()
            return bool(reponse)

    def _notifier_et_confirmer(self, prise_id: int, nom_medicament: str, heure_prevue: str, est_rappel: bool = False):
        if est_rappel:
            print(f"\n[RAPPEL] Prise non confirmée pour '{nom_medicament}' (prévu à {heure_prevue}).")
            titre = "Rappel de médicament !"
            message = (
                f"RAPPEL : Vous n'avez pas encore confirmé la prise de '{nom_medicament}' "
                f"(prévu à {heure_prevue}).\n\nAvez-vous pris votre médicament maintenant ?"
            )
        else:
            print(f"\n[NOTIFICATION] C'est l'heure de prendre '{nom_medicament}' ({heure_prevue}).")
            titre = "Heure de prendre votre médicament"
            message = (
                f"Il est {heure_prevue} : il est temps de prendre '{nom_medicament}'.\n\n"
                f"Confirmez-vous avoir pris ce médicament ?"
            )

        confirme = self._demander_confirmation(titre, message)
        if confirme:
            mettre_a_jour_statut_prise(prise_id, "confirme")
            print(f"[CONFIRMÉ] Prise de '{nom_medicament}' enregistrée comme confirmée.")
        else:
            if est_rappel:
                print(f"[NON CONFIRMÉ] Toujours non confirmé pour '{nom_medicament}'.")
            else:
                print(f"[EN ATTENTE] Non confirmé pour le moment. Rappel prévu dans {self.delai_rappel_secondes}s.")

    def _verifier_horaires(self, maintenant: datetime):
        date_str = maintenant.strftime("%Y-%m-%d")
        heure_actuelle = maintenant.strftime("%H:%M")

        medicaments = lister_medicaments_actifs()
        for med in medicaments:
            heure_prevue = med["heure_prevue"]
            if heure_actuelle == heure_prevue:
                if not prise_deja_enregistree(med["id"], date_str, heure_prevue):
                    prise_id = creer_prise_en_attente(
                        med["id"], med["nom"], date_str, heure_prevue
                    )
                    threading.Thread(
                        target=self._notifier_et_confirmer,
                        args=(prise_id, med["nom"], heure_prevue, False),
                        daemon=True,
                    ).start()

    def _verifier_oublis_et_rappels(self, maintenant: datetime):
        date_str = maintenant.strftime("%Y-%m-%d")
        en_attente = recuperer_prises_en_attente(date_str)

        for prise in en_attente:
            if prise["rappel_envoye"] == 0:
                try:
                    maj_dt = datetime.strptime(prise["date_mise_a_jour"], "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    continue

                ecoule = (maintenant - maj_dt).total_seconds()
                if ecoule >= self.delai_rappel_secondes:
                    mettre_a_jour_statut_prise(prise["id"], "en_attente", rappel_envoye=1)
                    threading.Thread(
                        target=self._notifier_et_confirmer,
                        args=(prise["id"], prise["nom_medicament"], prise["heure_prevue"], True),
                        daemon=True,
                    ).start()

    def _boucle_surveillance(self):
        print("[AGENT] Surveillance automatique démarrée...")
        while not self.stop_event.is_set():
            maintenant = datetime.now()
            try:
                self._verifier_horaires(maintenant)
                self._verifier_oublis_et_rappels(maintenant)
            except Exception as exc:
                print(f"[ERREUR AGENT] {exc}")
            self.stop_event.wait(self.intervalle_verification)
        print("[AGENT] Surveillance arrêtée.")

    def demarrer(self):
        if self.thread and self.thread.is_alive():
            return
        self.stop_event.clear()
        self.thread = threading.Thread(target=self._boucle_surveillance, daemon=True)
        self.thread.start()

    def arreter(self):
        self.stop_event.set()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2)