"""Human-readable view of an already checked budget draft; no financial decisions."""
from decimal import Decimal

def describe(record,language='pl'):
 plan=record['plan'];en=language=='en'
 def money(key):
  value=plan[key]
  if type(value) is not int:raise ValueError('Budget display requires integer minor units')
  return format(Decimal(value)/100,'.2f')+' PLN'
 fields=[(('As of','Stan na'),record['as_of']), (('Balance','Saldo'),money('balance_gr')),(('Reserved','Rezerwa'),money('reserve_gr')),(('Living expenses in this cycle','Na życie w tym cyklu'),money('allowance_gr')),(('Irregular expense fund','Fundusz wydatków nieregularnych'),money('to_fund_gr')),(('Buffer','Bufor'),money('to_buffer_gr')),(('Debt overpayment','Nadpłata długu'),money('to_debt_gr')),(('Unallocated','Nieprzydzielone'),money('left_gr')),(('Predicted next income date','Prognozowana data wypłaty'),str(plan['next_payday']))]
 text='\n'.join(labels[0 if en else 1]+': '+value for labels,value in fields)
 prefix=('Synthetic data.\n' if en else 'Dane syntetyczne.\n') if record.get('synthetic') else ''
 return prefix+text+('\nDraft for review.' if en else '\nProjekt do sprawdzenia.')
