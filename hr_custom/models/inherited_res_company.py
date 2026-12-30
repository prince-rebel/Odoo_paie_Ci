# -*- coding: utf-8 -*-
from odoo import fields, models, api, _


class ResCompany(models.Model):
    _inherit = 'res.company'

    hr_general_manager_id = fields.Many2one('hr.employee', 'Directeur Général',
                                            help="Directeur général de l'entreprise")
    hr_director_id = fields.Many2one('hr.employee', 'Directeur des Ressources Humaines',
                                     help="Directeur des ressources humaines de l'entreprise")
    hr_signatory_name = fields.Char(
        'Signataire des documents RH',
        help="Nom imprimé sur les courriers et attestations, par exemple un gérant qui n'est pas salarié. "
             "Vide : le directeur des ressources humaines, puis le directeur général.")
    hr_signatory_title = fields.Char('Qualité du signataire', help="Par exemple : Le Gérant, La Gérante.")
    hr_manager_id = fields.Many2one("hr.employee", "Responsale personnel",
                                    help="Responsable des ressources humaines")
    hr_assistant_id = fields.Many2one("hr.employee", "Assistant(e) Responsable personnel",
                                      help="Assistant(e) du responsable des ressources humaines")
    payroll_manager_id= fields.Many2one("hr.employee", "Responsable Paie", help="Responsable de la paye")
    payroll_assistant_id= fields.Many2one("hr.employee", "Assistant(e) Responsable Paie",
                                          help="Assistant(e) du responsable de la paye")
    max_age_child = fields.Integer('Age maximal enfant à charge', default=17,
                                   help="Dernier âge compté à charge pour l'ITS sans certificat de fréquentation : "
                                        "17 ans, car l'enfant doit être mineur (CGI art. 120).")
    max_age_child_certificat = fields.Integer('Age maximal enfant étudiant', default=26,
                                              help="Dernier âge compté à charge pour l'ITS avec un certificat de "
                                                   "fréquentation : 26 ans, car la loi dit « moins de 27 ans ».")
    max_age_child_social = fields.Integer('Age maximal enfant (CMU, congés des mères)', default=20,
                                          help="20 ans, car la règle dit « moins de 21 ans ».")
    alert_trial_contract_expiry = fields.Integer(string="Alerte de fin de période d'essai (Jours)", default=0)
    first_retirement_alert = fields.Integer(string="Première alerte depart retraite (Mois)", readonly=False)#first_alert_retraite
    second_retirement_alert = fields.Integer(string="Deuxième alerte depart retraite (Mois)", readonly=False)#second_alert_retraite
    retirement_age = fields.Integer("Age de départ à la retraite (ans)", default=60)

    def write(self, vals):
        res = super().write(vals)
        if {'max_age_child', 'max_age_child_certificat'} & vals.keys():
            self.env['hr.employee'].search([
                ('company_id', 'in', self.ids), ('childrens_ids', '!=', False)])._update_children_in_charge()
        return res

    def _get_hr_signatory(self, employee):
        """Titre et nom du signataire des courriers RH, qui ne signe jamais son propre dossier."""
        self.ensure_one()
        company = self.sudo()

        def words(*names):
            return sorted(' '.join(filter(None, names)).upper().split())

        if company.hr_signatory_name and words(company.hr_signatory_name) != words(employee.name, employee.first_name):
            return {'title': company.hr_signatory_title or _("La Direction"), 'name': company.hr_signatory_name}
        for signatory, title in ((company.hr_director_id, _("Le Directeur des Ressources Humaines")),
                                 (company.hr_general_manager_id, _("Le Directeur Général"))):
            if signatory and signatory != employee:
                return {'title': title, 'name': ' '.join(filter(None, [signatory.name, signatory.first_name]))}
        return {'title': _("La Direction"), 'name': ''}
