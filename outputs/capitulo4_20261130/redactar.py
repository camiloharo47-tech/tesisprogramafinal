from pathlib import Path
import json, statistics as st
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
import subprocess
P=Path(__file__).parent
d=json.loads((P/'analisis.json').read_text(encoding='utf8'))
M=['Completitud','Coherencia','Claridad','Verificabilidad']
def num(x):return f'{x:.4f}'.replace('.',',')
def table(caption,label,headers,rows,spec=None):
    spec=spec or 'l'+'r'*(len(headers)-1)
    return '\n'+r'\begin{table}[htbp]'+'\n'+r'\centering\small'+'\n'+r'\caption{'+caption+'}\n'+r'\label{'+label+'}\n'+r'\begin{tabular}{'+spec+'}\n'+r'\toprule'+'\n'+' & '.join(headers)+r' \\'+'\n'+r'\midrule'+'\n'+'\n'.join(' & '.join(str(v) for v in row)+r' \\' for row in rows)+'\n'+r'\bottomrule'+'\n'+r'\end{tabular}'+'\n'+r'\par\smallskip{\footnotesize Fuente: Elaboración propia a partir de los registros de evaluación.\par}'+'\n'+r'\end{table}'+'\n'
s=d['estadisticas']['25_historico']
c=canvas.Canvas(str(P/'medias_25_grafico.pdf'),pagesize=(600,280));c.setFont('Helvetica',10)
for i in range(6):
    y=45+i*36;c.setStrokeColor(HexColor('#E6E6E6'));c.line(50,y,580,y);c.setFillColor(HexColor('#233B50'));c.drawRightString(40,y-3,f'{i/5:.1f}')
for i,m in enumerate(M):
    x=80+130*i
    for j,(key,col) in enumerate([('referencia','#336B87'),('sistema','#233B50')]):
        v=s[m][key]['media'];c.setFillColor(HexColor(col));c.rect(x+j*35,45,30,180*v,stroke=0,fill=1);c.drawCentredString(x+j*35+15,50+180*v,f'{v:.3f}')
    c.setFillColor(HexColor('#233B50'));c.drawCentredString(x+32,25,m)
c.drawString(50,260,'Puntuación media (0–1)')
for x,label,col in [(270,'Referencia derivada','#336B87'),(440,'Sistema','#233B50')]:
    c.setFillColor(HexColor(col));c.rect(x,250,10,10,fill=1,stroke=0);c.drawString(x+16,251,label)
c.save()
subprocess.run([r'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt/dependencies/native/poppler/Library/bin/pdftoppm.exe','-singlefile','-r','180','-png',str(P/'medias_25_grafico.pdf'),str(P/'medias_25')],check=True)
t=r'''% Borrador basado en 25 ejecuciones existentes. No modifica notas ni el evaluador.
% Paquetes requeridos en el preámbulo: booktabs, graphicx, longtable, array, amsmath, url.
% Copiar medias_25.png junto a este archivo y ajustar la ruta de la figura al integrarlo.
% Confirmar antes de la entrega: selección de casos de esquí y procedimiento de audio/traducción.
\chapter{Resultados y análisis}
\label{cap:resultados}

\section{Diseño de la evaluación}

La evaluación examinó los requisitos funcionales producidos por el prototipo a partir de entrevistas de elicitación. Se realizó una comparación pareada entre un documento de referencia derivado de cada entrevista y el documento generado por el sistema, considerando cuatro dimensiones: completitud, coherencia, claridad y verificabilidad. Cada documento se valoró frente al texto de la misma entrevista. Las diferencias entre sus puntuaciones se calcularon después de la valoración individual.

El conjunto analizado comprende 25 entrevistas, 50 documentos de requisitos y 200 puntuaciones. La evaluación automatizada se ejecutó mediante un módulo independiente del prototipo, implementado con DeepEval y modelos locales a través de Ollama. Cada puntuación se acompañó de una justificación y de información sobre las condiciones de ejecución. Este componente ofrece una valoración automatizada del contenido y constituye un insumo para la revisión posterior por expertos.

Durante la preparación del evaluador se introdujeron cambios de rúbrica, modelo y organización de las instrucciones. Por ello, el conjunto completo se presenta como un resumen histórico descriptivo y se complementa con resultados agrupados por configuración. No se considera que las 25 entrevistas formen una serie experimental homogénea. Las puntuaciones se conservaron tal como quedaron registradas, incluidas aquellas que contienen advertencias del evaluador.

\section{Selección y preparación de los casos}
\subsection{Composición del conjunto evaluado}

Los casos proceden del conjunto de entrevistas disponible en la carpeta de trabajo, cuyo registro de procedencia remite al depósito de Zenodo 15016930.\footnote{Depósito identificado en el registro de fuentes del proyecto: \url{https://zenodo.org/records/15016930}.} La colección local contiene 33 conversaciones distribuidas entre los escenarios de salón y esquí. Para esta etapa se utilizaron las 25 conversaciones que cuentan con una ejecución completa de evaluación. La selección no se presenta como una muestra aleatoria ni como representativa de todos los dominios de software.

Las conversaciones de un mismo escenario comparten un contexto de negocio, pero constituyen entradas distintas. En consecuencia, la unidad de análisis es el documento de requisitos asociado a una entrevista, no un negocio independiente ni cada fila individual de una ficha. La Tabla~\ref{tab:casos-cap4} presenta los casos incluidos.
'''
t+=table('Composición del conjunto evaluado','tab:casos-cap4',['Escenario','Casos incluidos','Cantidad'],[['Salón','SALON-01 a SALON-15',15],['Esquí','ESQUI-01 a ESQUI-08; ESQUI-12 y ESQUI-15',10],['Total','',25]],'lp{0.58\linewidth}r')
t+=r'''
La selección incluye todos los casos de salón disponibles y diez de los dieciocho casos de esquí. Los ocho casos restantes de esquí no forman parte de este análisis. La pertenencia a estos dos escenarios limita la diversidad del conjunto y debe considerarse al interpretar los resultados.

\subsection{Documentos de entrada y referencia}

Cada caso reúne tres archivos: la entrevista fuente, los requisitos de referencia y los requisitos generados por el prototipo. El evaluador conserva una copia del texto efectivamente utilizado de cada archivo, lo que permite distinguir el contenido evaluado de modificaciones posteriores.
'''
t+=table('Archivos que componen un caso de evaluación','tab:archivos-cap4',['Archivo de ejemplo','Contenido'],[[r'\texttt{SALON-01.txt}','Texto de la entrevista utilizado como entrada del evaluador.'],[r'\texttt{M.SALON-01.txt}','Referencia derivada y organizada para esa entrevista.'],[r'\texttt{A.SALON-01.txt}','Requisitos producidos por el prototipo para la comparación.']],'lp{0.58\linewidth}')
t+=r'''
La denominación \texttt{manual} y el prefijo \texttt{M.} se conservan en los archivos por compatibilidad con el evaluador. Sin embargo, las referencias por entrevista fueron preparadas con asistencia de inteligencia artificial a partir de los diálogos y del catálogo de requisitos del conjunto de origen. No constituyen anotaciones originales por entrevista publicadas por los autores ni documentos cuya validación humana se haya acreditado. Por esta razón, en el análisis se utiliza la expresión \textit{referencia derivada}.

Las referencias distinguen funcionalidades respaldadas, parcialmente respaldadas, no identificadas y adicionales. Los elementos no identificados se mantienen como información de trazabilidad y no deben interpretarse como requisitos exigidos a una entrevista que no los menciona. La referencia también se somete a evaluación, sin asignarle de antemano una puntuación máxima.

El análisis automatizado compara los textos conservados por el evaluador. Estos archivos permiten auditar la entrada y los documentos, pero no reconstruir por sí solos todas las decisiones de traducción, preparación del audio o edición previa. La correspondencia con esos pasos debe documentarse con el registro de preparación de cada caso. No se calculó en esta etapa una tasa de error de transcripción de Whisper.

\section{Procedimiento de evaluación automatizada}
\subsection{Configuración del módulo}

Se utilizó DeepEval, versión \texttt{4.3.6}, mediante la métrica configurable \texttt{GEval}. El caso de evaluación contiene la entrevista como \texttt{INPUT} y el documento de requisitos como \texttt{ACTUAL\_OUTPUT}. La referencia no se emplea como una respuesta perfecta contra la cual se mida literalmente el documento del sistema. Ambos documentos se valoran individualmente frente a la entrevista común.

La rúbrica establece instrucciones y anclajes para cada dimensión. En la modalidad directa, un adaptador local obtiene del modelo una nota de cero a diez y hallazgos estructurados; la puntuación se registra en la escala de cero a uno utilizada en el informe. Este procedimiento corresponde a la implementación local de evaluación y no se presenta como una reproducción exacta de todos los mecanismos de ponderación del método G-Eval original.

Los 25 casos tienen una repetición por documento y dimensión. Se dispone, por tanto, de ocho puntuaciones por caso. Una sola repetición permite describir los resultados observados, pero no estimar la estabilidad del juez entre ejecuciones. Tampoco se definió un umbral para clasificar automáticamente el prototipo como aprobado o reprobado.

\subsection{Versiones y condiciones de ejecución}

La auditoría de los registros identificó siete grupos con distinto identificador de protocolo. SALON-01 y SALON-02 utilizaron RF-1.4, con una valoración inicial mediante \texttt{qwen3:8b} y una revisión mediante \texttt{gemma3:12b}. Desde SALON-03 se utilizó RF-1.5 con valoración directa de \texttt{gemma3:12b}. La modalidad directa posterior reorganizó las instrucciones para favorecer la reutilización del contexto de entrada.

En RF-1.5 se registraron temperatura cero, semilla 42 para la repetición utilizada y un máximo de 1536 tokens de salida por llamada. El tamaño de contexto varió entre ejecuciones. La Tabla~\ref{tab:protocolos-cap4} resume las condiciones. Los códigos G1 a G7 son etiquetas del consolidado y no nuevos tratamientos asignados experimentalmente.
'''
t+=table('Grupos según las condiciones registradas','tab:protocolos-cap4',['Grupo','Rúbrica','Modalidad','Contexto','Casos'],[[g['grupo'],g['rubrica'],{'Revisión en dos etapas':'Inicial y revisión','directa-1':'Directa 1','directa-2-prefijo-compartido':'Directa 2'}[g['directa']],g['ctx'],len(g['casos'])]for g in d['grupos']],'llllr')
t+=r'''
G1 contiene SALON-01 y SALON-02; G2, SALON-03; y G3, SALON-04 y SALON-05. G4 incluye SALON-06 a SALON-11, SALON-13 y SALON-14. G5 reúne SALON-12 y nueve entrevistas de esquí: ESQUI-01 a ESQUI-05, ESQUI-07, ESQUI-08, ESQUI-12 y ESQUI-15. G6 corresponde a SALON-15 y G7 a ESQUI-06.

SALON-01 está registrado como piloto. Su inclusión en el resumen histórico permite conservar la totalidad del trabajo realizado, pero no convierte esa ejecución en una evaluación independiente de las decisiones de desarrollo. Los grupos comparten una configuración dentro de cada grupo; las diferencias entre grupos no permiten atribuir efectos al contexto o al modelo, porque también cambia el contenido de las entrevistas.

\subsection{Trazabilidad y comprobación de los registros}

Se consolidaron 25 archivos de resultados JSON, sin duplicar casos ni elegir puntuaciones por su magnitud. Cada archivo conserva el modelo, la versión de DeepEval, la rúbrica, la configuración, el identificador del protocolo, las puntuaciones y las justificaciones. Se verificaron las huellas SHA-256 de las 75 copias de texto evaluado y todas coincidieron con sus registros. Esta comprobación acredita la correspondencia de los archivos, no la corrección semántica del juicio.

Las 200 puntuaciones son numéricas y se encuentran en el intervalo de cero a uno. No se sustituyeron fallos por ceros ni se eliminaron notas por contener advertencias. El libro consolidado conserva el detalle por documento y dimensión, las diferencias pareadas y los datos necesarios para localizar cada ejecución.

\section{Métricas y tratamiento de los datos}

Las dimensiones se aplican al contenido funcional expresado en la entrevista. La falta de información en la fuente debe distinguirse de una omisión introducida durante la extracción. Del mismo modo, una ficha incompleta no demuestra por sí sola una contradicción.
'''
t+=table('Dimensiones de la evaluación de requisitos funcionales','tab:metricas-cap4',['Dimensión','Criterio'],[['Completitud','Cobertura de funciones, actores y condiciones confirmadas en la entrevista, considerando equivalencia de significado.'],['Coherencia','Compatibilidad lógica de las afirmaciones entre sí y con la entrevista; conservación de negaciones, reglas y alcance.'],['Claridad','Comprensión de la acción, objeto y referencias del requisito, sin interpretaciones incompatibles.'],['Verificabilidad','Posibilidad de derivar comprobaciones y resultados observables de las funciones y condiciones documentadas.']],'lp{0.64\linewidth}')
t+=r'''
Para cada dimensión se calcularon media, mediana, desviación estándar muestral, mínimo y máximo. Las estadísticas se obtuvieron por separado para la referencia y el sistema. La diferencia pareada se definió como:
\begin{equation}
\Delta_{i,m}=s_{i,m}-r_{i,m},
\end{equation}
donde $s_{i,m}$ es la puntuación del sistema y $r_{i,m}$ la de referencia para la entrevista $i$ y la métrica $m$. Un valor positivo favorece al sistema en la valoración del juez; un valor negativo favorece a la referencia. También se contabilizaron los casos con puntuación superior, igual o inferior.

El promedio de una dimensión otorga el mismo peso a cada entrevista. No pondera por el número de requisitos ni por la longitud del documento. La desviación estándar describe diferencias entre casos y no variabilidad entre repeticiones. No se realizaron pruebas de significancia estadística ni se interpretaron las conversaciones de un mismo escenario como proyectos independientes.

Una puntuación de 0,6 expresa una valoración conforme a la rúbrica; no equivale a un 60\% de requisitos correctos. Por tanto, tampoco puede transformarse su complemento en una tasa de error del programa. Para estimar precisión, recuperación o proporción de requisitos incorrectos se necesitaría una correspondencia validada entre requisitos esperados y generados, además de criterios de clasificación explícitos.

\section{Resultados de la evaluación automatizada}
\subsection{Resumen histórico de las 25 entrevistas}

La Tabla~\ref{tab:medias-cap4} presenta el resumen de las 25 entrevistas. Los valores reúnen las siete configuraciones descritas y deben interpretarse como un balance histórico, acompañado de los resultados por grupo. La comparación pareada utiliza siempre los dos documentos del mismo caso.
'''
t+=table('Medias históricas por dimensión, 25 entrevistas','tab:medias-cap4',['Métrica','Referencia','Sistema','Diferencia'],[[m,num(s[m]['referencia']['media']),num(s[m]['sistema']['media']),num(s[m]['delta'])]for m in M])
t+=r'''
El sistema obtuvo medias inferiores a la referencia en las cuatro dimensiones. La diferencia más amplia se observó en claridad y la menor en completitud. Estas cifras describen la valoración del modelo; no acreditan por sí solas la cantidad de errores funcionales ni establecen una relación causal con un componente concreto del prototipo.

\begin{figure}[htbp]
\centering
\includegraphics[width=0.95\linewidth]{medias_25.png}
\caption{Puntuaciones medias históricas de los 25 casos. Se incluyen configuraciones diferentes del evaluador.}
\label{fig:medias-cap4}
\par\smallskip{\footnotesize Fuente: Elaboración propia a partir de las puntuaciones registradas.\par}
\end{figure}
'''
for m in M:
    z=s[m];t+='\n\\subsection{Resultados de '+m.lower()+'}\n\n'
    t+=f"En {m.lower()}, la media del sistema fue {num(z['sistema']['media'])} y la de referencia {num(z['referencia']['media'])}, con una diferencia de {num(z['delta'])} puntos. El sistema obtuvo una puntuación inferior en {z['inferior']} casos e igual en {z['igual']}; no presentó puntuaciones superiores.\n"
    t+=table('Estadísticas descriptivas de '+m.lower()+', resumen histórico','tab:desc-'+m.lower(),['Estadístico','Referencia','Sistema'],[[label,num(z['referencia'][key]),num(z['sistema'][key])]for label,key in [('Media','media'),('Mediana','mediana'),('Desviación estándar muestral','de'),('Mínimo','min'),('Máximo','max')]])
    t+={'Completitud':'Las puntuaciones sugieren una cobertura funcional menos favorable en los documentos del sistema. La mayor dispersión indica diferencias entre las entrevistas evaluadas. Para identificar omisiones concretas debe contrastarse cada observación del juez con una petición confirmada y con el documento completo; la ausencia de un campo no basta cuando la entrevista tampoco aporta ese dato.', 'Coherencia':'El resultado orienta la revisión hacia afirmaciones incompatibles y cambios de alcance. No corresponde atribuir automáticamente la diferencia a contradicciones demostradas: algunas justificaciones del evaluador también mencionan campos pendientes, por lo que es necesario verificar si aplican correctamente la dimensión.', 'Claridad':'Esta dimensión presenta la menor media del sistema y la mayor diferencia histórica entre ambos orígenes. Conviene priorizar en la revisión humana los enunciados vagos, las referencias poco explícitas y las agrupaciones de acciones. Una redacción diferente de la referencia no constituye por sí sola un defecto; debe comprobarse que dificulta comprender la funcionalidad.', 'Verificabilidad':'Las notas reflejan limitaciones para derivar comprobaciones a partir de los documentos. La revisión debe separar las funciones que admiten una prueba básica de los aspectos cuyo resultado sigue sin definirse. No se deben exigir límites o reglas que la persona entrevistada nunca proporcionó.'}[m]+'\n'
t+=r'''
\subsection{Resultados por configuración}

Para evitar que el resumen histórico oculte los cambios del evaluador, se presentan las medias por grupo en la Tabla~\ref{tab:grupos-cap4}. Cada celda expresa referencia/sistema. Los grupos de un solo caso no permiten estimar dispersión muestral; su contenido se mantiene como resultado individual.
'''
t+=table('Medias por grupo: referencia/sistema','tab:grupos-cap4',['Grupo','N','Completitud','Coherencia','Claridad','Verificabilidad'],[[g['grupo'],len(g['casos'])]+[num(d['estadisticas'][g['grupo']][m]['referencia']['media'])+'/'+num(d['estadisticas'][g['grupo']][m]['sistema']['media'])for m in M]for g in d['grupos']],'lrllll')
t+=r'''
G4 y G5 reúnen los mayores números de casos con un mismo identificador de protocolo: ocho y diez, respectivamente. En ambos grupos la media del sistema permanece por debajo de la referencia en las cuatro dimensiones. La dirección observada en el resumen histórico se mantiene, por tanto, en estos dos conjuntos, aunque la magnitud de la diferencia varía.

No se interpreta la diferencia entre G4 y G5 como una mejora provocada por ampliar el contexto. G4 contiene entrevistas de salón y G5 está compuesto mayoritariamente por entrevistas de esquí. El contenido, la extensión y las condiciones de ejecución varían conjuntamente. La agrupación permite describir los datos disponibles, pero no aislar el efecto de cada factor.

\subsection{Advertencias y tiempos de evaluación}

Se registraron advertencias en 19 de las 200 valoraciones. Doce corresponden a un aviso general que recuerda los límites de la revisión automatizada. Las siete restantes presentan incidencias: cuatro conservan la puntuación inicial porque falló la etapa de revisión de RF-1.4, dos señalan una omisión o limitación sin referencia a la entrevista y una identifica una contradicción sin dos afirmaciones localizables. Las siete notas se mantuvieron con su advertencia.

Estas incidencias describen problemas de soporte o de procesamiento de la valoración. No son siete errores confirmados de los requisitos generados ni una tasa de fallo del prototipo. Asimismo, la ausencia de alertas automáticas no garantiza que una justificación interprete correctamente el contenido.

La suma de los tiempos registrados para las ocho valoraciones de cada caso osciló entre 18,59 y 118,30 minutos, con una media de 39,75 y una mediana de 25,16 minutos. Esta duración corresponde al evaluador y no al tiempo de generación de requisitos del prototipo. Tampoco incluye una medición del trabajo manual necesario para preparar los documentos. La heterogeneidad de protocolos impide atribuir toda la variación a la extensión de las entrevistas o a una optimización concreta.

\section{Discusión y limitaciones}

Los resultados automatizados sitúan a los documentos del sistema por debajo de las referencias derivadas en las cuatro dimensiones analizadas. La claridad constituye la prioridad de revisión en el resumen histórico. Sin embargo, la evaluación también identifica empates y diferencias entre casos, por lo que la media no describe por igual todas las entrevistas.

La interpretación requiere considerar cuatro límites. Primero, las referencias se prepararon con asistencia de IA y no se dispone de una validación humana independiente que permita tratarlas como un patrón definitivo. Segundo, el juez es un modelo de lenguaje y puede aplicar incorrectamente la rúbrica aun cuando produzca una puntuación válida. Tercero, las ejecuciones incluyen cambios de protocolo y contexto. Cuarto, las 25 conversaciones pertenecen a dos escenarios, por lo que su número no equivale a una muestra de 25 proyectos de dominios diferentes.

La escala observada se concentra en valores de 0,3 a 0,7. Esta concentración y la única repetición por documento limitan el análisis de sensibilidad y estabilidad del juez. No se puede deducir de estos datos el grado de acuerdo con expertos ni la variabilidad que produciría repetir la evaluación bajo iguales condiciones.

El componente automatizado permite localizar casos y argumentos para una revisión dirigida, conservar una base trazable y describir diferencias entre documentos. Para establecer qué errores pertenecen al sistema y cuáles a la valoración se requiere contrastar los hallazgos con los pasajes de la entrevista. Esa comprobación será especialmente relevante para las omisiones alegadas, los cambios de negación y la confusión entre campos pendientes y contradicciones.

\section{Articulación con el juicio de expertos}

El juicio de expertos previsto en la investigación constituye una etapa complementaria. Al cierre de este análisis no se incorporan puntuaciones humanas ni se presentan acuerdos entre expertos y DeepEval. El instrumento deberá adaptarse a requisitos funcionales y conservar las cuatro dimensiones utilizadas: completitud, coherencia, claridad y verificabilidad.

Se propone entregar a cada experto la entrevista fuente y los dos documentos del caso, identificados de forma neutral, junto con una matriz de puntuación, evidencia y justificación. Las notas de DeepEval no deberían formar parte del material inicial de revisión, para reducir su influencia sobre el juicio. El perfil de los participantes deberá acreditar experiencia pertinente en ingeniería de requisitos, análisis o pruebas de software.

La selección de los casos y el número de expertos deben fijarse antes de recibir sus respuestas. La matriz permitirá registrar qué contenido respalda cada valoración y distinguir defectos del documento de insuficiencias de la entrevista. Una vez recibidos los instrumentos, se podrá añadir una sección de resultados humanos y comparar las valoraciones sobre los mismos casos, sin extrapolar la revisión de un subconjunto a las 25 entrevistas.
'''
(P/'capitulo04_deepeval.tex').write_text(t,encoding='utf8')
wrapper=r'''\documentclass[12pt,a4paper]{report}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage[spanish]{babel}
\addto\captionsspanish{\renewcommand{\tablename}{Tabla}}
\usepackage[margin=2.5cm]{geometry}
\usepackage{booktabs,graphicx,longtable,array,amsmath,url}
\usepackage{setspace}
\setstretch{1.2}
\begin{document}
\setcounter{chapter}{3}
\input{capitulo04_deepeval.tex}
\end{document}
'''
(P/'vista_capitulo04.tex').write_text(wrapper,encoding='utf8')
(P/'LEEME_entrega.txt').write_text('CAPÍTULO IV — 30/11/2026\n\nEl archivo capitulo04_deepeval.tex contiene el borrador integrable. La vista PDF es una compilación independiente; la paginación cambiará en la tesis. Copiar también medias_25.png y ajustar su ruta.\n\nAlcance: 25 casos, 200 notas sin modificaciones. El Excel incluye todas las notas y grupos separados por hash del protocolo. SALON-01 es piloto; SALON-01/02 usan RF-1.4. Las referencias M. son derivadas con asistencia de IA, no referencias humanas validadas.\n\nAntes del cierre: confirmar cómo se escogieron los 10 casos de esquí; documentar traducción, creación de audio y si hubo correcciones manuales antes de evaluar. No se ha supuesto un procedimiento no registrado. Incorporar la referencia bibliográfica del depósito a la bibliografía de la tesis.\n\nSiguiente etapa: definir casos para expertos y número/perfil de participantes; preparar guía, consentimiento propio y matriz con las cuatro dimensiones. No se han creado ni inventado resultados humanos.\n\nEl capítulo de referencia sirvió para ordenar diseño, casos, evaluación, métricas y resultados. No se copiaron sus cifras ni sus criterios sobre Scrum.\n',encoding='utf8')
print('Borrador LaTeX y figura generados')
