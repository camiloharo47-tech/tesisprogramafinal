import fs from 'node:fs/promises';
import {FileBlob,SpreadsheetFile} from '@oai/artifact-tool';
const base='C:/Users/sebastian/Desktop/tesis_srs/outputs';
const file=`${base}/expertos_20261202/Para_el_experto/05_Matriz_juicio_expertos.xlsx`;
const support=`${base}/expertos_revision_20261202`;
const backup=`${support}/matriz_antes_20261205.xlsx`;
try{await fs.access(backup);}catch{await fs.copyFile(file,backup);}
const wb=await SpreadsheetFile.importXlsx(await FileBlob.load(backup));
if(process.argv.includes('--inspect')){
 console.log((await wb.inspect({kind:'sheet',include:'id,name'})).ndjson);
 for(const name of ['Perfil','Rubrica','ESQUI-05']){
  const s=wb.worksheets.getItem(name);
  console.log(name,JSON.stringify(s.getUsedRange().values));
  const img=await wb.render({sheetName:name,range:name==='Perfil'?'A1:C26':name==='Rubrica'?'A1:C23':'A1:G25',scale:1,format:'png'});
  await fs.writeFile(`${support}/antes_${name}.png`,new Uint8Array(await img.arrayBuffer()));
 }
 process.exit(0);
}
function value(s,cell,text){s.getRange(cell).values=[[text]];}
const p=wb.worksheets.getItem('Perfil');
value(p,'B26','Complete 24 valoraciones (0–10 o NE) con justificación y evidencias. Revise cada documento por separado contra su entrevista, antes de consultar notas de DeepEval. Devuelva el consentimiento firmado por separado.');
p.getRange('B26:C26').format.rowHeight=44;
value(p,'B28','Procedencia de los materiales');
p.getRange('B28').format.font={name:'Helvetica Neue',size:10,bold:true,color:'#17354C'};
p.getRange('B29:C29').merge();
value(p,'B29','En LLMREI, el chatbot actúa como entrevistador y los participantes humanos como clientes. Los requisitos originales son de elaboración manual. Para esta tesis se organizaron por entrevista con asistencia de IA; esta reorganización no implica validación por los autores del conjunto.');
p.getRange('B29:C29').format.wrapText=true;
p.getRange('B29:C29').format.font={name:'Helvetica Neue',size:10,color:'#202B34'};
p.getRange('B29:C29').format.rowHeight=60;
const r=wb.worksheets.getItem('Rubrica');
value(r,'B21','Consulte 01_Guia_evaluacion para la rúbrica y 02_Casos_y_condiciones_evaluacion para los casos. Los archivos están en Documentos. Las notas expresan calidad, no porcentajes de requisitos correctos.');
r.getRange('B21:C21').format.rowHeight=42;
const mapping={'ESQUI-05':'5','SALON-11':'11','SALON-13':'13'};
for(const [name,n] of Object.entries(mapping)){
 const s=wb.worksheets.getItem(name);
 value(s,'B8','Valore cada documento por separado frente a su entrevista. Asigne una nota entera de 0 a 10 o NE y justifíquela. NE requiere explicar el motivo; no lo sustituya por cero.');
 value(s,'E9','Observaciones: justificación de la nota');
 value(s,'F9','Evidencia del documento: código, página o fragmento');
 value(s,'G9','Evidencia de la entrevista: petición, condición o fragmento');
 for(let row=10;row<=17;row++)value(s,`B${row}`,`Documento ${row<14?'A':'B'}${n}`);
 value(s,'B23','En Observaciones explique los aciertos, las omisiones o dificultades según la dimensión. Cite evidencia en las columnas correspondientes. Distinga los problemas del documento de la información ausente en la entrevista.');
 s.getRange('B23:G23').format.rowHeight=34;
 value(s,'B25',`Archivos en Documentos: Entrevista${n}.txt, Documento A${n}.pdf y Documento B${n}.pdf. Consulte Rubrica y 01_Guia_evaluacion. Las letras A/B no indican calidad ni un origen fijo entre casos.`);
 s.getRange('B25:G25').format.rowHeight=34;
}
wb.recalculate();
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#NUM!|#SPILL!',options:{useRegex:true,maxResults:20},summary:'Errores de fórmulas'})).ndjson);
await (await SpreadsheetFile.exportXlsx(wb)).save(file);
for(const name of ['Perfil','Rubrica',...Object.keys(mapping)]){
 const img=await wb.render({sheetName:name,range:name==='Perfil'?'A1:C29':name==='Rubrica'?'A1:C23':'A1:G25',scale:1,format:'png'});
 await fs.writeFile(`${support}/actualizada_${name}.png`,new Uint8Array(await img.arrayBuffer()));
}
console.log('Guardado:',file);
