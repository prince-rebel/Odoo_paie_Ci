# -*- coding: utf-8 -*-

from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
from dateutil.relativedelta import relativedelta
from datetime import datetime
from . import emergency_contacts
import logging

_logger = logging.getLogger(__name__)


Type_employee = [('h', 'Horaire'), ('j', 'Journalier'), ('m', 'Mensuel')]
Type_payment_method = [('espece', 'Espèces'), ('virement', 'Virement bancaire'), ('cheque', 'Chèques')]
# Au-delà, la cotisation CMU des enfants est payée en entier par le salarié
CMU_MAX_CHILDREN = 6

Type_employee_status = [('cadre', 'Cadre'), ('non_cadre', 'Non cadre'), ('csup', 'Csup')]


class HrEmployee(models.Model):
    _inherit = 'hr.employee'
    address_home_id = fields.Many2one('res.partner', string='Home Address', help="Employee's home address")
    
    @api.onchange('address_id')
    def _onchange_address_home_id(self):
        if self.address_id:
            self.address_home_id = self.address_id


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
    @api.depends('marital', 'children')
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
    hiring_date = fields.Date("Date d'embauche", tracking=True)
    seniority_employee = fields.Integer("Anciennété", compute="_get_seniority")
    age = fields.Integer('Âge employé', compute='_get_age_employee')
    total_children = fields.Integer('Nombre enfant total', compute='_compute_children',
                                    store=True, readonly=False)
    childrens_ids = fields.One2many('hr_custom.employee_children', 'employee_id', 'Enfants')
    diplome_id = fields.Many2one('hr_custom.diploma', 'Diplôme', help="Renseigner le diplôme le plus élévé")
    study_area_id = fields.Many2one('hr_custom.study_area', 'Domaine', help="Renseigner le domaine d'étude")
    children = fields.Integer(compute="_compute_children", store=True, readonly=False, tracking=True)
    salary_category_id = fields.Many2one('hr_custom.salary_category', 'Catégorie salariale',
                                         help="Catégorie salariale de l'employé")
    piece_identite_id = fields.Many2one("hr_custom.identity_card", "Pièce d'identité")
    num_piece = fields.Char("Numéro de la pièce",
                            help="Renseignez le numéro de la pièce que vous avez sélectionné plus haut")
    emergency_contacts_ids = fields.One2many('hr_custom.emergency_contacts', 'employee_id', 'Personnes à contacter')
    level_of_study_id = fields.Many2one('hr_custom.employee_degree', "Niveau d'étude")
    direction_id = fields.Many2one('hr.department', 'Direction', domain="[('type', '=', 'direction')]")
    service_id = fields.Many2one('hr.department', 'Service', domain="[('type', '=', 'service')]")

    nature_employe = fields.Selection([('local', 'Local'), ('expat', 'Expatrié')], "Nature de l'employé",
                                      default='local')
    payment_method = fields.Selection(Type_payment_method, string='Moyens de paiement', default='espece', tracking=True)
    employee_status = fields.Selection(Type_employee_status, string="Statut", tracking=True,
                                       help="Le statut de l'employé. Il permet de distinguer les cadres supérieurs, "
                                            "des cadres et des non-cadre et les ")
    first_retirement_notification_date = fields.Date("Date première alerte retraite")#date_first_alerte_retraite
    second_retirement_notification_date = fields.Date("Date seconde alerte retraite")#date_second_alerte_retraite
    estimated_date_retirement = fields.Date("Date prévisionnelle départ retraite")
    medical_visit_ids = fields.One2many('hr_custom.medical_visit', 'employee_id', 'Visites médicales',
                                        help="Les visites médicales de l'employé")
    professional_sanctions_ids = fields.One2many('hr_custom.professional_sanctions', 'employee_id', string='Sanctions',
                                                 help="Les sanctions de l'employé")
    mission_ids = fields.One2many('hr_custom.professional_mission', 'employee_id', string='Missions')
    work_accident_ids = fields.One2many('hr_custom.work_accident', 'employee_id', string='Accidents de travail')

    # SPOUSE'S INFORMATIONS
    conjoint_name = fields.Char(string="Nom conjoint(e)", groups="hr.group_hr_user", tracking=True)
    conjoint_first_name = fields.Char(string="Prénoms conjoint(e)", groups="hr.group_hr_user", tracking=True)
    gender_conjoint = fields.Selection(emergency_contacts.Type_gender, "Sexe conjoint(e)", groups="hr.group_hr_user", tracking=True)
    birthplace = fields.Char("Lieu de naissance", groups="hr.group_hr_user", tracking=True)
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

    @api.depends("childrens_ids", "childrens_ids.active", "childrens_ids.date_of_birth",
                 "childrens_ids.study_certificate", "childrens_ids.disabled", "company_id.max_age_child",
                 "company_id.max_age_child_certificat")
    def _compute_children(self):
        """
            Function to determine the number of children taken into account in the calculation of certain premiums.
            The fields are stored and editable: a value typed by the user is kept, and it is recalculated
            only when the list of children (or the age limits of the company) changes.
        :return:
        """
        for emp in self:
            emp.total_children = len(emp.childrens_ids)
            in_charge = emp.childrens_ids.filtered(lambda c: c.active and (
                c.disabled or c.age <= emp.company_id.max_age_child
                or (c.study_certificate and c.age <= emp.company_id.max_age_child_certificat)))
            emp.children = len(in_charge)
            emp.disabled_children = len(in_charge.filtered('disabled'))

    @api.constrains('identification_id', 'company_id')
    def _check_unique_name(self):
        """
        This function checks the uniqueness of the employee identification number within the company
        :return:
        """
        for rec in self.filtered('identification_id'):
            count_identification_id = self.search_count([
                ('identification_id', '=', rec.identification_id),
                ('company_id', '=', rec.company_id.id),
                ('id', '!=', rec.id),
            ])
            if count_identification_id > 0:
                raise ValidationError(
                    _("Ce matricule est déjà utilisé par un autre employé. S'il s'agit du même employé, veuillez le "
                      "rechercher et actualiser les données nécessaires. Dans le cas contraire, attribuez un matricule "
                      "différent de ceux existant."))

    @api.depends('birthday')
    def _get_age_employee(self):
        # En Odoo 19, les champs Date retournent directement des objets date
        this_date = fields.Date.today()
        for emp in self:
            if not emp.birthday:
                emp.age = 0
                continue
            tmp = relativedelta(this_date, emp.birthday)
            emp.age = tmp.years
            emp.determine_date_retirement()

    def determine_date_retirement(self, employees=False):
        """
        Cette fonction permet de déterminer les dates de notifications pour le départ à la retraite d'un employé ou du
        liste d'employés
        :param employees: Liste des employés
        :return: True
        """
        employees = employees if employees else self
        for rec in employees:
            if rec.company_id and rec.birthday:
                # En Odoo 19, birthday est déjà un objet date
                date_retirement = rec.birthday + relativedelta(years=rec.company_id.retirement_age)
                first_date = date_retirement + relativedelta(months=-rec.company_id.first_retirement_alert)
                second_date = date_retirement + relativedelta(months=-rec.company_id.second_retirement_alert)
                rec.first_retirement_notification_date = first_date
                rec.second_retirement_notification_date = second_date
                rec.estimated_date_retirement = date_retirement
        return True

    def cron_determine_date_retirement_all_employee(self): #determine_date_retirement_all_employee
        """
        Cette actions planifiées permet de détermniner les dates de départ à la retraite de l'ensemble des employés
        :return: Null
        """
        all_employee = self.env['hr.employee'].search([])
        self.determine_date_retirement(all_employee)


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
