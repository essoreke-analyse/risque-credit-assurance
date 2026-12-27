# Journal des règles de nettoyage

Ce journal fixe, pour chaque problème trouvé par les contrôles de qualité (`docs/rapport_qualite_brut.csv`), la règle appliquée et sa justification. Le script de nettoyage applique exactement ces règles, dans cet ordre.

## Principes

1. **La couche brut n'est jamais modifiée.** Les corrections produisent une nouvelle couche, `propre`, et on peut toujours comparer avant et après.
2. **On corrige quand la vraie valeur est connue ou se recalcule.** Une région écrite « IDF », un montant que la mensualité permet de retrouver.
3. **On déclare inconnue une valeur qu'on ne peut pas retrouver.** On ne devine jamais au moment du nettoyage : une valeur manquante sera traitée au moment de la modélisation, avec un indicateur qui garde la trace de son absence.
4. **On ne supprime pas une ligne valable.** Une ligne inutilisable (client inexistant) est mise de côté dans une table de quarantaine, avec son motif, et non effacée.
5. **Chaque règle est vérifiée.** Après le nettoyage, les mêmes contrôles sont relancés sur la couche propre et doivent tomber à zéro, sauf les valeurs volontairement laissées inconnues.

## Ordre d'application

Les doublons sont retirés en premier, pour ne pas corriger deux fois la même ligne. Les formats et les valeurs sont corrigés ensuite. Les clés étrangères sont vérifiées en dernier, une fois les identifiants clients consolidés.

## Règles

### clients_profile (20 140 lignes brutes)

| Règle | Problème | Lignes | Règle appliquée | Justification |
|---|---|---|---|---|
| C1 | Même profil enregistré sous deux `client_id` | 140 | On garde le client le plus ancien (date d'entrée en relation la plus ancienne). Une table de correspondance `qualite.correspondance_clients` relie l'identifiant en double au client conservé, et toutes les clés étrangères sont réécrites avec elle. | Un même client compté deux fois fausse les effectifs et les taux. La relation la plus ancienne porte l'historique réel. |
| C2 | `annual_income` saisi en texte (« 32 400 € ») | 232 | Espaces et symbole € retirés, valeur convertie en nombre. | La valeur est lisible : il s'agit d'un format, pas d'une donnée fausse. |
| C3 | `annual_income` manquant | 503 | Laissé inconnu. Imputation au moment de la modélisation (médiane par statut d'emploi et tranche d'âge), avec un indicateur « revenu manquant ». | Le revenu ne se recalcule pas à partir des autres colonnes. On vérifiera alors si son absence est liée au défaut. |
| C4 | `client_since` au format JJ/MM/AAAA | 1 206 | Converti en date à partir des deux formats. | Le premier nombre va jusqu'à 31 : c'est bien le jour, au format français, et non le mois. |
| C5 | `region` hors des 13 libellés officiels | 527 | Table de correspondance écrite à la main (`IDF` → Île-de-France, `PACA` → Provence-Alpes-Côte d'Azur…), après suppression des espaces en début et en fin. | Les abréviations ne se devinent pas par une règle automatique ; la table se relit et se vérifie. |
| C6 | `employment_status` hors des 7 libellés | 287 | Table de correspondance (`cdi`, `C.D.I.` → CDI ; `retraite` → Retraité ; `Travailleur indépendant` → Indépendant…). | Même logique que les régions. |
| C7 | `age` impossible (7, 12, 0, -1, 999) | 18 | Remplacé par une valeur inconnue. | 0, -1 et 999 sont des codes de saisie ; un mineur ne peut pas être client emprunteur. Aucune date de naissance ne permet de retrouver l'âge réel. |
| C8 | `digital_app_usage_score` manquant | 201 | Laissé inconnu, traité au moment de la modélisation avec un indicateur. | Aucune autre colonne ne permet de le retrouver. |

### credit_applications (30 300 lignes brutes)

| Règle | Problème | Lignes | Règle appliquée | Justification |
|---|---|---|---|---|
| A1 | Ligne entièrement identique à une autre | 200 | Une seule ligne conservée. | Double chargement : aucune information perdue. |
| A2 | Même `application_id` avec une petite différence | 100 | Une seule ligne conservée : celle dont les charges existantes sont les plus faibles. L'écart (1 € de charges mensuelles) est consigné. | Une demande n'existe qu'une fois. Un écart de 1 € n'a aucun effet sur l'analyse ; la règle est arbitraire mais reproductible. |
| A3 | `application_date` au format JJ/MM/AAAA | 1 512 | Converti en date à partir des deux formats. | Même vérification que C4. |
| A4 | `loan_term_months` négatif | 15 | Valeur absolue retenue. | Les valeurs (-24, -36, -180…) sont exactement des durées standard de leur type de crédit : erreur de signe. |
| A5 | `interest_rate` inférieur à 0,5 | 61 | Multiplié par 100. | 0,0397 est un taux de 3,97 % saisi en décimal ; une fois corrigé, il retombe dans la fourchette de son type de crédit et de son année. |
| A6 | `loan_amount` aberrant (plus de 3 fois le 99e centile de son type) | 24 | **Crédit accordé :** montant recalculé à partir de la mensualité, du taux et de la durée (formule de l'annuité). **Crédit refusé :** montant déclaré inconnu. | Pour un crédit accordé, la mensualité permet de retrouver le montant exact. Un refus n'a pas de mensualité : on ne peut pas vérifier le montant, donc on ne le devine pas. |
| A7 | `debt_to_income_ratio` manquant | 907 | **Crédit accordé hors immobilier, revenu connu :** recalculé = (mensualité + charges existantes) / (revenu annuel / 12). **Autres cas :** laissé inconnu, avec un indicateur. | La formule reproduit exactement tous les taux d'effort connus de ces crédits. Pour l'immobilier, le revenu du foyer (co-emprunteur) n'est pas dans les données ; pour un refus, la mensualité manque. |
| A8 | `client_id` absent de `clients_profile` | 90 | Demande mise en quarantaine (`qualite.quarantaine`, motif « client inexistant »), exclue des modèles. Les échéances des crédits concernés (71 crédits accordés) suivent leur crédit en quarantaine. | Sans profil client, il manque le revenu, l'âge et l'emploi : la demande ne peut pas être scorée. On la garde pour pouvoir la réintégrer si le client est retrouvé. |
| — | Demandes refusées (environ 25 %) | — | Conservées, avec leur décision. | Ce n'est pas une anomalie : elles servent à mesurer le biais de sélection du score. |

### loan_repayments (601 810 lignes brutes)

| Règle | Problème | Lignes | Règle appliquée | Justification |
|---|---|---|---|---|
| R1 | Même `repayment_id` présent deux fois (double chargement, parfois avec un format de montant ou une date différents) | 400 | Une seule ligne conservée par échéance : celle qui porte sa date de paiement. | Une échéance comptée deux fois fausserait le calcul du défaut. Les deux versions ont le même montant ; seule la saisie diffère. |
| R2 | `amount_paid` avec une virgule décimale (« 412,50 ») | 1 500 | Virgule remplacée par un point, valeur convertie en nombre. | Format français, valeur lisible. |
| R3 | Échéance payée sans date de paiement | 700 | Statut conservé, date laissée inconnue. Le retard en jours de ces échéances est inconnu. | Le défaut se calcule sur le statut (impayé ou non), pas sur la date : la règle n'a aucun effet sur la variable cible. |

### insurance_cross_sell (25 150 lignes brutes)

| Règle | Problème | Lignes | Règle appliquée | Justification |
|---|---|---|---|---|
| S1 | `campaign_id` présent plusieurs fois (lignes identiques) | 150 | Une seule ligne conservée. | Double chargement. |
| S2 | `contact_channel` hors des 6 libellés | 2 653 | Table de correspondance (`E-mail`, `mail` → Email ; `Tel`, `Tél.` → Téléphone ; `App`, `Mobile` → Application mobile ; `Postal` → Courrier…). | Même logique que les régions. « Mobile » désigne l'application, pas le téléphone : la table le précise. |
| S3 | `contact_channel` manquant | 1 002 | Catégorie « Non renseigné ». | Les contacts sans canal souscrivent comme les autres (13,2 % contre 12,5 %) : le canal manque au hasard. Remplacer par « Email » fausserait l'effet du canal, variable clé du score d'appétence. |
| S4 | `estimated_annual_premium` négative | 12 | Valeur absolue retenue. | Le montant, une fois positif, correspond aux primes du même produit : erreur de signe. |
| S5 | `estimated_annual_premium` manquante | 379 | Laissée inconnue. Imputée par la médiane du produit uniquement pour la simulation de gain de la campagne. | La prime n'entre pas dans le score d'appétence ; elle ne sert qu'à chiffrer le gain. |
| S6 | `client_id` absent de `clients_profile` | 60 | Contact mis en quarantaine, exclu des modèles. | Même logique que A8. |

## Contrôle final

Après le nettoyage, les contrôles de qualité sont relancés sur la couche `propre` (`sql/04_controles_propre.sql`). Les clés primaires et étrangères posées sur les tables propres garantissent en plus qu'il ne reste ni doublon ni clé orpheline : le script échouerait sinon. Résultat attendu : zéro doublon, zéro clé orpheline, zéro format ou libellé hors norme, zéro valeur impossible. Les seules valeurs manquantes restantes sont celles laissées inconnues volontairement (C3, C7, C8, A6 pour les refus, A7 hors recalcul, R3, S5), chacune comptée et signalée par un indicateur.
