# -*- conding:utf-8 -*-

from odoo import api, fields, models, _
import logging

_logger = logging.getLogger(__name__)


class Statement301(models.Model):
    _name = "hr_payroll_custom.statement_301"
    _description = "Déclaration 301"

    name = fields.Char("Libellé")
    date_from = fields.Date('Date de début')
    date_to = fields.Date('Date de fin')
    company_id = fields.Many2one('res.company', 'Compagnie', default=lambda self: self.env.company.id)
    versement_ids = fields.One2many("hr_payroll_custom.statement_301_versement", "statement_301_id",
                                    "Versements ou à Verser")
    line_ids = fields.One2many("hr_payroll_custom.statement_301_line", "statement_301_id", "Lignes")
    total_employee = fields.Integer("Effectif total", compute="_getSummary", store=True)
    total_employee_local = fields.Integer("Effectif employé Local", compute="_getSummary", store=True)
    total_employee_expat = fields.Integer("Effectif employé Expatrié", compute="_getSummary", store=True)
    total_employee_agricole = fields.Integer("Effectif employé Agricole", compute="_getSummary", store=True)
    total_employee_sal_min = fields.Integer("Effectif total Salaires Min", compute="_getSummary", store=True)
    total_amount_brut_total = fields.Float("Total Brut Total (avant retraitement)", compute="_getSummary", store=True)
    total_natural_advantage_software = fields.Float("Total Avantage en nature logiciel", compute="_getSummary",
                                                    store=True)
    total_natural_advantage_other = fields.Float("Total Avantage en nature autre", compute="_getSummary", store=True)
    total_cash_advantage = fields.Float("Total Avantage en espèce", compute="_getSummary", store=True)
    total_total_gross = fields.Float("Total Brut total (après retraitement)", compute="_getSummary", store=True)
    total_amount_is = fields.Float("Total ITS", compute="_getSummary", store=True)
    total_amount_cn = fields.Float("Total CN", compute="_getSummary", store=True)
    total_amount_igr = fields.Float("Total IGR", compute="_getSummary", store=True)
    total_employer_tax_local = fields.Float("Impôt employeur, personnel local", compute="_getSummary", store=True)
    total_employer_tax_expat = fields.Float("Impôt employeur, personnel expatrié", compute="_getSummary", store=True)
    total_amount_tp = fields.Float("Total Transport", compute="_getSummary", store=True)
    total_amount_af = fields.Float("Total Alloc. Fam.", compute="_getSummary", store=True)
    executive_number = fields.Integer('Cadre', compute="get_headcount_by_category", default=0, store=True)
    agent_control_number = fields.Integer('Maitrise', compute="get_headcount_by_category", default=0, store=True)
    employee_number = fields.Integer('Employés', compute="get_headcount_by_category", default=0, store=True)
    worker_number = fields.Integer('Ouvrier', compute="get_headcount_by_category", default=0, store=True)
    training_tax_ids = fields.One2many('hr_payroll_custom.statement_301_training_tax', 'statement_301_id',
                                       'Taxe à la formation')
    total_payroll = fields.Float("Masse salariale totale", compute="_getSummary", store=True,
                                 help="Masse salariale totale de l'exercice")
    exercise_contribution = fields.Float("Contribution 1,2% sur l'exercice", compute="_getSummary", store=True,
                                         help="Contribution 1,2% sur l'exercice (|16| *1,2%)", default="0.0")
    payments_already_made = fields.Float("Versements déjà effectués", default="0",
                                         help="Versements déjà effectués au titre de FPC (|15| des 12 mois)")
    commitment_on_plan = fields.Float("Engagement sur plans (FDFP)", default="0",
                                      help="Engagements sur plans agrée par le FDFP (utilisation directe)")
    payment_to_be_made = fields.Float("Versement à effectuer", default="0", compute="compute_payment_to_be_made",
                                      store=True,
                                      help="Versement à effectué si |17| est supérieur à |18| + |19| (20 = |17| - ("
                                           "|18| + |19|)")

    def compute(self):
        self._getDefaultData()
        self._getSummary()
        self.get_training_tax()
        return True

    def _getLines(self):
        """Une ligne par salarié, cumul des bulletins validés ou payés de la période."""
        self.env.flush_all()
        self.env.cr.execute("""
            WITH slips AS (
                SELECT id, employee_id, payable_days FROM hr_payslip
                WHERE date_from >= %(date_from)s AND date_to <= %(date_to)s AND company_id = %(company_id)s
                  AND state IN ('validated', 'paid')
            ), days AS (
                SELECT employee_id, SUM(payable_days) AS total_worked_days FROM slips GROUP BY employee_id
            ), amounts AS (
                SELECT p.employee_id,
                    SUM(l.total) FILTER (WHERE l.code = 'BRUT') AS gross,
                    SUM(l.total) FILTER (WHERE r.natural_advantage) AS natural_advantage_software,
                    SUM(l.total) FILTER (WHERE l.code = 'ITS') AS amount_is,
                    SUM(l.total) FILTER (WHERE l.code = 'CN') AS amount_cn,
                    SUM(l.total) FILTER (WHERE l.code = 'IGR') AS amount_igr,
                    SUM(l.total) FILTER (WHERE l.code = 'ITS_P') AS amount_employer_tax,
                    SUM(l.total) FILTER (WHERE l.code = 'TRSP') AS amount_tp,
                    SUM(l.total) FILTER (WHERE l.code = 'ALL_FAM') AS amount_af
                FROM slips p
                JOIN hr_payslip_line l ON l.slip_id = p.id
                LEFT JOIN hr_salary_rule r ON r.id = l.salary_rule_id
                GROUP BY p.employee_id
            )
            SELECT e.id AS employee_id,
                COALESCE(e.nature_employe, 'local') AS nature_employee,
                COALESCE(d.total_worked_days, 0) AS total_worked_days,
                COALESCE(a.gross, 0) - COALESCE(a.natural_advantage_software, 0) AS amount_brut_total,
                COALESCE(a.natural_advantage_software, 0) AS natural_advantage_software,
                COALESCE(a.amount_is, 0) AS amount_is,
                COALESCE(a.amount_cn, 0) AS amount_cn,
                COALESCE(a.amount_igr, 0) AS amount_igr,
                COALESCE(a.amount_employer_tax, 0) AS amount_employer_tax,
                COALESCE(a.amount_tp, 0) AS amount_tp,
                COALESCE(a.amount_af, 0) AS amount_af
            FROM days d
            JOIN hr_employee e ON e.id = d.employee_id
            LEFT JOIN amounts a ON a.employee_id = d.employee_id
            ORDER BY e.id
        """, {
            "date_from": self.date_from,
            "date_to": self.date_to,
            "company_id": self.company_id.id,
        })
        return self.env.cr.dictfetchall()

    def _getDefaultData(self):
        """Tableau I : les 12 versements saisis (ligne vide par défaut), 13 = ajustement, 14 = total dû."""
        self.ensure_one()
        amounts = ('amount_is', 'amount_cn', 'amount_igr', 'local_employee', 'expat_employee')
        payments = [{
            'statement_301_id': self.id,
            'month': line.month,
            'date': line.date,
            'type': line.type,
            'amount_total': line.amount_total,
            **{name: line[name] for name in amounts},
        } for line in self.versement_ids.filtered(lambda v: v.month <= 12)]
        if not payments:
            payments = [{'statement_301_id': self.id, 'month': month, 'type': 'out'} for month in range(1, 13)]

        lines = self._getLines()
        self.line_ids.unlink()
        self.env['hr_payroll_custom.statement_301_line'].create(
            [dict(line, statement_301_id=self.id) for line in lines])

        data = list(payments)
        if lines:
            due = {name: sum(line[name] for line in lines) for name in ('amount_is', 'amount_cn', 'amount_igr')}
            for name, nature in (('local_employee', 'local'), ('expat_employee', 'expat')):
                due[name] = sum(line['amount_employer_tax'] for line in lines if line['nature_employee'] == nature)
            due['amount_total'] = sum(due.values())
            paid = {name: sum(payment.get(name, 0) for payment in payments if payment['type'] == 'out')
                    for name in due}
            data += [
                {'statement_301_id': self.id, 'month': 13, 'type': 'in',
                 **{name: due[name] - paid[name] for name in due}},
                {'statement_301_id': self.id, 'month': 14, 'type': 'in', 'date': fields.Date.today(), **due},
            ]
        self.versement_ids.unlink()
        self.env['hr_payroll_custom.statement_301_versement'].create(data)

    def _getSummary(self):
        for rec in self:
            lines = rec.line_ids
            local = lines.filtered(lambda line: line.nature_employee != 'expat')
            expat = lines - local
            rec.total_employee = len(lines)
            rec.total_employee_local = len(local)
            rec.total_employee_expat = len(expat)
            rec.total_employee_agricole = 0
            rec.total_employee_sal_min = 0
            for name in ('amount_brut_total', 'natural_advantage_software', 'natural_advantage_other',
                         'cash_advantage', 'total_gross', 'amount_is', 'amount_cn', 'amount_igr', 'amount_tp',
                         'amount_af'):
                rec['total_' + name] = sum(lines.mapped(name))
            rec.total_employer_tax_local = sum(local.mapped('amount_employer_tax'))
            rec.total_employer_tax_expat = sum(expat.mapped('amount_employer_tax'))
            rec.total_payroll = rec.total_total_gross
            # formation professionnelle continue : même taux pour les locaux et les expatriés
            rec.exercise_contribution = round(rec.total_total_gross * 0.012)

    @api.depends('line_ids')
    def get_headcount_by_category(self):
        if self.line_ids:
            executive_number = 0
            agent_control_number = 0
            employee_number = 0
            worker_number = 0
            for rec in self.line_ids:
                if rec.category_employee_code == 'CS' or rec.category_employee_code == 'CA':
                    executive_number += 1
                if rec.category_employee_code == 'AM':
                    agent_control_number += 1
                if rec.category_employee_code == 'EM':
                    employee_number += 1
                if rec.category_employee_code == 'OU':
                    worker_number += 1

            self.executive_number = executive_number
            self.agent_control_number = agent_control_number
            self.employee_number = employee_number
            self.worker_number = worker_number

    def get_training_tax(self):
        res = []
        tax_fdfp = self.env['hr_payroll_custom.fdfp_settings'].search([])
        if tax_fdfp:
            for line in tax_fdfp:
                vals = {
                    'name': line.rule_id.name,
                    'tax': line.rate,
                    'sequence': line.sequence,
                    'gross_salary': self.total_total_gross,
                    'tax_amount': self.total_total_gross * line.rate / 100,
                    'fdfp_config_id': line.id,
                    'statement_301_id': self.id
                }
                res.append(vals)
        if res:
            self.training_tax_ids.unlink()
            self.env['hr_payroll_custom.statement_301_training_tax'].create(res)
            return True
        return False

    @api.depends('total_payroll', 'exercise_contribution', 'payments_already_made', 'commitment_on_plan')
    def compute_payment_to_be_made(self):
        for rec in self:
            payment_to_be_made = rec.exercise_contribution - (rec.payments_already_made + rec.commitment_on_plan)
            rec.payment_to_be_made = max(0, payment_to_be_made)


class Statement301Line(models.Model):
    _name = "hr_payroll_custom.statement_301_line"
    _description = "Line 301 management"
    _rec_name = "employee_id"

    employee_id = fields.Many2one("hr.employee", "Employé")
    nature_employee = fields.Selection([('local', 'Local'), ('expat', 'Expat')], string="Nature employé")
    category_employee_code = fields.Char('Catégorie', related='employee_id.employee_category_id.code', store=True)
    total_worked_days = fields.Float("Total jours travaillés/Congés")
    amount_brut_total = fields.Float("Brut Total (avant retraitement)")
    natural_advantage_software = fields.Float('Avantage en nature logiciel')
    natural_advantage_other = fields.Float('Avantage en nature autre')
    cash_advantage = fields.Float('Avantage en espèce')
    total_gross = fields.Float('Brut total (après retraitement)', compute='compute_total_gross', store=True)
    amount_is = fields.Float("ITS", help="ITS retenu sur les bulletins de la période")
    amount_cn = fields.Float("CN")
    amount_igr = fields.Float("IGR")
    amount_employer_tax = fields.Float("Impôt à la charge de l'employeur",
                                       help="ITS patronal des bulletins de la période")
    amount_tp = fields.Float('Transport')
    amount_af = fields.Float('Alloc. Fam.')
    statement_301_id = fields.Many2one("hr_payroll_custom.statement_301", "Etat 301", ondelete='cascade')  # etat_301_id

    @api.depends('amount_brut_total', 'natural_advantage_software', 'natural_advantage_other', 'cash_advantage')
    def compute_total_gross(self):
        for rec in self:
            total_gross = rec.amount_brut_total + rec.natural_advantage_software + rec.natural_advantage_other + \
                          rec.cash_advantage
            rec.total_gross = total_gross


class Statement301Versement(models.Model):
    _name = "hr_payroll_custom.statement_301_versement"
    _description = "HR 301 Versement management"
    _order = 'month'

    month = fields.Integer("Mois")
    date = fields.Date("Date")
    amount_total = fields.Float("Montant global des montants versés ou à verser")
    type = fields.Selection([('out', 'Versement'), ('in', "À verser")], default=False)
    amount_is = fields.Float("IS")
    amount_cn = fields.Float("CN")
    amount_igr = fields.Float("IGR")
    local_employee = fields.Float("Impôt employeur, personnel local")
    expat_employee = fields.Float("Impôt employeur, personnel expatrié")
    statement_301_id = fields.Many2one("hr_payroll_custom.statement_301", "Etat 301", ondelete='cascade')  # etat_301_id


class Statement301TrainingTax(models.Model):
    _name = 'hr_payroll_custom.statement_301_training_tax'
    _description = "Taxe à la formation"

    name = fields.Char('Taxe')
    sequence = fields.Integer('Sequence')
    tax = fields.Float('Taux')
    gross_salary = fields.Float('Salaire BRUT')
    tax_amount = fields.Float('Montant')
    fdfp_config_id = fields.Many2one('hr_payroll_custom.fdfp_settings', 'Taxe FDFP')
    statement_301_id = fields.Many2one("hr_payroll_custom.statement_301", "Etat 301", ondelete='cascade')  # etat_301_id
