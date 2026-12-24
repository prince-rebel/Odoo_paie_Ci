from odoo import api, SUPERUSER_ID

CODE = 'amount_python_compute'


def migrate(cr, version):
    """« Déjà perçu » est déduit du net, et une avance n'est plus réduite au prorata sur sa ligne. Les règles sont en
    noupdate : une formule déjà modifiée chez le client n'est pas touchée."""
    env = api.Environment(cr, SUPERUSER_ID, {'active_test': False})

    def rule(name):
        return env.ref(f'hr_payroll_custom.salary_rule_{name}', raise_if_not_found=False)

    net = rule('net')
    avs_line = "avs = inputs['AVS'].amount if 'AVS' in inputs else 0\n"
    code = (net and net[CODE]) or ''
    if avs_line in code and '- sypesca - avs -' in code and 'DEJAP' not in code:
        net[CODE] = code.replace(
            avs_line, avs_line + "dejap = inputs['DEJAP'].amount if 'DEJAP' in inputs else 0\n",
        ).replace('- sypesca - avs -', '- sypesca - avs - dejap -')

    for name in ('avs', 'dejap'):
        line = rule(name)
        if line and '.amount * payslip.get_prorata()' in (line[CODE] or ''):
            line[CODE] = line[CODE].replace('.amount * payslip.get_prorata()', '.amount')
