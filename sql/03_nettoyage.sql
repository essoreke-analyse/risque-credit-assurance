-- =============================================================================
-- 03_nettoyage.sql
-- Étape 1.3 : appliquer les règles de docs/journal_nettoyage.md et construire
-- la couche « propre », typée, avec clés primaires et étrangères.
--
-- La couche brut n'est jamais modifiée. Chaque règle porte son identifiant
-- du journal (C1, A6, S3…) et le nombre de lignes corrigées est consigné dans
-- qualite.journal_corrections.
-- =============================================================================

DROP SCHEMA IF EXISTS propre CASCADE;
CREATE SCHEMA propre;

DROP TABLE IF EXISTS qualite.journal_corrections, qualite.quarantaine, qualite.correspondance_clients,
                     qualite.map_regions, qualite.map_emplois, qualite.map_canaux;

CREATE TABLE qualite.journal_corrections (regle TEXT, table_source TEXT, description TEXT, nb_lignes INTEGER);
CREATE TABLE qualite.quarantaine (table_source TEXT, identifiant TEXT, motif TEXT);

-- Conversion de date : accepte AAAA-MM-JJ et JJ/MM/AAAA, renvoie NULL sinon
CREATE FUNCTION propre.en_date(x TEXT) RETURNS DATE LANGUAGE sql IMMUTABLE AS $$
  SELECT CASE WHEN x ~ '^\d{4}-\d{2}-\d{2}$' THEN to_date(x, 'YYYY-MM-DD')
              WHEN x ~ '^\d{2}/\d{2}/\d{4}$' THEN to_date(x, 'DD/MM/YYYY') END
$$;


-- -----------------------------------------------------------------------------
-- Tables de correspondance (règles C5, C6, S2)
-- La clé est la valeur saisie en minuscules, sans espaces en début et en fin.
-- -----------------------------------------------------------------------------
CREATE TABLE qualite.map_regions (saisie TEXT PRIMARY KEY, officiel TEXT NOT NULL);
INSERT INTO qualite.map_regions VALUES
  ('île-de-france', 'Île-de-France'), ('ile-de-france', 'Île-de-France'), ('ile de france', 'Île-de-France'), ('idf', 'Île-de-France'),
  ('auvergne-rhône-alpes', 'Auvergne-Rhône-Alpes'), ('auvergne rhone alpes', 'Auvergne-Rhône-Alpes'), ('ara', 'Auvergne-Rhône-Alpes'),
  ('provence-alpes-côte d''azur', 'Provence-Alpes-Côte d''Azur'), ('provence alpes cote d''azur', 'Provence-Alpes-Côte d''Azur'),
  ('paca', 'Provence-Alpes-Côte d''Azur'),
  ('hauts-de-france', 'Hauts-de-France'), ('hauts de france', 'Hauts-de-France'),
  ('nouvelle-aquitaine', 'Nouvelle-Aquitaine'), ('nouvelle aquitaine', 'Nouvelle-Aquitaine'),
  ('grand est', 'Grand Est'), ('grand-est', 'Grand Est'),
  ('occitanie', 'Occitanie'), ('pays de la loire', 'Pays de la Loire'), ('normandie', 'Normandie'), ('bretagne', 'Bretagne'),
  ('bourgogne-franche-comté', 'Bourgogne-Franche-Comté'), ('centre-val de loire', 'Centre-Val de Loire'), ('corse', 'Corse');

CREATE TABLE qualite.map_emplois (saisie TEXT PRIMARY KEY, officiel TEXT NOT NULL);
INSERT INTO qualite.map_emplois VALUES
  ('cdi', 'CDI'), ('c.d.i.', 'CDI'), ('cdd', 'CDD'), ('fonctionnaire', 'Fonctionnaire'),
  ('indépendant', 'Indépendant'), ('independant', 'Indépendant'), ('travailleur indépendant', 'Indépendant'),
  ('retraité', 'Retraité'), ('retraite', 'Retraité'), ('sans emploi', 'Sans emploi'), ('étudiant', 'Étudiant');

CREATE TABLE qualite.map_canaux (saisie TEXT PRIMARY KEY, officiel TEXT NOT NULL);
INSERT INTO qualite.map_canaux VALUES
  ('email', 'Email'), ('e-mail', 'Email'), ('mail', 'Email'),
  ('sms', 'SMS'),
  ('application mobile', 'Application mobile'), ('appli mobile', 'Application mobile'), ('app', 'Application mobile'),
  ('mobile', 'Application mobile'),
  ('téléphone', 'Téléphone'), ('telephone', 'Téléphone'), ('tel', 'Téléphone'), ('tél.', 'Téléphone'),
  ('agence', 'Agence'), ('en agence', 'Agence'),
  ('courrier', 'Courrier'), ('postal', 'Courrier');


-- -----------------------------------------------------------------------------
-- 1. Clients
-- -----------------------------------------------------------------------------
-- C1 : même profil sous plusieurs identifiants. Le client conservé (« maître ») est
-- celui dont la relation est la plus ancienne ; à égalité, le plus petit identifiant.
CREATE TABLE qualite.correspondance_clients AS
SELECT client_id::bigint AS client_id,
       first_value(client_id::bigint) OVER (
           PARTITION BY age, region, annual_income, employment_status, employment_seniority_years,
                        housing_status, marital_status, nb_children, nb_products_held, digital_app_usage_score
           ORDER BY propre.en_date(client_since), client_id::bigint) AS client_id_maitre
FROM brut.clients_profile;
CREATE UNIQUE INDEX ON qualite.correspondance_clients (client_id);

INSERT INTO qualite.journal_corrections
SELECT 'C1', 'clients_profile', 'doublon rattaché au client le plus ancien', count(*)
FROM qualite.correspondance_clients WHERE client_id <> client_id_maitre;

CREATE TABLE propre.clients_profile AS
SELECT b.client_id::bigint                                                       AS client_id,
       CASE WHEN b.age::int BETWEEN 18 AND 100 THEN b.age::int END                 AS age,                      -- C7
       r.officiel                                                                AS region,                   -- C5
       NULLIF(regexp_replace(b.annual_income, '[^0-9.]', '', 'g'), '')::numeric   AS annual_income,            -- C2
       e.officiel                                                                AS employment_status,        -- C6
       b.employment_seniority_years::numeric                                     AS employment_seniority_years,
       b.housing_status,
       b.marital_status,
       b.nb_children::int                                                        AS nb_children,
       b.tenure_years::numeric                                                   AS tenure_years,
       propre.en_date(b.client_since)                                            AS client_since,             -- C4
       b.nb_products_held::int                                                   AS nb_products_held,
       b.digital_app_usage_score::numeric::int                                   AS digital_app_usage_score,
       (b.annual_income IS NULL)                                                 AS revenu_manquant,          -- C3
       NOT (b.age::int BETWEEN 18 AND 100)                                       AS age_inconnu,              -- C7
       (b.digital_app_usage_score IS NULL)                                       AS score_digital_manquant    -- C8
FROM brut.clients_profile b
JOIN qualite.correspondance_clients m ON m.client_id = b.client_id::bigint AND m.client_id = m.client_id_maitre
LEFT JOIN qualite.map_regions r ON r.saisie = lower(trim(b.region))
LEFT JOIN qualite.map_emplois e ON e.saisie = lower(trim(b.employment_status));

ALTER TABLE propre.clients_profile ADD PRIMARY KEY (client_id);

INSERT INTO qualite.journal_corrections
SELECT 'C2', 'clients_profile', 'revenu saisi en texte converti', count(*)
  FROM brut.clients_profile WHERE annual_income !~ '^-?[0-9]+(\.[0-9]+)?$'
UNION ALL SELECT 'C3', 'clients_profile', 'revenu manquant laissé inconnu', count(*) FILTER (WHERE revenu_manquant) FROM propre.clients_profile
UNION ALL SELECT 'C4', 'clients_profile', 'date d''entrée convertie depuis JJ/MM/AAAA', count(*)
  FROM brut.clients_profile WHERE client_since ~ '^\d{2}/\d{2}/\d{4}$'
UNION ALL SELECT 'C5', 'clients_profile', 'région ramenée au libellé officiel', count(*)
  FROM brut.clients_profile b JOIN qualite.map_regions r ON r.saisie = lower(trim(b.region)) WHERE b.region <> r.officiel
UNION ALL SELECT 'C6', 'clients_profile', 'statut d''emploi ramené au libellé attendu', count(*)
  FROM brut.clients_profile b JOIN qualite.map_emplois e ON e.saisie = lower(trim(b.employment_status)) WHERE b.employment_status <> e.officiel
UNION ALL SELECT 'C7', 'clients_profile', 'âge impossible remplacé par inconnu', count(*) FILTER (WHERE age_inconnu) FROM propre.clients_profile
UNION ALL SELECT 'C8', 'clients_profile', 'score digital manquant laissé inconnu', count(*) FILTER (WHERE score_digital_manquant) FROM propre.clients_profile;


-- -----------------------------------------------------------------------------
-- 2. Demandes de crédit
-- -----------------------------------------------------------------------------
-- A1, A2 : une seule ligne par demande (à égalité, les charges existantes les plus faibles)
CREATE TEMP TABLE apps_uniques AS
SELECT DISTINCT ON (application_id::bigint) *
FROM brut.credit_applications
ORDER BY application_id::bigint, existing_monthly_debt::numeric;

INSERT INTO qualite.journal_corrections
SELECT 'A1', 'credit_applications', 'ligne en double retirée',
       (SELECT count(*) FROM brut.credit_applications) - (SELECT count(*) FROM (SELECT DISTINCT * FROM brut.credit_applications) d)
UNION ALL
SELECT 'A2', 'credit_applications', 'version en double d''une demande retirée',
       (SELECT count(*) FROM (SELECT DISTINCT * FROM brut.credit_applications) d) - (SELECT count(*) FROM apps_uniques);

-- A8 : demandes d'un client inexistant, mises en quarantaine
INSERT INTO qualite.quarantaine
SELECT 'credit_applications', a.application_id, 'client inexistant'
FROM apps_uniques a LEFT JOIN qualite.correspondance_clients m ON m.client_id = a.client_id::bigint
WHERE m.client_id IS NULL;

-- 99e centile des montants par type de crédit, pour repérer les montants aberrants (A6)
CREATE TEMP TABLE p99_montants AS
SELECT loan_type, percentile_cont(0.99) WITHIN GROUP (ORDER BY loan_amount::numeric) AS p99
FROM apps_uniques GROUP BY loan_type;

CREATE TABLE propre.credit_applications AS
WITH base AS (
  SELECT a.*,
         m.client_id_maitre,
         abs(a.loan_term_months::int)                                                      AS duree,       -- A4
         CASE WHEN a.interest_rate::numeric < 0.5 THEN a.interest_rate::numeric * 100
              ELSE a.interest_rate::numeric END                                             AS taux,        -- A5
         a.loan_amount::numeric > 3 * p.p99                                                AS montant_aberrant
  FROM apps_uniques a
  JOIN qualite.correspondance_clients m ON m.client_id = a.client_id::bigint                              -- exclut A8
  JOIN p99_montants p USING (loan_type)
)
SELECT b.application_id::bigint                         AS application_id,
       b.client_id_maitre                               AS client_id,
       b.loan_id::bigint                                AS loan_id,
       propre.en_date(b.application_date)               AS application_date,                                -- A3
       b.loan_type,
       b.application_channel,
       CASE WHEN NOT b.montant_aberrant THEN b.loan_amount::numeric
            WHEN b.decision = 'Accepté'                                                                     -- A6
              THEN round(b.monthly_payment::numeric * (1 - power(1 + b.taux / 1200, -b.duree)) / (b.taux / 1200), -2)
       END                                              AS loan_amount,
       b.duree                                          AS loan_term_months,
       b.taux                                           AS interest_rate,
       b.monthly_payment::numeric                       AS monthly_payment,
       b.down_payment::numeric                          AS down_payment,
       b.property_value::numeric                        AS property_value,
       b.nb_existing_loans::int                         AS nb_existing_loans,
       b.existing_monthly_debt::numeric                 AS existing_monthly_debt,
       CASE WHEN b.debt_to_income_ratio IS NOT NULL THEN b.debt_to_income_ratio::numeric
            WHEN b.decision = 'Accepté' AND b.loan_type <> 'Immobilier' AND c.annual_income > 0                 -- A7
              THEN round((b.monthly_payment::numeric + b.existing_monthly_debt::numeric) / (c.annual_income / 12), 4)
       END                                              AS debt_to_income_ratio,
       b.late_payments_12m::int                         AS late_payments_12m,
       b.overdraft_days_6m::int                         AS overdraft_days_6m,
       b.ficp_flag::int                                 AS ficp_flag,
       b.decision,
       NULLIF(b.refusal_reason, '')                     AS refusal_reason,
       b.montant_aberrant                               AS montant_corrige,
       (b.debt_to_income_ratio IS NULL)                 AS taux_effort_absent_a_l_origine
FROM base b
LEFT JOIN propre.clients_profile c ON c.client_id = b.client_id_maitre;

ALTER TABLE propre.credit_applications ADD PRIMARY KEY (application_id);
ALTER TABLE propre.credit_applications ADD UNIQUE (loan_id);
ALTER TABLE propre.credit_applications ADD FOREIGN KEY (client_id) REFERENCES propre.clients_profile (client_id);

INSERT INTO qualite.journal_corrections
SELECT 'A3', 'credit_applications', 'date convertie depuis JJ/MM/AAAA', count(*)
  FROM apps_uniques WHERE application_date ~ '^\d{2}/\d{2}/\d{4}$'
UNION ALL SELECT 'A4', 'credit_applications', 'durée négative remise en positif', count(*)
  FROM apps_uniques WHERE loan_term_months::int < 0
UNION ALL SELECT 'A5', 'credit_applications', 'taux saisi en décimal multiplié par 100', count(*)
  FROM apps_uniques WHERE interest_rate::numeric < 0.5
UNION ALL SELECT 'A6', 'credit_applications', 'montant aberrant recalculé (accordé)', count(*)
  FROM propre.credit_applications WHERE montant_corrige AND loan_amount IS NOT NULL
UNION ALL SELECT 'A6', 'credit_applications', 'montant aberrant laissé inconnu (refusé)', count(*)
  FROM propre.credit_applications WHERE montant_corrige AND loan_amount IS NULL
UNION ALL SELECT 'A7', 'credit_applications', 'taux d''effort recalculé', count(*)
  FROM propre.credit_applications WHERE taux_effort_absent_a_l_origine AND debt_to_income_ratio IS NOT NULL
UNION ALL SELECT 'A7', 'credit_applications', 'taux d''effort laissé inconnu', count(*)
  FROM propre.credit_applications WHERE debt_to_income_ratio IS NULL
UNION ALL SELECT 'A8', 'credit_applications', 'demande mise en quarantaine (client inexistant)', count(*)
  FROM qualite.quarantaine WHERE table_source = 'credit_applications';


-- -----------------------------------------------------------------------------
-- 3. Remboursements
-- -----------------------------------------------------------------------------
-- Les échéances d'un crédit mis en quarantaine (A8) suivent leur crédit en quarantaine
INSERT INTO qualite.quarantaine
SELECT DISTINCT 'loan_repayments', r.loan_id, 'crédit en quarantaine (client inexistant)'
FROM brut.loan_repayments r
WHERE NOT EXISTS (SELECT 1 FROM propre.credit_applications a WHERE a.loan_id = r.loan_id::bigint);

CREATE TABLE propre.loan_repayments AS
SELECT repayment_id::bigint                         AS repayment_id,
       loan_id::bigint                              AS loan_id,
       installment_number::int                      AS installment_number,
       due_date::date                               AS due_date,
       amount_due::numeric                          AS amount_due,
       replace(amount_paid, ',', '.')::numeric      AS amount_paid,                                         -- R2
       payment_date::date                           AS payment_date,
       payment_status,
       (payment_status IN ('Payé à l''échéance', 'Payé en retard') AND payment_date IS NULL) AS date_paiement_inconnue  -- R3
FROM (SELECT DISTINCT ON (repayment_id::bigint) * FROM brut.loan_repayments                               -- R1
      ORDER BY repayment_id::bigint, payment_date NULLS LAST) r
WHERE EXISTS (SELECT 1 FROM propre.credit_applications a WHERE a.loan_id = r.loan_id::bigint);

ALTER TABLE propre.loan_repayments ADD PRIMARY KEY (repayment_id);
ALTER TABLE propre.loan_repayments ADD UNIQUE (loan_id, installment_number);
ALTER TABLE propre.loan_repayments ADD FOREIGN KEY (loan_id) REFERENCES propre.credit_applications (loan_id);

INSERT INTO qualite.journal_corrections
SELECT 'R1', 'loan_repayments', 'échéance en double retirée',
       (SELECT count(*) - count(DISTINCT repayment_id) FROM brut.loan_repayments)
UNION ALL SELECT 'A8', 'loan_repayments', 'crédits dont les échéances suivent la quarantaine', count(*)
  FROM qualite.quarantaine WHERE table_source = 'loan_repayments'
UNION ALL SELECT 'R2', 'loan_repayments', 'montant payé converti depuis la virgule décimale', count(*)
  FROM brut.loan_repayments WHERE amount_paid LIKE '%,%'
UNION ALL SELECT 'R3', 'loan_repayments', 'échéance payée dont la date reste inconnue', count(*)
  FROM propre.loan_repayments WHERE date_paiement_inconnue;


-- -----------------------------------------------------------------------------
-- 4. Contacts d'assurance
-- -----------------------------------------------------------------------------
CREATE TEMP TABLE camp_uniques AS SELECT DISTINCT * FROM brut.insurance_cross_sell;                     -- S1

INSERT INTO qualite.quarantaine                                                                          -- S6
SELECT 'insurance_cross_sell', s.campaign_id, 'client inexistant'
FROM camp_uniques s LEFT JOIN qualite.correspondance_clients m ON m.client_id = s.client_id::bigint
WHERE m.client_id IS NULL;

CREATE TABLE propre.insurance_cross_sell AS
SELECT s.campaign_id::bigint                                AS campaign_id,
       m.client_id_maitre                                   AS client_id,
       s.campaign_code,
       s.insurance_product,
       coalesce(c.officiel, 'Non renseigné')                AS contact_channel,                             -- S2, S3
       s.campaign_date::date                                AS campaign_date,
       abs(s.estimated_annual_premium::numeric)             AS estimated_annual_premium,                    -- S4
       s.subscribed_flag::int                               AS subscribed_flag,
       (s.estimated_annual_premium IS NULL)                 AS prime_manquante                              -- S5
FROM camp_uniques s
JOIN qualite.correspondance_clients m ON m.client_id = s.client_id::bigint
LEFT JOIN qualite.map_canaux c ON c.saisie = lower(trim(s.contact_channel));

ALTER TABLE propre.insurance_cross_sell ADD PRIMARY KEY (campaign_id);
ALTER TABLE propre.insurance_cross_sell ADD FOREIGN KEY (client_id) REFERENCES propre.clients_profile (client_id);

INSERT INTO qualite.journal_corrections
SELECT 'S1', 'insurance_cross_sell', 'ligne en double retirée',
       (SELECT count(*) FROM brut.insurance_cross_sell) - (SELECT count(*) FROM camp_uniques)
UNION ALL SELECT 'S2', 'insurance_cross_sell', 'canal ramené au libellé attendu', count(*)
  FROM camp_uniques s JOIN qualite.map_canaux c ON c.saisie = lower(trim(s.contact_channel)) WHERE s.contact_channel <> c.officiel
UNION ALL SELECT 'S3', 'insurance_cross_sell', 'canal manquant classé « Non renseigné »', count(*)
  FROM propre.insurance_cross_sell WHERE contact_channel = 'Non renseigné'
UNION ALL SELECT 'S4', 'insurance_cross_sell', 'prime négative remise en positif', count(*)
  FROM camp_uniques WHERE estimated_annual_premium::numeric < 0
UNION ALL SELECT 'S5', 'insurance_cross_sell', 'prime manquante laissée inconnue', count(*)
  FROM propre.insurance_cross_sell WHERE prime_manquante
UNION ALL SELECT 'S6', 'insurance_cross_sell', 'contact mis en quarantaine (client inexistant)', count(*)
  FROM qualite.quarantaine WHERE table_source = 'insurance_cross_sell';
