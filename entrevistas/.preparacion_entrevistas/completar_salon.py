import json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
from preparar_entrevistas import TRANSLATIONS
inv=json.loads((ROOT/'.preparacion_entrevistas/batch_1.json').read_text(encoding='utf-8'))
# Cada fila corresponde a R1..R8. p = alcance parcial; n = sin respaldo.
spec={
1:[('r',[19]),('r',[19]),('p',[27],'El sistema deberá generar informes en tiempo real para el contador.','No se especifica envío por correo electrónico.'),('r',[39,41]),('r',[33]),('r',[19,27]),('p',[25],'El sistema deberá registrar recibos, gastos y salarios.','No se menciona GST.'),('n',[])],
2:[('r',[3,5]),('r',[5,19]),('r',[11]),('r',[3,19]),('r',[3,29]),('r',[5,21]),('r',[3,11,13]),('r',[11])],
3:[('r',[5]),('r',[9]),('r',[19]),('r',[5,31,35]),('r',[5,25,27]),('p',[15],'El sistema deberá mostrar las horas de mayor demanda para apoyar la asignación de personal.','No se concreta la gestión de turnos integrada en la agenda.'),('r',[21]),('r',[9])],
4:[('r',[9,11]),('r',[9,13]),('p',[9,13],'El sistema deberá enviar mensualmente registros al asesor fiscal mediante FAST ACCOUNTS.','No se precisa el canal de envío al contador; el correo citado es para alertas de suministros.'),('p',[17],'El sistema deberá proporcionar informes para optimizar el rendimiento del negocio.','No se detallan los datos de reservas a recopilar.'),('r',[11,13]),('r',[9,11,13]),('r',[11]),('r',[9,11])],
5:[('r',[9,21]),('r',[17]),('r',[25]),('r',[36,37]),('r',[29,32,33]),('r',[13,17]),('r',[9]),('n',[])],
6:[('r',[21]),('p',[21],'El sistema deberá registrar reservas realizadas por clientes en la web y por empleados para llamadas.','No se especifica una agenda digital para seguimiento de demanda.'),('r',[13]),('n',[]),('r',[13,17]),('p',[11],'El sistema deberá asignar personal según la demanda para evitar exceso o falta de cobertura.','No se concreta su integración en una agenda digital.'),('p',[11],'El sistema deberá gestionar digitalmente los registros de caja para facilitar el trabajo del contador.','No se enumeran todos los conceptos contables del catálogo.'),('n',[])],
7:[('r',[15,35]),('r',[9,25]),('n',[]),('r',[23,35]),('r',[35]),('r',[25]),('r',[35]),('r',[19,21])],
8:[('r',[7,17]),('p',[7],'El sistema deberá registrar las citas de los clientes.','No se concreta la agenda ni el seguimiento de demanda.'),('n',[]),('p',[7],'El sistema deberá generar informes para mejorar la gestión del negocio.','No se especifica la recopilación de datos de reservas.'),('r',[7]),('p',[17],'El sistema deberá mejorar la programación y asignación del personal.','No se concreta su integración en la agenda digital.'),('p',[7],'El sistema deberá mantener los registros del negocio.','No se enumeran los conceptos contables.'),('n',[])],
9:[('r',[17]),('r',[11,19,21]),('p',[15],'El sistema deberá preparar un informe para el contador sin darle acceso al sistema.','No se especifica envío por correo electrónico.'),('r',[11]),('p',[3,9],'El sistema deberá mostrar los suministros disponibles y cuáles se están agotando.','No se solicita explícitamente una notificación automática.'),('r',[19,21]),('p',[3],'El sistema deberá registrar recibos, gastos y otros datos contables.','No se precisan salarios ni GST.'),('n',[])],
10:[('p',[9],'El sistema deberá digitalizar la asignación de citas.','No se establece reserva directa por los clientes.'),('r',[15]),('p',[13],'El sistema deberá facilitar la comunicación digital con el asesor fiscal.','No se precisa envío de registros por correo electrónico.'),('r',[15,17,23]),('n',[]),('r',[9,13,15]),('p',[9,13],'El sistema deberá digitalizar la contabilidad.','No se detallan todos los conceptos contables del catálogo.'),('n',[])],
11:[('r',[5,7]),('r',[5,13]),('n',[]),('r',[11]),('r',[9]),('r',[13]),('p',[11],'El sistema deberá registrar gastos, incluidos salarios y costes de proveedores, y generar resúmenes de ventas.','No se explicitan recibos ni GST.'),('r',[7])],
12:[('r',[3,5]),('r',[3,7]),('p',[7],'El sistema deberá preparar registros para que el contador elabore las declaraciones tributarias.','El correo mensual se solicita para informes al participante, no explícitamente para enviar registros al contador.'),('r',[5,7]),('r',[3,5]),('r',[3,5,7]),('p',[3,7],'El sistema deberá registrar recibos, gastos y salarios y preparar información para las declaraciones tributarias.','No se especifica el registro o cálculo de GST.'),('n',[])],
13:[('r',[3,5]),('r',[5]),('n',[]),('r',[3,7]),('r',[15]),('p',[5,7],'El sistema deberá mostrar qué empleados están disponibles y cuánto trabaja cada uno.','No se detalla la creación de turnos integrada en la agenda.'),('p',[7],'El sistema deberá registrar ingresos, gastos y beneficio del negocio.','No se precisan salarios, recibos ni GST.'),('n',[])],
14:[('r',[7,9]),('r',[19]),('r',[17]),('r',[5,19,33]),('r',[5]),('r',[7,11,19]),('r',[5]),('n',[])],
15:[('r',[21]),('r',[11,21]),('n',[]),('r',[11,21]),('r',[11]),('r',[23,25,27]),('r',[11,13]),('n',[])],
}
extras={
1:[([19],'Permitir consultar disponibilidad, elegir peluquero y gestionar listas de espera.')],
2:[([7,8,9],'Recoger género, longitud del cabello, servicio, fecha, hora y notas de la reserva.'),([21],'Permitir reservar manicura y tratamientos faciales únicamente con personal a tiempo parcial disponible.')],
3:[],
4:[([9],'Enviar recordatorios de citas por correo electrónico y SMS.'),([11],'Permitir cancelar y reprogramar citas en línea y avisar a la lista de espera cuando se libere una cita.'),([11,13],'Limitar las reservas al personal disponible, registrado manualmente por la persona propietaria, y evitar sobreocupación.')],
5:[([21],'Permitir reservar servicios especiales únicamente cuando haya personal cualificado disponible.'),([13,39],'Como función opcional, enviar recordatorios de citas por correo electrónico.'),([13,39],'Como función opcional, admitir pagos con tarjeta, móvil y efectivo.')],
6:[([17],'Permitir realizar pedidos de reposición desde el software bajo control manual, sin pedidos automáticos.'),([21],'Permitir al personal registrar las citas recibidas por teléfono.'),([25],'Permitir consultar la actividad del salón desde casa.')],
7:[([9,11],'Predecir o seguir la demanda de clientes sin reserva y con cita, teniendo en cuenta la actividad universitaria.')],
8:[],
9:[([19],'Notificar los cambios de horario a los empleados y permitirles solicitar vacaciones sujetas a aprobación de la persona propietaria.'),([21],'Proponer horarios de personal que la persona propietaria pueda ajustar.'),([27],'Restringir la consulta de datos para que los empleados no vean información de otros empleados ni de clientes.')],
10:[([23],'Presentar mediante diagramas y gráficos la información sobre horarios y demanda.')],
11:[([7],'Enviar confirmaciones por correo electrónico o SMS y recordatorios un día antes de la cita.'),([7],'Permitir a los clientes cancelar y reprogramar citas en línea y consultar disponibilidad por estilista.'),([13],'Dar al personal acceso de consulta a horarios y citas y reservar la modificación del horario general a la persona propietaria.')],
12:[([7],'Permitir reservar hasta un mes por adelantado y distintos servicios en un día, sin repetir el mismo servicio ese día.'),([7],'Permitir intercambiar turnos, obtener aprobación de clientes afectados u ofrecer citas alternativas y notificar los cambios a la persona propietaria.'),([7],'Enviar informes mensuales por correo electrónico y exportarlos en Excel y PDF.'),([9],'Restringir el acceso a registros financieros e información del personal a la persona propietaria y al contador.')],
13:[([5],'Gestionar cancelaciones y la selección del empleado solicitado por el cliente.'),([9,11],'Recoger valoraciones anónimas de clientes con opciones positiva, intermedia o negativa.'),([15,17],'Registrar productos mediante escaneo y recomendar proveedores según el precio, sin ordenar automáticamente.'),([21],'Permitir comunicación por chat entre trabajadores.')],
14:[([9],'Permitir cancelar citas hasta 24 horas antes y enviar confirmaciones por correo de reservas y cancelaciones.'),([11,13],'Permitir seleccionar estilista entre los asignados manualmente para la semana.')],
15:[([15,17],'Mantener preferencias, historial de servicios y comentarios de clientes mediante funciones CRM.'),([17],'Incluir un programa de fidelización o recompensas y seguimiento del efecto de acciones de marketing sobre las reservas.'),([21],'Permitir al cliente iniciar sesión y consultar su historial de reservas.'),([21],'Ajustar la duración de las citas según servicios y complementos elegidos, mostrando disponibilidad en tiempo real y evitando reservas duplicadas.'),([21],'Enviar confirmaciones y recordatorios por correo electrónico o SMS y notificar cancelaciones y reprogramaciones a clientes y personal.'),([21],'Permitir anticipos o depósitos al reservar mediante pasarelas de pago y la opción de pago presencial.'),([23,25],'Gestionar perfiles y especialidades del personal, ausencias, descansos, intercambios de turnos y asignación automática según disponibilidad y competencias.'),([23],'Permitir que los clientes valoren al personal después de sus citas.')],
}
extras[3].append(([14,15],'Enviar confirmaciones por correo electrónico y permitir reprogramar citas en línea.'))
extras[6].append(([18,19],'Dar al personal acceso individual para consultar horarios y horas trabajadas y solicitar ausencias.'))
extras[7].append(([26,27],'Recomendar o ajustar horarios según la demanda prevista y notificar los turnos al personal; concretar el grado de automatización.'))
extras[7].append(([28,29],'Incluir comentarios de clientes y seguimiento del rendimiento del personal, excluyendo programas de fidelización.'))
extras[8].append(([22,23],'Permitir seleccionar servicios, empleado y horario, registrar datos del cliente o iniciar sesión y recibir una confirmación de reserva.'))
extras[13].append(([22,23],'Incluir chat grupal, intercambio de archivos y estados de disponibilidad para los trabajadores.'))
spec[15][6]=('p',[11,13],'El sistema deberá automatizar el registro de recibos, gastos, salarios e impuestos.','Se mencionan impuestos en general, sin precisar GST.')
cases=[]
for i,e in enumerate(inv,1):
    data=json.loads((ROOT/e['source_json']).read_text(encoding='utf-8'))
    ms={m['position']:m for m in data['messages']}
    def evidence(positions):
        return [{'position':p,'quote':ms[p]['message_text'].strip()} for p in positions]
    cat=[]
    for n,item in enumerate(spec[i],1):
        flag,positions,*rest=item
        status={'r':'respaldado','p':'parcial','n':'no_identificado'}[flag]
        cat.append({'id':f'R{n}','status':status,'requirement_es':('' if flag=='n' else rest[0] if rest else TRANSLATIONS['salon'][n-1]),'evidence':evidence(positions),'note':rest[1] if len(rest)>1 else ''})
    notes=[]
    if i==10:notes.append('Conversación en alemán; se conservan los caracteres del archivo original. La redacción española es una interpretación para revisión.')
    if i==9:notes.append('La reserva directa por clientes se plantea inicialmente como ampliación futura y después se concreta; conviene confirmar la fase de implementación.')
    if i==5:notes.append('Los recordatorios y pagos integrados se describen como funciones opcionales; evaluar por separado del alcance obligatorio.')
    cases.append({'case_id':e['case_id'],'notes':notes,'catalog':cat,'additional':[{'requirement_es':t,'evidence':evidence(p),'note':''} for p,t in extras[i]]})
(ROOT/'.preparacion_entrevistas/review_1.json').write_text(json.dumps({'cases':cases},ensure_ascii=False,indent=2),encoding='utf-8')
print('Referencias de 15 entrevistas Salon preparadas.')
