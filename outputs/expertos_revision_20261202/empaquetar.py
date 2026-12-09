from pathlib import Path
import json, zipfile, hashlib, shutil
from openpyxl import load_workbook
root=Path(__file__).resolve().parents[1]/'expertos_20261202'
internal=Path(__file__).resolve().parent
book=root/'Para_el_experto/05_Matriz_juicio_expertos.xlsx'
w=load_workbook(book)
assert w.sheetnames==['Perfil','Rubrica','ESQUI-05','SALON-13','SALON-11']
for name in w.sheetnames[2:]:
    s=w[name]
    assert all(s[f'D{i}'].value is None for i in range(10,18))
    assert all(s[f'{col}{i}'].value is None for i in range(10,18) for col in 'EFG')
    assert [s[f'C{i}'].value for i in range(10,14)]==['Completitud','Coherencia','Claridad','Verificabilidad']
    dv=[d for d in s.data_validations.dataValidation if 'D10:D17' in str(d.sqref)]
    assert len(dv)==1 and 'NE' in dv[0].formula1 and '10' in dv[0].formula1
assert all(s.sheet_state=='visible' for s in w)
assert len(w._external_links)==0
sidecar=book.with_name(book.name+'.inspect.ndjson')
if sidecar.exists():shutil.move(str(sidecar),str(internal/sidecar.name))
# Copias de resultados para conservar la trazabilidad sin exponer notas al experto.
sel=json.loads((root/'Solo_investigador_NO_ENVIAR/seleccion_y_resultados_automatizados.json').read_text(encoding='utf-8'))
for c in sel['casos']:
    d=root/'Solo_investigador_NO_ENVIAR/Resultados_DeepEval'/c['caso'];d.mkdir(parents=True,exist_ok=True)
    shutil.copy2(c['fuente'],d/'resultados.json')
manifest=[]
for p in sorted(root.rglob('*')):
    if p.is_file() and p.suffix!='.zip' and p.name not in ('manifiesto_entrega.json',):
        manifest.append({'archivo':str(p.relative_to(root)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size})
(root/'Solo_investigador_NO_ENVIAR/manifiesto_entrega.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
for folder,output in [('Para_el_experto','01_Paquete_para_experto.zip'),('Fuentes_consulta','02_Fuentes_documentales.zip'),('Solo_investigador_NO_ENVIAR','03_Uso_interno_NO_ENVIAR.zip')]:
    files=sorted(p for p in (root/folder).rglob('*') if p.is_file())
    dest=root/output
    with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=7) as z:
        for p in files:z.write(p,p.relative_to(root).as_posix())
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
        assert len(z.namelist())==len(files)
        if folder=='Para_el_experto':
            assert not any('resultados' in n.lower() or 'seleccion' in n.lower() or 'inspect' in n.lower() for n in z.namelist())
    print(output,len(files),'archivos',dest.stat().st_size,'bytes')
print('Validado: 5 hojas, 24 notas vacías, sin enlaces externos ni hojas ocultas; ZIP íntegros.')
