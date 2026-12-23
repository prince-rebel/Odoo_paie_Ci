from odoo import fields, models


class ProfessionalSanctions(models.Model):
    _inherit = 'hr_custom.professional_sanctions'

    leave_id = fields.Many2one('hr.leave', 'Absence créée', readonly=True, copy=False,
                               help="Absence non payée créée par la mise à pied. La paie la déduit du salaire.")

    def action_notify(self):
        action = super().action_notify()
        self.filtered(lambda rec: rec.kind == 'suspension' and not rec.leave_id)._create_suspension_leave()
        return action

    def _create_suspension_leave(self):
        """Crée l'absence non payée de la mise à pied. Le type « Mise à pied » la valide sans approbation."""
        leave_type = self.env.ref('hr_holidays_custom.work_entry_type_suspension')
        for rec in self:
            rec.leave_id = self.env['hr.leave'].sudo().with_context(leave_skip_state_check=True).create({
                'name': rec.name,
                'employee_id': rec.employee_id.id,
                'work_entry_type_id': leave_type.id,
                'request_date_from': rec.suspension_start,
                'request_date_to': rec.suspension_end,
            })

    def action_cancel(self):
        super().action_cancel()
        for leave in self.leave_id.sudo().filtered(lambda leave: leave.state in ('confirm', 'validate1', 'validate')):
            leave.action_refuse()
        self.leave_id = False
