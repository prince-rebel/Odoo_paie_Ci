# -*- coding: utf-8 -*-

from odoo import fields, models, api
from dateutil.relativedelta import relativedelta

Type_gender = [('male', 'Masculin'), ('female', 'Féminin'), ('other', 'Autre')]


class EmployeeChildren(models.Model):
    _name = 'hr_custom.employee_children'
    _description = 'Enfants des employées'

    @api.depends('date_of_birth')
    def _get_age_child(self):
        this_date = fields.Datetime.now()
        for child in self:
            date_of_birth = fields.Datetime.from_string(child.date_of_birth)
            delta = relativedelta(this_date, date_of_birth)
            child.age = delta.years

    @api.depends('name', 'first_name')
    def _compute_display_name(self):
        for child in self:
            child.display_name = ' '.join(filter(None, [child.name, child.first_name]))

    name = fields.Char('Nom', size=128, )
    first_name = fields.Char("Prénoms", size=225)
    date_of_birth = fields.Date("Date de naissance")
    mobile = fields.Char('Portable', size=128)
    email = fields.Char('email', size=128)
    num_cmu = fields.Char("N° CMU")
    employee_id = fields.Many2one('hr.employee', 'Employé')
    age = fields.Integer('Âge', compute="_get_age_child")
    gender = fields.Selection(Type_gender, "Sexe")
    study_certificate = fields.Boolean('Certificat de fréquentation', default=False,
                                       help="Cocher le bouton si vous avez reçu un certificat de fréquentation pour "
                                            "cet enfant, ensuite ajouter le document numérique dans les documents")
    disabled = fields.Boolean('Enfant infirme', help="Compté à charge quel que soit son âge, pour une part entière.")
    active = fields.Boolean('Actif', default=True)

    @api.model_create_multi
    def create(self, vals_list):
        children = super().create(vals_list)
        children.employee_id._update_children_in_charge()
        return children

    def write(self, vals):
        employees = self.employee_id
        res = super().write(vals)
        if {'employee_id', 'active', 'date_of_birth', 'study_certificate', 'disabled'} & vals.keys():
            (employees | self.employee_id)._update_children_in_charge()
        return res

    def unlink(self):
        employees = self.employee_id
        res = super().unlink()
        employees._update_children_in_charge()
        return res
