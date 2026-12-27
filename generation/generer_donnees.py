"""
Génération de données synthétiques de bancassurance : risque de crédit et appétence assurance.

Toutes les données sont fictives. Le script est reproductible (graine fixe).
Sorties :
  donnees/clients_profile.csv
  donnees/credit_applications.csv
  donnees/loan_repayments.csv
  donnees/insurance_cross_sell.csv
  corrige/anomalies_introduites.csv
  corrige/defaut_reel.csv
  corrige/souscription_probabilites.csv
  corrige/parametres_generation.json
"""
import json
import os
from datetime import date, timedelta

import numpy as np
import pandas as pd

GRAINE = 2027
rng = np.random.default_rng(GRAINE)
ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(ICI, "..", "donnees", "brutes")
CORRIGE = os.path.join(ICI, "..", "corrige")
os.makedirs(SORTIE, exist_ok=True)
os.makedirs(CORRIGE, exist_ok=True)

N_CLIENTS = 20_000
N_DEMANDES = 30_000
N_CONTACTS = 25_000
DATE_EXTRACTION = date(2025, 12, 31)
anomalies = []  # journal du corrigé


def journal(table, identifiant, colonne, type_anomalie, valeur_propre, valeur_saisie):
    anomalies.append(dict(table=table, identifiant=identifiant, colonne=colonne, type_anomalie=type_anomalie,
                          valeur_correcte=valeur_propre, valeur_dans_le_fichier=valeur_saisie))


def logistique(z):
    return 1 / (1 + np.exp(-z))


def mois_suivant(d):
    return date(d.year + d.month // 12, d.month % 12 + 1, 5)


# ---------------------------------------------------------------------------
# 1. Clients
# ---------------------------------------------------------------------------
REGIONS = {  # poids proches de la population de France métropolitaine, effet sur le revenu
    "Île-de-France": (0.185, 0.22), "Auvergne-Rhône-Alpes": (0.123, 0.04), "Nouvelle-Aquitaine": (0.092, -0.04),
    "Occitanie": (0.091, -0.06), "Hauts-de-France": (0.090, -0.08), "Grand Est": (0.084, -0.03),
    "Provence-Alpes-Côte d'Azur": (0.078, 0.00), "Pays de la Loire": (0.058, -0.02), "Normandie": (0.050, -0.05),
    "Bretagne": (0.051, -0.02), "Bourgogne-Franche-Comté": (0.042, -0.05), "Centre-Val de Loire": (0.039, -0.04),
    "Corse": (0.005, -0.06),
}
noms_regions = list(REGIONS)
poids = np.array([v[0] for v in REGIONS.values()]); poids /= poids.sum()

age = np.clip(np.round(rng.gamma(5.5, 5.6, N_CLIENTS) + 18), 18, 92).astype(int)
region = rng.choice(noms_regions, N_CLIENTS, p=poids)


def statut_emploi(a):
    if a < 23:
        p = dict(etudiant=.45, CDI=.20, CDD=.22, sans_emploi=.10, independant=.03, fonctionnaire=0, retraite=0)
    elif a < 62:
        p = dict(etudiant=.01, CDI=.58, CDD=.10, sans_emploi=.07, independant=.10, fonctionnaire=.14, retraite=0)
    elif a < 67:
        p = dict(etudiant=0, CDI=.30, CDD=.03, sans_emploi=.05, independant=.08, fonctionnaire=.09, retraite=.45)
    else:
        p = dict(etudiant=0, CDI=.02, CDD=0, sans_emploi=0, independant=.03, fonctionnaire=0, retraite=.95)
    k = list(p); v = np.array(list(p.values())); v = v / v.sum()
    return rng.choice(k, p=v)


LIBELLE_EMPLOI = dict(CDI="CDI", CDD="CDD", fonctionnaire="Fonctionnaire", independant="Indépendant",
                      retraite="Retraité", sans_emploi="Sans emploi", etudiant="Étudiant")
emploi = np.array([statut_emploi(a) for a in age])

effet_emploi = pd.Series(dict(CDI=0.10, fonctionnaire=0.08, independant=0.12, CDD=-0.18, retraite=-0.08,
                              sans_emploi=-0.75, etudiant=-1.05))[emploi].to_numpy()
effet_age = -0.00055 * (age - 52) ** 2 + 0.12
effet_region = np.array([REGIONS[r][1] for r in region])
revenu = np.exp(np.log(27_000) + effet_emploi + effet_age + effet_region + rng.normal(0, 0.42, N_CLIENTS))
revenu = np.round(np.clip(revenu, 4_800, 450_000), -1)

anciennete_emploi = np.where(np.isin(emploi, ["sans_emploi", "etudiant", "retraite"]), 0,
                             np.round(np.minimum(rng.exponential(7, N_CLIENTS), np.maximum(age - 18, 0)), 1))
anciennete_emploi = np.where(emploi == "CDD", np.round(rng.uniform(0, 2, N_CLIENTS), 1), anciennete_emploi)

proba_proprio = logistique(-3.2 + 0.065 * (age - 18) + 0.6 * (revenu > 35_000) - 0.4 * (region == "Île-de-France"))
logement = np.where(rng.random(N_CLIENTS) < proba_proprio,
                    np.where(rng.random(N_CLIENTS) < np.clip((70 - age) / 40, 0.05, 0.9), "Accédant", "Propriétaire"),
                    np.where((age < 27) & (rng.random(N_CLIENTS) < 0.45), "Hébergé", "Locataire"))
situation = np.where(age < 25, rng.choice(["Célibataire", "En couple"], N_CLIENTS, p=[.75, .25]),
                     rng.choice(["Célibataire", "En couple", "Marié(e)", "Divorcé(e)", "Veuf(ve)"], N_CLIENTS,
                                p=[.24, .20, .42, .11, .03]))
enfants = np.where((age > 24) & (age < 60), rng.poisson(1.1, N_CLIENTS), rng.poisson(0.15, N_CLIENTS)).clip(0, 6)
anciennete_client = np.round(np.minimum(rng.gamma(1.6, 6.5, N_CLIENTS), age - 17), 1)
score_digital = np.clip(np.round(95 - 1.05 * (age - 18) + rng.normal(0, 16, N_CLIENTS)), 0, 100).astype(int)
nb_produits = np.clip(1 + rng.poisson(0.6 + 0.07 * anciennete_client.clip(0, 25), N_CLIENTS), 1, 9)
debut_relation = [DATE_EXTRACTION - timedelta(days=int(a * 365.25)) for a in anciennete_client]

clients = pd.DataFrame(dict(
    client_id=np.arange(100_001, 100_001 + N_CLIENTS), age=age, region=region, annual_income=revenu,
    employment_status=[LIBELLE_EMPLOI[e] for e in emploi], employment_seniority_years=anciennete_emploi,
    housing_status=logement, marital_status=situation, nb_children=enfants, tenure_years=anciennete_client,
    client_since=[d.isoformat() for d in debut_relation], nb_products_held=nb_produits,
    digital_app_usage_score=score_digital))
clients_propres = clients.copy()

# ---------------------------------------------------------------------------
# 2. Demandes de crédit (avant décision)
# ---------------------------------------------------------------------------
TYPES = {  # part, montant médian, sigma, durées possibles, taux de base début 2021
    "Immobilier":   (0.17, 210_000, 0.45, [180, 240, 300], 1.10),
    "Consommation": (0.33, 12_000, 0.65, [24, 36, 48, 60, 72, 84], 4.20),
    "Auto":         (0.22, 18_000, 0.45, [36, 48, 60, 72], 3.80),
    "Travaux":      (0.13, 25_000, 0.60, [60, 84, 120, 144], 3.40),
    "Renouvelable": (0.15, 3_000, 0.55, [36], 16.50),
}
noms_types = list(TYPES)
p_types = np.array([v[0] for v in TYPES.values()])

attrait = np.where((age >= 23) & (age <= 65), 1.0, 0.35) * np.where(emploi == "etudiant", 0.3, 1.0)
idx = rng.choice(N_CLIENTS, N_DEMANDES, p=attrait / attrait.sum())
cl = clients_propres.iloc[idx].reset_index(drop=True)
emp_d = emploi[idx]

jours = (date(2025, 6, 30) - date(2021, 1, 1)).days
date_demande = np.array([date(2021, 1, 1) + timedelta(days=int(j)) for j in rng.integers(0, jours + 1, N_DEMANDES)])
annee = np.array([d.year + (d.month - 1) / 12 for d in date_demande])

type_pret = np.empty(N_DEMANDES, dtype=object)
for i in range(N_DEMANDES):
    p = p_types.copy()
    if cl.age[i] > 62: p[0] *= 0.15
    if cl.age[i] < 26: p[0] *= 0.25; p[4] *= 1.6
    if cl.annual_income[i] < 18_000: p[0] *= 0.2
    type_pret[i] = rng.choice(noms_types, p=p / p.sum())

montant = np.zeros(N_DEMANDES); duree = np.zeros(N_DEMANDES, dtype=int); taux = np.zeros(N_DEMANDES)
apport = np.zeros(N_DEMANDES); valeur_bien = np.full(N_DEMANDES, np.nan)
for t, (part, med, sig, durees, base) in TYPES.items():
    m = type_pret == t; n = m.sum()
    mult_revenu = (cl.annual_income[m].to_numpy() / 27_000) ** (0.55 if t == "Immobilier" else 0.35)
    montant[m] = np.round(np.exp(np.log(med) + rng.normal(0, sig, n)) * mult_revenu, -2)
    duree[m] = rng.choice(durees, n)
    # courbe des taux : hausse forte en 2022-2023, détente en 2024-2025
    choc = np.interp(annee[m], [2021, 2022, 2022.5, 2023, 2023.9, 2024.5, 2025.5],
                     [0, 0.1, 0.8, 2.3, 3.1, 2.6, 2.1])
    sensibilite = 1.0 if t == "Immobilier" else (0.25 if t == "Renouvelable" else 0.7)
    taux[m] = np.round(base + sensibilite * choc + rng.normal(0, 0.25 if t != "Renouvelable" else 1.0, n), 2)
    if t == "Immobilier":
        apport[m] = np.round(montant[m] * np.clip(rng.beta(2, 9, n), 0, 0.6), -2)
        valeur_bien[m] = np.round((montant[m] + apport[m]) * rng.uniform(0.98, 1.08, n), -2)
montant = np.clip(montant, 500, 900_000)
taux = np.clip(taux, 0.5, 21.0)
taux_m = taux / 1200
mensualite = np.round(montant * taux_m / (1 - (1 + taux_m) ** (-duree)), 2)

nb_credits_encours = np.clip(rng.poisson(0.55 + 0.4 * (cl.age.to_numpy() > 30), N_DEMANDES), 0, 6)
charges_existantes = np.round(nb_credits_encours * rng.gamma(2, 140, N_DEMANDES), 0)
revenu_mensuel = cl.annual_income.to_numpy() / 12
taux_effort = np.round((mensualite + charges_existantes) / revenu_mensuel, 4)

# crédit immobilier : le montant est dimensionné sur la capacité d'emprunt du ménage (taux d'effort visé autour de 30 %)
mi = type_pret == "Immobilier"
cible_effort = np.clip(rng.normal(0.30, 0.055, N_DEMANDES), 0.12, 0.45)
mens_cible = np.maximum(cible_effort * revenu_mensuel * rng.uniform(1.0, 1.9, N_DEMANDES) - charges_existantes, 250)
montant_immo = np.round(mens_cible * (1 - (1 + taux_m) ** (-duree)) / taux_m, -3)
montant[mi] = np.clip(montant_immo[mi], 40_000, 900_000)
apport[mi] = np.round(montant[mi] * np.clip(rng.beta(2, 9, mi.sum()), 0, 0.6), -2)
valeur_bien[mi] = np.round((montant[mi] + apport[mi]) * rng.uniform(0.98, 1.08, mi.sum()), -2)
mensualite = np.round(montant * taux_m / (1 - (1 + taux_m) ** (-duree)), 2)
# le revenu du foyer (co-emprunteur compris) est utilisé pour le taux d'effort immobilier
revenu_foyer = np.where(mi, revenu_mensuel * np.where(rng.random(N_DEMANDES) < 0.6, rng.uniform(1.5, 2.1, N_DEMANDES), 1.0), revenu_mensuel)
taux_effort = np.round((mensualite + charges_existantes) / revenu_foyer, 4)

# comportement passé, connu à la date de la demande
fragilite = (rng.normal(0, 1, N_DEMANDES) + 0.9 * np.isin(emp_d, ["sans_emploi", "CDD"])
             - 0.25 * (cl.tenure_years.to_numpy() > 8))
retards_12m = rng.poisson(np.exp(-1.9 + 0.9 * fragilite)).clip(0, 12)
jours_decouvert_6m = np.round(rng.gamma(0.6, 8, N_DEMANDES) * np.exp(0.5 * fragilite)).clip(0, 180).astype(int)
ficp = (rng.random(N_DEMANDES) < logistique(-4.6 + 1.1 * fragilite)).astype(int)
canal_demande = rng.choice(["Agence", "Site web", "Application mobile", "Courtier"], N_DEMANDES, p=[.46, .22, .14, .18])
canal_demande = np.where((type_pret == "Immobilier") & (rng.random(N_DEMANDES) < .35), "Courtier", canal_demande)

# ---------------------------------------------------------------------------
# 3. Vrai risque (inconnu de la banque) puis décision d'octroi
# ---------------------------------------------------------------------------
ltv = np.where(np.isnan(valeur_bien), np.nan, montant / np.where(np.isnan(valeur_bien), 1, valeur_bien))
effet_type = pd.Series({"Immobilier": -2.30, "Consommation": 0.0, "Auto": -0.35, "Travaux": -0.30,
                        "Renouvelable": 0.55})[type_pret].to_numpy()
effet_emp = pd.Series(dict(CDI=0, fonctionnaire=-0.55, independant=0.35, CDD=0.55, retraite=-0.20,
                           sans_emploi=1.10, etudiant=0.60))[emp_d].to_numpy()
vintage = np.interp(annee, [2021, 2022, 2022.7, 2023.5, 2024.5, 2025.5], [-0.15, -0.05, 0.30, 0.35, 0.15, 0.05])
logit_defaut = (-2.75 + effet_type + effet_emp
                + 3.2 * np.clip(taux_effort - 0.30, -0.25, 0.6)
                + 0.42 * np.minimum(retards_12m, 6)
                + 0.012 * jours_decouvert_6m
                + 1.35 * ficp
                - 0.28 * np.log1p(cl.annual_income.to_numpy() / 10_000)
                - 0.035 * np.minimum(cl.employment_seniority_years.to_numpy(), 15)
                - 0.020 * np.minimum(cl.tenure_years.to_numpy(), 20)
                + 0.00045 * (cl.age.to_numpy() - 45) ** 2
                + 0.12 * nb_credits_encours
                + 1.4 * np.nan_to_num(np.clip(ltv - 0.9, 0, 0.3))
                + 0.25 * (canal_demande == "Site web")
                + vintage
                + rng.normal(0, 0.35, N_DEMANDES))
p_defaut_12m = logistique(logit_defaut)

# règles d'octroi : la banque voit les variables du dossier, mais pas le bruit
regle_hcsf = (type_pret == "Immobilier") & (taux_effort > 0.35) & (rng.random(N_DEMANDES) > 0.18)
score_banque = logit_defaut + rng.normal(0, 0.45, N_DEMANDES)
refus_score = score_banque > np.quantile(score_banque, 0.82)
refus = (ficp == 1) | regle_hcsf | refus_score | (taux_effort > 0.60)
raison = np.where(ficp == 1, "Inscription FICP", np.where(regle_hcsf | (taux_effort > 0.60), "Taux d'effort",
                  np.where(refus_score, "Score insuffisant", "")))
decision = np.where(refus, "Refusé", "Accepté")

app = pd.DataFrame(dict(
    tmp_ordre=np.arange(N_DEMANDES), client_id=cl.client_id.to_numpy(),
    application_date=[d.isoformat() for d in date_demande], loan_type=type_pret, application_channel=canal_demande,
    loan_amount=montant, loan_term_months=duree, interest_rate=taux, monthly_payment=mensualite,
    down_payment=np.where(type_pret == "Immobilier", apport, np.nan), property_value=valeur_bien,
    nb_existing_loans=nb_credits_encours, existing_monthly_debt=charges_existantes,
    debt_to_income_ratio=taux_effort, late_payments_12m=retards_12m, overdraft_days_6m=jours_decouvert_6m,
    ficp_flag=ficp, decision=decision, refusal_reason=raison))
app = app.sort_values("application_date", kind="stable").reset_index(drop=True)
p_def_tri = p_defaut_12m[app.tmp_ordre.to_numpy()]
app = app.drop(columns="tmp_ordre")
app.insert(0, "application_id", np.arange(5_000_001, 5_000_001 + N_DEMANDES))
acc = (app.decision == "Accepté").to_numpy()
loan_id = pd.array([pd.NA] * N_DEMANDES, dtype="Int64")
loan_id[acc] = np.arange(70_000_001, 70_000_001 + acc.sum())
app.insert(2, "loan_id", loan_id)
app.loc[~acc, "interest_rate"] = np.nan  # pas de taux contractuel pour un refus
app.loc[~acc, "monthly_payment"] = np.nan

# ---------------------------------------------------------------------------
# 4. Historique des remboursements (crédits acceptés, 36 premières échéances au plus)
# ---------------------------------------------------------------------------
lignes = []
defaut_reel = []
for i in np.flatnonzero(acc):
    r = app.iloc[i]
    d0 = date.fromisoformat(r.application_date)
    premier = mois_suivant(mois_suivant(d0))  # 1re échéance le 5 du mois M+2
    echeances = []
    d = premier
    while d <= DATE_EXTRACTION and len(echeances) < min(r.loan_term_months, 36):
        echeances.append(d); d = mois_suivant(d)
    n_obs = len(echeances)
    if n_obs == 0:
        continue
    p12 = p_def_tri[i]
    mois_defaut = None
    if rng.random() < p12:
        g = int(round(rng.gamma(2.2, 2.4)))  # 3 impayés consécutifs avant la 12e échéance
        mois_defaut = g if 1 <= g <= 10 else (1 if g < 1 else 1 + (g - 1) % 10)  # queue répartie, pas d'accumulation à 10
    elif rng.random() < p12 * 0.6:
        mois_defaut = int(rng.integers(11, 37))  # défaut plus tardif, hors fenêtre de 12 mois
    fragile = rng.random() < min(0.9, 4 * p12)
    du = float(r.monthly_payment)
    for k, d in enumerate(echeances, start=1):
        if mois_defaut is not None and k >= mois_defaut:
            paye = round(du * rng.uniform(0.2, 0.6), 2) if rng.random() < 0.10 else 0.0
            jour_paiement, statut = None, ("Paiement partiel" if paye > 0 else "Impayé")
        else:
            if rng.random() < (0.07 if fragile else 0.012):
                retard = int(rng.choice([4, 8, 12, 18, 25, 35, 45], p=[.25, .22, .18, .14, .1, .07, .04]))
            else:
                retard = 0 if rng.random() < 0.93 else int(rng.integers(1, 4))
            statut = "Payé à l'échéance" if retard == 0 else "Payé en retard"
            paye, jour_paiement = du, d + timedelta(days=retard)
        lignes.append((int(r.loan_id), k, d.isoformat(), du, paye,
                       jour_paiement.isoformat() if jour_paiement else None, statut))
    complet12 = n_obs >= 12
    defaut_reel.append(dict(loan_id=int(r.loan_id), application_id=int(r.application_id),
                            probabilite_defaut_12m=round(float(p12), 5),
                            defaut_12m=(int(mois_defaut is not None and mois_defaut <= 10) if complet12 else None),
                            echeance_premier_impaye=mois_defaut, fenetre_12_mois_complete=int(complet12)))

remb = pd.DataFrame(lignes, columns=["loan_id", "installment_number", "due_date", "amount_due", "amount_paid",
                                     "payment_date", "payment_status"])
remb.insert(0, "repayment_id", np.arange(1, len(remb) + 1))

# ---------------------------------------------------------------------------
# 5. Campagnes d'assurance (cross-selling)
# ---------------------------------------------------------------------------
PRODUITS = {  # prime annuelle médiane, appétence de base
    "Assurance emprunteur": (420, -2.6), "Habitation": (260, -3.1), "Auto": (640, -3.5),
    "Prévoyance": (380, -3.7), "Complémentaire santé": (980, -3.9), "Garantie accidents de la vie": (190, -3.6),
}
jours_c = (date(2025, 11, 30) - date(2021, 3, 1)).days
w = np.where(age < 85, 1.0, 0.3)
cible = rng.choice(N_CLIENTS, N_CONTACTS, p=w / w.sum())
date_contact = np.array([date(2021, 3, 1) + timedelta(days=int(j)) for j in rng.integers(0, jours_c + 1, N_CONTACTS)])

prets = app.loc[acc, ["client_id", "application_date", "loan_type"]].copy()
prets["d"] = pd.to_datetime(prets.application_date)
groupes = {k: g for k, g in prets.groupby("client_id")}
credit_actif = np.zeros(N_CONTACTS, dtype=int); credit_immo = np.zeros(N_CONTACTS, dtype=int)
for j in range(N_CONTACTS):
    g = groupes.get(100_001 + cible[j])
    if g is None:
        continue
    dc = pd.Timestamp(date_contact[j])
    act = g[(g.d <= dc) & (g.d > dc - pd.Timedelta(days=5 * 365))]
    if len(act):
        credit_actif[j] = 1
        credit_immo[j] = int((act.loan_type == "Immobilier").any())

produit = np.empty(N_CONTACTS, dtype=object)
for j in range(N_CONTACTS):
    p = np.array([0.10, 0.25, 0.17, 0.18, 0.16, 0.14])
    if credit_actif[j]: p[0] = 0.45
    if credit_immo[j]: p[1] *= 1.8
    produit[j] = rng.choice(list(PRODUITS), p=p / p.sum())

a_c = age[cible]; rev_c = revenu[cible]; dig_c = score_digital[cible]; anc_c = anciennete_client[cible]
canal = np.where(rng.random(N_CONTACTS) < logistique(0.9 - 0.045 * (a_c - 40) + 0.015 * (dig_c - 50)),
                 rng.choice(["Email", "Application mobile", "SMS"], N_CONTACTS, p=[.5, .3, .2]),
                 rng.choice(["Téléphone", "Agence", "Courrier"], N_CONTACTS, p=[.5, .35, .15]))
digital = np.isin(canal, ["Email", "Application mobile", "SMS"])
base_prod = pd.Series({k: v[1] for k, v in PRODUITS.items()})[produit].to_numpy()
effet_canal = pd.Series({"Email": -0.35, "Application mobile": 0.05, "SMS": -0.55, "Téléphone": 0.25,
                         "Agence": 0.85, "Courrier": -0.9})[canal].to_numpy()
logit_sous = (base_prod + effet_canal
              + 1.15 * credit_actif * (produit == "Assurance emprunteur")
              + 0.80 * credit_immo * (produit == "Habitation")
              + 0.35 * credit_actif
              + 0.022 * (dig_c - 50) * digital
              + 0.5 * digital * (a_c < 35) - 0.6 * digital * (a_c > 65)
              + 0.30 * np.log1p(rev_c / 30_000)
              + 0.018 * np.minimum(anc_c, 25)
              - 0.10 * (nb_produits[cible] >= 5)
              + 0.25 * ((produit == "Prévoyance") & (enfants[cible] > 0))
              + 0.25 * ((produit == "Auto") & (a_c < 30))
              + rng.normal(0, 0.5, N_CONTACTS))
p_sous = logistique(logit_sous)
souscrit = (rng.random(N_CONTACTS) < p_sous).astype(int)
prime_med = pd.Series({k: v[0] for k, v in PRODUITS.items()})[produit].to_numpy()
prime = np.round(prime_med * np.exp(rng.normal(0, 0.35, N_CONTACTS)) * (1 + 0.004 * np.clip(a_c - 40, -20, 40)), 2)

camp = pd.DataFrame(dict(
    tmp_ordre=np.arange(N_CONTACTS), client_id=100_001 + cible,
    campaign_code=[f"CAMP-{d.year}-T{(d.month - 1) // 3 + 1}" for d in date_contact],
    insurance_product=produit, contact_channel=canal, campaign_date=[d.isoformat() for d in date_contact],
    estimated_annual_premium=prime, subscribed_flag=souscrit))
camp = camp.sort_values("campaign_date", kind="stable").reset_index(drop=True)
o = camp.tmp_ordre.to_numpy(); camp = camp.drop(columns="tmp_ordre")
camp.insert(0, "campaign_id", np.arange(900_001, 900_001 + N_CONTACTS))
proba_sous = pd.DataFrame(dict(campaign_id=camp.campaign_id, client_id=camp.client_id,
                               probabilite_souscription=np.round(p_sous[o], 5),
                               credit_actif_a_la_date=credit_actif[o]))

# ---------------------------------------------------------------------------
# 6. Anomalies réalistes (toutes consignées dans le corrigé)
# ---------------------------------------------------------------------------
def tirer(df, frac=None, n=None):
    n = n if n is not None else int(round(frac * len(df)))
    return rng.choice(df.index.to_numpy(), n, replace=False)


# --- clients
clients = clients.astype(object)
for i in tirer(clients, 0.025):
    journal("clients_profile", clients.client_id[i], "annual_income", "valeur manquante", clients.annual_income[i], "")
    clients.at[i, "annual_income"] = None
for i in tirer(clients, 0.012):
    v = clients.annual_income[i]
    if v is None: continue
    s = f"{v:,.0f} €".replace(",", " ")
    journal("clients_profile", clients.client_id[i], "annual_income", "montant saisi en texte", v, s)
    clients.at[i, "annual_income"] = s
for i in tirer(clients, n=18):
    v = clients.age[i]; faux = int(rng.choice([7, 12, 131, 999, -1, 0]))
    journal("clients_profile", clients.client_id[i], "age", "âge impossible", v, faux)
    clients.at[i, "age"] = faux
variantes = {"Île-de-France": ["Ile-de-France", "IDF", "ile de france"],
             "Auvergne-Rhône-Alpes": ["Auvergne Rhone Alpes", "ARA", "auvergne-rhône-alpes"],
             "Provence-Alpes-Côte d'Azur": ["PACA", "Provence Alpes Cote d'Azur"],
             "Hauts-de-France": ["Hauts de France", "hauts-de-france"], "Nouvelle-Aquitaine": ["Nouvelle Aquitaine"],
             "Grand Est": ["Grand-Est", "GRAND EST"], "Occitanie": ["occitanie", "Occitanie "]}
for i in tirer(clients, 0.035):
    r = clients.region[i]
    if r in variantes:
        v = str(rng.choice(variantes[r]))
        journal("clients_profile", clients.client_id[i], "region", "orthographe non normalisée", r, v)
        clients.at[i, "region"] = v
for i in tirer(clients, 0.06):
    v = clients.client_since[i]; s = date.fromisoformat(v).strftime("%d/%m/%Y")
    journal("clients_profile", clients.client_id[i], "client_since", "format de date différent", v, s)
    clients.at[i, "client_since"] = s
emp_var = {"CDI": ["cdi", "C.D.I."], "Retraité": ["retraite", "RETRAITE"],
           "Indépendant": ["Independant", "Travailleur indépendant"]}
for i in tirer(clients, 0.02):
    e = clients.employment_status[i]
    if e in emp_var:
        v = str(rng.choice(emp_var[e]))
        journal("clients_profile", clients.client_id[i], "employment_status", "libellé non normalisé", e, v)
        clients.at[i, "employment_status"] = v
for i in tirer(clients, 0.01):
    journal("clients_profile", clients.client_id[i], "digital_app_usage_score", "valeur manquante",
            clients.digital_app_usage_score[i], "")
    clients.at[i, "digital_app_usage_score"] = None
# quasi-doublons : même personne enregistrée une seconde fois sous un autre identifiant
doubles = tirer(clients, n=140)
nouveaux = clients.loc[doubles].copy().reset_index(drop=True)
nouveaux["client_id"] = np.arange(130_001, 130_001 + len(nouveaux))
for k, i in enumerate(doubles):
    journal("clients_profile", int(nouveaux.client_id[k]), "client_id", "quasi-doublon d'un autre client",
            int(clients.client_id[i]), int(nouveaux.client_id[k]))
    if k % 3 == 0:
        nouveaux.at[k, "tenure_years"] = 0.1
        nouveaux.at[k, "client_since"] = (DATE_EXTRACTION - timedelta(days=36)).isoformat()
clients = pd.concat([clients, nouveaux], ignore_index=True)

# --- demandes de crédit
app = app.astype({"application_date": object, "loan_amount": object, "interest_rate": object,
                  "loan_term_months": object, "client_id": object, "debt_to_income_ratio": object})
for i in tirer(app, 0.03):
    journal("credit_applications", app.application_id[i], "debt_to_income_ratio", "valeur manquante",
            app.debt_to_income_ratio[i], "")
    app.at[i, "debt_to_income_ratio"] = None
for i in tirer(app, n=22):
    v = float(app.loan_amount[i]); faux = v * 100 if rng.random() < .6 else 9_999_999.0
    journal("credit_applications", app.application_id[i], "loan_amount", "valeur aberrante de saisie", v, faux)
    app.at[i, "loan_amount"] = faux
for i in tirer(app, 0.05):
    v = app.application_date[i]; s = date.fromisoformat(v).strftime("%d/%m/%Y")
    journal("credit_applications", app.application_id[i], "application_date", "format de date différent", v, s)
    app.at[i, "application_date"] = s
for i in tirer(app[acc], n=60):
    v = float(app.interest_rate[i])
    journal("credit_applications", app.application_id[i], "interest_rate", "taux saisi en décimal au lieu de %",
            v, round(v / 100, 4))
    app.at[i, "interest_rate"] = round(v / 100, 4)
for i in tirer(app, n=15):
    v = int(app.loan_term_months[i])
    journal("credit_applications", app.application_id[i], "loan_term_months", "durée négative", v, -v)
    app.at[i, "loan_term_months"] = -v
for i in tirer(app, n=90):
    faux = int(rng.integers(150_001, 160_000))
    journal("credit_applications", app.application_id[i], "client_id", "client inexistant (orphelin)",
            int(app.client_id[i]), faux)
    app.at[i, "client_id"] = faux
dup = app.loc[tirer(app, n=300)].copy()
for k, i in enumerate(dup.index):
    quasi = k % 3 == 0
    journal("credit_applications", app.application_id[i], "ligne entière", "quasi-doublon" if quasi else "doublon exact",
            "", "existing_monthly_debt + 1" if quasi else "")
    if quasi:
        dup.at[i, "existing_monthly_debt"] = float(dup.at[i, "existing_monthly_debt"]) + 1
app = pd.concat([app, dup]).sort_values("application_id", kind="stable").reset_index(drop=True)

# --- remboursements
lignes_dupliquees = rng.choice(remb.index.to_numpy(), 400, replace=False)
for i in lignes_dupliquees:
    journal("loan_repayments", int(remb.repayment_id[i]), "ligne entière", "doublon exact (double chargement)", "", "")
remb = pd.concat([remb, remb.loc[lignes_dupliquees]]).sort_values(["loan_id", "installment_number"],
                                                                  kind="stable").reset_index(drop=True)
remb = remb.astype({"amount_paid": object, "payment_date": object})
payes = remb.index[remb.payment_status.isin(["Payé à l'échéance", "Payé en retard"])].to_numpy()
for i in rng.choice(payes, 1_500, replace=False):
    v = float(remb.amount_paid[i]); s = f"{v:.2f}".replace(".", ",")
    journal("loan_repayments", int(remb.repayment_id[i]), "amount_paid", "montant avec virgule décimale (texte)", v, s)
    remb.at[i, "amount_paid"] = s
for i in rng.choice(payes, 700, replace=False):
    journal("loan_repayments", int(remb.repayment_id[i]), "payment_date", "date de paiement manquante alors que payé",
            remb.payment_date[i], "")
    remb.at[i, "payment_date"] = None

# --- campagnes
camp = camp.astype({"contact_channel": object, "estimated_annual_premium": object, "client_id": object})
var_canal = {"Email": ["email", "E-mail", "EMAIL", "mail"], "Téléphone": ["Tel", "téléphone", "Telephone", "Tél."],
             "Application mobile": ["App", "appli mobile", "Mobile"], "SMS": ["sms", "Sms"],
             "Agence": ["agence", "En agence"], "Courrier": ["courrier", "Postal"]}
for i in tirer(camp, 0.11):
    c = camp.contact_channel[i]; v = str(rng.choice(var_canal[c]))
    journal("insurance_cross_sell", camp.campaign_id[i], "contact_channel", "libellé non normalisé", c, v)
    camp.at[i, "contact_channel"] = v
for i in tirer(camp, 0.04):
    journal("insurance_cross_sell", camp.campaign_id[i], "contact_channel", "valeur manquante", camp.contact_channel[i], "")
    camp.at[i, "contact_channel"] = None
for i in tirer(camp, 0.015):
    journal("insurance_cross_sell", camp.campaign_id[i], "estimated_annual_premium", "valeur manquante",
            camp.estimated_annual_premium[i], "")
    camp.at[i, "estimated_annual_premium"] = None
for i in tirer(camp, n=12):
    v = camp.estimated_annual_premium[i]
    if v is None: continue
    journal("insurance_cross_sell", camp.campaign_id[i], "estimated_annual_premium", "prime négative", v, -float(v))
    camp.at[i, "estimated_annual_premium"] = -float(v)
for i in tirer(camp, n=60):
    faux = int(rng.integers(150_001, 160_000))
    journal("insurance_cross_sell", camp.campaign_id[i], "client_id", "client inexistant (orphelin)",
            int(camp.client_id[i]), faux)
    camp.at[i, "client_id"] = faux
dupc = camp.loc[tirer(camp, n=150)]
for i in dupc.index:
    journal("insurance_cross_sell", camp.campaign_id[i], "ligne entière", "doublon exact", "", "")
camp = pd.concat([camp, dupc]).sort_values("campaign_id", kind="stable").reset_index(drop=True)

# ---------------------------------------------------------------------------
# 7. Écriture
# ---------------------------------------------------------------------------
clients = clients.sample(frac=1, random_state=GRAINE).reset_index(drop=True)  # ordre non trié, comme une extraction
clients.to_csv(f"{SORTIE}/clients_profile.csv", index=False, encoding="utf-8")
app.to_csv(f"{SORTIE}/credit_applications.csv", index=False, encoding="utf-8")
remb.to_csv(f"{SORTIE}/loan_repayments.csv", index=False, encoding="utf-8")
camp.to_csv(f"{SORTIE}/insurance_cross_sell.csv", index=False, encoding="utf-8")

pd.DataFrame(anomalies).to_csv(f"{CORRIGE}/anomalies_introduites.csv", index=False, encoding="utf-8")
pd.DataFrame(defaut_reel).astype({"defaut_12m": "Int64", "echeance_premier_impaye": "Int64"}) \
  .to_csv(f"{CORRIGE}/defaut_reel.csv", index=False, encoding="utf-8")
proba_sous.to_csv(f"{CORRIGE}/souscription_probabilites.csv", index=False, encoding="utf-8")
json.dump(dict(
    graine=GRAINE, date_extraction=DATE_EXTRACTION.isoformat(),
    definition_defaut="3 échéances consécutives impayées (90 jours) parmi les 12 premières échéances",
    effets_defaut_logit={
        "constante": -2.75,
        "type_pret": {"Immobilier": -2.30, "Consommation": 0, "Auto": -0.35, "Travaux": -0.30, "Renouvelable": 0.55},
        "emploi": {"CDI": 0, "Fonctionnaire": -0.55, "Indépendant": 0.35, "CDD": 0.55, "Retraité": -0.20,
                   "Sans emploi": 1.10, "Étudiant": 0.60},
        "taux_effort_au_dela_de_30pct": 3.2, "retards_12m_par_retard_max6": 0.42, "jours_decouvert_6m": 0.012,
        "ficp": 1.35, "log1p_revenu_par_10k": -0.28, "anciennete_emploi_annees_max15": -0.035,
        "anciennete_client_max20": -0.020, "age_ecart_45_au_carre": 0.00045, "credits_en_cours": 0.12,
        "ltv_au_dela_de_90pct": 1.4, "canal_site_web": 0.25,
        "effet_millesime": "plus élevé pour les crédits accordés de mi-2022 à mi-2024 (inflation, hausse des taux)",
        "bruit_non_observable_ecart_type": 0.35},
    regles_octroi=["refus si inscription FICP",
                   "refus immobilier si taux d'effort > 35 % (82 % des cas, le reste en dérogation HCSF)",
                   "refus si taux d'effort > 60 %", "refus des 18 % de demandes au score interne le plus défavorable"],
    effets_souscription_logit={
        "base_produit": {k: v[1] for k, v in PRODUITS.items()},
        "canal": {"Email": -0.35, "Application mobile": 0.05, "SMS": -0.55, "Téléphone": 0.25, "Agence": 0.85,
                  "Courrier": -0.9},
        "credit_actif_x_emprunteur": 1.15, "credit_immo_x_habitation": 0.80, "credit_actif": 0.35,
        "score_digital_x_canal_digital": 0.022, "canal_digital_moins_35_ans": 0.5, "canal_digital_plus_65_ans": -0.6,
        "log1p_revenu_par_30k": 0.30, "anciennete_client_max25": 0.018, "5_produits_ou_plus": -0.10,
        "prevoyance_avec_enfants": 0.25, "auto_moins_30_ans": 0.25, "bruit_ecart_type": 0.5}),
    open(f"{CORRIGE}/parametres_generation.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("clients", len(clients), "demandes", len(app), "remboursements", len(remb), "contacts", len(camp),
      "anomalies", len(anomalies))
