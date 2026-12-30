# Odoo Paie Côte d'Ivoire

Modules de gestion de la paie ivoirienne pour **Odoo 20.0 Enterprise** (branche `odoo20` ; la version Odoo 19 reste sur `Prod`).

## Modules inclus

### `hr_custom`
Personnalisations RH de base :
- Gestion des conventions collectives et secteurs d'activité
- Catégories salariales avec grilles de salaires
- Champs spécifiques employé (CNPS, CMU, ancienneté, etc.)
- Alertes de fin de période d'essai et de départ à la retraite
- Mesures disciplinaires : demande d'explication (72 heures), avertissement, mise à pied de 1 à 8 jours, lettre de sanction
- Attestation de travail et certificat de travail

### `hr_holidays_custom`
Gestion des congés ivoiriens :
- Calcul des congés progressifs (jours calendaires ou ouvrables)
- Allocation congés selon ancienneté
- Reprise de service
- Mise à pied : l'absence est créée par la sanction, sans saisie

### `hr_payroll_custom`
Module principal de paie ivoirienne :
- Règles salariales : IGR, ITS, CNPS (salariale & patronale), CMU, FDFP
- Déclarations fiscales : CNPS mensuelle, ITS mensuelle, CMU mensuelle, FDFP mensuelle, État 301, DISA
- Solde de tout compte et reçu à signer
- Gratification de fin d'année : rubrique sur le bulletin de décembre ou bulletin séparé, au choix de la société
- Primes fixes par employé
- Livre de paie

### `payroll_ci_custom`
Calcul inversé du sursalaire :
- Calcul automatique du sursalaire pour atteindre un net souhaité
- Barème ITS 2025 intégré

## Dépendances

- Odoo 20.0 Enterprise
- `hr`, `hr_holidays`, `hr_payroll`
- `report_xlsx` (inclus dans ce dépôt)

## Installation

```bash
# Copier les modules dans le dossier addons
cp -r hr_custom hr_holidays_custom hr_payroll_custom payroll_ci_custom /opt/odoo/custom-addons/

# Mettre à jour la liste des modules puis installer
odoo-bin -d <database> -i hr_custom,hr_holidays_custom,hr_payroll_custom,payroll_ci_custom
```

## Ordre d'installation

1. `hr_custom`
2. `hr_holidays_custom`
3. `hr_payroll_custom`
4. `payroll_ci_custom`

## État de la version Odoo 20

- Les entrées de bulletin (« autres entrées ») sont des règles salariales. Un type de prime crée sa règle automatiquement.
- Le type de congé « Congés payés » (code `CONG`) est créé par `hr_holidays_custom`.
- Les heures supplémentaires demandent des types de prestation de codes `HS15`, `HS50`, `HS75` et `HS100`, à créer dans Odoo. Les heures payées chaque mois se saisissent sur le dossier de l'employé, onglet Paie ; elles se corrigent ensuite sur chaque bulletin, avant « Calculer ».
- Allocation de congés : cocher « À payer » sur le congé approuvé ; elle s'ajoute au calcul du bulletin du mois de départ. Montant : moyenne des bruts des 12 mois précédents (bulletins validés, plus les montants repris sur la fiche du salarié) ÷ 30 × jours calendaires. Les jours de congé sont retirés des jours travaillés, y compris le mois suivant. Pour changer la base, cocher « utilisée pour le calcul des congés » sur d'autres règles que le brut.
- Compteur de congés : 2,2 jours ouvrables par mois, comptés 7/6 en jours calendaires, plus les jours d'ancienneté et d'enfants à charge à chaque anniversaire d'embauche.
- Gratification séparée : créer un lot avec la structure « Gratification de fin d'année ». L'ITS se calcule sur le total du mois, les plafonds CNPS et la CMU ne comptent qu'une fois.
- Gratification différente pour un salarié : remplir la base ou le taux sur son dossier, onglet Paie. Sur la base « Salaire minimum de la catégorie », le montant de chaque catégorie salariale doit être saisi, sinon le brut est utilisé.
- Livre de paie : les règles principales sont cochées d'origine ; cocher les autres au besoin. Il ne compte que les bulletins validés ou payés, comme la DISA et l'État 301.
- CNPS et DISA : les cinq tranches de l'appel de cotisation sont livrées (75 000 et 3 375 000 FCFA par mois). Le seuil journalier de 3 462 FCFA est déduit de l'ancien imprimé (3 231 FCFA pour 70 000), à confirmer avec la CNPS. Sans « ligne de cotisation » saisie pour la société, les taux de la fiche société sont utilisés. Un salarié sans « Type » compte comme mensuel ; sans tranche correspondante, la déclaration s'arrête avec un message.
- État 301 : l'ITS et l'impôt de l'employeur viennent des bulletins. Colonnes 8 et 9 : impôt employeur des locaux et des expatriés. La DGI a publié un nouveau modèle en juin 2025 : celui du module reste l'ancien, adapté à l'ITS unique, à comparer avant le dépôt.
- Catégories d'employés : les codes CS, CA, AM, EM et OU donnent les effectifs de l'État 301, ne pas les changer.
- Transport : la part au-delà du plafond de la société se règle sur la prime de l'employé (payée et imposée par défaut, payée sans impôt, ou non payée).
- Entrée ou sortie en cours de mois : paie au prorata des jours sous contrat, sur 30, d'après les dates de contrat.
- Dans une règle salariale, utiliser `payslip.get_prorata()` pour la part du mois payée. L'ancienne règle `TX` est archivée : la Paie arrondit chaque ligne au franc et 0,5 devenait 1.
- Taux d'accident du travail : à saisir dans la fiche de chaque société (2 % par défaut, de 2 à 5 % selon la notification de la CNPS). Le bulletin et la déclaration utilisent ce réglage, comme pour le plafond de retraite (3 375 000 FCFA).
- ITS patronal : 1,2 % pour un salarié local, 10,4 % si la « Nature de l'employé » est Expatrié.
- CMU : 1 000 FCFA par personne, moitié salarié et moitié employeur, pour le salarié, son conjoint sans emploi et six enfants de moins de 21 ans. Les enfants suivants sont payés en entier par le salarié. Cocher « Conjoint(e) avec emploi » pour ne pas compter le conjoint.
- Parts ITS : un concubin compte comme un célibataire. Enfants à charge : mineurs, moins de 27 ans avec certificat de fréquentation, ou infirmes. Le nombre est recalculé quand la liste des enfants change, pas à chaque anniversaire.
- Préavis (solde de tout compte) : proposé selon la catégorie et l'ancienneté (décret n° 2026-198 du 15 avril 2026), et modifiable.
- Fin de CDD : 3 % des bruts du contrat, ajoutés au bulletin du mois où le CDD se termine (et au solde de tout compte). La case « Contrat à durée déterminée » doit être cochée et la date de fin saisie. Rien n'est payé si un CDD ou un CDI suit dès le lendemain, si l'employé démissionne ou si « Indemnité de fin de CDD non due » est coché. Pour un CDD commencé avant Odoo, saisir les bruts déjà versés. L'indemnité est comptée dans le brut (ITS et CNPS), faute d'exonération trouvée dans les textes.
- Absences : la déduction suit le « Taux de rémunération » du type d'absence (0 % = tout est déduit, 100 % = rien, 50 % = la moitié). Un jour calendaire d'absence vaut un trentième. L'absence doit être approuvée avant la création du bulletin. Un mois entier sans salaire ne retient pas la CMU. Les congés payés (`CONG`) ont leur propre calcul.
- Mise à pied : notifier la sanction crée une absence « Mise à pied » (code `MAP`, taux 0 %) déjà approuvée ; la paie la déduit seule. À notifier avant la création du bulletin. Annuler la sanction annule l'absence.
- Solde de tout compte : sans 13e mois ; la gratification suit les réglages de la société (75 % par défaut) et une seule indemnité de congés est payée.
- Documents RH : nom, logo et coordonnées de la société de l'employé. Remplir la fiche de chaque société. Le signataire est le nom saisi dans « Signataire des documents RH », sinon le directeur des ressources humaines, sinon le directeur général.
- Champs natifs d'Odoo 20 utilisés à la place de champs du module : matricule (`registration_number`, défini par `hr_payroll`, unique par société), RIB complet dans `account_number` (l'IBAN et les comptes étrangers sont acceptés), enfants à charge et catégorie salariale sur le dossier (`hr.version`), pièce d'identité, contact d'urgence, domaine d'étude, description du département (`note`), adresse de la société.
- Enfants à charge : recalculés quand la liste des enfants ou les âges limites changent, sur le dossier en cours seulement. Sans liste, le nombre saisi est gardé.
- Date d'embauche : reprise du premier contrat si elle n'est pas saisie. La corriger si l'ancienneté remonte plus loin.
- Fin de contrat : l'alerte est celle d'Odoo (délai dans les paramètres Employés). Le module garde celles de la période d'essai et de la retraite.
- « N° de compte » des déclarations ITS, FDFP et 301 : champ de la société, ou à défaut son numéro fiscal (compte contribuable). À confirmer par le cabinet.
- Fichiers Excel d'avantages en nature (301, DISA) : la colonne du matricule s'appelle `matricule` ; l'ancien nom `identification_id` reste lu.
- Chaque société doit avoir sa « date de mise en service du système ».
- `l10n_ci_liasse_fiscale` n'est pas adapté à Odoo 20.
- Testé sur Odoo 20 Community avec une simulation du module Paie. À valider sur une base de développement Odoo.sh avec la Paie Enterprise avant toute mise en production.
