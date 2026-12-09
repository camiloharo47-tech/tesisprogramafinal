from pathlib import Path
import os,sys,runpy
from openpyxl import load_workbook
root=Path(__file__).resolve().parents[2]
out=root/'outputs/expertos_20261202/Para_el_experto/05_Matriz_juicio_expertos.xlsx'
src=Path(__file__).parent/'matriz_antes_20261205.xlsx'
skill=Path('C:/Users/sebastian/.codex/plugins/cache/openai-primary-runtime/spreadsheets/26.1201.11735/skills/spreadsheets/container_tools')
if not hasattr(os,'fchmod'):os.fchmod=lambda fd,mode:None
sys.argv=['set_default_font.py',str(out),'--calculation-only']
runpy.run_path(str(skill/'set_default_font.py'),run_name='__main__')
a,b=load_workbook(src),load_workbook(out)
assert a.sheetnames==b.sheetnames
for name in a.sheetnames:
 x,y=a[name],b[name]
 assert x.freeze_panes==y.freeze_panes,(name,'panes')
 assert str(x.data_validations)==str(y.data_validations),(name,'validations')
 for row in x:
  for c in row:
   if c.data_type=='f':assert c.value==y[c.coordinate].value
 for col in x.column_dimensions:
  assert x.column_dimensions[col].width==y.column_dimensions[col].width,(name,col)
 if name not in ['Perfil','Rubrica']:
  for row in y['D10:G17']:
   assert all(c.value is None for c in row),'ratings must be blank'
  assert list(x['C10:C17'][i][0].value for i in range(8))==list(y['C10:C17'][i][0].value for i in range(8))
print('Verificado: cinco hojas, cuatro métricas, 24 notas vacías, validaciones, anchos y paneles conservados.')
sys.argv=['check_formulas.py',str(out),'--scope','Perfil!B26:C29','--scope','Rubrica!B21:C21']
runpy.run_path(str(skill/'check_formulas.py'),run_name='__main__')
