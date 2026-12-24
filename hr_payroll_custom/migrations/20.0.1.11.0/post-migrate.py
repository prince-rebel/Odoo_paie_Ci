import re

from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    """Accident du travail : la base est le brut, dans la limite du plafond, et non toujours le plafond.
    La règle est en noupdate ; une formule déjà modifiée chez le client n'est pas touchée."""
    env = api.Environment(cr, SUPERUSER_ID, {'active_test': False})
    rule = env.ref('hr_payroll_custom.salary_rule_act', raise_if_not_found=False)
    if rule and rule.amount_python_compute:
        rule.amount_python_compute = re.sub(
            r'(?m)^(\s*result\s*=\s*)company\.max_other_tax_base\s*$',
            r'\1min(BRUT, company.max_other_tax_base)', rule.amount_python_compute)
