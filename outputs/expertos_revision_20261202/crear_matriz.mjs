import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook,SpreadsheetFile} from 'file:///C:/Program%20Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs';
const root='C:/Users/sebastian/Desktop/tesis_srs/outputs';
const cfg=JSON.parse(await fs.readFile(`${root}/expertos_revision_20261202/contenido_matriz.json`,'utf8'));
const out=`${root}/expertos_20261202/Para_el_experto/05_Matriz_juicio_expertos.xlsx`;
const previews=`${root}/expertos_revision_20261202/previews_excel`;
await fs.mkdir(previews,{recursive:true});
const wb=Workbook.create();
const names=['Perfil','Rubrica',...cfg.casos];
const sheets=names.map(n=>wb.worksheets.add(n));
function put(s,range,values){s.getRange(range).values=values;}
function span(s,range,text){s.getRange(range).merge();s.getRange(range.split(':')[0]).values=[[text]];}
function base(s,title,lastcol='G',lastrow=26){
  s.showGridLines=false;s.getRange(`A1:${lastcol}${lastrow}`).format.font={name:'Helvetica Neue',size:10,color:'#202B34'};
  s.getRange(`A1:${lastcol}${lastrow}`).format.rowHeight=14;
  s.getRange(`A1:A${lastrow}`).format.columnWidth=2.83;
  s.getRange(`B2:${lastcol}2`).merge();put(s,'B2',[[title]]);
  s.getRange('B2').format.font={name:'Helvetica Neue',size:14,bold:true,color:'#17354C'};
  s.getRange(`B2:${lastcol}2`).format.borders={bottom:{style:'thin',color:'#17354C'}};
  s.getRange('B2').format.rowHeight=24;put(s,'B3',[[s.name]]);
  s.getRange(`B5:${lastcol}${lastrow}`).format.wrapText=true;
  s.getRange(`B5:${lastcol}${lastrow}`).format.verticalAlignment='center';
  s.freezePanes.freezeRows(9);
}
function band(s,range){s.getRange(range).format.fill='#17354C';s.getRange(range).format.font={name:'Helvetica Neue',size:10,bold:true,color:'#FFFFFF'};}
function input(s,range){s.getRange(range).format.fill='#FFF2CC';s.getRange(range).format.font={name:'Helvetica Neue',size:10,color:'#174F78'};}

const profile=sheets[0];base(profile,'Perfil del experto y declaración','C',26);
profile.getRange('B:B').format.columnWidth=34;profile.getRange('C:C').format.columnWidth=95;
put(profile,'B5:C5',[['Investigador',cfg.author]]);put(profile,'B6:C6',[['Contacto',cfg.email]]);
put(profile,'B7:C7',[['Tesis',cfg.title]]);profile.getRange('B7:C7').format.rowHeight=40;
put(profile,'B9:C9',[['Campo','Complete las celdas amarillas']]);band(profile,'B9:C9');
const fields=['Código de experto (asignado)','Nombre completo','Título / formación académica','Institución y cargo','Años de experiencia relevante','Áreas de experiencia (requisitos, análisis, desarrollo, pruebas)','Relación con el investigador / posibles conflictos','Fecha de inicio (dd/mm/aaaa)','Fecha de finalización (dd/mm/aaaa)','Consentimiento aceptado y firmado (Sí/No)','Consulta de fuentes originales (Sí/No y detalle)','Incidencias del material o de la revisión','Declaración de autoría de las valoraciones'];
put(profile,'B10:C22',fields.map(x=>[x,null]));input(profile,'C10:C22');
profile.getRange('B10:C22').format.rowHeight=32;
for(const r of [15,16,20,21,22])profile.getRange(`B${r}:C${r}`).format.rowHeight=46;
profile.getRange('C19').dataValidation={rule:{type:'list',values:['Sí','No']}};
span(profile,'B24:C24','Declaración: escriba «Confirmo» si las notas reflejan su propio juicio, sin calificaciones generadas por IA. No complete las notas si no ha aceptado el consentimiento.');profile.getRange('B24:C24').format.rowHeight=40;
span(profile,'B26:C26','Complete 24 puntuaciones o marcas NE en las tres hojas de casos, con sus razones y evidencias. Devuelva el consentimiento firmado por separado.');profile.getRange('B26:C26').format.rowHeight=30;

const rub=sheets[1];base(rub,'Rúbrica para valorar los documentos','C',23);
rub.getRange('B:B').format.columnWidth=24;rub.getRange('C:C').format.columnWidth=105;
span(rub,'B5:C5','JE-RF-1.0 — Definiciones adaptadas de RF-1.5. Evalúe cada documento frente a la entrevista de su caso.');rub.getRange('B5:C5').format.rowHeight=28;
put(rub,'B7:C7',[['Dimensión','Criterio de valoración']]);band(rub,'B7:C7');
put(rub,'B8:C11',Object.entries(cfg.criterios).map(([k,v])=>[k,v.replaceAll('INPUT','la entrevista')]));
rub.getRange('B8:C11').format.rowHeight=104;
put(rub,'B13:C13',[['Nota (0–10)','Anclaje común']]);band(rub,'B13:C13');
put(rub,'B14:C18',cfg.anclajes.map(x=>[`${x.score_range[0]}–${x.score_range[1]}`,x.expected_outcome]));rub.getRange('B14:C18').format.rowHeight=34;
put(rub,'B19:C19',[['NE','No evaluable: explique el motivo. No se convierte en cero. Una celda vacía es una respuesta no registrada.']]);rub.getRange('B19:C19').format.rowHeight=34;
span(rub,'B21:C21','Fuente del instrumento: 02_Condiciones_y_rubrica. Los materiales de cada caso están en Casos. Las puntuaciones representan juicio de calidad, no porcentajes de requisitos correctos.');rub.getRange('B21:C21').format.rowHeight=34;
span(rub,'B23:C23','El análisis posterior divide las notas válidas por 10 para expresarlas entre 0 y 1. El experto introduce la nota 0–10 y su justificación; no necesita hacer cálculos.');rub.getRange('B23:C23').format.rowHeight=34;

for(let k=2;k<sheets.length;k++){
 const s=sheets[k];base(s,'Valoración independiente de los documentos','G',25);
 for(const [col,width] of Object.entries({B:15,C:22,D:13,E:48,F:45,G:45}))s.getRange(`${col}:${col}`).format.columnWidth=width;
 put(s,'B5:C5',[['Código de experto',null]]);input(s,'C5');
 put(s,'B6:C6',[['Primero revisado',null]]);input(s,'C6');s.getRange('C6').dataValidation={rule:{type:'list',values:['A','B']}};
 put(s,'E5:F5',[['Fecha de revisión (dd/mm/aaaa)',null]]);input(s,'F5');
 put(s,'E6:F6',[['Tiempo aproximado (minutos)',null]]);input(s,'F6');
 span(s,'B8:G8','Registre una nota entera de 0 a 10 o NE. Justifique cada nota; para NE explique la imposibilidad. Valore A y B contra la entrevista, sin tomar ninguno como patrón infalible.');s.getRange('B8:G8').format.rowHeight=30;
 put(s,'B9:G9',[['Documento','Dimensión','Nota 0–10 / NE','Observaciones: cumplimiento y problemas','Evidencia del documento: RF, página o cita','Evidencia de la entrevista: pasaje o cita']]);band(s,'B9:G9');s.getRange('B9:G9').format.rowHeight=42;
 put(s,'B10:G17',['A','B'].flatMap(ab=>Object.keys(cfg.criterios).map(m=>[ab,m,null,null,null,null])));
 input(s,'D10:G17');s.getRange('B10:G17').format.rowHeight=90;
 s.getRange('B10:C13').format.fill='#EEF3F7';s.getRange('B14:C17').format.fill='#E4EBF1';
 s.getRange('D10:D17').dataValidation={rule:{type:'list',values:['0','1','2','3','4','5','6','7','8','9','10','NE']}};
 s.getRange('D10:D17').format.horizontalAlignment='center';
 s.getRange('B9:G17').format.borders={insideHorizontal:{style:'thin',color:'#D9E0E6'},bottom:{style:'thin',color:'#D9E0E6'}};
 span(s,'B19:G19','Observaciones generales del caso (opcional):');s.getRange('B19:G19').format.rowHeight=20;
 s.getRange('B20:G21').merge();input(s,'B20:G21');s.getRange('B20:G21').format.rowHeight=30;
 span(s,'B23:G23','No exija lo que no aparece en la entrevista. No premie longitud ni cantidad de campos. Distinga defectos del documento y limitaciones de la información de entrada.');s.getRange('B23:G23').format.rowHeight=30;
 span(s,'B25:G25','Archivos del caso: Casos/'+s.name+'/01_Entrevista, 02_Documento_A y 03_Documento_B. Consulte los anclajes en Rubrica y el procedimiento en 01_Guia_evaluacion.');s.getRange('B25:G25').format.rowHeight=30;
}

const xlsx=await SpreadsheetFile.exportXlsx(wb);await xlsx.save(out);
for(const s of sheets){const img=await wb.render({sheetName:s.name,range:s.name==='Perfil'?'A1:C26':s.name==='Rubrica'?'A1:C23':'A1:G25',scale:1,format:'png'});await fs.writeFile(path.join(previews,`${s.name}.png`),new Uint8Array(await img.arrayBuffer()));}
console.log('Matriz exportada y cinco hojas renderizadas:',out);
