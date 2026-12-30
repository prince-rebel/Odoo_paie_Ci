# -*- coding: utf-8 -*-
# Migration Odoo 17 → 19 : hr.contract remplacé par hr.version
from odoo import fields, models, api
import logging

_logger = logging.getLogger(__name__)


class HrVersion(models.Model):
    _inherit = 'hr.version'

    extra_pay = fields.Integer('Sursalaire', help="le sursalaire de l'employé")
    convention_id = fields.Many2one("hr_custom.convention", "Convention")
    activity_area_id = fields.Many2one("hr_custom.activity_area", "Secteur", help="Secteur d'activité")
    fixed_premiums_ids = fields.One2many("hr_payroll_custom.fixed_premiums", 'version_id', "Primes Fixes", copy=True)
    gratification_base = fields.Selection(
        [('gross', "Brut imposable mensuel du salarié"), ('category', "Salaire minimum de la catégorie")],
        string="Base de la gratification", help="À remplir si ce salarié suit une autre règle que sa société.")
    gratification_rate = fields.Float(
        "Taux de la gratification (%)", help="À remplir si ce salarié suit un autre taux que sa société. 0 : celui de la société.")
    hs15_hours = fields.Float("Heures à 15 %", help="Heures supplémentaires payées chaque mois, reprises sur le bulletin.")
    hs50_hours = fields.Float("Heures à 50 %", help="Heures supplémentaires payées chaque mois, reprises sur le bulletin.")
    hs75_hours = fields.Float("Heures à 75 %", help="Heures supplémentaires payées chaque mois, reprises sur le bulletin.")
    hs100_hours = fields.Float("Heures à 100 %", help="Heures supplémentaires payées chaque mois, reprises sur le bulletin.")
    cdd_indemnity_excluded = fields.Boolean(
        "Indemnité de fin de CDD non due", copy=False,
        help="À cocher si le salarié refuse un CDI équivalent, rompt lui-même le contrat avant son terme, ou en cas "
             "de faute lourde (Code du travail, art. 15.8).")
    cdd_previous_gross = fields.Monetary(
        "Salaires bruts du CDD avant Odoo", copy=False,
        help="Total des bruts déjà versés pour ce CDD sans bulletin dans Odoo. Ajouté à la base de l'indemnité de 3 %.")
    # Note : wage existe déjà sur hr.version (Monetary). On le remplit via onchange salary_category_id.
    # salary_category_id est défini dans hr_custom sur hr.version.

    @api.onchange("convention_id")
    def on_change_convention_id(self):
        for rec in self:
            if rec.convention_id:
                return {'domain': {'activity_area_id': [('convention_id', '=', rec.convention_id.id)]}}
            else:
                return {'domain': {'activity_area_id': [('convention_id', '=', False)]}}

    @api.onchange("activity_area_id")
    def on_change_activity_area_id(self):
        for rec in self:
            if rec.activity_area_id:
                return {'domain': {'salary_category_id': [('activity_area_id', '=', rec.activity_area_id.id)]}}
            else:
                return {'domain': {'salary_category_id': [('activity_area_id', '=', False)]}}

    @api.depends('salary_category_id')
    def on_change_salary_category_id(self):
        for rec in self:
            if rec.salary_category_id:
                rec.wage = rec.salary_category_id.category_salary_amount
            else:
                rec.wage = 0


class FixedPremiums(models.Model):
    _name = 'hr_payroll_custom.fixed_premiums'
    _description = "Primes fixes"

    prime_type_id = fields.Many2one(
        'hr_payroll_custom.prime_type', 'Type de prime', required=True,
        help="Sélectionnez une rubrique créée dans la configuration des primes. "
             "La règle salariale correspondante sera appliquée automatiquement."
    )
    is_taxable = fields.Boolean('Imposable', related='prime_type_id.is_taxable', store=False)
    # Migration Odoo 19 : contract_id → version_id
    version_id = fields.Many2one('hr.version', 'Dossier employé', ondelete='cascade')
    amount = fields.Integer('Montant')
    is_transport = fields.Boolean(compute='_compute_is_transport')
    transport_excess = fields.Selection([
        ('taxed', "Payé et imposé"),
        ('exempt', "Payé sans impôt"),
        ('unpaid', "Non payé"),
    ], string="Transport au-delà du plafond", default='taxed', required=True,
        help="Traitement de la part de la prime de transport qui dépasse le plafond de la société.")

    @api.depends('prime_type_id')
    def _compute_is_transport(self):
        for rec in self:
            rec.is_transport = rec.prime_type_id.code == 'TRSP'
