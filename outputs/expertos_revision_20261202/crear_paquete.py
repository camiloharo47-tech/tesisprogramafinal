from pathlib import Path
import json, hashlib, shutil, re, sys, csv
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'outputs/expertos_20261202'
PACK=OUT/'Para_el_experto'
INTERNAL=OUT/'Solo_investigador_NO_ENVIAR'
SOURCES=OUT/'Fuentes_consulta'
for p in (PACK,INTERNAL,SOURCES): p.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(ROOT/'evaluacion'))
from rubrica import CRITERIOS, ANCLAJES
SEL=json.loads((ROOT/'outputs/expertos_revision_20261202/seleccion_propuesta.json').read_text(encoding='utf-8'))
TITLE='Generación automática de requisitos funcionales de software mediante inteligencia artificial generativa y arquitectura Multi-agente'
AUTHOR='Andrés Sebastian Haro Osnayo'
DIRECTOR='Dra. Cathy Pamela Guevara Vega'
EMAIL='asharoo@utn.edu.ec'
VERSION='JE-RF-1.0 · 2 de diciembre de 2026'
MAP={'ESQUI-05':{'A':'sistema','B':'manual'},'SALON-13':{'A':'manual','B':'sistema'},'SALON-11':{'A':'sistema','B':'manual'}}
MANIFEST=[]

def doc(title,sub='Instrumento de juicio de expertos'):
    d=Document(); sec=d.sections[0]
    sec.page_width=Inches(8.5);sec.page_height=Inches(11)
    sec.top_margin=sec.bottom_margin=sec.left_margin=sec.right_margin=Inches(1)
    sec.header_distance=sec.footer_distance=Inches(.45)
    for name in ('Normal','Title','Subtitle','Heading 1','Heading 2','Header','Footer'):
        s=d.styles[name];s.font.name='Times New Roman';s.font.color.rgb=RGBColor(0,0,0)
        s.font.size=Pt(12)
        rfonts=s.element.get_or_add_rPr().get_or_add_rFonts()
        for key in ('asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme'):
            rfonts.attrib.pop(qn('w:'+key),None)
        for key in ('ascii','hAnsi','eastAsia','cs'):rfonts.set(qn('w:'+key),'Times New Roman')
        s.paragraph_format.space_after=Pt(6)
        s.paragraph_format.line_spacing=1.1
    d.styles['Title'].font.size=Pt(18)
    d.styles['Heading 1'].font.size=Pt(15)
    d.styles['Heading 2'].font.size=Pt(12)
    d.styles['Subtitle'].font.size=Pt(11)
    for border in d.styles['Title'].element.xpath('./w:pPr/w:pBdr/w:bottom'):
        border.set(qn('w:val'),'nil')
    for name in ('Title','Heading 1','Heading 2'):
        d.styles[name].paragraph_format.keep_with_next=True
    d.styles['Heading 1'].paragraph_format.space_before=Pt(12)
    h=sec.header.paragraphs[0];h.text='Universidad Técnica del Norte — Ingeniería en Tecnologías de la Información'
    h.runs[0].font.size=Pt(9)
    p=sec.footer.paragraphs[0];p.text=VERSION+'    Página '
    for r in p.runs:r.font.size=Pt(9)
    f=OxmlElement('w:fldSimple');f.set(qn('w:instr'),'PAGE');p._p.append(f)
    d.core_properties.author=AUTHOR;d.core_properties.title=title
    d.core_properties.subject='Evaluación de requisitos funcionales mediante juicio de expertos'
    d.add_paragraph(title,'Title');d.add_paragraph(sub,'Subtitle')
    return d

def p(d,text,style=None):return d.add_paragraph(text,style)
def h(d,text):return d.add_heading(text,1)
def bullet(d,text):return p(d,text,'List Bullet')
def link(d,label,url):
    para=d.add_paragraph(); rId=d.part.relate_to(url,'http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink',is_external=True)
    hyp=OxmlElement('w:hyperlink');hyp.set(qn('r:id'),rId)
    run=OxmlElement('w:r');pr=OxmlElement('w:rPr');col=OxmlElement('w:color');col.set(qn('w:val'),'174F78');pr.append(col);run.append(pr)
    t=OxmlElement('w:t');t.text=label;run.append(t);hyp.append(run);para._p.append(hyp)

def table(d,headers,rows,widths):
    t=d.add_table(rows=1,cols=len(headers));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
    for i,(text,w) in enumerate(zip(headers,widths)):
        t.columns[i].width=Inches(w);t.rows[0].cells[i].text=text
    trpr=t.rows[0]._tr.get_or_add_trPr();rep=OxmlElement('w:tblHeader');trpr.append(rep)
    for row in rows:
        for c,value in zip(t.add_row().cells,row):c.text=str(value)
    for ri,row in enumerate(t.rows):
        for ci,c in enumerate(row.cells):
            c.width=Inches(widths[ci]);tcpr=c._tc.get_or_add_tcPr()
            sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'E8EDF2' if ri==0 else 'FFFFFF');tcpr.append(sh)
            borders=OxmlElement('w:tcBorders')
            for edge in ('top','left','bottom','right'):
                e=OxmlElement('w:'+edge);e.set(qn('w:val'),'single');e.set(qn('w:sz'),'4');e.set(qn('w:color'),'D9D9D9');borders.append(e)
            tcpr.append(borders)
            for para in c.paragraphs:
                para.paragraph_format.space_after=Pt(4);para.paragraph_format.line_spacing=1.05
                for run in para.runs:run.font.size=Pt(11);run.bold=(ri==0)
    return t

def save(d,path):
    path.parent.mkdir(parents=True,exist_ok=True);d.save(path);print(path.relative_to(OUT))

# CONSENTIMIENTO: dos páginas intencionales, con bloque de firma amplio.
d=doc('Consentimiento informado')
p(d,'Investigación: '+TITLE+'.')
p(d,'Investigador: '+AUTHOR+'.\nDirectora: '+DIRECTOR+'.\nContacto: '+EMAIL+'.')
h(d,'Invitación y actividad')
p(d,'Se le invita a participar voluntariamente como experto en la revisión de requisitos funcionales de software. El propósito es valorar su completitud, coherencia, claridad y verificabilidad y contrastar posteriormente estas valoraciones con las obtenidas mediante un evaluador automatizado.')
p(d,'La actividad consiste en leer tres entrevistas y dos documentos de requisitos por entrevista, y registrar 24 valoraciones con sus justificaciones en una matriz Excel. No se evaluará su desempeño profesional. Puede organizar la revisión en varias sesiones; se prevé reservar entre dos y tres horas, como estimación de planificación que puede variar según su ritmo de lectura.')
h(d,'Participación voluntaria')
p(d,'Puede rechazar la invitación, omitir una respuesta indicando la razón, solicitar aclaraciones o interrumpir la revisión sin penalización. Puede pedir al investigador que retire sus respuestas identificables antes de incorporarlas a los resultados anónimos definitivos. Una vez publicados resultados agregados sin identificación individual, puede no ser posible separar su aportación.')
h(d,'Información y uso de los datos')
p(d,'Se solicitarán su nombre, formación, experiencia profesional, relación con el investigador y las valoraciones de los documentos. El consentimiento y los datos identificativos se mantendrán separados de la matriz codificada. Los resultados se utilizarán en la tesis y su defensa, mediante códigos de experto y síntesis de observaciones; no se publicarán su firma ni datos de contacto.')
p(d,'El investigador custodiará los archivos de revisión y limitará el acceso a él y a la dirección académica cuando resulte necesario. No se contempla publicar las matrices nominales. Para consultar el tratamiento de sus datos o solicitar su retiro, puede escribir al contacto indicado.')
h(d,'Molestias y beneficios')
p(d,'La actividad puede ocasionar cansancio por lectura y requiere tiempo. Puede realizar pausas. No se prevé remuneración ni un beneficio personal directo; su aportación contribuirá a analizar la calidad de los requisitos y las limitaciones de su evaluación automatizada.')
h(d,'Declaración de consentimiento').paragraph_format.page_break_before=True
p(d,'He leído la información anterior, he podido plantear preguntas y comprendo el propósito de la actividad, el uso académico de mis respuestas y el carácter voluntario de mi participación.')
p(d,'Marque una opción:')
p(d,'[  ] Acepto participar en la evaluación descrita.\n[  ] No acepto participar.')
p(d,'Si no acepta, no es necesario completar la matriz. Puede conservar una copia de este consentimiento.')
p(d,'Nombre del participante: __________________________________________________')
p(d,'Código de experto asignado: ____________    Fecha: ___________________________')
sig=p(d,'Firma del participante: __________________________________________________')
sig.paragraph_format.space_before=Pt(48)
p(d,'Nombre del investigador: '+AUTHOR)
sig=p(d,'Firma del investigador: __________________________________________________')
sig.paragraph_format.space_before=Pt(48)
p(d,'Fecha: ___________________________')
p(d,'Contacto para consultas o retiro de respuestas: '+EMAIL+'.')
save(d,PACK/'00_Consentimiento_informado.docx')

# GUÍA: reglas compatibles con RF-1.5, independiente de resultados previos.
d=doc('Guía para la evaluación de requisitos')
h(d,'Propósito y alcance')
p(d,'Valore cada documento por su contenido frente a la entrevista del mismo caso. Se revisan tres casos seleccionados de dos escenarios: un salón de belleza y una estación de esquí. La revisión se concentra en los requisitos funcionales; no es una prueba de ejecución del prototipo ni una evaluación de un plan Scrum.')
p(d,'La selección es intencional y no constituye una muestra aleatoria. Los documentos se presentan como A y B para reducir expectativas sobre su origen. Se conserva el contenido de los archivos evaluados; algunos encabezados o estilos pueden revelar su procedencia, por lo que no se garantiza un cegamiento completo.')
h(d,'Material que debe utilizar')
table(d,['Archivo o carpeta','Uso'],[
('00_Consentimiento_informado','Decidir si participa y firmar antes de valorar.'),
('02_Condiciones_y_rubrica','Consultar las dimensiones, la escala y las reglas comunes.'),
('Casos / código del caso','Leer Entrevista, Documento A y Documento B. Hay PDF, Word y TXT equivalentes en contenido.'),
('05_Matriz_juicio_expertos.xlsx','Completar el perfil y ocho valoraciones por cada caso.'),
('Fuentes_consulta (anexo opcional)','Consultar el artículo y el repositorio original si necesita verificar la procedencia. No sustituye la entrevista del caso.')],[2.3,4.2])
h(d,'Secuencia de revisión')
for text in [
'Lea el consentimiento. Si acepta, complete y firme el documento; el investigador le asignará un código (por ejemplo, E01).',
'Complete la hoja Perfil del Excel. Lea las condiciones y la rúbrica antes de calificar.',
'Abra la entrevista de ESQUI-05, SALON-13 o SALON-11. Puede elegir el orden de los casos. En cada hoja registre qué documento revisó primero (A o B).',
'Revise A y B por separado contra la misma entrevista. No utilice un documento como patrón infalible para puntuar el otro.',
'Asigne una nota entera de 0 a 10 en cada dimensión, explique el cumplimiento y los problemas y cite evidencia localizada. Si no puede valorar, elija NE y explique el motivo; no sustituya una imposibilidad de evaluación por cero.',
'Compruebe las 24 valoraciones o marcas NE, complete las fechas y la declaración del perfil. Devuelva el Excel y el consentimiento firmado al investigador; conserve una copia.']:
    p(d,text,'List Number')
h(d,'Cómo justificar una puntuación')
p(d,'En Observaciones explique qué cumple el documento y qué limita la nota. En Evidencia del documento cite el identificador del RF, la página o un fragmento breve. En Evidencia de la entrevista localice la petición, respuesta o condición que permite contrastar el hallazgo. Si no resulta necesaria una cita de la entrevista para un defecto de redacción, indique «No aplica a este hallazgo» y justifique con el texto del requisito.')
p(d,'Para una omisión, señale la petición confirmada en la entrevista que no está documentada. Para una contradicción, cite las dos afirmaciones incompatibles. Si no encuentra defectos, describa el cumplimiento observado y cite ejemplos; una nota alta también requiere justificación.')
h(d,'Reglas comunes')
for text in [
'No solicite funciones que solo aparezcan en otras entrevistas ni suponga confirmada una propuesta del entrevistador sin aceptación del participante.',
'Valore el significado. No exija igual número de RF, idénticos códigos, una redacción literal ni una plantilla determinada. No premie la extensión o las repeticiones.',
'Un campo pendiente no es una omisión del documento si la información nunca se proporcionó. Distinga las limitaciones de la entrevista de la información perdida o alterada al documentarla.',
'En las referencias que incluyan RESPALDADO, PARCIAL o NO IDENTIFICADO, confirme la evidencia: un elemento NO IDENTIFICADO no es un requisito exigible; un elemento PARCIAL solo permite valorar el alcance expresado.',
'Ignore apartados orientativos, bibliografía y contexto académico. Señale en observaciones los elementos no funcionales que estén mezclados, sin exigirlos como cobertura funcional.',
'No utilice un modelo de IA para generar las calificaciones. Registre su propio juicio y consulte al investigador únicamente sobre el procedimiento, no para acordar una puntuación.',
'No modifique los documentos durante la revisión. Registre las correcciones sugeridas en el Excel. Si una frase traducida parece dudosa, anótelo y, si consulta la fuente original, registre ese hecho en el perfil.']:
    bullet(d,text)
h(d,'Entrega')
p(d,'Guarde una copia del Excel con su código, por ejemplo E01_Matriz_juicio_expertos.xlsx. Entregue el consentimiento firmado por separado. Para consultas y devolución: '+EMAIL+'. No envíe sus respuestas a otros expertos antes de concluir la revisión independiente.')
save(d,PACK/'01_Guia_evaluacion.docx')

d=doc('Condiciones y rúbrica de valoración')
p(d,'Instrumento JE-RF-1.0. Las definiciones y los anclajes se adaptan de la rúbrica RF-1.5 utilizada por el evaluador de esta tesis. Se aplican de igual manera a los dos documentos de cada entrevista.')
h(d,'Unidad de evaluación y fuente de contraste')
p(d,'La unidad de valoración es un documento completo de requisitos funcionales asociado a una entrevista. Cada documento recibe cuatro puntuaciones independientes. La entrevista del caso delimita las funcionalidades y condiciones que pueden exigirse; ninguno de los documentos A o B se considera una solución perfecta.')
p(d,'Las entrevistas proceden de situaciones simuladas de elicitación del estudio LLMREI y se prepararon en español para esta tesis. Los materiales de referencia reorganizados son derivados y requieren contraste con el diálogo. La revisión humana del estudio original no equivale a la validación de esta reorganización posterior.')
link(d,'Paquete de replicación LLMREI — Korn, Gorsch y Vogelsang (2025), versión 2','https://doi.org/10.5281/zenodo.15016930')
h(d,'Dimensiones')
for metric,text in CRITERIOS.items():
    d.add_heading(metric,2)
    text=text.replace('INPUT','la entrevista').replace('RF','requisito funcional')
    p(d,text)
h(d,'Escala común de puntuación')
p(d,'Asigne un entero entre 0 y 10 según el cumplimiento demostrado del criterio. No es un porcentaje de requisitos correctos ni un recuento de errores. Los anclajes orientan el juicio; elija el valor dentro de cada intervalo según la extensión y gravedad de los hallazgos y explique su elección.')
table(d,['Puntuación','Interpretación'],[(str(a['score_range'][0])+'–'+str(a['score_range'][1]),a['expected_outcome']) for a in ANCLAJES]+[('NE','No evaluable con los materiales disponibles. Indique la razón; se registra como dato faltante, no como cero.')],[1.0,5.5])
p(d,'Para el análisis posterior, el investigador dividirá las notas válidas por 10 y las expresará en la escala 0–1 utilizada en la evaluación automatizada. Una celda vacía representa una valoración no registrada. No se deben completar respuestas por cuenta del experto ni sustituir NE por una nota estimada.')
p(d,'Distinga omisiones, contradicciones, ambigüedades y aspectos no comprobables. Si un mismo fragmento afecta varias dimensiones, explique el problema específico en cada una.')
save(d,PACK/'02_Condiciones_y_rubrica.docx')

# MATERIAL DE CADA CASO: no corregir ni recortar el texto evaluado.
for c in SEL['casos']:
    case=c['caso'];dest=PACK/'Casos'/case;dest.mkdir(parents=True,exist_ok=True)
    for name,role in [('01_Entrevista','entrevista'),('02_Documento_A',MAP[case]['A']),('03_Documento_B',MAP[case]['B'])]:
        src=Path(c['copias_verificadas'][role]['ruta']);raw=src.read_bytes();text=raw.decode('utf-8-sig')
        target=dest/(name+'.txt');target.write_bytes(raw)
        label='Entrevista' if role=='entrevista' else ('Documento A' if name.startswith('02') else 'Documento B')
        d=doc(case+' — '+label,'Material de evaluación. Contenido conservado de la copia utilizada en la evaluación automatizada.')
        p(d,'Cite el código del caso y, cuando corresponda, el identificador del requisito, la página o un fragmento breve. Las instrucciones de valoración se encuentran en la guía y en la rúbrica.')
        lines=text.splitlines()
        compact=[];i=0
        while i<len(lines):
            line=lines[i]
            if not line.strip(): i+=1;continue
            if line.rstrip().endswith(':') and i+1<len(lines) and 0<len(lines[i+1].strip())<70 and not lines[i+1].startswith(('•','RF-')):
                line=line+' '+lines[i+1];i+=1
            compact.append(line);i+=1
        assert re.sub(r'\s+',' ',text).strip()==re.sub(r'\s+',' ','\n'.join(compact)).strip()
        for line in compact:
            para=p(d,line)
            para.paragraph_format.space_after=Pt(0)
            para.paragraph_format.widow_control=True
            if re.match(r'^(RF-\d+|(?:SALON|ESQUI)-\d+-R\d+)',line):
                para.paragraph_format.keep_with_next=True
                para.paragraph_format.space_before=Pt(6)
                for r in para.runs:r.bold=True
        save(d,dest/(name+'.docx'))
        MANIFEST.append({'caso':case,'archivo':str(target.relative_to(PACK)),'rol_interno':role,'sha256':hashlib.sha256(raw).hexdigest(),'origen':str(src)})

# FUENTES ORIGINALES, archivo completo y derivados separados.
meta=json.loads((OUT/'zenodo_metadata.json').read_text(encoding='utf-8'))
checks=[]
for f in meta['files']:
    original=SOURCES/'Zenodo_original_v2'/f['key'];md5=hashlib.md5(original.read_bytes()).hexdigest()
    assert 'md5:'+md5==f['checksum'],f['key']
    checks.append({'archivo':f['key'],'md5':md5,'verificado_con_zenodo':True})
shutil.copy2(OUT/'zenodo_metadata.json',SOURCES/'Zenodo_original_v2/registro_zenodo.json')
(SOURCES/'Zenodo_original_v2/verificacion_descarga.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
clean=ROOT/'entrevistas/entrevistas_limpias'
for source in clean.rglob('*'):
    if source.is_file() and source.suffix in ('.txt','.json'):
        target=SOURCES/'Derivados_organizados'/source.relative_to(clean);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
for row in MANIFEST:
    src=PACK/row['archivo'];target=SOURCES/'Copias_exactas_evaluadas'/row['caso']/({'entrevista':'Entrevista.txt','manual':'Referencia.txt','sistema':'Sistema.txt'}[row['rol_interno']]);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,target)

d=doc('Procedencia de los materiales','Anexo de consulta documental')
p(d,'Este anexo permite distinguir el material original de LLMREI, la organización posterior por entrevista y las copias utilizadas en la evaluación. Para puntuar, utilice los documentos de la carpeta Casos; las fuentes ampliadas sirven para verificar la procedencia.')
h(d,'1. Repositorio original')
p(d,'Korn, Alexander; Gorsch, Samuel; y Vogelsang, Andreas. LLMREI: Automating Requirements Elicitation Interviews with LLMs. Paquete de replicación, versión 2, Zenodo, 2025. Se adjuntan los ocho archivos publicados en el registro 15016930, sin cambios de contenido. Las sumas MD5 se comprobaron contra los metadatos del registro.')
link(d,'Registro y licencia del conjunto en Zenodo','https://doi.org/10.5281/zenodo.15016930')
table(d,['Material','Contenido y alcance'],[
('requirements.csv','Catálogo general de requisitos de los dos escenarios; no es una especificación individual de cada entrevista.'),
('interviews_json.zip','Entrevistas originales en formato JSON.'),
('interviews_categorized_rq3.zip','Archivos XLSX con la categorización de intervenciones del estudio original.'),
('RQ1_data.csv y RQ2_data.csv','Datos de evaluación del estudio original; no son resultados de esta tesis.'),
('long_prompt.txt y short_prompt.txt','Instrucciones utilizadas en el estudio original.'),
('Evaluation_Plots.ipynb','Cuaderno de análisis y gráficos del estudio original.')],[2.5,4.0])
p(d,'Licencia del registro: Creative Commons Attribution 4.0 International (CC BY 4.0). Se mantiene la atribución de los autores; la inclusión del recurso no implica su respaldo a esta tesis.')
h(d,'2. Artículo asociado')
p(d,'Korn, Alexander; Gorsch, Samuel; y Vogelsang, Andreas. LLMREI: Automating Requirements Elicitation Interviews with LLMs. Prepublicación arXiv:2507.02564, 2025. El PDF se incluye como fuente de consulta del estudio original.')
link(d,'Artículo LLMREI en arXiv','https://arxiv.org/abs/2507.02564')
h(d,'3. Materiales derivados para esta tesis')
p(d,'Derivados_organizados contiene la organización local de entrevistas y referencias por escenario y por caso. No forma parte del paquete original de Zenodo. Los archivos de referencia por entrevista fueron preparados con asistencia de IA, asociando los enunciados a fragmentos del diálogo y señalando su respaldo; no se presentan como una extracción manual nueva validada por los autores del conjunto original.')
p(d,'Copias_exactas_evaluadas conserva, para los tres casos seleccionados, la entrevista preparada en español y los documentos de referencia y del sistema que se utilizaron en la evaluación automatizada. Su contenido se mantiene en los TXT de la carpeta Casos; los archivos Word y PDF solo añaden presentación y paginación. Si existe diferencia con una versión de Derivados_organizados, la copia exacta evaluada identifica el material sometido a juicio en esta revisión.')
p(d,'Los nombres de origen y las sumas SHA-256 se registran en el manifiesto de fuentes. Las traducciones, la reorganización de referencias y las salidas del prototipo son materiales derivados, no archivos originales del estudio LLMREI.')
h(d,'Cómo utilizar este anexo')
p(d,'Puede consultar las fuentes para verificar una duda, pero no debe exigir a una entrevista funcionalidades que solo aparecen en el catálogo general u otros diálogos. Registre en la matriz cualquier problema de traducción, correspondencia o clasificación encontrado y si consultó el material original. La consulta de fuentes puede revelar la procedencia de A y B; las notas deben basarse en el contenido y la evidencia.')
save(d,SOURCES/'00_Procedencia_materiales.docx')

# DOCUMENTACIÓN INTERNA: selección, correspondencia y plan de análisis.
d=doc('Protocolo interno de juicio de expertos','Solo para el investigador. No incluir en el envío inicial al experto.')
p(d,'Investigador: '+AUTHOR+'. Directora: '+DIRECTOR+'.')
h(d,'Selección de casos')
p(d,'La muestra intencional reúne dos casos con notas altas del sistema y uno de contraste. Se utiliza la media de las cuatro dimensiones únicamente para ordenar y seleccionar, no como una quinta métrica. El conjunto principal del capítulo IV contiene 23 entrevistas; estos tres casos no representan aleatoriamente su distribución.')
table(d,['Caso','Criterio','Sistema: C / Co / Cl / V'],[(c['caso'],c['criterio'],' / '.join(str(c['puntuaciones']['sistema_'+m]) for m in CRITERIOS)) for c in SEL['casos']],[1.0,3.5,2.0])
p(d,'El propósito es comprobar si las puntuaciones altas y bajas seleccionadas encuentran respaldo en el juicio humano. No se usarán estos casos para afirmar que el experto validó todas las entrevistas ni para estimar el error global del prototipo.')
h(d,'Correspondencia reservada de documentos')
table(d,['Caso','Documento A','Documento B'],[(case,'Sistema' if m['A']=='sistema' else 'Referencia derivada','Sistema' if m['B']=='sistema' else 'Referencia derivada') for case,m in MAP.items()],[1.5,2.5,2.5])
p(d,'No muestre las notas de DeepEval, la clasificación alto/bajo ni esta tabla antes de cerrar las valoraciones independientes. No se promete cegamiento completo: se conservan encabezados y estilos originales, y las fuentes permiten reconstruir la procedencia. Se registra el orden de lectura y la consulta de fuentes.')
h(d,'Selección y contacto de expertos')
p(d,'Invite profesionales o docentes con experiencia demostrable en ingeniería de requisitos, análisis de sistemas, desarrollo o pruebas de software. Registre formación, años y área de experiencia, y relación con el investigador. No exija certificación Scrum porque no corresponde al objeto de esta tesis. Documente la razón de selección y posibles conflictos de interés. El número de expertos y sus identidades se consignarán cuando acepten; no se registran participaciones inexistentes.')
h(d,'Procedimiento de aplicación')
for text in [
'Revise el título, el contacto y las condiciones del consentimiento con la dirección académica antes de enviar. Se tomaron del anteproyecto y de la confirmación del usuario; no se afirma una aprobación ética institucional.',
'Asigne un código E01, E02, etc. Guarde una copia independiente del Excel para cada experto. Entregue Para_el_experto y, como consulta, Fuentes_consulta. Conserve este protocolo y las notas automatizadas fuera del envío.',
'Solicite el consentimiento firmado antes de la evaluación. Aclare el procedimiento sin orientar puntuaciones ni pedir correcciones para favorecer al sistema.',
'Reciba los archivos, conserve una copia original inalterada y compruebe 24 notas o marcas NE, motivos y evidencias. Si faltan campos, solicite su cumplimentación al experto; nunca asigne una nota en su lugar.',
'Cierre y feche las respuestas independientes antes de revelar los resultados automatizados o discutir diferencias. Cualquier aclaración posterior se guardará como nueva versión y se describirá como tal.']:
    p(d,text,'List Number')
h(d,'Análisis posterior')
p(d,'Normalice cada nota válida dividiéndola por 10. Por caso, documento y dimensión, compare la nota humana con la nota automatizada de la misma copia evaluada; calcule la diferencia humano menos automatizado y su valor absoluto. Informe las notas individuales y, si participa más de un experto, su mediana y rango. Con un único experto no se calcula acuerdo entre evaluadores humanos.')
p(d,'Registre NE y celdas vacías como faltantes, junto con su motivo; no los sustituya por cero ni impute notas. Mantenga los ceros que el experto asigne justificadamente como notas válidas. Describa las coincidencias y discrepancias con citas y no solo con promedios. La media de notas no equivale al porcentaje de requisitos correctos.')
p(d,'Use las cuatro dimensiones por separado. Con tres casos intencionales, los resultados aportan contraste cualitativo y descriptivo; no permiten estimar una tasa de error poblacional ni confirmar estadísticamente el rendimiento de todos los escenarios. Las conclusiones del capítulo IV se redactarán después de recibir los juicios.')
h(d,'Trazabilidad y custodia')
p(d,'El manifiesto interno registra los archivos de origen y sus SHA-256; las copias TXT de los casos son idénticas byte a byte a las utilizadas en DeepEval. Se conservan los resultados JSON previos sin modificarlos. El paquete documental original de Zenodo tiene sus ocho archivos y verificación MD5.')
p(d,'Custodie consentimientos e identificación por separado de las matrices codificadas. No publique firmas, correos de los expertos ni respuestas nominales. Este protocolo no implica que se haya contactado a expertos ni que exista una evaluación humana finalizada.')
save(d,INTERNAL/'00_Protocolo_y_seleccion.docx')
SEL['estado']='selección implementada en el paquete JE-RF-1.0; pendiente aplicación a expertos'
SEL['correspondencia_AB']=MAP
(INTERNAL/'seleccion_y_resultados_automatizados.json').write_text(json.dumps(SEL,ensure_ascii=False,indent=2),encoding='utf-8')
(INTERNAL/'manifiesto_copias.json').write_text(json.dumps(MANIFEST,ensure_ascii=False,indent=2),encoding='utf-8')
(SOURCES/'manifiesto_copias_evaluadas.json').write_text(json.dumps([{k:v for k,v in r.items() if k!='origen'} for r in MANIFEST],ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'LEEME.txt').write_text('PAQUETE DE JUICIO DE EXPERTOS — JE-RF-1.0\n\n1. Para enviar: carpeta Para_el_experto o su ZIP. Incluye consentimiento, guía, rúbrica, matriz y tres casos.\n2. Fuentes_consulta: anexo documental opcional con el repositorio completo de Zenodo, artículo y derivados. Puede revelar el origen de A y B; no contiene las notas de DeepEval.\n3. Solo_investigador_NO_ENVIAR: selección, notas automatizadas y correspondencia A/B. No enviar antes del juicio independiente.\n\nIdentidad: '+AUTHOR+'\nDirectora: '+DIRECTOR+'\nTítulo: '+TITLE+'\nContacto: '+EMAIL+' (tomado del anteproyecto local).\n\nNo se han enviado archivos a nadie ni cumplimentado notas de expertos. Revisar el consentimiento antes de su uso académico.\n',encoding='utf-8')
(PACK/'LEER_PRIMERO.txt').write_text('JUICIO DE EXPERTOS SOBRE REQUISITOS FUNCIONALES\n\n1. Lea y firme 00_Consentimiento_informado si acepta participar.\n2. Lea 01_Guia_evaluacion y 02_Condiciones_y_rubrica.\n3. Complete Perfil en 05_Matriz_juicio_expertos.xlsx.\n4. Revise los tres casos: entrevista, documento A y documento B. PDF, Word y TXT tienen el mismo contenido de origen.\n5. Complete las cuatro dimensiones de cada documento: 24 notas en total. Use NE solo si no puede valorar y explique el motivo.\n6. Devuelva el Excel con su código y el consentimiento firmado por separado.\n\nInvestigador: '+AUTHOR+'\nConsultas: '+EMAIL+'\n',encoding='utf-8')
(SOURCES/'referencias.bib').write_text('''@dataset{korn2025llmreiDataset,
  author = {Korn, Alexander and Gorsch, Samuel and Vogelsang, Andreas},
  title = {LLMREI: Automating Requirements Elicitation Interviews with LLMs},
  year = {2025}, version = {2}, publisher = {Zenodo},
  doi = {10.5281/zenodo.15016930}, url = {https://doi.org/10.5281/zenodo.15016930}
}
@misc{korn2025llmreiPaper,
  author = {Korn, Alexander and Gorsch, Samuel and Vogelsang, Andreas},
  title = {LLMREI: Automating Requirements Elicitation Interviews with LLMs},
  year = {2025}, eprint = {2507.02564}, archivePrefix = {arXiv},
  doi = {10.48550/arXiv.2507.02564}, url = {https://arxiv.org/abs/2507.02564}
}
''',encoding='utf-8')
# Contenido usado por el constructor de la matriz.
(ROOT/'outputs/expertos_revision_20261202/contenido_matriz.json').write_text(json.dumps({'title':TITLE,'author':AUTHOR,'email':EMAIL,'criterios':CRITERIOS,'anclajes':ANCLAJES,'casos':list(MAP)},ensure_ascii=False,indent=2),encoding='utf-8')
print('Fuentes Zenodo verificadas:',len(checks),'Copias exactas:',len(MANIFEST))
