# -*- coding:utf-8 -*-

from odoo import api, fields, _, models
from odoo.exceptions import UserError
from . import cnps_settings
import logging

_logger = logging.getLogger(__name__)


class CnpsMonthly(models.Model):
    _name = "hr_payroll_custom.cnps_monthly"
    _description = "CNPS Mensuel"

    @api.depends("line_ids", "cotisation_ids", "cnps_monthly_line_ids")
    def _get_total(self):
        for rec in self:
            rec.total_employee = sum(rec.line_ids.mapped('number_of_employees'))
            rec.total_cnps_base = sum(rec.line_ids.mapped('retirement_plan'))
            rec.total_other_base = sum(rec.line_ids.mapped('other_plan'))
            rec.total_amount_of_contributions = sum(rec.cotisation_ids.mapped('amount_contributed'))
            rec.total_gross_salary = sum(rec.cnps_monthly_line_ids.mapped('gross_salary'))

    name = fields.Char("Libellé")
    date_from = fields.Date("Date de début")
    date_to = fields.Date("Date de fin")
    slip_ids = fields.Many2many("hr.payslip", 'slip_id', "Bulletins_de_paie")
    slips_count = fields.Integer(compute='_compute_slips_count', string='Nombre de bulletins de paie', store=True)
    company_id = fields.Many2one('res.company', "Société", default=lambda self: self.env.company.id)
    total_employee = fields.Integer("Nombre total d'employés", compute='_get_total', store=True)
    total_cnps_base = fields.Float("Total assiette CNPS", compute='_get_total', store=True, digits=(12, 0)) #total_assiette_cnps
    total_other_base = fields.Float('Autre total assiette', compute='_get_total', store=True, digits=(12, 0)) #total_assiette_other
    total_amount_of_contributions = fields.Float('Montant total cotisation', compute='_get_total', store=True,
                                                digits=(12, 0)) #total_cotisation_contributed
    total_gross_salary = fields.Float("Total salaires bruts payes", digits=(12, 0), compute='_get_total', store=True) #total_salaire_brut
    line_ids = fields.One2many('hr_payroll_custom.cnps_monthly_category_line', 'cnps_monthly_id', 'Lignes')
    cnps_monthly_line_ids = fields.One2many('hr_payroll_custom.cnps_monthly_line', 'cnps_monthly_id', "Les elements") #other_line_ids
    cotisation_ids = fields.One2many("hr_payroll_custom.cnps_monthly_cotisation_line", "cnps_monthly_id", "Decomptes de cotisations")
    # type_employee = fields.Selection([('h', 'Horaire'), ('j', 'Journalier'), ('m', 'Mensuel'),
    #                                  ('all', 'Tous les employés')], "Livre de paie pour ", default="all")
    @api.onchange('slip_ids')
    def _compute_slips_count(self):
        self.slips_count = len(self.slip_ids)

    def _get_slice(self, slices, employee_type, gross, daily_base):
        """Tranche du salarié. Les salariés à l'heure suivent les tranches des journaliers."""
        kind = 'm' if employee_type == 'm' else 'j'
        amount = gross if kind == 'm' else daily_base
        return slices.filtered(lambda s: s.type == kind and s.amount_min < amount <= s.amount_max)[:1]

    def compute(self):
        for rec in self:
            rec.line_ids.unlink()
            rec.cnps_monthly_line_ids.unlink()
            rec.cotisation_ids.unlink()
            company = rec.company_id
            slips = self.env['hr.payslip'].search([
                ('date_from', '>=', rec.date_from), ('date_to', '<=', rec.date_to),
                ('company_id', '=', company.id), ('state', 'in', ('validated', 'paid'))])
            if not slips:
                continue
            slices = self.env['hr_payroll_custom.cnps_slice'].search([])
            if not slices:
                raise UserError(_("Aucune tranche CNPS n'est paramétrée (Configuration > Tranches CNPS)."))

            lines = []
            missing = self.env['hr.employee']
            totals = {s.id: {'name': s.name, 'number_of_employees': 0, 'retirement_plan': 0, 'other_plan': 0,
                             'cnps_monthly_id': rec.id} for s in slices}
            for employee, employee_slips in slips.grouped('employee_id').items():
                gross = sum(employee_slips.mapped('gross_taxable'))
                if gross <= 0:
                    continue
                employee_type = employee.type or 'm'
                days = sum(employee_slips.mapped('payable_days'))
                daily_base = gross / days if days else gross
                cnps_slice = rec._get_slice(slices, employee_type, gross, daily_base)
                if not cnps_slice:
                    missing |= employee
                    continue
                cnps_base = min(gross, company.max_cnps_tax_base)
                other_base = min(gross, company.max_other_tax_base)
                employee_rate = (company.expatriate_employee_cnps_rate if employee.nature_employe == 'expat'
                                 else company.local_employee_cnps_rate)
                lines.append({
                    'employee_id': employee.id,
                    'type': employee_type,
                    'gross_salary': gross,
                    'daily_base': daily_base,
                    'cnps_slice_id': cnps_slice.id,
                    'date_start': rec.date_from,
                    'date_end': rec.date_to,
                    'cnps_monthly_id': rec.id,
                    'cnps_tax_base': cnps_base,
                    'other_tax_base': other_base,
                    'maternity_insurance_amount': round(other_base * company.maternity_insurance_rate / 100),
                    'family_benefit_amount': round(other_base * company.family_benefit_rate / 100),
                    'work_accident_amount': round(other_base * company.work_accident_rate / 100),
                    'cnps_amount': (round(cnps_base * employee_rate / 100)
                                    + round(cnps_base * company.employer_cnps_rate / 100)),
                })
                total = totals[cnps_slice.id]
                total['number_of_employees'] += 1
                total['retirement_plan'] += cnps_base
                total['other_plan'] += other_base
            if missing:
                raise UserError(_("Aucune tranche CNPS ne correspond au salaire de : %s. Compléter les tranches "
                                  "(Configuration > Tranches CNPS).", ', '.join(missing.mapped('name'))))

            rec.line_ids.create(list(totals.values()))
            rec.cnps_monthly_line_ids.create(lines)
            cnps_lines = slips.line_ids.filtered(lambda l: l.code in ('CNPS', 'CNPS_P'))
            cotisations = []
            for scheme in company._get_cnps_contributions():
                submitted = rec.total_cnps_base if scheme['type'] == 'cnps' else rec.total_other_base
                cotisations.append({
                    'name': scheme['name'],
                    'rate': scheme['rate'],
                    'cnps_monthly_id': rec.id,
                    'amount_submitted': submitted,
                    'amount_contributed': (sum(cnps_lines.mapped('total')) if scheme['type'] == 'cnps'
                                           else round(submitted * scheme['rate'] / 100)),
                })
            rec.cotisation_ids.create(cotisations)
        return True

    def export_xls(self):
        for rec in self:
            context = self.env.context
            rec.ensure_one()
            data = {}
            data['ids'] = rec.id
            data['model'] = rec._name
            return self.env.ref('hr_payroll_custom.action_list_contributors_xls').report_action(self, data=data)


class CnpsMonthlyLine(models.Model):
    _name = 'hr_payroll_custom.cnps_monthly_line'
    _description = "Ligne CNPS mensuel"
    _order = "employee_id"

    name = fields.Char('Matricule', related="employee_id.registration_number", store=True)
    employee_id = fields.Many2one('hr.employee', 'Employé')
    type = fields.Selection(cnps_settings.Type_employee, 'Type', default=False)
    cnps_slice_id = fields.Many2one('hr_payroll_custom.cnps_slice', 'Tranche') #tranche_id
    gross_salary = fields.Float("Salaire brut", digits=(12, 0)) #amount_brut
    cnps_tax_base = fields.Float("Assiette CNPS", digits=(12, 0)) #assiette_cnps
    other_tax_base = fields.Float("Assiette pour autres prélèvements", digits=(12, 0)) #assiette_other
    daily_base = fields.Float("Base journalière", digits=(12, 0)) #daily_basis
    cnps_amount = fields.Float("Montant CNPS", digits=(12, 0))
    maternity_insurance_amount = fields.Float("Montant Assurance maternité", digits=(12, 0)) #assurance_maternite_amount
    family_benefit_amount = fields.Float("Montant Prestation familiale", digits=(12, 0)) #prestation_family_amount
    work_accident_amount = fields.Float("Montant Accident de travail", digits=(12, 0)) #accident_travail_amount
    cnps_monthly_id = fields.Many2one("hr_payroll_custom.cnps_monthly", "CPNS mensuel")
    date_start = fields.Date("Date de début")
    date_end = fields.Date("Date de fin") #date_to


class CnpsMonthlyCategoryLine(models.Model):
    _name = "hr_payroll_custom.cnps_monthly_category_line"
    _description = "Ligne catégorie CNPS mensuel"

    name = fields.Char("Designation")
    number_of_employees = fields.Integer("Nombre de salaries") #salaries_number
    retirement_plan = fields.Float("Regime de retraite", digits=(12, 0)) #regime_retraite
    other_plan = fields.Float("Autre regime", digits=(12, 0)) #regime_autre
    cnps_monthly_id = fields.Many2one("hr_payroll_custom.cnps_monthly", "CNPS Mensuel")


class CnpsCotisationLine(models.Model):
    _name = "hr_payroll_custom.cnps_monthly_cotisation_line"
    _description = "ligne cotisation CNPS mensuel"

    name = fields.Char("Designation")
    amount_submitted = fields.Float("salaires soumis à cotisation", digits=(12, 0))
    rate = fields.Float("Taux") #taux
    amount_contributed = fields.Float("Montant", digits=(12, 0))
    cnps_monthly_id = fields.Many2one("hr_payroll_custom.cnps_monthly", "CNPS Mensuel")
