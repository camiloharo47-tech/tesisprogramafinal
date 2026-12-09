from pathlib import Path
import json, zipfile
from pypdf import PdfReader
from docx import Document
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).parent
pdf=PdfReader(r'C:/Users/sebastian/Downloads/TEMPLATE_FICA_UTN_Joan_Shiguango (6).pdf')
pages=[p.extract_text() or '' for p in pdf.pages]
(OUT/'referencia_pdf.txt').write_text('\n'.join(f'\n=== PAGINA PDF {i+1} ===\n{t}' for i,t in enumerate(pages)),encoding='utf-8')
print('PDF',len(pages),'páginas')
for i,t in enumerate(pages):
    if any(k in t.lower() for k in ['capítulo iv','capitulo iv','deepeval','juicio de expertos']):
        print('Página',i+1, t[:200].replace('\n',' '))
doc=Document(r'C:/Users/sebastian/Downloads/00_Consentimiento_informado_CP05.docx')
(OUT/'consentimiento_extraido.txt').write_text('\n'.join([p.text for p in doc.paragraphs]+[' | '.join(c.text for c in r.cells) for tb in doc.tables for r in tb.rows]),encoding='utf-8')
with zipfile.ZipFile(r'C:/Users/sebastian/Downloads/Carpeta_experto_CP05.zip') as z:
    print('ZIP:', '\n'.join(z.namelist()))
for p in sorted((ROOT/'evaluacion/resultados').glob('*/resultados.json')):
    d=json.loads(p.read_text(encoding='utf-8-sig'))
    print(d['caso'],'keys',list(d.keys()))
    print('row keys',list(d['resultados'][0].keys()))
    print('row',json.dumps({k:v for k,v in d['resultados'][0].items() if k not in ['respuestas_juez','revision','hallazgos_iniciales','hallazgos']},ensure_ascii=False)[:1800])
    break
