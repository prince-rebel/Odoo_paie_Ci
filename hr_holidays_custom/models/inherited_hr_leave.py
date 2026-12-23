from odoo import fields, models


class HrLeave(models.Model):
    _inherit = 'hr.leave'

    resumption_of_service = fields.Boolean('Reprise de service', default=False)
    number_due = fields.Integer("Nbre jour max", related="work_entry_type_id.max_days",
                                help="Nombre de jours max qu'il est possible de prendre")


class HrWorkEntryType(models.Model):
    # Depuis Odoo 20, les types de congés sont des types de prestation (hr.work.entry.type).
    # Le décompte en jours calendaires est natif : champ count_days_as.
    _inherit = 'hr.work.entry.type'

    legal_absences = fields.Boolean('Absence légale', default=False)
    max_days = fields.Integer('Nbre max jours', help="Nombre de jours maximum qui peut être pris", default=0)
