from odoo import api, models


class HrPayrollStructure(models.Model):
    _inherit = 'hr.payroll.structure'

    @api.model
    def _sync_gratification_rules(self):
        """Le bulletin séparé de gratification reprend les règles de la paie, y compris celles des primes."""
        pay = self.env.ref('hr_payroll_custom.structure_cdi_cdd')
        gratification = self.env.ref('hr_payroll_custom.structure_gratification')
        gratification.rule_ids = pay.rule_ids
