# -*- coding: utf-8 -*-

from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
from dateutil.relativedelta import relativedelta
from datetime import datetime
from .employee_children import Type_gender
import logging

_logger = logging.getLogger(__name__)


Type_employee = [('h', 'Horaire'), ('j', 'Journalier'), ('m', 'Mensuel')]
Type_payment_method = [('espece', 'Espèces'), ('virement', 'Virement bancaire'), ('cheque', 'Chèques')]
# Au-delà, la cotisation CMU des enfants est payée en entier par le salarié
CMU_MAX_CHILDREN = 6

Type_employee_status = [('cadre', 'Cadre'), ('non_cadre', 'Non cadre'), ('csup', 'Csup')]


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    def button_mission_pro(self):
        active_id = self.id
        return {
            'name': "Mission professionnelle",
            'id': self.id,
            'res_model': 'hr_custom.professional_mission',
            'type': 'ir.actions.act_window',
            'context': {"default_employee_id": active_id},
            'domain':[('employee_id','=',active_id)],
            'view_mode': 'list,form',
        }

    def button_work_accident(self):
        active_id = self.id
        return {
            'name': "Accidents de travail",
            'id': self.id,
            'res_model': 'hr_custom.work_accident',
            'type': 'ir.actions.act_window',
            'context': {"default_employee_id": active_id},
            'domain':[('employee_id','=',active_id)],
            'view_mode': 'list,form',
        }
    @api.depends('marital', 'children', 'disabled_children', 'extra_half_part')
    def _get_part_igr(self):
        """Nombre de parts pour la réduction d'ITS (CGI art. 120, ordonnance n° 2023-719 du 13/09/2023).

        Seuls le mariage et le veuvage avec enfants ouvrent des parts : un concubin, comme une situation
        non renseignée, compte comme un célibataire.
        """
        for rec in self:
            children = rec.children
            if rec.marital == 'married':
                parts = 2 + children * 0.5
            elif not children:
                parts = 1.5 if rec.extra_half_part else 1
            elif rec.marital == 'widower':
                parts = 2 + children * 0.5
            else:
                parts = 1.5 + children * 0.5
            # un enfant infirme donne une part entière au lieu d'une demi-part
            parts += min(rec.disabled_children, children) * 0.5
            rec.part_igr = min(parts, 5)

    @api.depends('total_children', 'children', 'childrens_ids.active', 'childrens_ids.date_of_birth',
                 'childrens_ids.disabled', 'company_id.max_age_child_social')
    def _compute_social_children(self):
        """Enfants couverts par la CMU et comptés pour les congés des mères (moins de 21 ans ou infirmes)."""
        for emp in self:
            if emp.childrens_ids:
                emp.social_children = len(emp.childrens_ids.filtered(
                    lambda c: c.active and (c.disabled or c.age <= emp.company_id.max_age_child_social)))
            else:
                # liste non saisie (reprise initiale) : on se fie au nombre indiqué
                emp.social_children = emp.total_children or emp.children

    @api.depends('marital', 'spouse_employed', 'social_children')
    def _get_nb_part_cmu(self):
        """Personnes dont la cotisation CMU est partagée entre l'employeur et le salarié : le salarié,
        son conjoint sans emploi et six enfants au plus. Les enfants suivants sont à la charge du salarié."""
        for emp in self:
            spouse = 1 if emp.marital == 'married' and not emp.spouse_employed else 0
            emp.part_cmu = 1 + spouse + min(emp.social_children, CMU_MAX_CHILDREN)
            emp.cmu_extra_children = max(emp.social_children - CMU_MAX_CHILDREN, 0)

    @api.constrains('identification_cnps')
    def check_identification_cnsp(self):
        """
        This function checks that the registered CNPS number respects the number of mandatory characters
        :return:
        """
        for rec in self:
            if rec.identification_cnps and len(rec.identification_cnps) < 12:
                raise ValidationError(
                    _("Le numéro CNPS est de 12 caractères, merci de faire les vérifications nécessaires."))

    @api.depends('hiring_date', 'departure_date')
    def _get_seniority(self):
        """
        This function makes it possible to calculate the seniority of the employee in the company since his hiring date
        :return: none
        """
        today = fields.Date.today()

        for emp in self:
            if not emp.hiring_date:
                emp.seniority_employee = 0
                continue
            # En Odoo 19, les champs Date retournent directement des objets date
            hiring_date = emp.hiring_date
            if emp.departure_date:
                this_date = min(today, emp.departure_date)
            else:
                this_date = today
            tmp = relativedelta(this_date, hiring_date)
            emp.seniority_employee = tmp.years

    first_name = fields.Char("Prénoms")
    # En Odoo 19, le sexe est sur hr.version. Ce champ related assure la compatibilité.
    gender = fields.Selection(related='version_id.sex', string='Sexe', store=False, readonly=True)
    identification_cnps = fields.Char('N° CNPS', size=12)
    employee_category_id = fields.Many2one('hr_custom.employee_category', 'Catégorie employé',
                                           help="Catégorie de l'employé. Ex: Cadre, Employé, Agent de maitrise...")
    type = fields.Selection(Type_employee, 'Type', default=False,
                            help="Ce type est utilisé pour la génération des déclations sociales/fiscales telle que "
                                 "la CNPS")
    identification_cmu = fields.Char('N° CMU')
    part_igr = fields.Float(compute=_get_part_igr, string='Part IGR', tracking=True)
    part_cmu = fields.Integer("Nombre de part CMU", compute="_get_nb_part_cmu", tracking=True)
    cmu_extra_children = fields.Integer("Enfants CMU au-delà de six", compute="_get_nb_part_cmu",
                                        help="Leur cotisation CMU est payée en entier par le salarié.")
    social_children = fields.Integer("Enfants de moins de 21 ans", compute="_compute_social_children",
                                     help="Utilisé pour la CMU et les congés des mères.")
    disabled_children = fields.Integer("Enfants infirmes à charge", compute='_compute_children', store=True,
                                       readonly=False, help="Chacun donne une part entière au lieu d'une demi-part.")
    extra_half_part = fields.Boolean(
        "Demi-part supplémentaire",
        help="Pour un célibataire, divorcé ou veuf sans enfant à charge, dans les cas prévus par l'article 120 du "
             "Code général des impôts : enfants majeurs, enfant décédé, enfant adopté ou pension d'invalidité "
             "d'au moins 40 %.")
    spouse_employed = fields.Boolean("Conjoint(e) avec emploi",
                                     help="Un conjoint qui travaille cotise lui-même à la CMU : il n'est pas compté ici.")
    hiring_date = fields.Date("Date d'embauche", compute='_compute_hiring_date', store=True, readonly=False,
                              tracking=True, help="Reprise du premier contrat si elle n'est pas saisie. À corriger si "
                                                  "l'ancienneté remonte plus loin.")
    seniority_employee = fields.Integer("Anciennété", compute="_get_seniority")
    total_children = fields.Integer('Nombre enfant total', compute='_compute_children',
                                    store=True, readonly=False)
    childrens_ids = fields.One2many('hr_custom.employee_children', 'employee_id', 'Enfants')
    level_of_study_id = fields.Many2one('hr_custom.employee_degree', "Niveau d'étude")
    direction_id = fields.Many2one('hr.department', 'Direction', domain="[('type', '=', 'direction')]")
    service_id = fields.Many2one('hr.department', 'Service', domain="[('type', '=', 'service')]")

    nature_employe = fields.Selection([('local', 'Local'), ('expat', 'Expatrié')], "Nature de l'employé",
                                      default='local')
    payment_method = fields.Selection(Type_payment_method, string='Moyens de paiement', default='espece', tracking=True)
    employee_status = fields.Selection(Type_employee_status, string="Statut", tracking=True,
                                       help="Le statut de l'employé. Il permet de distinguer les cadres supérieurs, "
                                            "des cadres et des non-cadre et les ")
    first_retirement_notification_date = fields.Date("Date première alerte retraite",
                                                     compute='_compute_retirement_dates', store=True)
    second_retirement_notification_date = fields.Date("Date seconde alerte retraite",
                                                      compute='_compute_retirement_dates', store=True)
    estimated_date_retirement = fields.Date("Date prévisionnelle départ retraite",
                                            compute='_compute_retirement_dates', store=True)
    medical_visit_ids = fields.One2many('hr_custom.medical_visit', 'employee_id', 'Visites médicales',
                                        help="Les visites médicales de l'employé")
    professional_sanctions_ids = fields.One2many('hr_custom.professional_sanctions', 'employee_id', string='Sanctions',
                                                 help="Les sanctions de l'employé")
    mission_ids = fields.One2many('hr_custom.professional_mission', 'employee_id', string='Missions')
    work_accident_ids = fields.One2many('hr_custom.work_accident', 'employee_id', string='Accidents de travail')

    # SPOUSE'S INFORMATIONS
    conjoint_name = fields.Char(string="Nom conjoint(e)", groups="hr.group_hr_user", tracking=True)
    conjoint_first_name = fields.Char(string="Prénoms conjoint(e)", groups="hr.group_hr_user", tracking=True)
    gender_conjoint = fields.Selection(Type_gender, "Sexe conjoint(e)", groups="hr.group_hr_user", tracking=True)
    num_cmu_conjoint = fields.Char('N° CMU conjoint', tracking=True)

    def _get_employment_dates(self):
        """Dates d'entrée et de sortie de l'employé (la sortie est False tant qu'elle n'est pas connue)."""
        self.ensure_one()
        versions = self.with_context(active_test=False).version_ids
        starts = [date for date in versions.mapped('contract_date_start') if date]
        start = self.hiring_date or (min(starts) if starts else False)
        last_version = versions.filtered('contract_date_start').sorted('contract_date_start')[-1:]
        return start, self.departure_date or last_version.contract_date_end

    def _get_job_history(self, start, end):
        """Emplois occupés entre deux dates, d'après l'historique du dossier (versions)."""
        self.ensure_one()
        versions = self.with_context(active_test=False).version_ids.filtered(
            lambda v: v.date_version <= end).sorted('date_version')
        jobs = []
        for version in versions:
            name = version.job_id.name or version.job_title
            if not name or (jobs and jobs[-1]['name'] == name):
                continue
            version_start = max(version.date_version, start) if jobs else start
            if jobs:
                jobs[-1]['end'] = version_start - relativedelta(days=1)
            jobs.append({'name': name, 'start': version_start, 'end': end})
        return [job for job in jobs if job['start'] <= job['end']]

    def _get_children_in_charge(self):
        """Enfants comptés pour l'ITS : mineurs, étudiants avec certificat de fréquentation, ou infirmes."""
        self.ensure_one()
        company = self.company_id
        return self.childrens_ids.filtered(lambda c: c.active and (
            c.disabled or c.age <= company.max_age_child
            or (c.study_certificate and c.age <= company.max_age_child_certificat)))

    @api.depends("childrens_ids", "childrens_ids.active", "childrens_ids.date_of_birth",
                 "childrens_ids.study_certificate", "childrens_ids.disabled", "company_id.max_age_child",
                 "company_id.max_age_child_certificat")
    def _compute_children(self):
        """Enfants de la liste : total et infirmes à charge. Une valeur saisie est gardée tant que la liste
        (ou les âges limites de la société) ne change pas."""
        for emp in self:
            emp.total_children = len(emp.childrens_ids)
            emp.disabled_children = len(emp._get_children_in_charge().filtered('disabled'))

    @api.model_create_multi
    def create(self, vals_list):
        employees = super().create(vals_list)
        # La liste est créée avant que le dossier soit rattaché à l'employé : le nombre écrit alors est perdu
        self.browse([
            emp.id for emp, vals in zip(employees, vals_list) if vals.get('childrens_ids') and 'children' not in vals
        ])._update_children_in_charge()
        return employees

    def _update_children_in_charge(self):
        """Reporte le nombre d'enfants à charge dans le champ d'Odoo (dossier en cours de l'employé).

        Écrit seulement quand la liste des enfants ou les âges limites changent : les anciens dossiers
        et le nombre saisi sans liste sont gardés.
        """
        for emp in self:
            in_charge = len(emp._get_children_in_charge())
            if emp.children != in_charge:
                emp.children = in_charge

    @api.depends('first_contract_date')
    def _compute_hiring_date(self):
        for emp in self:
            start = emp.first_contract_date
            # une embauche ne peut pas suivre le premier contrat : la date du contrat a été corrigée
            if start and (not emp.hiring_date or start < emp.hiring_date):
                emp.hiring_date = start

    @api.depends('birthday', 'company_id.retirement_age', 'company_id.first_retirement_alert',
                 'company_id.second_retirement_alert')
    def _compute_retirement_dates(self):
        """Date de départ à la retraite et dates des deux alertes qui la précèdent."""
        for emp in self:
            company = emp.company_id
            retirement = emp.birthday + relativedelta(years=company.retirement_age) if emp.birthday else False
            emp.estimated_date_retirement = retirement
            emp.first_retirement_notification_date = retirement and retirement - relativedelta(
                months=company.first_retirement_alert)
            emp.second_retirement_notification_date = retirement and retirement - relativedelta(
                months=company.second_retirement_alert)

    def cron_send_mail_retirement(self):
        """
        Fonction permettant d'envoyer des emails de notification concernant les départs à la retraite
        :return:
        """
        today = datetime.today()
        employees = self.search(['|', ('first_retirement_notification_date', '=', today),
                                 ('second_retirement_notification_date', '=', today)])
        if employees:
            email_template_id = self.env.ref('hr_custom.template_email_retirement').id
            email_template = self.env['mail.template'].browse(email_template_id)
            for employee in employees:
                email_template.send_mail(employee.id, force_send=True)


class EmployeeCategory(models.Model):
    _name = 'hr_custom.employee_category'
    _description = "Categorie des employés"
    _order = 'sequence'

    name = fields.Char('Désignation')
    code = fields.Char('Code', size=2)
    sequence = fields.Integer('Séquence')
    description = fields.Text('Description')
