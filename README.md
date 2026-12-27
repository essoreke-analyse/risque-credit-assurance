# Risque de crédit et appétence assurance en bancassurance

Projet en cours. Quels clients une banque doit-elle solliciter en priorité pour une offre d'assurance, de façon à vendre davantage tout en restant sur des clients à faible risque de défaut ?

Le projet construit deux scores, un score de risque de défaut et un score d'appétence à l'assurance, puis les croise dans une matrice de décision.

**Données :** synthétiques, générées pour reproduire les systèmes d'une banque de détail française (`generation/generer_donnees.py`, graine fixe). Aucun client ni établissement réel.

## Avancement

- [x] Cahier des charges
- [x] Génération des données
- [x] Étape 1 : qualité des données (chargement, 28 contrôles, 25 règles de nettoyage, contrôles sur la couche propre)
- [x] Étape 2 : variable de défaut (3 échéances impayées consécutives dans les 12 premiers mois)
- [ ] Étape 3 : score de risque
- [ ] Étape 4 : score d'appétence
- [ ] Étape 5 : matrice de décision
- [ ] Étape 6 : tableau de bord et restitution

## Reproduire

```bash
pip install -r requirements.txt
python generation/generer_donnees.py     # crée les 4 fichiers dans donnees/brutes
cp .env.exemple .env                     # puis renseigne ta connexion PostgreSQL
python pipeline/01_charger_brut.py       # charge les fichiers dans le schéma brut
python pipeline/02_controles_qualite.py  # mesure la qualité de la couche brut
python pipeline/03_nettoyer.py           # applique les règles et vérifie la couche propre
python pipeline/04_variable_defaut.py    # construit la variable de défaut et les premiers taux
```

## Structure

```
generation/   génération des données synthétiques
sql/          scripts SQL (schémas, contrôles, nettoyage, variable de défaut)
pipeline/     scripts Python qui exécutent chaque étape
donnees/      fichiers CSV (non versionnés, régénérables)
docs/         journal de qualité et documentation
```
