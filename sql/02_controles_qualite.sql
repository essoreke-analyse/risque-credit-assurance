-- =============================================================================
-- 02_controles_qualite.sql
-- Étape 1.2 : mesurer la qualité des données de la couche brut, sans rien corriger.
--
-- Chaque contrôle compte les lignes concernées par un problème précis.
-- Les résultats sont rangés dans qualite.controles : une ligne par contrôle.
-- Ce tableau sert ensuite à décider de chaque règle de nettoyage (étape 1.3).
--
-- Familles de contrôles :
--   unicite    : doublons, identifiants répétés
--   integrite  : clés étrangères qui pointent vers une ligne absente
--   completude : valeurs manquantes
--   format     : valeur mal saisie (date, nombre, libellé)
--   validite   : valeur bien formée mais impossible
--   coherence  : contradiction entre deux colonnes d'une même ligne
-- =============================================================================

DROP SCHEMA IF EXISTS qualite CASCADE;
CREATE SCHEMA qualite;

-- Index sur les clés : sans eux, les contrôles d'intégrité comparent chaque ligne
-- à toute l'autre table et prennent plusieurs minutes.
CREATE INDEX IF NOT EXISTS ix_brut_clients_id ON brut.clients_profile (client_id);
CREATE INDEX IF NOT EXISTS ix_brut_apps_client ON brut.credit_applications (client_id);
CREATE INDEX IF NOT EXISTS ix_brut_apps_loan ON brut.credit_applications (loan_id);
CREATE INDEX IF NOT EXISTS ix_brut_remb_loan ON brut.loan_repayments (loan_id);
CREATE INDEX IF NOT EXISTS ix_brut_camp_client ON brut.insurance_cross_sell (client_id);

CREATE TABLE qualite.controles (
    table_source TEXT,
    famille      TEXT,
    controle     TEXT,
    nb_lignes    INTEGER,
    total_lignes INTEGER
);

-- Formes attendues, réutilisées par les contrôles
CREATE TEMP TABLE ref_regions (valeur TEXT);
INSERT INTO ref_regions VALUES
  ('Île-de-France'), ('Auvergne-Rhône-Alpes'), ('Nouvelle-Aquitaine'), ('Occitanie'), ('Hauts-de-France'),
  ('Grand Est'), ('Provence-Alpes-Côte d''Azur'), ('Pays de la Loire'), ('Normandie'), ('Bretagne'),
  ('Bourgogne-Franche-Comté'), ('Centre-Val de Loire'), ('Corse');

CREATE TEMP TABLE ref_emplois (valeur TEXT);
INSERT INTO ref_emplois VALUES ('CDI'), ('CDD'), ('Fonctionnaire'), ('Indépendant'), ('Retraité'), ('Sans emploi'), ('Étudiant');

CREATE TEMP TABLE ref_canaux (valeur TEXT);
INSERT INTO ref_canaux VALUES ('Email'), ('SMS'), ('Application mobile'), ('Téléphone'), ('Agence'), ('Courrier');

-- Un nombre bien formé : chiffres, éventuellement un signe et un point décimal
-- Une date ISO : AAAA-MM-JJ
-- (expressions régulières utilisées dans tous les contrôles de format)


-- -----------------------------------------------------------------------------
-- 1. clients_profile
-- -----------------------------------------------------------------------------
INSERT INTO qualite.controles
SELECT 'clients_profile', 'unicite', 'client_id présent plusieurs fois',
       count(*) - count(DISTINCT client_id), count(*) FROM brut.clients_profile;

-- Quasi-doublons : même profil complet sous deux identifiants différents
INSERT INTO qualite.controles
SELECT 'clients_profile', 'unicite', 'même profil enregistré sous plusieurs client_id',
       coalesce(sum(n - 1), 0), (SELECT count(*) FROM brut.clients_profile)
FROM (SELECT count(*) AS n
      FROM brut.clients_profile
      GROUP BY age, region, annual_income, employment_status, employment_seniority_years,
               housing_status, marital_status, nb_children, nb_products_held, digital_app_usage_score
      HAVING count(*) > 1) g;

INSERT INTO qualite.controles
SELECT 'clients_profile', 'completude', 'annual_income manquant',
       count(*) FILTER (WHERE annual_income IS NULL), count(*) FROM brut.clients_profile;

INSERT INTO qualite.controles
SELECT 'clients_profile', 'completude', 'digital_app_usage_score manquant',
       count(*) FILTER (WHERE digital_app_usage_score IS NULL), count(*) FROM brut.clients_profile;

INSERT INTO qualite.controles
SELECT 'clients_profile', 'format', 'annual_income saisi en texte (non numérique)',
       count(*) FILTER (WHERE annual_income !~ '^-?[0-9]+(\.[0-9]+)?$'), count(*) FROM brut.clients_profile;

INSERT INTO qualite.controles
SELECT 'clients_profile', 'format', 'client_since hors format AAAA-MM-JJ',
       count(*) FILTER (WHERE client_since !~ '^\d{4}-\d{2}-\d{2}$'), count(*) FROM brut.clients_profile;

INSERT INTO qualite.controles
SELECT 'clients_profile', 'format', 'region hors des 13 libellés officiels',
       count(*) FILTER (WHERE region NOT IN (SELECT valeur FROM ref_regions)), count(*) FROM brut.clients_profile;

INSERT INTO qualite.controles
SELECT 'clients_profile', 'format', 'employment_status hors des 7 libellés attendus',
       count(*) FILTER (WHERE employment_status NOT IN (SELECT valeur FROM ref_emplois)), count(*) FROM brut.clients_profile;

INSERT INTO qualite.controles
SELECT 'clients_profile', 'validite', 'age hors de 18 à 100 ans',
       count(*) FILTER (WHERE age ~ '^-?[0-9]+$' AND age::int NOT BETWEEN 18 AND 100), count(*) FROM brut.clients_profile;


-- -----------------------------------------------------------------------------
-- 2. credit_applications
-- -----------------------------------------------------------------------------
INSERT INTO qualite.controles
SELECT 'credit_applications', 'unicite', 'ligne entièrement identique à une autre',
       count(*) - (SELECT count(*) FROM (SELECT DISTINCT * FROM brut.credit_applications) d), count(*)
FROM brut.credit_applications;

INSERT INTO qualite.controles
SELECT 'credit_applications', 'unicite', 'application_id présent plusieurs fois',
       count(*) - count(DISTINCT application_id), count(*) FROM brut.credit_applications;

INSERT INTO qualite.controles
SELECT 'credit_applications', 'integrite', 'client_id absent de clients_profile',
       count(*) FILTER (WHERE NOT EXISTS (SELECT 1 FROM brut.clients_profile c WHERE c.client_id = a.client_id)),
       count(*)
FROM brut.credit_applications a;

INSERT INTO qualite.controles
SELECT 'credit_applications', 'completude', 'debt_to_income_ratio manquant',
       count(*) FILTER (WHERE debt_to_income_ratio IS NULL), count(*) FROM brut.credit_applications;

INSERT INTO qualite.controles
SELECT 'credit_applications', 'format', 'application_date hors format AAAA-MM-JJ',
       count(*) FILTER (WHERE application_date !~ '^\d{4}-\d{2}-\d{2}$'), count(*) FROM brut.credit_applications;

INSERT INTO qualite.controles
SELECT 'credit_applications', 'validite', 'loan_term_months négatif ou nul',
       count(*) FILTER (WHERE loan_term_months::numeric <= 0), count(*) FROM brut.credit_applications;

-- Montant aberrant : plus de 3 fois le 99e centile des montants du même type de crédit
INSERT INTO qualite.controles
SELECT 'credit_applications', 'validite', 'loan_amount > 3 fois le 99e centile de son type',
       count(*) FILTER (WHERE a.loan_amount::numeric > 3 * p.p99), count(*)
FROM brut.credit_applications a
JOIN (SELECT loan_type, percentile_cont(0.99) WITHIN GROUP (ORDER BY loan_amount::numeric) AS p99
      FROM brut.credit_applications GROUP BY loan_type) p USING (loan_type);

INSERT INTO qualite.controles
SELECT 'credit_applications', 'validite', 'interest_rate inférieur à 0,5 (taux saisi en décimal ?)',
       count(*) FILTER (WHERE interest_rate::numeric < 0.5), count(*) FROM brut.credit_applications;

INSERT INTO qualite.controles
SELECT 'credit_applications', 'coherence', 'décision et loan_id contradictoires',
       count(*) FILTER (WHERE (decision = 'Accepté' AND loan_id IS NULL) OR (decision = 'Refusé' AND loan_id IS NOT NULL)),
       count(*)
FROM brut.credit_applications;


-- -----------------------------------------------------------------------------
-- 3. loan_repayments
-- -----------------------------------------------------------------------------
INSERT INTO qualite.controles
SELECT 'loan_repayments', 'unicite', 'repayment_id présent plusieurs fois',
       count(*) - count(DISTINCT repayment_id), count(*) FROM brut.loan_repayments;

INSERT INTO qualite.controles
SELECT 'loan_repayments', 'integrite', 'loan_id absent des crédits accordés',
       count(*) FILTER (WHERE NOT EXISTS (SELECT 1 FROM brut.credit_applications a WHERE a.loan_id = r.loan_id)),
       count(*)
FROM brut.loan_repayments r;

INSERT INTO qualite.controles
SELECT 'loan_repayments', 'format', 'amount_paid non numérique (virgule décimale)',
       count(*) FILTER (WHERE amount_paid !~ '^-?[0-9]+(\.[0-9]+)?$'), count(*) FROM brut.loan_repayments;

INSERT INTO qualite.controles
SELECT 'loan_repayments', 'coherence', 'échéance payée sans date de paiement',
       count(*) FILTER (WHERE payment_status IN ('Payé à l''échéance', 'Payé en retard') AND payment_date IS NULL),
       count(*)
FROM brut.loan_repayments;


-- -----------------------------------------------------------------------------
-- 4. insurance_cross_sell
-- -----------------------------------------------------------------------------
INSERT INTO qualite.controles
SELECT 'insurance_cross_sell', 'unicite', 'campaign_id présent plusieurs fois',
       count(*) - count(DISTINCT campaign_id), count(*) FROM brut.insurance_cross_sell;

INSERT INTO qualite.controles
SELECT 'insurance_cross_sell', 'integrite', 'client_id absent de clients_profile',
       count(*) FILTER (WHERE NOT EXISTS (SELECT 1 FROM brut.clients_profile c WHERE c.client_id = s.client_id)),
       count(*)
FROM brut.insurance_cross_sell s;

INSERT INTO qualite.controles
SELECT 'insurance_cross_sell', 'completude', 'contact_channel manquant',
       count(*) FILTER (WHERE contact_channel IS NULL), count(*) FROM brut.insurance_cross_sell;

INSERT INTO qualite.controles
SELECT 'insurance_cross_sell', 'completude', 'estimated_annual_premium manquant',
       count(*) FILTER (WHERE estimated_annual_premium IS NULL), count(*) FROM brut.insurance_cross_sell;

INSERT INTO qualite.controles
SELECT 'insurance_cross_sell', 'format', 'contact_channel hors des 6 libellés attendus',
       count(*) FILTER (WHERE contact_channel NOT IN (SELECT valeur FROM ref_canaux)), count(*) FROM brut.insurance_cross_sell;

INSERT INTO qualite.controles
SELECT 'insurance_cross_sell', 'validite', 'estimated_annual_premium négative ou nulle',
       count(*) FILTER (WHERE estimated_annual_premium::numeric <= 0), count(*) FROM brut.insurance_cross_sell;


-- -----------------------------------------------------------------------------
-- Vue de synthèse : le tableau à lire
-- -----------------------------------------------------------------------------
CREATE VIEW qualite.synthese AS
SELECT table_source, famille, controle, nb_lignes, total_lignes,
       round(100.0 * nb_lignes / nullif(total_lignes, 0), 2) AS pct_lignes
FROM qualite.controles
ORDER BY table_source, famille, nb_lignes DESC;
