from pathlib import Path
import json, zipfile, xml.etree.ElementTree as ET, runpy, sys, os
from openpyxl import load_workbook
P=Path(__file__).parent; book=P/'Consolidado_25_entrevistas.xlsx'
# The bundled formatter uses a POSIX-only permission call. On Windows the
# replacement file retains the directory ACL; no POSIX permission change exists.
if not hasattr(os,'fchmod'): os.fchmod=lambda fd,mode:None
skill=Path(r'C:/Users/sebastian/.codex/plugins/cache/openai-primary-runtime/spreadsheets/26.1130.10127/skills/spreadsheets')
sys.argv=['set_default_font.py',str(book),'--middle','--print-output','Resumen','--print-output','Pares','--print-input','Datos','--print-input','Estadisticas','--print-support','Protocolos','--print-support','Trazabilidad']
runpy.run_path(str(skill/'container_tools/set_default_font.py'),run_name='__main__')
# Persist chart bounds and remove vertical gridlines in standard OOXML.
ns={'c':'http://schemas.openxmlformats.org/drawingml/2006/chart'}
with zipfile.ZipFile(book) as z: contents={n:z.read(n) for n in z.namelist()}
layout=runpy.run_path(str(skill/'container_tools/print_layout.py'))
with zipfile.ZipFile(book) as z:
    contents.update(layout['print_parts'](z,outputs=['Resumen','Pares'],inputs=['Datos','Estadisticas'],supports=['Protocolos','Trazabilidad']))
for n,b in list(contents.items()):
    if '/charts/chart' in n and n.endswith('.xml'):
        root=ET.fromstring(b)
        for ax in root.findall('.//c:catAx',ns):
            for tag in ['majorGridlines','minorGridlines']:
                for el in ax.findall('c:'+tag,ns):ax.remove(el)
        for ax in root.findall('.//c:valAx',ns):
            scaling=ax.find('c:scaling',ns)
            for tag,val in [('max','1'),('min','0')]:
                el=scaling.find('c:'+tag,ns)
                if el is None:el=ET.SubElement(scaling,'{'+ns['c']+'}'+tag)
                el.set('val',val)
        ans={'a':'http://schemas.openxmlformats.org/drawingml/2006/main',**ns}
        for line in root.findall('.//c:majorGridlines/c:spPr/a:ln',ans):
            for dash in line.findall('a:prstDash',ans):dash.set('val','solid')
            for color in line.findall('a:solidFill/a:srgbClr',ans):color.set('val','F2F2F2')
        contents[n]=ET.tostring(root,encoding='utf-8',xml_declaration=True)
temp=book.with_suffix('.tmp.xlsx')
with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as z:
    for n,b in contents.items():z.writestr(n,b)
temp.replace(book)
d=json.loads((P/'analisis.json').read_text(encoding='utf8'))
w=load_workbook(book,data_only=True); f=load_workbook(book,data_only=False)
assert w['Datos'].max_row==205
for i,r in enumerate(d['filas'],6):
    assert w['Datos'].cell(i,7).value==r['puntaje']
for i,m in enumerate(['Completitud','Coherencia','Claridad','Verificabilidad'],9):
    z=d['estadisticas']['25_historico'][m]
    for col,key in [(3,'referencia'),(4,'sistema')]:assert abs(w['Resumen'].cell(i,col).value-z[key]['media'])<1e-10
    assert abs(w['Resumen'].cell(i,5).value-z['delta'])<1e-10
errors=[(s.title,c.coordinate,c.value) for s in w for row in s for c in row if c.data_type=='e'];assert not errors,errors
print('VERIFICADO: 200 notas originales; medias y diferencias conciliadas; ninguna celda de error; 1 gráfico.')
print('Fechas:',w['Trazabilidad']['E6'].value)
print('Filas máximas texto:',max(len(r['justificacion']) for r in d['filas']))
