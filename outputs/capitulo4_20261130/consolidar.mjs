import fs from 'node:fs/promises';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const dir=new URL('.',import.meta.url); const d=JSON.parse(await fs.readFile(new URL('analisis.json',dir),'utf8'));
const wb=Workbook.create(); const names=['Resumen','Pares','Estadisticas','Datos','Protocolos','Trazabilidad'];
const sheets=Object.fromEntries(names.map(n=>[n,wb.worksheets.add(n)]));
const M=['Completitud','Coherencia','Claridad','Verificabilidad'];
function base(n,title,last,rows){const s=sheets[n];s.showGridLines=false;s.getRange(`A1:${last}${rows}`).format.font={name:'Helvetica Neue',size:10,color:'#202D39'};s.getRange(`A1:${last}${rows}`).format.verticalAlignment='center';s.getRange(`B2:${last}2`).format.borders={bottom:{style:'thin',color:'#B7CCD8'}};s.getRange('B2').values=[[title]];s.getRange('B2').format.font.size=14;s.getRange('B3').values=[[n]];s.getRange(`A1:A${rows}`).format.columnWidth=2.83203125; s.getRange(`B5:${last}${rows}`).format.rowHeight=14;return s;}
function header(s,r,labels){const rg=s.getRangeByIndexes(r-1,1,1,labels.length);rg.values=[labels];rg.format.fill='#F2F2F2';rg.format.font.bold=true;rg.format.horizontalAlignment='center';rg.format.wrapText=true;rg.format.rowHeight=28;}
function widths(s,values){for(const [col,v] of Object.entries(values))s.getRange(`${col}1:${col}250`).format.columnWidth=v;}
const raw=base('Datos','Puntuaciones originales y argumentos del juez','O',205);
header(raw,5,['Caso','Escenario','Grupo','Origen','Métrica','Puntaje','Segundos','Estado','Revisión','Avisos (#)','Advertencias originales','Justificación original','Fuente JSON','Revisión humana']);
raw.getRange('B6:O205').values=d.filas.map(r=>[r.caso,r.escenario,r.grupo,r.origen,r.metrica,r.puntaje,r.segundos,r.estado,r.estado_revision,r.advertencias.length,r.advertencias.join('\n'),r.justificacion,r.fuente,'No registrada']);
widths(raw,{B:14,C:12,D:9,E:12,F:19,G:10,H:12,I:10,J:28,K:12,L:75,M:105,N:65,O:22});
raw.getRange('G6:H205').setNumberFormat('0.0000');raw.getRange('G6:K205').format.horizontalAlignment='right';raw.getRange('L6:M205').format.wrapText=true;raw.getRange('B6:O205').format.rowHeight=210;raw.freezePanes.freezeRows(5);raw.freezePanes.freezeColumns(2);raw.tables.add('B5:O205',true,'Puntuaciones').style='TableStyleLight9';
// Original scores remain untouched. Paired differences are calculated per document and criterion.
const pairs=base('Pares','Comparación pareada por entrevista y métrica','K',105);
header(pairs,5,['Caso','Escenario','Grupo','Métrica','Referencia','Sistema','Diferencia S-R','Comparación','Avisos ref. (#)','Avisos sist. (#)']);
const pairRows=[];let pr=6;
for(const c of d.casos){for(const m of M){const ref=d.filas.findIndex(r=>r.caso===c.caso&&r.metrica===m&&r.origen==='manual')+6;const sys=d.filas.findIndex(r=>r.caso===c.caso&&r.metrica===m&&r.origen==='sistema')+6;
pairs.getRange(`B${pr}:E${pr}`).values=[[c.caso,c.escenario,c.grupo,m]];
pairs.getRange(`F${pr}:K${pr}`).formulas=[[`=Datos!G${ref}`,`=Datos!G${sys}`,`=G${pr}-F${pr}`,`=IF(H${pr}>0,"Superior",IF(H${pr}<0,"Inferior","Igual"))`,`=Datos!K${ref}`,`=Datos!K${sys}`]];pairRows.push({row:pr,caso:c.caso,grupo:c.grupo,escenario:c.escenario,m});pr++;}}
widths(pairs,{B:14,C:12,D:10,E:20,F:14,G:14,H:19,I:15,J:18,K:18});pairs.getRange('F6:H105').setNumberFormat('0.0000');pairs.getRange('F6:K105').format.horizontalAlignment='right';pairs.freezePanes.freezeRows(5);pairs.freezePanes.freezeColumns(2);pairs.tables.add('B5:K105',true,'Comparaciones');
pairs.getRange('H6:H105').conditionalFormats.add('cellIs',{operator:'lessThan',formula:0,format:{font:{color:'#9C332D'}}});
const stats=base('Estadisticas','Estadísticas por alcance y configuración','Q',49);
header(stats,5,['Alcance','Métrica','N pares','Media ref.','Media sist.','Delta S-R','Mediana ref.','Mediana sist.','DE ref.','DE sist.','Mín. sist.','Máx. sist.','Superior (#)','Igual (#)','Inferior (#)','Interpretación']);
const scopes=[['25 casos',()=>true,'Histórico heterogéneo'],['20 directa-2',p=>d.casos.find(c=>c.caso===p.caso).directa==='directa-2-prefijo-compartido','Contextos distintos'],...d.grupos.map(g=>[g.grupo,p=>p.grupo===g.grupo,'Mismo hash de protocolo']),...['SALON','ESQUI'].map(sc=>[sc,p=>p.escenario===sc,'Contextos/protocolos distintos'])];
let sr=6;const scopeRows={};
for(const [label,filter,note] of scopes){scopeRows[label]=sr;for(const m of M){const rr=pairRows.filter(p=>filter(p)&&p.m===m);const refs=col=>rr.map(p=>`Pares!${col}${p.row}`).join(',');stats.getRange(`B${sr}:C${sr}`).values=[[label,m]];
stats.getRange(`D${sr}:M${sr}`).formulas=[[`=COUNT(${refs('F')})`,`=AVERAGE(${refs('F')})`,`=AVERAGE(${refs('G')})`,`=AVERAGE(${refs('H')})`,`=MEDIAN(${refs('F')})`,`=MEDIAN(${refs('G')})`,rr.length>1?`=STDEV(${refs('F')})`:'="n.a."',rr.length>1?`=STDEV(${refs('G')})`:'="n.a."',`=MIN(${refs('G')})`,`=MAX(${refs('G')})`]];
for(const [col,sign] of [['N','>0'],['O','=0'],['P','<0']])stats.getRange(`${col}${sr}`).formulas=[['='+rr.map(p=>`COUNTIFS(Pares!H${p.row},"${sign}")`).join('+')]];
stats.getRange(`Q${sr}`).values=[[note]];sr++;}}
widths(stats,{B:20,C:20,D:12,E:14,F:14,G:14,H:16,I:16,J:12,K:12,L:13,M:13,N:15,O:13,P:15,Q:36});stats.getRange(`E6:M${sr-1}`).setNumberFormat('0.0000');stats.getRange(`D6:P${sr-1}`).format.horizontalAlignment='right';stats.freezePanes.freezeRows(5);stats.freezePanes.freezeColumns(3);
const pro=base('Protocolos','Configuraciones registradas en las evaluaciones','H',18);header(pro,5,['Grupo','Casos (#)','Rúbrica','Modalidad','Contexto','Casos incluidos','Hash del protocolo']);
pro.getRange('B6:H12').values=d.grupos.map(g=>[g.grupo,g.casos.length,g.rubrica,g.directa,g.ctx,g.casos.join(', '),g.hash]);widths(pro,{B:10,C:12,D:14,E:35,F:14,G:68,H:72});pro.getRange('G6:H12').format.wrapText=true;pro.getRange('B6:H12').format.rowHeight=42;pro.getRange('B15').values=[['G1: Qwen3:8b inicial y Gemma3:12b revisor. G2–G7: Gemma3:12b directo.']];pro.getRange('B17').values=[['Cada grupo comparte hash. No representa una asignación aleatoria de entrevistas.']];
const tr=base('Trazabilidad','Registro de las 25 ejecuciones y archivos evaluados','P',30);header(tr,5,['Caso','Grupo','Fase','Fecha UTC','Minutos acumulados','Avisos (# filas)','Revisión fallida (#)','DeepEval','Fuente JSON','SHA-256 JSON','SHA-256 entrevista','SHA-256 referencia','SHA-256 sistema','Estado de las copias','Contexto']);
tr.getRange('B6:P30').values=d.casos.map(c=>[c.caso,c.grupo,c.fase,c.fecha,null,c.filas_advertidas,c.fallos_revision,String(c.deepeval),c.fuente,c.hash_json,c.archivos.entrevista.sha256_texto_evaluado,c.archivos.manual.sha256_texto_evaluado,c.archivos.sistema.sha256_texto_evaluado,'3 huellas coinciden',c.ctx]);
for(let i=0;i<25;i++)tr.getRange(`F${i+6}`).formulas=[[`=SUMIFS(Datos!$H$6:$H$205,Datos!$B$6:$B$205,B${i+6})/60`]];
widths(tr,{B:14,C:10,D:15,E:29,F:22,G:18,H:23,I:13,J:70,K:70,L:70,M:70,N:70,O:25,P:14});tr.getRange('E6:E30').setNumberFormat('yyyy-mm-dd hh:mm');tr.getRange('F6:F30').setNumberFormat('0.00');tr.freezePanes.freezeRows(5);tr.freezePanes.freezeColumns(2);
const sum=base('Resumen','Evaluación de requisitos funcionales: 25 entrevistas','M',49);widths(sum,{B:22,C:15,D:15,E:15,F:15,G:15,H:15,I:4,J:18,K:18,L:18,M:18});
sum.getRange('B5').values=[['15 casos de salón y 10 de esquí. 50 documentos, 200 puntuaciones.']];
sum.getRange('B6').values=[['Resumen histórico con 7 configuraciones. Las notas no son porcentajes de error.']];
header(sum,8,['Métrica','Referencia','Sistema','Delta S-R','Superior (#)','Igual (#)','Inferior (#)']);
for(let i=0;i<4;i++){let r=9+i,s=6+i;sum.getRange(`B${r}`).values=[[M[i]]];sum.getRange(`C${r}:H${r}`).formulas=[[`=Estadisticas!E${s}`,`=Estadisticas!F${s}`,`=Estadisticas!G${s}`,`=Estadisticas!N${s}`,`=Estadisticas!O${s}`,`=Estadisticas!P${s}`]];}
sum.getRange('C9:E12').setNumberFormat('0.0000');sum.getRange('C9:H12').format.horizontalAlignment='right';
sum.getRange('B15').values=[['G4: 8 casos, contexto 32768, directa-2']];sum.getRange('B16').values=[['G5: 10 casos, contexto 40960, directa-2']];
header(sum,18,['Métrica','G4 ref.','G4 sist.','G4 delta','G5 ref.','G5 sist.','G5 delta']);
for(let i=0;i<4;i++){let r=19+i,a=scopeRows.G4+i,b=scopeRows.G5+i;sum.getRange(`B${r}`).values=[[M[i]]];sum.getRange(`C${r}:H${r}`).formulas=[[`=Estadisticas!E${a}`,`=Estadisticas!F${a}`,`=Estadisticas!G${a}`,`=Estadisticas!E${b}`,`=Estadisticas!F${b}`,`=Estadisticas!G${b}`]];}
sum.getRange('C19:H22').setNumberFormat('0.0000');sum.getRange('C19:H22').format.horizontalAlignment='right';
sum.getRange('B25').values=[['Los otros grupos y el detalle por escenario están en Estadisticas.']];sum.getRange('B26').values=[['No se descartan notas. La referencia fue preparada con asistencia de IA.']];sum.getRange('B27').values=[['19 filas contienen avisos: 12 son una advertencia general, 7 presentan incidencias.']];sum.getRange('B28').values=[['Las incidencias del juez no son errores confirmados del generador.']];
const ch=sum.charts.add('bar',sum.getRange('B8:D12'));ch.title='Medias históricas (0–1)';ch.setPosition('J8','Q24');ch.series.items[0].fill='#336B87';ch.series.items[1].fill='#233B50';ch.titleTextStyle.typeface='Helvetica Neue';ch.titleTextStyle.fontSize=13;ch.legend={position:'bottom',textStyle:{typeface:'Helvetica Neue',fontSize:10}};ch.xAxis={textStyle:{typeface:'Helvetica Neue',fontSize:10}};ch.yAxis={minimumScale:0,maximumScale:1,numberFormatCode:'0.0',numberFormatSourceLinked:false,textStyle:{typeface:'Helvetica Neue',fontSize:10}};
sum.getRange('B2:Q2').format.borders={bottom:{style:'thin',color:'#B7CCD8'}};
await wb.recalculate();
// Independent reconciliation and a live recalculation check; restore the source.
const initial=sum.getRange('D9').values[0][0];if(Math.abs(initial-d.estadisticas['25_historico'].Completitud.sistema.media)>1e-9)throw new Error('Media no conciliada');
const sysIndex=d.filas.findIndex(r=>r.origen==='sistema'&&r.metrica==='Completitud')+6;const old=raw.getRange(`G${sysIndex}`).values[0][0];raw.getRange(`G${sysIndex}`).values=[[old-0.1]];await wb.recalculate();if(Math.abs(sum.getRange('D9').values[0][0]-(initial-0.1/25))>1e-9)throw new Error('No recalcula');raw.getRange(`G${sysIndex}`).values=[[old]];await wb.recalculate();
await fs.writeFile(new URL('verificacion_excel.json',dir),JSON.stringify({media_inicial:initial,recalculo_comprobado:true,filas:200,pares:100},null,2));
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#NUM!',options:{useRegex:true,maxResults:30},summary:'Errores de fórmulas'})).ndjson);
const out=await SpreadsheetFile.exportXlsx(wb);await out.save(new URL('Consolidado_25_entrevistas.xlsx',dir).pathname.replace(/^\//,''));
for(const [name,range] of [['Resumen','B2:Q28'],['Pares','B2:K17'],['Estadisticas','B2:Q14'],['Datos','B2:M8'],['Protocolos','B2:H17'],['Trazabilidad','B2:I12']]){const im=await wb.render({sheetName:name,range,scale:1,format:'png'});await fs.writeFile(new URL(`vista_${name}.png`,dir),new Uint8Array(await im.arrayBuffer()));}
console.log('Excel exportado y vistas generadas');

