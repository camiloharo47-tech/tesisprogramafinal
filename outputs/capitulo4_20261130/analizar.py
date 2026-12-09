from pathlib import Path
import json, statistics as st, hashlib, collections, io, zipfile
from pypdf import PdfReader
from openpyxl import load_workbook
ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).parent
MET=['Completitud','Coherencia','Claridad','Verificabilidad']
reports=[(p,json.loads(p.read_text(encoding='utf-8-sig'))) for p in (ROOT/'evaluacion/resultados').glob('*/resultados.json')]
reports.sort(key=lambda x:x[1]['fecha_utc'])
groups={}; cases=[]; rows=[]; issues=[]
for p,d in reports:
    h=d['protocolo_sha256']; g=groups.setdefault(h,{'grupo':f'G{len(groups)+1}','hash':h,'casos':[], 'rubrica':d['rubrica_version'],'modelo':d['modelo']['name'],'ctx':d['configuracion']['num_ctx'],'directa':d['configuracion'].get('valoracion_directa',{}).get('version','Revisión en dos etapas')})
    g['casos'].append(d['caso'])
    c={'caso':d['caso'],'escenario':d['caso'].split('-')[0],'grupo':g['grupo'],'fecha':d['fecha_utc'],'fase':d['fase'],'fuente':str(p.relative_to(ROOT)).replace('\\','/'),'hash_json':hashlib.sha256(p.read_bytes()).hexdigest(),'ctx':g['ctx'],'rubrica':g['rubrica'],'directa':g['directa'],'protocolo':h,'modelo':g['modelo'],'digest':d['modelo']['digest'],'deepeval':d['deepeval'],'repeticiones':d['repeticiones_solicitadas'],'archivos':d['archivos'],'scores':{}}
    assert len(d['resultados'])==8 and d['estado']=='completado'
    for role, meta in d['archivos'].items():
        snap=p.parent/f'{role}_evaluado.txt'
        if snap.exists():
            text=snap.read_text(encoding='utf-8-sig')
            ok=hashlib.sha256(text.encode('utf-8')).hexdigest()==meta['sha256_texto_evaluado']
            if not ok: issues.append([d['caso'],role,'hash snapshot distinto'])
        else: issues.append([d['caso'],role,'snapshot ausente'])
    for r in d['resultados']:
        assert r['estado']=='ok' and isinstance(r['puntaje'],(float,int)) and 0<=r['puntaje']<=1
        c['scores'][r['origen']+'_'+r['metrica']]=r['puntaje']
        rows.append({'caso':c['caso'],'escenario':c['escenario'],'grupo':g['grupo'],**{k:r.get(k) for k in ['origen','metrica','puntaje','segundos','estado','justificacion','advertencias','estado_revision','revision_evidencia','hallazgos']},'fuente':c['fuente']})
    c['segundos']=sum(r['segundos'] for r in d['resultados'])
    c['filas_advertidas']=sum(bool(r.get('advertencias')) for r in d['resultados'])
    c['fallos_revision']=sum(r.get('estado_revision')=='fallo_conserva_inicial' for r in d['resultados'])
    cases.append(c)
assert len(cases)==len({c['caso'] for c in cases})==25
def stats(cs):
    res={}
    for m in MET:
        a=[c['scores']['manual_'+m] for c in cs]; b=[c['scores']['sistema_'+m] for c in cs]; dif=[y-x for x,y in zip(a,b)]
        def desc(x): return {'media':st.mean(x),'mediana':st.median(x),'de':st.stdev(x) if len(x)>1 else None,'min':min(x),'max':max(x)}
        res[m]={'n':len(cs),'referencia':desc(a),'sistema':desc(b),'delta':st.mean(dif),'superior':sum(v>1e-10 for v in dif),'igual':sum(abs(v)<=1e-10 for v in dif),'inferior':sum(v< -1e-10 for v in dif)}
    return res
allstats={'25_historico':stats(cases),'20_directa2_contextos_distintos':stats([c for c in cases if c['directa']=='directa-2-prefijo-compartido'])}
for g in groups.values(): allstats[g['grupo']]=stats([c for c in cases if c['grupo']==g['grupo']])
for scene in ['SALON','ESQUI']: allstats[scene]=stats([c for c in cases if c['escenario']==scene])
analysis={'casos':cases,'filas':rows,'grupos':list(groups.values()),'estadisticas':allstats,'incidencias_snapshot':issues}
(OUT/'analisis.json').write_text(json.dumps(analysis,ensure_ascii=False,indent=2),encoding='utf-8')
print('GRUPOS',json.dumps(list(groups.values()),ensure_ascii=False))
print('ESTADISTICAS',json.dumps(allstats['25_historico'],ensure_ascii=False))
print('20 recientes',json.dumps(allstats['20_directa2_contextos_distintos'],ensure_ascii=False))
print('SNAPSHOTS',issues,'advertencias',sum(c['filas_advertidas'] for c in cases),'revisionfallida',sum(c['fallos_revision'] for c in cases))
print('TIEMPOS min media mediana max minutos',*[round(f([c['segundos']/60 for c in cases]),2) for f in [min,st.mean,st.median,max]])
print('DEEPEVAL',set(str(c['deepeval']) for c in cases),'REPS',set(c['repeticiones'] for c in cases))
print('ADVERTENCIAS',collections.Counter(w for r in rows for w in r['advertencias']))
with zipfile.ZipFile(r'C:/Users/sebastian/Downloads/Carpeta_experto_CP05.zip') as z:
    for name in z.namelist():
        if 'Guia_' in name:
            text='\n'.join(p.extract_text() for p in PdfReader(io.BytesIO(z.read(name))).pages)
            (OUT/'guia_experto_referencia.txt').write_text(text,encoding='utf-8')
            print('GUIA:',text[:3500])
        elif name.endswith('.xlsx'):
            wb=load_workbook(io.BytesIO(z.read(name)),data_only=True)
            print('EXCEL EXPERTO',[(s.title,s.max_row,s.max_column) for s in wb])
            for s in wb:
                print(s.title, list(s.values)[:9])
