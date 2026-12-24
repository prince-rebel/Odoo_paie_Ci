from odoo import api, SUPERUSER_ID

EARNINGS = ('base', 'sursa', 'panc', 'cong', 'gratif', 'brut', 'trsp', 'net')
DEDUCTIONS = ('its', 'cnps', 'cmu')
EMPLOYER = ('its_p', 'cnps_p', 'pf', 'act', 'cmu_p', 'taxeap', 'taxefp')


def migrate(cr, version):
    """Les règles salariales sont en noupdate : on coche ici celles des déclarations et du livre de paie, sans
    toucher à une base où ces cases ont déjà été réglées. De même, les tranches CNPS et la FDFP livrées sont
    archivées si la base a déjà les siennes."""
    env = api.Environment(cr, SUPERUSER_ID, {'active_test': False})
    Rule = env['hr.salary.rule']

    def rules(names):
        found = Rule
        for name in names:
            found |= env.ref(f'hr_payroll_custom.salary_rule_{name}', raise_if_not_found=False) or Rule
        return found

    if not Rule.search_count([('appears_on_payroll', '=', True)]):
        rules(EARNINGS + DEDUCTIONS + EMPLOYER).appears_on_payroll = True
    rules(EARNINGS).filtered(lambda r: not r.imputation_type).imputation_type = 'earnings'
    rules(DEDUCTIONS).filtered(lambda r: not r.imputation_type).imputation_type = 'deductions'
    rules(('taxeap', 'taxefp')).is_tax_fdfp = True

    for model in ('hr_payroll_custom.cnps_slice', 'hr_payroll_custom.fdfp_settings'):
        shipped = env[model].browse(env['ir.model.data'].search([
            ('module', '=', 'hr_payroll_custom'), ('model', '=', model)]).mapped('res_id')).exists()
        if env[model].search_count([('id', 'not in', shipped.ids), ('active', '=', True)]):
            shipped.active = False
