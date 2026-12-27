"""
Étape 1.3 et 1.4 : appliquer les règles de nettoyage, puis vérifier la couche propre.

Le script :
  1. exécute sql/03_nettoyage.sql, qui construit le schéma propre (tables typées,
     clés primaires et étrangères) et consigne chaque correction ;
  2. exécute sql/04_controles_propre.sql, qui relance les contrôles sur la couche propre ;
  3. affiche le bilan et l'enregistre dans docs/.

Lancement, depuis la racine du dépôt :
    python pipeline/03_nettoyer.py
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


def nombre(n):
    return f"{n:,}".replace(",", " ")


def exporter(cur, requete, fichier):
    cur.execute(requete)
    with open(RACINE / "docs" / fichier, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow([d.name for d in cur.description])
        w.writerows(cur.fetchall())


def main():
    with connexion() as con, con.cursor() as cur:
        cur.execute((RACINE / "sql" / "03_nettoyage.sql").read_text(encoding="utf-8"))
        cur.execute((RACINE / "sql" / "04_controles_propre.sql").read_text(encoding="utf-8"))

        print("CORRECTIONS APPLIQUÉES")
        cur.execute("SELECT regle, table_source, description, nb_lignes FROM qualite.journal_corrections")
        for regle, table, description, n in cur.fetchall():
            print(f"  {regle:<3} {table:<21} {description:<52} {nombre(n):>7}")

        print("\nTAILLE DES TABLES")
        for table in ("clients_profile", "credit_applications", "loan_repayments", "insurance_cross_sell"):
            cur.execute(f"SELECT (SELECT count(*) FROM brut.{table}), (SELECT count(*) FROM propre.{table})")
            avant, apres = cur.fetchone()
            print(f"  {table:<21} brut {nombre(avant):>8}   propre {nombre(apres):>8}")

        print("\nCONTRÔLES SUR LA COUCHE PROPRE")
        cur.execute("SELECT table_source, famille, controle, nb_lignes FROM qualite.controles_propre")
        echecs = 0
        for table, famille, controle, n in cur.fetchall():
            if famille == "inconnu assumé":
                marque = "  "
            else:
                marque = "OK" if n == 0 else "!!"
                echecs += n > 0
            print(f"  {marque} {table:<21} {famille:<15} {controle:<52} {nombre(n):>6}")

        exporter(cur, "SELECT * FROM qualite.journal_corrections", "journal_corrections.csv")
        exporter(cur, "SELECT * FROM qualite.controles_propre", "rapport_qualite_propre.csv")

    if echecs:
        sys.exit(f"\n{echecs} contrôle(s) en échec : la couche propre n'est pas validée.")
    print("\nTous les contrôles passent. Couche propre validée ; bilans enregistrés dans docs/.")


if __name__ == "__main__":
    main()
