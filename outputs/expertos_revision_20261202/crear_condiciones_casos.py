from pathlib import Path
from docx import Document
from docx.shared import Inches,Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from copy import deepcopy
root=Path(__file__).resolve().parents[2]
out=root/'outputs/expertos_20261202/Para_el_experto'
d=Document(out/'02_Condiciones_y_rubrica.docx')
table_template=deepcopy(d.tables[0]._tbl)
for child in list(d._element.body):
    if child.tag!=qn('w:sectPr'):d._element.body.remove(child)
for sec in d.sections:
    for p in sec.footer.paragraphs:
        for r in p.runs:r.text=r.text.replace('2 de diciembre de 2026','4 de diciembre de 2026')
def p(text):return d.add_paragraph(text)
def h(text):return d.add_heading(text,1)
d.add_paragraph('Casos y condiciones de evaluación','Title')
d.add_paragraph('Material de consulta para el juicio de expertos','Subtitle')
p('Este documento identifica los casos y las condiciones de comparación. Consulte la guía para conocer las cuatro dimensiones, la escala y las instrucciones de la matriz Excel.')
h('1. Casos incluidos')
p('Se revisan tres casos de dos escenarios simulados. ESQUI-05 corresponde a una estación de esquí; SALON-11 y SALON-13 corresponden a un salón de belleza. Aunque dos entrevistas pertenecen al mismo escenario, cada una delimita su propio contenido y debe evaluarse de forma independiente.')
h('2. Correspondencia de los archivos')
p('La carpeta Documentos contiene los siguientes archivos. Registre las notas en la hoja del Excel correspondiente a cada caso.')
t=d.add_table(rows=1,cols=3);t.autofit=False
for i,(label,width) in enumerate(zip(['Caso y hoja del Excel','Entrevista','Documentos de requisitos'],[1.4,1.65,3.45])):
    t.columns[i].width=Inches(width);t.cell(0,i).text=label
for case,num in [('ESQUI-05','5'),('SALON-11','11'),('SALON-13','13')]:
    cells=t.add_row().cells
    for cell,text in zip(cells,[case,'Entrevista'+num+'.txt','Documento A'+num+'.pdf\nDocumento B'+num+'.pdf']):cell.text=text
for ri,row in enumerate(t.rows):
    for ci,cell in enumerate(row.cells):
        cell.width=Inches([1.4,1.65,3.45][ci]);pr=cell._tc.get_or_add_tcPr()
        sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'E8EDF2' if ri==0 else 'FFFFFF');pr.append(sh)
        borders=OxmlElement('w:tcBorders')
        for edge in ('top','left','bottom','right'):
            e=OxmlElement('w:'+edge);e.set(qn('w:val'),'single');e.set(qn('w:sz'),'4');e.set(qn('w:color'),'D9D9D9');borders.append(e)
        pr.append(borders)
        for para in cell.paragraphs:
            para.paragraph_format.space_after=Pt(4)
            for r in para.runs:r.font.size=Pt(11);r.bold=(ri==0)
p('Cada pareja A/B incluye un documento de referencia y otro generado por el prototipo. Las letras identifican los materiales y no indican una clasificación de calidad. No debe suponerse que A o B tiene siempre la misma procedencia en los tres casos.')
h('3. Procedencia de los materiales')
p('Las entrevistas proceden del paquete de replicación LLMREI, publicado por Alexander Korn, Samuel Gorsch y Andreas Vogelsang en Zenodo (2025, versión 2; DOI: 10.5281/zenodo.15016930). El estudio utiliza entrevistas simuladas entre un chatbot y participantes humanos que asumen el papel de clientes.')
p('Para esta tesis se prepararon entrevistas en español y audios de entrada al prototipo. Los documentos generados proceden del procesamiento de esos audios. Los requisitos de referencia se organizaron por entrevista con asistencia de IA a partir de los materiales disponibles; son documentos derivados y su reorganización no implica una validación por los autores del conjunto original.')
p('En Fuentes_consulta están el artículo y los materiales de origen. Se conservan los requisitos evaluados automáticamente, sin corregirlos antes del juicio humano.')
h('4. Condiciones de comparación').paragraph_format.page_break_before=True
for title,text in [
('Fuente común de contraste.','Compare A y B por separado con la entrevista de su propio caso. Ninguno de los documentos se considera una solución perfecta ni sustituye la lectura de la entrevista.'),
('Alcance confirmado.','Considere las necesidades expresadas o aceptadas por el participante. Una pregunta o sugerencia del entrevistador no constituye por sí sola un requisito confirmado. No exija funciones de otras entrevistas ni del catálogo general que no tengan respaldo en el caso.'),
('Referencia reorganizada.','Cuando aparezcan las categorías RESPALDADO, PARCIAL o NO IDENTIFICADO, compruebe su correspondencia con el diálogo. Los elementos parciales se limitan a lo expresado y los no identificados no se convierten en requisitos exigibles. Las funciones adicionales también requieren evidencia.'),
('Información ausente.','Distinga lo que nunca se proporcionó en la entrevista de lo que se perdió o alteró en el documento. No complete actores, reglas, cantidades o condiciones por suposición. Registre los posibles problemas de traducción o correspondencia que afecten la valoración.'),
('Equivalencia de contenido.','No exija igual número de requisitos, códigos idénticos, una plantilla específica ni la misma agrupación de funciones. Evalúe el significado y las condiciones documentadas. Una mayor extensión no implica una mejor calidad.'),
('Unidad de valoración.','Asigne las cuatro puntuaciones a cada documento completo. En total se revisan seis documentos y se registran 24 valoraciones. Los ejemplos y fragmentos citados sustentan esas notas; no constituyen una evaluación independiente de cada requisito.')]:
    para=p('');r=para.add_run(title+' ');r.bold=True;para.add_run(text)
h('5. Alcance y límites de la revisión')
p('La revisión se concentra en el contenido funcional. No se califican la presentación visual, el contexto académico, la bibliografía ni los apartados orientativos del SRS. Los requisitos no funcionales que aparezcan no se convierten en exigencias adicionales de cobertura funcional.')
p('La actividad valora documentos; no verifica mediante pruebas la ejecución del prototipo ni certifica su cumplimiento de una norma. Los tres casos fueron seleccionados intencionalmente y los resultados del juicio se interpretarán dentro de ese alcance, sin generalizarlos automáticamente a todas las entrevistas.')
p('Realice la valoración antes de consultar puntuaciones automatizadas o discutir notas con otros expertos. Las etiquetas A/B reducen las expectativas sobre su origen, pero los encabezados y la consulta de fuentes pueden revelarlo; no se garantiza un cegamiento completo. Registre las fuentes consultadas y sustente las notas en el contenido.')
p('Para asignar las puntuaciones, justificar los hallazgos y registrar una dimensión no evaluable, siga la guía y la matriz entregadas. No modifique los documentos durante la revisión.')
d.core_properties.title='Casos y condiciones de evaluación'
d.save(out/'02_Casos_y_condiciones_evaluacion.docx')
print(out/'02_Casos_y_condiciones_evaluacion.docx')

