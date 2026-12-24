# -*- coding:utf-8 -*-

from odoo import api, fields, models, exceptions, _
import xlrd


class ImportAdvantages(models.TransientModel):
    _name = 'hr_payroll_custom.benefits_in_kind_disa'
    _description = 'Importer les avantages (Nature et espèce) DISA'

    data_file = fields.Binary("Fichier à import", required=True,
                              help="Le fichier joint doit contenir deux colonnes : 'matricule' et "
                                   " 'natural_advantage'(montant cumulé de l'avantage en nature)")

    def _get_compute_data(self, sheet):
        try:
            keys = [sheet.cell(0, col_index).value for col_index in range(sheet.ncols)]

            dict_list = []
            for row_index in range(1, sheet.nrows):
                d = {keys[col_index]: sheet.cell(row_index, col_index).value
                     for col_index in range(sheet.ncols)}
                dict_list.append(d)
            return dict_list
        except:
            return False

    def compute_data(self):
        statement = self.env['hr_payroll_custom.statement_disa'].browse(self.env.context.get('active_id'))
        book = xlrd.open_workbook(file_contents=self.data_file.content)
        sheet_names = book.sheet_names()
        if sheet_names:
            for name in sheet_names:
                sheet = book.sheet_by_name(name)
                data = self._get_compute_data(sheet)
                for dt in data:
                    matricule = dt.get('matricule') or dt.get('identification_id')
                    identification = str(int(matricule)) if isinstance(matricule, float) \
                        else str(matricule).strip()
                    id_employee = self.env['hr.employee'].search([
                        ('registration_number', '=', identification),
                        ('company_id', '=', statement.company_id.id)], limit=1).id
                    record_employe = self.env['hr_payroll_custom.statement_disa_line'].search([('employee_id', '=', id_employee),
                                                                                   ('disa_id', '=',
                                                                                    self.env.context.get('active_id'))])
                    if record_employe:
                        record_employe.natural_advantage = dt['natural_advantage']
                    else:
                        pass
