# -*- coding: utf-8 -*-

from odoo import fields, models, api, _
from odoo.exceptions import ValidationError

class EmployeeDegree(models.Model):
    _name = "hr_custom.employee_degree"
    _description = "Niveau d'étude"
    _order = "sequence"

    name = fields.Char('Niveau')
    sequence = fields.Integer('Sequence', help="Est utilisé pour l'affichage des niveaux d'étude.", default=1)

    @api.constrains('name')
    def _check_unique_name(self):
        for rec in self:
            count_name = self.search_count([('name','=', rec.name),('id','!=',rec.id)])
            if count_name > 0:
                raise ValidationError(_("Le niveau d'étude doit être unique"))
