from pathlib import Path
import subprocess, concurrent.futures, json, re, hashlib
from PIL import Image,ImageDraw
from pypdf import PdfReader
from docx import Document
root=Path(__file__).resolve().parents[1]/'expertos_20261202'
out=Path(__file__).resolve().parent/'revision_pdf_final';out.mkdir(exist_ok=True)
pop=Path('C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt/dependencies/native/poppler/Library/bin/pdftoppm.exe')
pdfs=sorted(p.with_suffix('.pdf') for p in root.rglob('*.docx'))
def render(p):
    key=str(p.relative_to(root)).replace('\\','__').replace('/','__').replace('.pdf','')
    folder=out/key;folder.mkdir(exist_ok=True)
    subprocess.run([str(pop),'-r','72','-png',str(p),str(folder/'page')],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    r=PdfReader(p)
    pages=sorted(folder.glob('page-*.png'),key=lambda x:int(x.stem.split('-')[-1]))
    assert len(pages)==len(r.pages)
    for i,page in enumerate(r.pages):
        assert len(page.extract_text())>150, (p,i,'Página vacía')
    return key,pages
results=list(concurrent.futures.ThreadPoolExecutor(max_workers=4).map(render,pdfs))
flat=[(key,p) for key,ps in results for p in ps]
for start in range(0,len(flat),3):
    group=flat[start:start+3];canvas=Image.new('RGB',(612*len(group),824),'#e5e7eb');draw=ImageDraw.Draw(canvas)
    for i,(key,p) in enumerate(group):
        im=Image.open(p).convert('RGB');assert im.size==(612,792),im.size
        canvas.paste(im,(i*612,32));draw.text((i*612+5,3),key[-72:],fill='black');draw.text((i*612+5,16),p.stem,fill='black')
    canvas.save(out/f'lamina_{start//3+1:02d}.png')
manifest=json.loads((root/'Solo_investigador_NO_ENVIAR/manifiesto_copias.json').read_text(encoding='utf-8'))
for m in manifest:
    txt=root/'Para_el_experto'/m['archivo'];assert hashlib.sha256(txt.read_bytes()).hexdigest()==m['sha256']
    d=Document(txt.with_suffix('.docx'))
    body=' '.join(p.text for p in d.paragraphs[3:])
    source=txt.read_text(encoding='utf-8-sig')
    assert re.sub(r'\s+',' ',body).strip()==re.sub(r'\s+',' ',source).strip(),str(txt)
    pdftext=' '.join(page.extract_text() for page in PdfReader(txt.with_suffix('.pdf')).pages)
    assert 'JE-RF-1.0' in pdftext
summary={'documentos_pdf':len(pdfs),'paginas':len(flat),'copias_txt_identicas':len(manifest),'contenido_word_verificado':len(manifest),'paginas_por_documento':{key:len(ps) for key,ps in results}}
(out/'revision.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False,indent=2))
