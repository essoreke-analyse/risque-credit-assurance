-- =============================================================================
-- 01_schema_brut.sql
-- Couche « brut » : les quatre fichiers chargés tels quels, sans aucune correction.
--
-- Toutes les colonnes sont en TEXT, volontairement :
--   * une date au format 05/04/2023, un montant écrit « 1 200 € » ou « 412,50 »
--     ne font pas échouer le chargement ;
--   * on garde une copie exacte de ce qui a été reçu, à laquelle on peut
--     toujours revenir pour vérifier une correction.
-- Les types (dates, nombres) seront posés à l'étape de nettoyage, couche « propre ».
-- =============================================================================

DROP SCHEMA IF EXISTS brut CASCADE;
CREATE SCHEMA brut;

CREATE TABLE brut.clients_profile (
    client_id                  TEXT,
    age                        TEXT,
    region                     TEXT,
    annual_income              TEXT,
    employment_status          TEXT,
    employment_seniority_years TEXT,
    housing_status             TEXT,
    marital_status             TEXT,
    nb_children                TEXT,
    tenure_years               TEXT,
    client_since               TEXT,
    nb_products_held           TEXT,
    digital_app_usage_score    TEXT
);

CREATE TABLE brut.credit_applications (
    application_id        TEXT,
    client_id             TEXT,
    loan_id               TEXT,
    application_date      TEXT,
    loan_type             TEXT,
    application_channel   TEXT,
    loan_amount           TEXT,
    loan_term_months      TEXT,
    interest_rate         TEXT,
    monthly_payment       TEXT,
    down_payment          TEXT,
    property_value        TEXT,
    nb_existing_loans     TEXT,
    existing_monthly_debt TEXT,
    debt_to_income_ratio  TEXT,
    late_payments_12m     TEXT,
    overdraft_days_6m     TEXT,
    ficp_flag             TEXT,
    decision              TEXT,
    refusal_reason        TEXT
);

CREATE TABLE brut.loan_repayments (
    repayment_id       TEXT,
    loan_id            TEXT,
    installment_number TEXT,
    due_date           TEXT,
    amount_due         TEXT,
    amount_paid        TEXT,
    payment_date       TEXT,
    payment_status     TEXT
);

CREATE TABLE brut.insurance_cross_sell (
    campaign_id              TEXT,
    client_id                TEXT,
    campaign_code            TEXT,
    insurance_product        TEXT,
    contact_channel          TEXT,
    campaign_date            TEXT,
    estimated_annual_premium TEXT,
    subscribed_flag          TEXT
);

-- Trace de chaque chargement : quel fichier, combien de lignes lues et chargées, quand.
CREATE TABLE brut.journal_chargement (
    fichier          TEXT,
    table_cible      TEXT,
    lignes_fichier   INTEGER,
    lignes_chargees  INTEGER,
    controle         TEXT,
    charge_le        TIMESTAMP DEFAULT now()
);
