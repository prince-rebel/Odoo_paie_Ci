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

    def cron_end_contract_notification(self):
        """
        Vérifie les dates de fin de contrat et de fin de période d'essai
        et envoie des emails de notification aux responsables.
        Chaque société utilise ses propres délais d'alerte.
        """
        today = fields.Date.context_today(self)
        trial_template_id = self.env.ref('hr_custom.template_end_trial_period').id
        contract_template_id = self.env.ref('hr_custom.template_end_contract').id

        def expiring(company, field_name, delay):
            # is_current et is_in_contract sont calculés sans être stockés : ils ne peuvent pas servir de domaine
            return self.env['hr.version'].search([
                ('company_id', '=', company.id),
                ('employee_id', '!=', False),
                (field_name, '=', today + relativedelta(days=delay)),
            ])

        for company in self.env['res.company'].search([]):
            # Dossiers dont la période d'essai arrive à échéance
            trial = expiring(company, 'trial_date_end', company.alert_trial_contract_expiry)
            trial = trial.filtered('is_current')
            # Dossiers des cadres et des non-cadres arrivant à expiration
            executives = expiring(company, 'contract_date_end', company.alert_contract_expiry_cadre)
            executives = executives.filtered(
                lambda v: v.is_in_contract and v.employee_id.employee_status in ('cadre', 'csup'))
            others = expiring(company, 'contract_date_end', company.alert_contract_expiry_non_cadre)
            others = others.filtered(
                lambda v: v.is_in_contract and v.employee_id.employee_status not in ('cadre', 'csup'))

            if trial:
                self.send_alert_contract(trial_template_id, trial)
            if executives or others:
                self.send_alert_contract(contract_template_id, executives | others)
