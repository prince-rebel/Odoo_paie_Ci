# -*- coding: utf-8 -*-
"""Reprise des champs du module remplacés par les champs natifs d'Odoo 20.

Les anciennes colonnes existent encore à ce stade : Odoo ne les supprime qu'à la fin de la mise à jour.
"""

from odoo import api, SUPERUSER_ID
from odoo.tools.sql import column_exists, set_not_null


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env.flush_all()

    # Le matricule quitte le numéro d'identification, qui redevient celui de la pièce d'identité
    cr.execute("""
        UPDATE hr_employee e SET registration_number = v.identification_id
          FROM hr_version v
         WHERE v.id = e.current_version_id AND v.identification_id <> '' AND e.registration_number IS NULL
    """)
    cr.execute("""
        UPDATE hr_version v SET identification_id = NULLIF(e.num_piece, '')
          FROM hr_employee e
         WHERE e.id = v.employee_id AND e.registration_number IS NOT NULL
    """)
    # Dossier en cours : nombre d'enfants et catégorie salariale étaient sur l'employé
    cr.execute("""
        UPDATE hr_version v SET children = COALESCE(e.children, v.children),
                                salary_category_id = COALESCE(e.salary_category_id, v.salary_category_id)
          FROM hr_employee e
         WHERE v.id = e.current_version_id
    """)
    cr.execute("""
        UPDATE hr_employee e SET study_field = a.name
          FROM hr_custom_study_area a
         WHERE a.id = e.study_area_id AND e.study_field IS NULL
    """)
    cr.execute("""
        UPDATE hr_employee e SET emergency_contact = c.name, emergency_phone = c.first_contact
          FROM (SELECT DISTINCT ON (employee_id) employee_id, name, first_contact
                  FROM hr_custom_emergency_contacts ORDER BY employee_id, id) c
         WHERE c.employee_id = e.id AND e.emergency_contact IS NULL
    """)
    cr.execute("UPDATE hr_department SET note = description WHERE note IS NULL AND description IS NOT NULL")
    if column_exists(cr, 'res_company', 'address'):
        cr.execute("""
            UPDATE res_partner p SET street = c.address
              FROM res_company c
             WHERE c.partner_id = p.id AND p.street IS NULL AND c.address IS NOT NULL
        """)
    env.invalidate_all()

    # Le code banque n'était pas saisi : le RIB repris commence au code guichet
    cr.execute("""
        SELECT id, CONCAT(box_office_code, account_number, rib) FROM res_partner_bank
         WHERE box_office_code IS NOT NULL AND rib IS NOT NULL
    """)
    for bank_id, rib in cr.fetchall():
        env['res.partner.bank'].browse(bank_id).account_number = rib

    # Le module rendait le titulaire du compte facultatif : Odoo l'exige de nouveau
    cr.execute("SELECT 1 FROM res_partner_bank WHERE partner_id IS NULL LIMIT 1")
    if not cr.rowcount:
        set_not_null(cr, 'res_partner_bank', 'partner_id')

    # Actions planifiées remplacées (noupdate : Odoo ne les supprime pas seul)
    for xmlid in ('hr_custom.cron_end_contract', 'hr_custom.cron_determine_date_retirement'):
        cron = env.ref(xmlid, raise_if_not_found=False)
        if cron:
            cron.unlink()
