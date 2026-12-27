"""
Étape 1.2 : exécuter les contrôles de qualité et afficher la synthèse.

Le script exécute sql/02_controles_qualite.sql, affiche les problèmes trouvés
et enregistre le tableau dans docs/rapport_qualite_brut.csv.

Lancement, depuis la racine du dépôt :
    python pipeline/02_controles_qualite.py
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


def main():
    with connexion() as con, con.cursor() as cur:
        cur.execute((RACINE / "sql" / "02_controles_qualite.sql").read_text(encoding="utf-8"))
        cur.execute("SELECT * FROM qualite.synthese")
        colonnes = [d.name for d in cur.description]
        lignes = cur.fetchall()

    table_courante = None
    for t, famille, controle, n, total, pct in lignes:
        if t != table_courante:
            print(f"\n{t} ({total:,} lignes)".replace(",", " "))
            table_courante = t
        marque = "  " if n == 0 else "! "
        nombre = f"{n:,}".replace(",", " ")
        print(f"  {marque}{famille:<11} {controle:<58} {nombre:>7}  ({str(pct).replace('.', ',')} %)")

    sortie = RACINE / "docs" / "rapport_qualite_brut.csv"
    sortie.parent.mkdir(exist_ok=True)
    with open(sortie, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(colonnes)
        w.writerows(lignes)
    problemes = sum(1 for l in lignes if l[3] > 0)
    print(f"\n{problemes} contrôles sur {len(lignes)} signalent un problème. Rapport : docs/rapport_qualite_brut.csv")


if __name__ == "__main__":
    main()
