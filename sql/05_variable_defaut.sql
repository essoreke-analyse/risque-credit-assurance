-- =============================================================================
-- 05_variable_defaut.sql
-- Étape 2 : construire la variable de défaut à partir des remboursements.
--
-- Définition (cahier des charges) :
--   un crédit est en défaut s'il compte au moins 3 échéances consécutives impayées
--   (impayé ou paiement partiel, soit 90 jours de retard) parmi ses 12 premières échéances.
--
-- Fenêtre d'observation :
--   seuls les crédits qui ont au moins 12 échéances observées au 31/12/2025 reçoivent
--   une valeur de défaut. Les crédits plus récents n'ont pas encore eu le temps de
--   faire défaut : leur valeur reste inconnue (NULL), et ils sont exclus des modèles.
--
-- Résultat : analytique.defaut_credits, une ligne par crédit accordé.
-- (Le schéma s'appelle « analytique » : « analyse » est un mot réservé de PostgreSQL.)
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS analytique;
DROP TABLE IF EXISTS analytique.defaut_credits CASCADE;

CREATE TABLE analytique.defaut_credits AS
WITH echeances AS (
  -- les 12 premières échéances de chaque crédit, avec un indicateur d'impayé
  SELECT loan_id, installment_number,
         (payment_status IN ('Impayé', 'Paiement partiel'))::int AS impaye
  FROM propre.loan_repayments
  WHERE installment_number <= 12
),
series AS (
  -- Technique des « îlots » : dans une suite d'impayés consécutifs, l'écart entre le
  -- numéro d'échéance et le rang parmi les impayés reste constant. Cet écart identifie
  -- chaque série d'impayés consécutifs.
  SELECT loan_id, installment_number,
         installment_number - row_number() OVER (PARTITION BY loan_id ORDER BY installment_number) AS serie
  FROM echeances
  WHERE impaye = 1
),
longueurs AS (
  SELECT loan_id, serie, count(*) AS longueur, min(installment_number) AS premiere_echeance
  FROM series
  GROUP BY loan_id, serie
),
par_credit AS (
  SELECT loan_id,
         max(longueur) AS plus_longue_serie_impayes,
         min(premiere_echeance) FILTER (WHERE longueur >= 3) AS echeance_entree_defaut
  FROM longueurs
  GROUP BY loan_id
),
observation AS (
  SELECT loan_id, max(installment_number) AS nb_echeances_observees
  FROM propre.loan_repayments
  GROUP BY loan_id
)
SELECT a.loan_id,
       a.application_id,
       a.client_id,
       a.loan_type,
       a.application_date,
       extract(year FROM a.application_date)::int                AS millesime,
       coalesce(o.nb_echeances_observees, 0)                     AS nb_echeances_observees,
       coalesce(o.nb_echeances_observees, 0) >= 12               AS fenetre_complete,
       coalesce(p.plus_longue_serie_impayes, 0)                  AS plus_longue_serie_impayes,
       p.echeance_entree_defaut,
       CASE WHEN coalesce(o.nb_echeances_observees, 0) < 12 THEN NULL
            WHEN p.echeance_entree_defaut IS NOT NULL THEN 1
            ELSE 0 END                                           AS defaut_12m
FROM propre.credit_applications a
LEFT JOIN observation o ON o.loan_id = a.loan_id
LEFT JOIN par_credit p  ON p.loan_id = a.loan_id
WHERE a.decision = 'Accepté';

ALTER TABLE analytique.defaut_credits ADD PRIMARY KEY (loan_id);


-- -----------------------------------------------------------------------------
-- Vues d'analyse
-- -----------------------------------------------------------------------------
-- Qui entre dans l'échantillon de modélisation, et pourquoi les autres en sortent
CREATE VIEW analytique.v_perimetre AS
SELECT CASE WHEN fenetre_complete THEN 'Fenêtre de 12 mois complète : retenu'
            ELSE 'Moins de 12 échéances observées : exclu' END AS statut,
       count(*) AS nb_credits,
       min(application_date) AS premiere_demande,
       max(application_date) AS derniere_demande
FROM analytique.defaut_credits
GROUP BY 1;

-- Taux de défaut global et par type de crédit
CREATE VIEW analytique.v_defaut_par_type AS
SELECT coalesce(loan_type, 'Tous types') AS loan_type,
       count(*) AS nb_credits,
       sum(defaut_12m) AS nb_defauts,
       round(100.0 * avg(defaut_12m), 2) AS taux_defaut_pct
FROM analytique.defaut_credits
WHERE fenetre_complete
GROUP BY ROLLUP (loan_type)
ORDER BY loan_type = 'Tous types', taux_defaut_pct DESC;

-- Taux de défaut par millésime (année d'octroi) : l'effet de la conjoncture
CREATE VIEW analytique.v_defaut_par_millesime AS
SELECT millesime,
       count(*) AS nb_credits,
       sum(defaut_12m) AS nb_defauts,
       round(100.0 * avg(defaut_12m), 2) AS taux_defaut_pct
FROM analytique.defaut_credits
WHERE fenetre_complete
GROUP BY millesime
ORDER BY millesime;

-- À quelle échéance les crédits entrent en défaut
CREATE VIEW analytique.v_entree_en_defaut AS
SELECT echeance_entree_defaut, count(*) AS nb_defauts
FROM analytique.defaut_credits
WHERE defaut_12m = 1
GROUP BY echeance_entree_defaut
ORDER BY echeance_entree_defaut;
