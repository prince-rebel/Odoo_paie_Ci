# -*- coding: utf-8 -*-
from odoo import fields, models, api, _


class ResCompany(models.Model):
    _inherit = 'res.company'

    max_cnps_tax_base = fields.Float("Plafond regime de retraite mensuel", default=3375000,
                                     help="Plafond du regime de la CNPS est de 3.375.000 FCFA (45 fois le SMIG). Utilisé par les bulletins et les déclarations")
    max_other_tax_base = fields.Float("Plafond regime autres contributions", default=75000,
                                      help="Plafond du regime des autres contributions est de 75.000 FCFA par défaut")
    work_accident_rate = fields.Float('Taux accident de travail', default=2.0,
                                      help="De 2 à 5 % selon l'activité : reprendre le taux notifié par la CNPS à la "
                                           "société. Utilisé par les bulletins et les déclarations.")
    family_benefit_rate = fields.Float('Taux prestation familiale', default=5.0)  # taux_prestation_familiale
    maternity_insurance_rate = fields.Float('Taux assurance maternité', default=0.75)  # taux_assurance_mater
    local_employee_cnps_rate = fields.Float('Taux CNPS employé local', default=6.30)  # taux_cnps_employee_local
    expatriate_employee_cnps_rate = fields.Float('Taux CNPS employé expatrié', default=6.30)  # taux_cnps_employe_expat
    employer_cnps_rate = fields.Float('Taux CNPS employeur', default=7.70)  # taux_cnps_employer
    employer_identification_cnps = fields.Char("Numéro CNPS", size=124, required=False)  # num_cnps
    acronym = fields.Char('Sigle')
    legal_status = fields.Char('Forme', help="S.A., S.A.R.L., S.N.C., S.C.S...")
    tax_base_service = fields.Char("Service des impots",
                                   help="Service des impôts en charge de receptionner les déclarations "
                                        "de l'entreprise.")
    account_number = fields.Char('Numéro de compte', help="N° de compte des déclarations ITS, FDFP et 301. Vide : le numéro fiscal de la "
                                                         "société (compte contribuable) est imprimé.")
    system_implementation_date = fields.Date('Date de mise en place du système', default="2022-01-01",
                                             help="Cette date permettra de tenir compte de certaines informations "
                                                  "antérieur telle que le solde antérieur des congés dans les calculs")
    profession = fields.Char('Profession', help="Profession de la société. Utilisé dans l'Etat 301")
    establishment_code = fields.Char('Code Etab.', help="Code Établissement. Utilisé au niveau de la déclaration CNPS")
    activity_code = fields.Char('Code Activ.', help="Code Activité. Utilisé au niveau de la déclaration CNPS")
    activity_label = fields.Char('Activité', help="Activité. Utilisé dans la déclaration FDFP")
    cmu_amount = fields.Integer('Montant de la CMU', default=1000,
                                help="Renseigner le montant cumulé patronal et salarial de la mensualité de la cotisation CMU")
    bonus_transport = fields.Integer('Primes de transport', default=30000,
                                     help="Renseignez la prime de transport non imposable selon la législation "
                                          "en vigueur")
    # Gratification de fin d'année (art. 53 de la Convention collective interprofessionnelle)
    gratification_auto = fields.Boolean(
        "Calcul automatique de la gratification", default=False,
        help="Si coché, la gratification est ajoutée sur les bulletins du mois de versement, au prorata des jours de "
             "présence dans l'année. Un montant saisi dans l'entrée GRATIF du bulletin reste prioritaire. Un bulletin "
             "séparé se calcule toujours, même si cette case est vide.")
    gratification_payment = fields.Selection(
        [('payslip', "Rubrique sur le bulletin du mois"), ('separate', "Bulletin séparé")],
        string="Présentation de la gratification", default='payslip', required=True,
        help="Bulletin séparé : créer un lot de paie avec la structure « Gratification de fin d'année ». L'impôt et les "
             "cotisations tiennent compte du bulletin de paie du même mois.")
    gratification_base = fields.Selection(
        [('gross', "Brut imposable mensuel du salarié"), ('category', "Salaire minimum de la catégorie")],
        string="Base de la gratification", default='gross', required=True,
        help="Brut imposable d'un mois complet : salaire de base, sursalaire, ancienneté et primes fixes imposables. "
             "Sans catégorie salariale, la seconde base revient au brut du salarié.")
    gratification_rate = fields.Float(
        "Taux de la gratification (%)", default=75.0,
        help="Part de la base versée pour une année complète. Le montant ne descend jamais sous 75 % du salaire minimum "
             "de la catégorie, le minimum de la convention collective (art. 53).")
    gratification_month = fields.Selection(
        [(str(m), name) for m, name in enumerate(
            ['Janvier', 'Février', 'Mars', 'Avril', 'Mai', 'Juin', 'Juillet', 'Août', 'Septembre',
             'Octobre', 'Novembre', 'Décembre'], start=1)],
        string="Mois de versement de la gratification", default='12')

    def _get_cnps_contributions(self):
        """Lignes de cotisation CNPS des déclarations : celles saisies pour la société, ou à défaut ses taux,
        les mêmes que ceux des bulletins."""
        self.ensure_one()
        templates = self.env['hr_payroll_custom.cnps_cotisation_template'].search(
            [('company_id', 'in', (False, self.id))], order='sequence')
        if templates:
            return [{'name': t.name, 'rate': t.rate, 'type': t.type} for t in templates]
        return [
            {'name': _("Régime de retraite"), 'type': 'cnps',
             'rate': round(self.local_employee_cnps_rate + self.employer_cnps_rate, 2)},
            {'name': _("Assurance maternité"), 'type': 'other', 'rate': self.maternity_insurance_rate},
            {'name': _("Prestations familiales"), 'type': 'other', 'rate': self.family_benefit_rate},
            {'name': _("Accidents du travail"), 'type': 'other', 'rate': self.work_accident_rate},
        ]
