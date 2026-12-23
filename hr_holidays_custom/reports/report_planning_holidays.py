from dateutil.relativedelta import relativedelta
from odoo import models, fields
from datetime import datetime, timedelta, date


class EmployeeXlsx(models.AbstractModel):
    _name = 'report.hr_holidays_custom.report_planning_holidays_xls'
    _inherit = 'report.report_xlsx.abstract'
    _description = 'Planning des congés (xlsx)'

    now = datetime.now()

    title = [
        "MTLE",
        "NOM & PRENOMS",
        "SEXE",
        "FONCTION",
        "DÉPARTEMENT",
        "DIRECTION",
        "TOTAL Antérieur " + str((date.today() - relativedelta(years=1)).strftime('%Y')),
        "CONGÉS PREV " + str(now.year),
        "TOTAL " + str(now.year),
        "janv.-" + str(now.year),
        "févr.-" + str(now.year),
        'mars.-' + str(now.year),
        'avr.-' + str(now.year),
        "mai.-" + str(now.year),
        "juin.-" + str(now.year),
        "juil.-" + str(now.year),
        "août.-" + str(now.year),
        "sept.-" + str(now.year),
        "oct.-" + str(now.year),
        "nov.-" + str(now.year),
        "déc.-" + str(now.year),
        "STOCKS CONGÉS au 31 Déc." + str(now.year),
    ]
    months = [
        "Jan-" + str(now.year),
        "Feb-" + str(now.year),
        'Mar-' + str(now.year),
        'Apr-' + str(now.year),
        "May-" + str(now.year),
        "Jun" + str(now.year),
        "Jul-" + str(now.year),
        "Aug-" + str(now.year),
        "Sep-" + str(now.year),
        "Oct-" + str(now.year),
        "Nov-" + str(now.year),
        "Dec-" + str(now.year),
    ]

    cols = [
        'registration_number', 'name', 'job_id', 'number_days_estimed_holidays', 'date_from', 'duree',
    ]
    i = 0

    # Formattage pour les headers
    h_format = {
        'bold': 1,
        'border': 1,
        'font_size': 10,
        'align': 'center',
        'valign': 'vcenter',
        'bg_color': 'silver',
        'text_wrap': 1,
        'font_name': 'Helvetica'
    }

    c_format = {
        'bold': 0,
        'border': 1,
        'align': 'left',
        'valign': 'vcenter',
        'fg_color': 'white',
        'num_format': '# ##0',
        'font_name': 'Helvetica'
    }

    a_format = {
        'border': 1,
        'align': 'left',
        'valign': 'vcenter',
        'num_format': 'dd/mm/yy',
        'font_name': 'Helvetica'
    }

    a_total_format = {
        'border': 1,
        'align': 'right',
        'valign': 'vcenter',
        'num_format': '# ##0',
        'fg_color': 'gray',
        'font_name': 'Helvetica'
    }

    def formatSheet(self, sheet):
        sheet.add_table('A1:V1', {'autofilter': True})
        sheet.set_default_row(30)
        sheet.set_row(0, 35)
        sheet.set_column('A:A', 8)
        sheet.set_column('B:B', 35)
        sheet.set_column('C:C', 8)
        sheet.set_column('D:D', 35)
        sheet.set_column('E:E', 35)
        sheet.set_column('F:F', 40)
        sheet.set_column('G:G', 10)
        sheet.set_column('H:H', 10)
        sheet.set_column('I:I', 10)
        sheet.set_column('J:J', 10)
        sheet.set_column('K:K', 10)
        sheet.set_column('L:L', 10)
        sheet.set_column('M:M', 10)
        sheet.set_column('N:N', 10)
        sheet.set_column('O:O', 10)
        sheet.set_column('P:P', 10)
        sheet.set_column('Q:Q', 10)
        sheet.set_column('R:R', 10)
        sheet.set_column('S:S', 10)
        sheet.set_column('T:T', 10)
        sheet.set_column('U:U', 10)
        sheet.set_column('V:V', 20)

    def generateLines(self, sheet, lines, content_format):
        row = 1
        for line in lines:
            sheet.write(row, 0, line['registration_number'] or '', content_format)
            sheet.write(row, 1, line['name'] or '', content_format)
            sheet.write(row, 2, line['gender'] or '', content_format)
            sheet.write(row, 3, line['job_id'] or '', content_format)
            sheet.write(row, 4, line['department_id'] or '', content_format)
            sheet.write(row, 5, line['direction_id'] or '', content_format)
            sheet.write(row, 6, line['stock_holiday'], content_format)
            sheet.write(row, 7, line['number_days_estimed_holidays'], content_format)
            sheet.write(row, 8, line['total'], content_format)
            sheet.write(row, 9, '', content_format)
            sheet.write(row, 10, '', content_format)
            sheet.write(row, 11, '', content_format)
            sheet.write(row, 12, '', content_format)
            sheet.write(row, 13, '', content_format)
            sheet.write(row, 14, '', content_format)
            sheet.write(row, 15, '', content_format)
            sheet.write(row, 16, '', content_format)
            sheet.write(row, 17, '', content_format)
            sheet.write(row, 18, '', content_format)
            sheet.write(row, 19, '', content_format)
            sheet.write(row, 20, '', content_format)
            sheet.write(row, 21, line['total'], content_format)
            holiday_planning = self.env['hr_holidays_custom.planning_holidays'].search([('state', '=', 'done'),
                                                                       ('holiday_type.code', '=', 'CONG')])
            o = 8
            duree = []
            for i in self.months:
                o += 1
                for planning in holiday_planning:
                    if planning.employee_id.registration_number == line['registration_number'] and \
                            i == planning.date_from.strftime('%b-%Y'):
                        sheet.write(row, o, planning.number_of_days or '', content_format)
                        duree.append(planning.number_of_days)
                        sheet.write(row, 21, (line['total'] - sum(duree)) or line['total'], content_format)
            row += 1

    def writeHeaders(self, sheet, header_format, obj):
        col = 0
        row = 0
        for i in range(len(self.title)):
            sheet.write(row, col, self.title[i], header_format)
            col += 1

    def generate_xlsx_report(self, workbook, data, obj):
        lines = data['lines']
        sheet = workbook.add_worksheet('PLANNING CONGÉS ANNUEL')
        header_format = workbook.add_format(self.h_format)
        content_format = workbook.add_format(self.c_format)
        self.formatSheet(sheet)
        self.writeHeaders(sheet, header_format, obj)
        self.generateLines(sheet, lines, content_format)
        workbook.close()
