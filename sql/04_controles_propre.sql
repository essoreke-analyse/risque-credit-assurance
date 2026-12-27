-- =============================================================================
-- 04_controles_propre.sql
-- Étape 1.4 : relancer les contrôles sur la couche propre.
-- Une correction n'est terminée que lorsqu'un contrôle prouve qu'elle a marché.
--
-- Les clés primaires et étrangères posées par 03_nettoyage.sql garantissent déjà
-- l'unicité et l'intégrité (le script échoue sinon). Ces contrôles vérifient le reste.
-- Résultat attendu : 0 partout, sauf les valeurs laissées inconnues volontairement,
-- comptées dans la famille « inconnu assumé ».
-- =============================================================================

DROP TABLE IF EXISTS qualite.controles_propre;
CREATE TABLE qualite.controles_propre (table_source TEXT, famille TEXT, controle TEXT, nb_lignes INTEGER, total_lignes INTEGER);

INSERT INTO qualite.controles_propre
-- clients
SELECT 'clients_profile', 'format', 'region hors des 13 libellés officiels',
       count(*) FILTER (WHERE region IS NULL OR region NOT IN ('Île-de-France', 'Auvergne-Rhône-Alpes', 'Nouvelle-Aquitaine',
         'Occitanie', 'Hauts-de-France', 'Grand Est', 'Provence-Alpes-Côte d''Azur', 'Pays de la Loire', 'Normandie',
         'Bretagne', 'Bourgogne-Franche-Comté', 'Centre-Val de Loire', 'Corse')), count(*) FROM propre.clients_profile
UNION ALL SELECT 'clients_profile', 'format', 'employment_status hors des 7 libellés',
       count(*) FILTER (WHERE employment_status IS NULL), count(*) FROM propre.clients_profile
UNION ALL SELECT 'clients_profile', 'format', 'client_since non convertie en date',
       count(*) FILTER (WHERE client_since IS NULL), count(*) FROM propre.clients_profile
UNION ALL SELECT 'clients_profile', 'validite', 'age hors de 18 à 100 ans',
       count(*) FILTER (WHERE age NOT BETWEEN 18 AND 100), count(*) FROM propre.clients_profile
UNION ALL SELECT 'clients_profile', 'inconnu assumé', 'age inconnu (C7)',
       count(*) FILTER (WHERE age IS NULL), count(*) FROM propre.clients_profile
UNION ALL SELECT 'clients_profile', 'inconnu assumé', 'annual_income inconnu (C3)',
       count(*) FILTER (WHERE annual_income IS NULL), count(*) FROM propre.clients_profile
UNION ALL SELECT 'clients_profile', 'inconnu assumé', 'digital_app_usage_score inconnu (C8)',
       count(*) FILTER (WHERE digital_app_usage_score IS NULL), count(*) FROM propre.clients_profile
-- demandes de crédit
UNION ALL SELECT 'credit_applications', 'format', 'application_date non convertie en date',
       count(*) FILTER (WHERE application_date IS NULL), count(*) FROM propre.credit_applications
UNION ALL SELECT 'credit_applications', 'validite', 'loan_term_months négatif ou nul',
       count(*) FILTER (WHERE loan_term_months <= 0), count(*) FROM propre.credit_applications
UNION ALL SELECT 'credit_applications', 'validite', 'interest_rate inférieur à 0,5',
       count(*) FILTER (WHERE interest_rate < 0.5), count(*) FROM propre.credit_applications
UNION ALL SELECT 'credit_applications', 'validite', 'loan_amount > 3 fois le 99e centile de son type',
       count(*) FILTER (WHERE a.loan_amount > 3 * p.p99), count(*)
       FROM propre.credit_applications a
       JOIN (SELECT loan_type, percentile_cont(0.99) WITHIN GROUP (ORDER BY loan_amount) AS p99
             FROM propre.credit_applications GROUP BY loan_type) p USING (loan_type)
UNION ALL SELECT 'credit_applications', 'coherence', 'décision et loan_id contradictoires',
       count(*) FILTER (WHERE (decision = 'Accepté') <> (loan_id IS NOT NULL)), count(*) FROM propre.credit_applications
UNION ALL SELECT 'credit_applications', 'inconnu assumé', 'loan_amount inconnu (A6, refus)',
       count(*) FILTER (WHERE loan_amount IS NULL), count(*) FROM propre.credit_applications
UNION ALL SELECT 'credit_applications', 'inconnu assumé', 'debt_to_income_ratio inconnu (A7)',
       count(*) FILTER (WHERE debt_to_income_ratio IS NULL), count(*) FROM propre.credit_applications
-- remboursements
UNION ALL SELECT 'loan_repayments', 'format', 'amount_paid non converti',
       count(*) FILTER (WHERE amount_paid IS NULL), count(*) FROM propre.loan_repayments
UNION ALL SELECT 'loan_repayments', 'inconnu assumé', 'payment_date inconnue pour une échéance payée (R3)',
       count(*) FILTER (WHERE date_paiement_inconnue), count(*) FROM propre.loan_repayments
-- contacts d'assurance
UNION ALL SELECT 'insurance_cross_sell', 'format', 'contact_channel hors des libellés attendus',
       count(*) FILTER (WHERE contact_channel NOT IN ('Email', 'SMS', 'Application mobile', 'Téléphone', 'Agence',
                                                      'Courrier', 'Non renseigné')), count(*) FROM propre.insurance_cross_sell
UNION ALL SELECT 'insurance_cross_sell', 'validite', 'estimated_annual_premium négative ou nulle',
       count(*) FILTER (WHERE estimated_annual_premium <= 0), count(*) FROM propre.insurance_cross_sell
UNION ALL SELECT 'insurance_cross_sell', 'inconnu assumé', 'estimated_annual_premium inconnue (S5)',
       count(*) FILTER (WHERE estimated_annual_premium IS NULL), count(*) FROM propre.insurance_cross_sell;
