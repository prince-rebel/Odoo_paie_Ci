
from odoo import fields, models, api, _

class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    # Champs related vers hr.version pour affichage dans le formulaire employé (onglet Payroll)
    convention_id = fields.Many2one(
        'hr_custom.convention', 'Convention',
        related='version_id.convention_id', readonly=False, store=False)
    activity_area_id = fields.Many2one(
        'hr_custom.activity_area', 'Secteur',
        related='version_id.activity_area_id', readonly=False, store=False)
    extra_pay = fields.Integer(
        'Sursalaire',
        related='version_id.extra_pay', readonly=False, store=False)
    fixed_premiums_ids = fields.One2many(
        related='version_id.fixed_premiums_ids',
        string='Primes Fixes',
        readonly=False)

    annual_leave_payment_date = fields.Date('Date de payement congé')
    leave_balance = fields.Float('Solde congé antérieur',
                                 help="Utilisé dans le calcul des allocations congés. Il permet l'intégration des "
                                      "données issues d'un autre système")
    days_worked_since_last_leave = fields.Integer("Jours travaillé depuis dernier congé", default=0,
                                                  help="Utilisé dans le calcul des allocations congés. Il permet de "
                                                       "l'intégration des données issues d'un autre système.")
    cmu_contributor = fields.Selection([('do_not_contribute', 'Ne cotise pas'),
                                        ('supported_fifty', 'Pris en charge 50%'),
                                        ('fully_supported', 'Pris en charge 100%')], "Contribution CMU",
                                       default='supported_fifty',
                                       help="Ne cotise pas: Conseillé pour les fonctionnaires de l'entreprise\n"
                                            "Pris en charge 50%: Appliqué par la législation en vigueur \n"
                                            "Pris en charge 100%: Appliqué s'il a été convenu avec la société de "
                                            "supporter la totalité de la cotisaion.")

    cmu_employee_amount = fields.Float("CMU salarié", compute='_compute_cmu_amounts')
    cmu_employer_amount = fields.Float("CMU employeur", compute='_compute_cmu_amounts')

    @api.depends('cmu_contributor', 'part_cmu', 'cmu_extra_children', 'company_id.cmu_amount')
    def _compute_cmu_amounts(self):
        """Cotisation CMU du mois : moitié-moitié pour les personnes couvertes, en entier à la charge du
        salarié pour les enfants au-delà de six. À 100 %, l'employeur prend tout."""
        for emp in self:
            amount = emp.company_id.cmu_amount
            shared, extra = emp.part_cmu * amount, emp.cmu_extra_children * amount
            if emp.cmu_contributor == 'supported_fifty':
                emp.cmu_employee_amount, emp.cmu_employer_amount = shared / 2 + extra, shared / 2
            elif emp.cmu_contributor == 'fully_supported':
                emp.cmu_employee_amount, emp.cmu_employer_amount = 0, shared + extra
            else:
                emp.cmu_employee_amount = emp.cmu_employer_amount = 0

    def _get_validated_slips(self, date_from, date_to):
        return self.slip_ids.filtered(lambda slip: slip.state in ('validated', 'paid')
                                      and slip.date_from >= date_from and slip.date_to <= date_to)

    def getMonthsWorkedByPeriod(self, date_from, date_to):
        """Nombre de mois payés sur la période : un mois incomplet compte pour un."""
        payslips = self._get_validated_slips(date_from, date_to).filtered(lambda slip: slip.payable_days > 0)
        return len({(slip.date_from.year, slip.date_from.month) for slip in payslips})

    def getTotalRubriqueByPeriod(self, code, date_from, date_to):
        amount = 0
        payslips = self._get_validated_slips(date_from, date_to)
        if payslips:
            p_lines = self.env['hr.payslip.line'].search([('code', '=', code), ('slip_id', 'in', payslips.ids)])
            if p_lines:
                amount = sum([line.total for line in p_lines])
        return amount

    def getBaseATPF(self, code, date_from, date_to):
        """
        This function determines the basis for calculating the work accident and family benefit for each month and
        cumulates over the year.
        :param code:
        :param date_from:
        :param date_to:
        :return amount:
        """
        amount = 0
        max_other_tax_base = self.company_id.max_other_tax_base
        payslips = self._get_validated_slips(date_from, date_to)
        if payslips:
            p_lines = self.env['hr.payslip.line'].search([('code', '=', code), ('slip_id', 'in', payslips.ids)])
            if p_lines:
                amount = sum([min(line.amount, max_other_tax_base) for line in p_lines])
        return amount

    def getAmountRubriqueByPeriod(self, code, date_from, date_to):
        amount = 0
        payslips = self._get_validated_slips(date_from, date_to)
        if payslips:
            p_lines = self.env['hr.payslip.line'].search([('code', '=', code), ('slip_id', 'in', payslips.ids)])
            if p_lines:
                amount = sum([line.amount for line in p_lines])
        return amount


class HrDepartureReason(models.Model):
    _inherit = 'hr.departure.reason'

    indemnity = fields.Boolean('Indemnité à calculer', default=False,
                               help="Utilisé pour la détermination des indemnités lors du calcul du solde de "
                                    "tout compte")