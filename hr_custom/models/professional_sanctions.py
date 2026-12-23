# -*- coding: utf-8 -*-
from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

SANCTION_KINDS = [('warning', 'Avertissement écrit'), ('suspension', 'Mise à pied sans salaire'),
                  ('dismissal', 'Licenciement')]
MAX_SUSPENSION_DAYS = 8


class ProfessionalSanctions(models.Model):
    """Mesure disciplinaire, de la demande d'explication à la notification de la sanction.

    Code du travail ivoirien : sanctions possibles (art. 17.3) ; le travailleur dispose de 72 heures
    pour s'expliquer avant toute sanction (art. 17.5).
    """
    _name = 'hr_custom.professional_sanctions'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Sanctions professionnelles'
    _order = 'date_of_penalty desc, id desc'

    name = fields.Char('Motif', required=True, tracking=True)
    description = fields.Text('Faits reprochés', help="Repris dans la demande d'explication et dans la lettre de "
                                                      "sanction.")
    employee_id = fields.Many2one('hr.employee', 'Employé', required=True, index=True, ondelete='cascade',
                                  tracking=True)
    company_id = fields.Many2one(related='employee_id.company_id', store=True)
    state = fields.Selection([('draft', 'Brouillon'), ('requested', 'Explication demandée'),
                              ('notified', 'Sanction notifiée'), ('closed', 'Sans suite'), ('cancel', 'Annulée')],
                             'Etat', default='draft', required=True, copy=False, tracking=True)

    explanation_request_datetime = fields.Datetime('Demande remise le', copy=False, tracking=True,
                                                   help="Date et heure de remise de la demande d'explication à "
                                                        "l'employé. Le délai de 72 heures part de là.")
    explanation_deadline = fields.Datetime('Réponse attendue avant le', compute='_compute_explanation_deadline',
                                           store=True)
    explanation_date = fields.Date('Explication reçue le', copy=False, tracking=True)
    explanation = fields.Text("Explication de l'employé", copy=False)

    type_sanction_id = fields.Many2one('hr_custom.type_of_penalty', 'Type sanction', tracking=True)
    kind = fields.Selection(related='type_sanction_id.kind')
    date_of_penalty = fields.Date('Date de la sanction', copy=False, tracking=True)
    number_of_days_suspension = fields.Integer('Nbre de jours', compute='_compute_number_of_days_suspension',
                                               store=True, readonly=False, tracking=True,
                                               help="Jours calendaires de mise à pied, de 1 à 8.")
    suspension_start = fields.Date('Début de la mise à pied', copy=False, tracking=True)
    suspension_end = fields.Date('Fin de la mise à pied', compute='_compute_suspension_end', store=True)

    @api.depends('explanation_request_datetime')
    def _compute_explanation_deadline(self):
        for rec in self:
            start = rec.explanation_request_datetime
            rec.explanation_deadline = start and start + relativedelta(hours=72)

    @api.depends('type_sanction_id')
    def _compute_number_of_days_suspension(self):
        for rec in self:
            if rec.kind != 'suspension':
                rec.number_of_days_suspension = 0
            elif not rec.number_of_days_suspension:
                rec.number_of_days_suspension = rec.type_sanction_id.number_of_days_suspension

    @api.depends('suspension_start', 'number_of_days_suspension')
    def _compute_suspension_end(self):
        for rec in self:
            days = rec.number_of_days_suspension
            rec.suspension_end = rec.suspension_start and days > 0 \
                and rec.suspension_start + relativedelta(days=days - 1)

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = ' - '.join(filter(None, [rec.employee_id.name, rec.name]))

    def action_request_explanation(self):
        for rec in self.filtered(lambda r: r.state == 'draft'):
            rec.write({
                'state': 'requested',
                'explanation_request_datetime': rec.explanation_request_datetime or fields.Datetime.now(),
            })
        return self.action_print_explanation_request()

    def action_print_explanation_request(self):
        return self.env.ref('hr_custom.action_report_explanation_request').report_action(self)

    def action_print_sanction_letter(self):
        return self.env.ref('hr_custom.action_report_sanction_letter').report_action(self)

    def _check_can_notify(self):
        self.ensure_one()
        if self.state != 'requested':
            raise ValidationError(_("Remettez d'abord une demande d'explication à l'employé."))
        if not self.type_sanction_id.kind:
            raise ValidationError(_("Choisissez un type de sanction, et vérifiez que sa nature est renseignée."))
        if not (self.explanation or self.explanation_date) and fields.Datetime.now() < self.explanation_deadline:
            raise ValidationError(_("L'employé a 72 heures pour s'expliquer. Saisissez son explication, ou attendez "
                                    "la fin du délai."))
        if self.kind == 'suspension':
            if not 1 <= self.number_of_days_suspension <= MAX_SUSPENSION_DAYS:
                raise ValidationError(_("Une mise à pied dure de 1 à %s jours.", MAX_SUSPENSION_DAYS))
            if not self.suspension_start:
                raise ValidationError(_("Indiquez le premier jour de la mise à pied."))

    def action_notify(self):
        for rec in self:
            rec._check_can_notify()
            rec.write({'state': 'notified', 'date_of_penalty': rec.date_of_penalty or fields.Date.context_today(rec)})
        return self.action_print_sanction_letter()

    def action_close(self):
        self.filtered(lambda r: r.state in ('draft', 'requested')).state = 'closed'

    def action_cancel(self):
        self.state = 'cancel'

    def action_to_draft(self):
        self.filtered(lambda r: r.state in ('closed', 'cancel')).state = 'draft'

    @api.ondelete(at_uninstall=False)
    def _unlink_except_notified(self):
        if any(rec.state == 'notified' for rec in self):
            raise ValidationError(_("Annulez la sanction notifiée avant de la supprimer."))


class TypePenalty(models.Model):
    _name = 'hr_custom.type_of_penalty'
    _description = "Type de sanctions"

    name = fields.Char('Libelle', required=True)
    kind = fields.Selection(SANCTION_KINDS, 'Nature', required=True, default='warning')
    number_of_days_suspension = fields.Integer('Nbre de jours', help="Nombre de jours de suspension proposé")
