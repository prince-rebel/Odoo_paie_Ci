# -*- coding: utf-8 -*-
"""
Migration 19.0.1.3.8 -> 19.0.1.4.0

Gratification de fin d'année calculée automatiquement (art. 53 de la Convention
collective interprofessionnelle) :

- GRATIF passe en séquence 299 (juste avant BRUT) pour disposer de toutes les
  primes et heures supplémentaires du mois.
- Un montant saisi dans l'entrée GRATIF reste prioritaire.
- Sinon, si la société a coché « Calcul automatique de la gratification » et que
  le bulletin est du mois de versement : taux x brut imposable du mois (hors
  gratification, allocation de congés et transport) x jours de présence / 360.

La règle est chargée avec noupdate="1" : il faut forcer la mise à jour en base.
Toutes les règles de code GRATIF sont mises à jour (quelle que soit la structure
ou l'identifiant XML d'origine).
"""
import logging

_logger = logging.getLogger(__name__)

CONDITION = "result = bool(inputs.get('GRATIF')) or payslip.is_gratification_payslip()"
FORMULA = """
if inputs.get('GRATIF'):
    result = inputs['GRATIF'].amount
else:
    base = categories['BASIC'] + categories['SURSA'] + categories['PRIM'] + categories['HSUPP'] - ((result_rules.get('CONG') or {}).get('total') or 0)
    result = payslip.compute_gratification_amount(base)
"""


def migrate(cr, version):
    if not version:
        return
    cr.execute("""
        UPDATE hr_salary_rule
           SET sequence = 299,
               condition_select = 'python',
               condition_python = %s,
               amount_select = 'code',
               amount_python_compute = %s
         WHERE code = 'GRATIF'
     RETURNING id
    """, (CONDITION, FORMULA))
    ids = [r[0] for r in cr.fetchall()]
    _logger.info("Migration 1.4.0 : règle(s) GRATIF mise(s) à jour pour le calcul automatique : %s", ids)
