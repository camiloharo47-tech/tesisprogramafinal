from pathlib import Path
import os,sys,runpy
from openpyxl import load_workbook
base=Path(__file__).resolve().parent
out=base.parent/'expertos_20261202/Para_el_experto/05_Matriz_juicio_expertos.xlsx'
skill=Path('C:/Users/sebastian/.codex/plugins/cache/openai-primary-runtime/spreadsheets/26.1205.10035/skills/spreadsheets/container_tools')
if not hasattr(os,'fchmod'):os.fchmod=lambda fd,mode:None
sys.argv=['set_default_font.py',str(out),'--calculation-only']
runpy.run_path(str(skill/'set_default_font.py'),run_name='__main__')
a,b=load_workbook(base/'antes.xlsx'),load_workbook(out)
assert a.sheetnames==b.sheetnames
for name in a.sheetnames[1:]:
 x,y=a[name],b[name]
 assert str(x.data_validations)==str(y.data_validations)
 assert x.freeze_panes==y.freeze_panes
 assert str(x.merged_cells)==str(y.merged_cells)
 for row in x:
  for cell in row:
   other=y[cell.coordinate]
   assert cell.value==other.value,(name,cell.coordinate)
   for attr in ['font','fill','border','alignment','number_format','protection']:
    assert str(getattr(cell,attr))==str(getattr(other,attr)),(name,cell.coordinate,attr)
for name in ['ESQUI-05','SALON-11','SALON-13']:
 assert all(b[name][f'D{r}'].value is None for r in range(10,18))
assert b['Perfil']['C29'].value is None
assert 'C31:C33' in str(b['Perfil'].merged_cells)
print('Perfil actualizado. Rúbrica, casos, estilos, validaciones y 24 notas conservados.')
sys.argv=['check_formulas.py',str(out),'--scope','Perfil!B10:C37']
runpy.run_path(str(skill/'check_formulas.py'),run_name='__main__')
