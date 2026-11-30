from datetime import datetime
from agent import AgentMedicaments
from database import (
    afficher_historique,
    ajouter_medicament,
    init_db,
    lister_medicaments_actifs,
)


def heure_valide(heure_str: str) -> bool:
    try:
        datetime.strptime(heure_str.strip(), "%H:%M")
        return len(heure_str.strip()) == 5
    except ValueError:
        return False


def menu_ajouter_medicament():
    print("\n--- Ajouter un médicament ---")
    nom = input("Nom du médicament : ").strip()
    if not nom:
        print("Le nom ne peut pas être vide.")
        return

    while True:
        heure = input("Heure prévue (format HH:MM, ex. 08:30 ou 20:00) : ").strip()
        if heure_valide(heure):
            break
        print("Format invalide. Utilisez HH:MM (ex. 09:00).")

    frequence = input("Fréquence (ex. Tous les jours, Matin et soir) : ").strip() or "Tous les jours"
    ajouter_medicament(nom, heure, frequence)
    print(f"Médicament '{nom}' enregistré à {heure} ({frequence}).")


def menu_lister_medicaments():
    meds = lister_medicaments_actifs()
    if not meds:
        print("\nAucun médicament actif enregistré.")
        return
    print("\n=== MÉDICAMENTS ACTIFS ===")
    for m in meds:
        print(f"#{m['id']} - {m['nom']} | Heure : {m['heure_prevue']} | Fréquence : {m['frequence']}")


def main():
    init_db()
    agent = AgentMedicaments(delai_rappel_secondes=120, intervalle_verification=15)
    agent.demarrer()

    try:
        while True:
            print("\n==========================================")
            print("  AGENT AUTONOME DE RAPPEL DE MÉDICAMENTS")
            print("==========================================")
            print("1. Ajouter un médicament")
            print("2. Voir les médicaments actifs")
            print("3. Afficher l'historique des prises")
            print("4. Quitter")
            choix = input("Votre choix (1-4) : ").strip()

            if choix == "1":
                menu_ajouter_medicament()
            elif choix == "2":
                menu_lister_medicaments()
            elif choix == "3":
                afficher_historique()
            elif choix == "4":
                print("Arrêt de l'agent...")
                break
            else:
                print("Choix invalide, veuillez entrer 1, 2, 3 ou 4.")
    finally:
        agent.arreter()


if __name__ == "__main__":
    main()