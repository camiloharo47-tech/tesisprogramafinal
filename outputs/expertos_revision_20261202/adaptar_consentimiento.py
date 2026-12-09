from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as E
import hashlib,shutil,json
root=Path(__file__).resolve().parents[2]
work=root/'outputs/expertos_revision_20261202/consentimiento_plantilla';work.mkdir(exist_ok=True)
src=Path('C:/Users/sebastian/AppData/Local/Temp/00_Consentimiento_informado_CP05.docx')
dest=root/'outputs/expertos_20261202/Para_el_experto/00_Consentimiento_formato_original.docx'
shutil.copy2(src,work/'Plantilla_original.docx')
if not (work/'Consentimiento_anterior.docx').exists():shutil.copy2(dest.with_name('00_Consentimiento_informado.docx'),work/'Consentimiento_anterior.docx')
ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
with ZipFile(src) as z:parts={n:z.read(n) for n in z.namelist()}
t=E.fromstring(parts['word/document.xml']);ps=t.findall('w:body/w:p',ns)
def settext(el,text):
    nodes=el.findall('.//w:t',ns);assert nodes
    nodes[0].text=text;nodes[0].set('{http://www.w3.org/XML/1998/namespace}space','preserve')
    for n in nodes[1:]:n.text=''
def sub(old,new):
    count=0
    for node in t.findall('.//w:t',ns):
        if node.text and old in node.text:node.text=node.text.replace(old,new);count+=1
    assert count,old
sub('Participación como experto en la evaluación del caso CP05','Participación como experto en la evaluación de requisitos funcionales')
sub('Sistema Multi-agente basado en Inteligencia artificial y model context protocol para la generación automatizada de artefactos scrum a partir de requisitos funcionales de software','Generación automática de requisitos funcionales de software mediante inteligencia artificial generativa y arquitectura Multi-agente')
sub('Joan Anthony Shiguango Zapata','Andrés Sebastian Haro Osnayo')
sub('jashiguangoz@utn.edu.ec','asharoo@utn.edu.ec')
sub('Tutor o supervisor:','Directora de tesis:')
sub('MSc. Pablo Andrés Landeta López','Dra. Cathy Pamela Guevara Vega')
sub('palandeta@utn.edu.ec','________________________________')
replacements={
8:'Evaluar la calidad de los requisitos funcionales generados por el prototipo a partir de audios de entrevistas, mediante métricas y juicio de expertos. Su participación aportará una valoración profesional de los documentos generados y de los requisitos de referencia, contrastados con la entrevista de cada caso.',
10:'Esta actividad forma parte del trabajo de titulación de Andrés Sebastian Haro Osnayo en la Universidad Técnica del Norte. Se revisarán ESQUI-05, SALON-13 y SALON-11, derivados del conjunto LLMREI, con escenarios simulados de esquí y salón de belleza. Cada caso incluye una entrevista y dos documentos de requisitos: una referencia reorganizada y una salida del prototipo. No se evaluará su desempeño personal o profesional.',
12:'Después de aceptar participar, revisará la guía, la rúbrica, las tres entrevistas y sus documentos A y B. Completará un Excel con cuatro puntuaciones por documento (24 en total), justificaciones y perfil profesional, y firmará este consentimiento. Puede consultar el artículo y el repositorio original de LLMREI. Se estima una dedicación orientativa de dos a tres horas, con posibilidad de pausas o de emplear más tiempo según su revisión.',
17:'Se recogerán su nombre, título y formación, cargo e institución, experiencia en requisitos, análisis, desarrollo o pruebas de software, relación previa con el proyecto o autor, fechas, firma, puntuaciones y justificaciones. El correo de contacto es opcional. Los datos profesionales describen el perfil del evaluador; el nombre y la firma documentan su autoría y consentimiento. También se registrarán el orden de revisión y las fuentes consultadas.',
18:'El investigador custodiará los archivos en una carpeta digital con acceso restringido y protegida por contraseña o por controles de acceso de su cuenta. El acceso a documentos identificables quedará limitado al investigador y a la directora de tesis para supervisar este trabajo. Los formularios firmados se conservarán separados de las tablas de resultados utilizadas para el análisis.',
21:'Puede solicitar aclaraciones, acceso, corrección o eliminación de sus datos, o comunicar el retiro de su consentimiento, mediante el correo del investigador. Mientras sea posible vincular sus respuestas a su identidad, podrá solicitar su exclusión del análisis. Una vez que los resultados sean anónimos e irreversiblemente agregados, no será posible identificar su aporte para retirarlo de esos resultados.',
24:'La actividad puede causar cansancio por la lectura o incomodidad al expresar una valoración crítica. Puede realizar pausas o dejar de participar. Existe un riesgo de acceso no autorizado a información personal, que se reduce mediante la custodia y el acceso restringido descritos. No se garantiza un beneficio personal directo; su participación contribuirá al análisis académico de la calidad de los requisitos funcionales.'}
for i,text in replacements.items():settext(ps[i],text)
rows=t.findall('.//w:tbl/w:tr',ns)
data=[('Completitud','Cobertura de las funciones y condiciones expresadas en la entrevista.'),('Coherencia','Compatibilidad de los requisitos entre sí y con la entrevista.'),('Claridad','Comprensión inequívoca de las acciones y condiciones descritas.'),('Verificabilidad','Posibilidad de comprobar los comportamientos y resultados descritos.')]
for row,values in zip(rows[1:],data):
    for cell,value in zip(row.findall('w:tc',ns),values):settext(cell,value)
new=E.tostring(t,encoding='UTF-8',xml_declaration=True,standalone=True)
with ZipFile(dest,'w',ZIP_DEFLATED) as z:
    for name,data in parts.items():z.writestr(name,new if name=='word/document.xml' else data)
with ZipFile(dest) as z:
    assert all(z.read(n)==data for n,data in parts.items() if n!='word/document.xml')
    for tag in ('pPr','rPr','sectPr','tblPr','tblGrid','tcPr'):
        old=E.fromstring(parts['word/document.xml'])
        assert [E.tostring(x) for x in old.findall('.//w:'+tag,ns)]==[E.tostring(x) for x in t.findall('.//w:'+tag,ns)],tag
(work/'artifact.md').write_text('Referencia: '+str(src)+'\nSHA256: '+hashlib.sha256(src.read_bytes()).hexdigest()+'\nContrato: copia del paquete original. Conservar íntegros estilos, fuentes, propiedades de párrafos y caracteres, secciones, márgenes, tabla de 5 filas y 2 columnas, encabezados, pies, campos y espacios de firma. Solo se modifican nodos w:t del cuerpo y tabla. Ubicaciones: párrafos 2,3,5,6,8,10,12,17,18,21,24,42 y tabla de dimensiones. Correo de directora no verificado: campo para completar. No copiar firmas ni atribuir consentimiento previo. Se conserva el plazo de custodia de un año del modelo. Verificación: igualdad de todos los demás componentes ZIP y de propiedades de formato. PDF original y final para comparación visual.\n',encoding='utf-8')
print(dest)

