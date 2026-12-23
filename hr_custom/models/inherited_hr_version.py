# -*- coding: utf-8 -*-

from odoo import fields, models, api, _
from datetime import datetime
from odoo.exceptions import ValidationError
from dateutil.relativedelta import relativedelta
import logging

_logger = logging.getLogger(__name__)


class HrVersion(models.Model):
    _inherit = 'hr.version'

    # Repris tel quel sur hr.employee (_inherits) : un seul département par dossier.
    department_id = fields.Many2one(domain="[('type', '=', 'department')]")
    salary_category_id = fields.Many2one('hr_custom.salary_category', 'Catégorie salariale',
                                         help="Catégorie salariale. Ex: CV-1,M III-1")

    def send_alert_contract(self, email_template_id, versions):
        """
        Envoie un email de notification pour chaque dossier/contrat employé

        :param email_template_id: id du template email
        :param versions: liste de hr.version
        :return: None
        """
        for version in versions:
            email_template = self.env['mail.template'].browse(email_template_id)
            email_template.send_mail(version.id, force_send=True)

    def cron_end_trial_notification(self):
        """
        Avertit les responsables des fins de période d'essai, selon le délai de chaque société.
        La fin de contrat est suivie par Odoo (« Contract Expiry Notice Period » dans les paramètres).
        """
        today = fields.Date.context_today(self)
        template_id = self.env.ref('hr_custom.template_end_trial_period').id
        for company in self.env['res.company'].search([]):
            trial = self.env['hr.version'].search([
                ('company_id', '=', company.id),
                ('employee_id', '!=', False),
                ('trial_date_end', '=', today + relativedelta(days=company.alert_trial_contract_expiry)),
            ]).filtered('is_current')  # calculé sans être stocké : ne peut pas servir de domaine
            self.send_alert_contract(template_id, trial)
