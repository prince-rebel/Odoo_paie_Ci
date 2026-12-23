# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.fields import Command


class PrimeType(models.Model):
    _name = 'hr_payroll_custom.prime_type'
    _description = 'Type de prime / rubrique salariale'
    _order = 'name'

    name = fields.Char('Libellé', required=True)
    code = fields.Char('Code', required=True, size=10,
                        help="Code unique de la rubrique (ex: LOG, RESP_DIR, PROD). "
                             "Max 10 caractères, sans espaces.")
    is_taxable = fields.Boolean(
        'Imposable', default=True,
        help="Coché = prime imposable (entre dans le Brut, soumise à ITS et CNPS).\n"
             "Décoché = prime non imposable (ex: transport, logement NI — ajoutée au Brut Total uniquement)."
    )
    appears_on_payslip = fields.Boolean('Visible sur bulletin', default=True)
    description = fields.Char('Description')
    active = fields.Boolean(default=True)

    # Rubrique gérée par le système (TRSP, ASM, CMU) : pas de règle auto-créée
    is_system = fields.Boolean('Rubrique système', default=False, readonly=True,
                                help="Les rubriques système sont gérées par le module. "
                                     "Leur règle salariale est définie dans le code et ne peut pas être supprimée.")

    salary_rule_id = fields.Many2one(
        'hr.salary.rule', 'Règle salariale', readonly=True, ondelete='set null',
        help="Règle qui reçoit le montant de la prime sur le bulletin.",
    )
    _code_unique = models.Constraint(
        'UNIQUE(code)',
        'Ce code est déjà utilisé. Choisissez un code unique.',
    )

    @api.constrains('code')
    def _check_code(self):
        for rec in self:
            if not rec.code.isidentifier():
                raise ValidationError(
                    f"Le code '{rec.code}' est invalide. Utilisez uniquement des lettres, chiffres et '_', "
                    f"sans espaces ni caractères spéciaux."
                )

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for rec in records:
            rec._setup_salary_infrastructure()
        return records

    def write(self, vals):
        res = super().write(vals)
        for rec in self.filtered(lambda r: r.salary_rule_id and not r.is_system):
            update = {}
            if 'name' in vals:
                update['name'] = rec.name
            if 'appears_on_payslip' in vals:
                update['appears_on_payslip'] = rec._get_rule_visibility()
            if update:
                rec.salary_rule_id.write(update)
        return res

    def _get_rule_visibility(self):
        return 'always' if self.appears_on_payslip else 'never'

    def unlink(self):
        for rec in self:
            if rec.is_system:
                raise ValidationError(
                    f"La rubrique '{rec.name}' est une rubrique système et ne peut pas être supprimée."
                )
            if rec.salary_rule_id:
                rec.salary_rule_id.write({'active': False})
        return super().unlink()

    def _setup_salary_infrastructure(self):
        """Crée la règle salariale de la prime. Dans Odoo 20, la règle est aussi l'entrée du bulletin."""
        self.ensure_one()
        if self.salary_rule_id or self.is_system:
            return
        structure = self.env.ref('hr_payroll_custom.structure_cdi_cdd')
        if self.is_taxable:
            category = self.env.ref('hr_payroll_custom.cat_prim')
            sequence = 130  # après PANC (102), avant BRUT (300)
        else:
            category = self.env.ref('hr_payroll_custom.cat_indmni')
            sequence = 520  # après TRSP (501)

        rules = self.env['hr.salary.rule'].search([('struct_ids', 'in', structure.ids)])
        rule = rules.filtered(lambda r: r.code == self.code)
        if rule:
            raise ValidationError(
                f"Le code '{self.code}' est déjà celui de la règle « {rule[0].name} ». Choisissez un autre code.")
        used_sequences = set(rules.mapped('sequence'))
        while sequence in used_sequences:
            sequence += 1

        self.salary_rule_id = self.env['hr.salary.rule'].create({
            'name': self.name,
            'code': self.code,
            'sequence': sequence,
            'struct_ids': [Command.link(structure.id)],
            'category_ids': [Command.link(category.id)],
            'country_id': structure.country_id.id,
            'input_usage_payslip': True,
            'condition_select': 'python',
            'condition_python': f"result = '{self.code}' in inputs",
            'amount_select': 'code',
            'amount_python_compute': f"result = inputs['{self.code}'].amount\nresult_name = inputs['{self.code}'].name",
            'appears_on_payslip': self._get_rule_visibility(),
        })
