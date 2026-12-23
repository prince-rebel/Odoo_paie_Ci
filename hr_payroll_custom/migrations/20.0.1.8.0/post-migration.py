import re

from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    """Les règles salariales ne sont jamais écrasées par une mise à jour (noupdate) : on remplace seulement
    la variable TX, arrondie au franc par la Paie, par payslip.get_prorata()."""
    env = api.Environment(cr, SUPERUSER_ID, {'active_test': False})
    tx_rule = env.ref('hr_payroll_custom.salary_rule_tx', raise_if_not_found=False)
    if not tx_rule:
        return
    for rule in env['hr.salary.rule'].search([('struct_ids', 'in', tx_rule.struct_ids.ids), ('id', '!=', tx_rule.id)]):
        values = {}
        for name in ('quantity', 'amount_percentage_base', 'amount_python_compute', 'condition_python'):
            code = rule[name]
            if code and re.search(r'\bTX\b', code):
                values[name] = re.sub(r'\bTX\b', 'payslip.get_prorata()', code)
        if values:
            rule.write(values)
    tx_rule.active = False
