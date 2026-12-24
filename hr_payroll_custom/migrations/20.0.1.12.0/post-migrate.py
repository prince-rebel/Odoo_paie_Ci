import re

from odoo import api, SUPERUSER_ID

CODE = 'amount_python_compute'
BASE = 'amount_percentage_base'
CMU_OLD = 'if not payslip.payable_days and not BRUT:'
CMU_NEW = 'if not payslip.is_cmu_due(BRUT):'


def migrate(cr, version):
    """Gratification et congés. Les règles sont en noupdate : seules les formules livrées sont remplacées, une formule
    déjà modifiée chez le client n'est pas touchée."""
    env = api.Environment(cr, SUPERUSER_ID, {'active_test': False})

    def replace(name, field, old, new):
        rule = env.ref(f'hr_payroll_custom.salary_rule_{name}', raise_if_not_found=False)
        if rule and old in (rule[field] or ''):
            rule[field] = rule[field].replace(old, new)

    cnps = 'min(BRUT, company.max_cnps_tax_base)'
    other = 'min(BRUT, company.max_other_tax_base)'
    replace('cnps', BASE, cnps, "payslip.get_month_base('CNPS', BRUT, company.max_cnps_tax_base)")
    replace('cnps_p', BASE, cnps, "payslip.get_month_base('CNPS_P', BRUT, company.max_cnps_tax_base)")
    replace('act', CODE, other, "payslip.get_month_base('ACT', BRUT, company.max_other_tax_base)")
    replace('pf', BASE, 'min(BRUT,75000)', "payslip.get_month_base('PF', BRUT, company.max_other_tax_base)")
    replace('cmu', CODE, CMU_OLD, CMU_NEW)
    replace('cmu_p', CODE, CMU_OLD, CMU_NEW)
    replace('panc', CODE, 'payslip.payable_days / 30', 'payslip.get_prorata()')

    gratif = env.ref('hr_payroll_custom.salary_rule_gratif', raise_if_not_found=False)
    if gratif and 'payslip.compute_gratification_amount(' in (gratif[CODE] or ''):
        gratif[CODE] = """
if inputs.get('GRATIF'):
    result = inputs['GRATIF'].amount
else:
    result = payslip.get_gratification_amount()
"""

    its = env.ref('hr_payroll_custom.salary_rule_its', raise_if_not_found=False)
    end = 'result = max(0, result1 - reduction)'
    if its and end in (its[CODE] or '') and 'get_linked_total' not in its[CODE]:
        its[CODE] = ("\nbrut = BRUT + payslip.get_linked_total('BRUT')\n"
                     + re.sub(r'\bBRUT\b', 'brut', its[CODE]).strip()
                     .replace(end, end + " - payslip.get_linked_total('ITS')") + '\n')

