# -*- coding: utf-8 -*-
from odoo import _, models
from odoo.exceptions import ValidationError


class ReportEmploymentCertificate(models.AbstractModel):
    _name = 'report.hr_custom.report_employment_certificate'
    _description = 'Certificat de travail'

    def _get_report_values(self, docids, data=None):
        employees = self.env['hr.employee'].browse(docids)
        periods = {}
        for employee in employees:
            start, end = employee._get_employment_dates()
            if not (start and end):
                raise ValidationError(_("%s : le certificat de travail demande une date d'embauche et une date de "
                                        "sortie. Enregistrez d'abord la fin de collaboration.", employee.name))
            periods[employee.id] = {'start': start, 'end': end, 'jobs': employee._get_job_history(start, end)}
        return {'doc_ids': docids, 'doc_model': 'hr.employee', 'docs': employees, 'periods': periods}
