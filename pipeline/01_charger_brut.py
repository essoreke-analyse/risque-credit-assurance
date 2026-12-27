"""
Étape 1.1 : charger les quatre fichiers CSV dans PostgreSQL, couche « brut ».

Ce que fait le script :
  1. crée le schéma brut et ses tables (sql/01_schema_brut.sql) ;
  2. charge chaque fichier avec COPY, la méthode la plus rapide de PostgreSQL ;
  3. compare le nombre de lignes du fichier et le nombre de lignes chargées,
     et s'arrête si les deux diffèrent ;
  4. inscrit chaque chargement dans brut.journal_chargement.

Connexion : les paramètres sont lus dans le fichier .env (voir .env.exemple).
Le mot de passe n'est jamais écrit dans le code.

Lancement, depuis la racine du dépôt :
    python pipeline/01_charger_brut.py
"""
import csv
import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

RACINE = Path(__file__).resolve().parent.parent
DONNEES = RACINE / "donnees" / "brutes"
TABLES = ["clients_profile", "credit_applications", "loan_repayments", "insurance_cross_sell"]


def connexion():
    load_dotenv(RACINE / ".env")
    manquants = [v for v in ("PGHOST", "PGPORT", "PGDATABASE", "PGUSER", "PGPASSWORD") if v not in os.environ]
    if manquants:
        sys.exit(f"Paramètres absents du fichier .env : {', '.join(manquants)}")
    return psycopg.connect(host=os.environ["PGHOST"], port=os.environ["PGPORT"], dbname=os.environ["PGDATABASE"],
                           user=os.environ["PGUSER"], password=os.environ["PGPASSWORD"])


def compter_lignes(fichier):
    """Nombre de lignes de données (hors en-tête), en lisant le CSV comme un CSV."""
    with open(fichier, encoding="utf-8", newline="") as f:
        return sum(1 for _ in csv.reader(f)) - 1


def charger(cur, table):
    fichier = DONNEES / f"{table}.csv"
    if not fichier.exists():
        sys.exit(f"Fichier introuvable : {fichier}. Lance d'abord python generation/generer_donnees.py")
    with open(fichier, encoding="utf-8", newline="") as f:
        colonnes = next(csv.reader(f))
    attendu = compter_lignes(fichier)
    liste = ", ".join(colonnes)
    with open(fichier, "rb") as f:
        with cur.copy(f"COPY brut.{table} ({liste}) FROM STDIN WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')") as copie:
            while bloc := f.read(1 << 20):
                copie.write(bloc)
    cur.execute(f"SELECT count(*) FROM brut.{table}")
    charge = cur.fetchone()[0]
    controle = "OK" if charge == attendu else "ÉCART"
    cur.execute("INSERT INTO brut.journal_chargement (fichier, table_cible, lignes_fichier, lignes_chargees, controle) "
                "VALUES (%s, %s, %s, %s, %s)", (fichier.name, f"brut.{table}", attendu, charge, controle))
    print(f"{table:<22} fichier {attendu:>8,} lignes   chargées {charge:>8,}   {controle}".replace(",", " "))
    return controle == "OK"


def main():
    with connexion() as con, con.cursor() as cur:
        cur.execute((RACINE / "sql" / "01_schema_brut.sql").read_text(encoding="utf-8"))
        resultats = [charger(cur, t) for t in TABLES]
        if not all(resultats):
            con.rollback()
            sys.exit("Écart entre fichier et table : chargement annulé.")
    print("Chargement terminé : couche brut prête.")


if __name__ == "__main__":
    main()
