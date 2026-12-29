from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    """Lignes sans intérêt à l'écran : « TEST » est archivée, « Basic Salary » est masquée. Les règles sont en
    noupdate, et une règle renommée ou modifiée chez le client n'est pas touchée."""
    env = api.Environment(cr, SUPERUSER_ID, {'active_test': False})

    test = env.ref('hr_payroll_custom.salary_rule_test', raise_if_not_found=False)
    if test and test.amount_select == 'fix' and not test.amount_fix:
        test.active = False

    basic = env.ref('hr_payroll_custom.salary_rule_basic', raise_if_not_found=False)
    if basic and basic.name == 'Basic Salary':
        basic.write({'name': "Montant des jours travaillés (information)", 'appears_on_payslip': 'never'})
