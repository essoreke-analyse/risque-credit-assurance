"""
Étape 2 : construire la variable de défaut et afficher les premiers taux de défaut.

Le script exécute sql/05_variable_defaut.sql, puis affiche :
  - le périmètre retenu (crédits dont la fenêtre de 12 mois est complète) ;
  - le taux de défaut global et par type de crédit ;
  - le taux de défaut par millésime (année d'octroi) ;
  - l'échéance à laquelle les crédits entrent en défaut.
Les tableaux sont enregistrés dans docs/.

Lancement, depuis la racine du dépôt :
    python pipeline/04_variable_defaut.py
"""
import csv
import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

RACINE = Path(__file__).resolve().parent.parent


def connexion():
    load_dotenv(RACINE / ".env")
    manquants = [v for v in ("PGHOST", "PGPORT", "PGDATABASE", "PGUSER", "PGPASSWORD") if v not in os.environ]
    if manquants:
        sys.exit(f"Paramètres absents du fichier .env : {', '.join(manquants)}")
    return psycopg.connect(host=os.environ["PGHOST"], port=os.environ["PGPORT"], dbname=os.environ["PGDATABASE"],
                           user=os.environ["PGUSER"], password=os.environ["PGPASSWORD"])


def afficher(cur, titre, vue, fichier):
    cur.execute(f"SELECT * FROM analytique.{vue}")
    colonnes = [d.name for d in cur.description]
    lignes = cur.fetchall()
    print(f"\n{titre}")
    largeurs = [max(len(str(c)), *(len(str(l[i])) for l in lignes)) for i, c in enumerate(colonnes)]
    print("  " + "  ".join(str(c).ljust(w) for c, w in zip(colonnes, largeurs)))
    for l in lignes:
        print("  " + "  ".join(str(v).ljust(w) for v, w in zip(l, largeurs)))
    with open(RACINE / "docs" / fichier, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(colonnes)
        w.writerows(lignes)


def main():
    with connexion() as con, con.cursor() as cur:
        cur.execute((RACINE / "sql" / "05_variable_defaut.sql").read_text(encoding="utf-8"))
        afficher(cur, "PÉRIMÈTRE", "v_perimetre", "defaut_perimetre.csv")
        afficher(cur, "TAUX DE DÉFAUT À 12 MOIS PAR TYPE DE CRÉDIT", "v_defaut_par_type", "defaut_par_type.csv")
        afficher(cur, "TAUX DE DÉFAUT À 12 MOIS PAR MILLÉSIME", "v_defaut_par_millesime", "defaut_par_millesime.csv")
        afficher(cur, "ÉCHÉANCE D'ENTRÉE EN DÉFAUT", "v_entree_en_defaut", "defaut_entree.csv")
    print("\nVariable de défaut construite : table analytique.defaut_credits.")


if __name__ == "__main__":
    main()
