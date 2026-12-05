# Traslado entre instituciones

**Estado:** flujo disponible en código para un piloto con expedientes ficticios. Para activarlo, aplica la migración Alembic `3af102c4b569` en la base de pruebas y configura `TRANSFER_PILOT_INSTITUTIONS` con una lista JSON de los UUID de los centros de origen y destino. El valor por defecto es una lista vacía. La habilitación para datos reales requiere validar el procedimiento de autorización y tratamiento de datos.

El personal autorizado puede registrar la ubicación de su centro desde **Estudiantes → Traslados**. El catálogo abre el punto registrado en OpenStreetMap. Las solicitudes caducan después de 30 días. Se puede cancelar una solicitud vencida desde el centro de origen. Los avisos de decisión y las constancias se consultan en el portal del encargado legal.

El cupo se verifica en los grupos obligatorios de la sección al aceptar y al confirmar. La primera decisión no reserva un asiento. Si cambia el cupo, el destino puede modificar la sección. El encargado legal confirma la decisión que vio y debe revisar de nuevo una constancia actualizada. Cuando hay una evaluación en curso, el sistema mantiene la matrícula de origen hasta que el intento deje de estar activo.

## Actuaciones

1. **Solicitud familiar en el centro de origen.** La madre, el padre o la persona encargada legal se presenta ante el centro de origen. Una persona directora o administradora autorizada busca al estudiante en **Estudiantes → Traslados**, valida el expediente y registra la solicitud y su evidencia. En el siguiente paso selecciona el centro de destino y consulta su ficha y ubicación, cuando el centro tenga una ubicación registrada. Al enviar la solicitud, la matrícula de origen sigue activa.
2. **Decisión del centro de destino.** Su personal autorizado revisa la solicitud y los datos habilitados para este caso. Si hay cupo, registra el nivel, el período y la sección de destino y emite una boleta o constancia de aceptación vinculada a la solicitud. Si rechaza el traslado, registra la decisión. Ambas decisiones generan una notificación dentro del sistema para la cuenta de la persona encargada legal. La constancia se distingue de las boletas disciplinarias.
3. **Confirmación final.** Desde su propia cuenta, la persona encargada legal verificada consulta la decisión, la información del centro y la constancia. Si acepta, el servidor comprueba de nuevo el vínculo, la vigencia de la solicitud, la sección, el cupo y la matrícula de origen. En una sola transacción finaliza las pertenencias y matrículas activas del centro de origen y registra la matrícula de destino. Si la sección o el cupo ya no están disponibles, la operación se detiene y el centro de destino debe resolverlo antes de una nueva confirmación.

Estados propuestos: `requested` → `awaiting_guardian_confirmation` → `completed`. Estados de salida: `rejected`, `cancelled`. La aceptación del colegio de destino por sí sola mantiene intacta la matrícula de origen. La confirmación repetida no crea matrículas duplicadas. Registrar quién realizó cada actuación, en qué centro, cuándo y con qué evidencia.

## Datos y alcance

- **Centro de destino:** la revisión de una solicitud dirigida a ese centro incluye el expediente del estudiante, con notas y notas de conducta, boletas disciplinarias, ausencias e identificación y teléfono de la persona encargada legal. Este acceso se limita al personal autorizado para tramitar esa solicitud. El expediente incluye los registros propios del estudiante y los datos de contacto previstos para el trámite. El dato de contacto debe proceder de una fuente verificada.
- **Persona encargada legal:** consulta el estado del trámite, la ficha del centro, la decisión y la constancia según su vínculo verificado y vigente. Su portal también presenta aulas, actividades, exámenes, calificaciones, asistencia y boletas de los hijos bajo los permisos aplicables.
- **Estudiante:** consulta su historial académico por año, período e institución, con sus notas, asistencia y boletas. Cada registro conserva su procedencia. La identidad se vincula mediante el identificador interno estable y los vínculos verificados del sistema.
- **Otros centros y cuentas:** el catálogo de instituciones permite buscar un destino para la solicitud. El acceso a un expediente depende del ámbito de la cuenta, del vínculo con el estudiante o de una solicitud concreta y de su estado.

## Validación

| Caso | Resultado esperado |
| --- | --- |
| La dirección o administración de origen envía la solicitud | Solo puede seleccionar expedientes de su centro y la matrícula se mantiene activa. |
| Otro centro intenta abrir el expediente de una solicitud ajena | El servidor deniega el acceso. |
| El destino acepta sin sección válida o sin cupo | La decisión de aceptación queda bloqueada. |
| El destino acepta con sección y cupo | Emite la constancia, notifica al encargado y espera su confirmación. |
| El destino rechaza | El encargado recibe la decisión y la matrícula de origen continúa. |
| Un encargado con vínculo revocado o ajeno intenta confirmar | El servidor deniega la operación. |
| El encargado confirmado acepta dos veces o en paralelo | Se registra un único traslado efectivo, con el historial de origen preservado. |
| La matrícula de destino falla durante la confirmación | La transacción se revierte y la matrícula de origen sigue activa. |

Antes de habilitar expedientes reales, definir quién verifica la evidencia de la solicitud familiar, cuál es el momento autorizado para dar acceso al destino y cuándo vence ese acceso tras un rechazo, una cancelación o el cierre del trámite. Definir también la conservación y rectificación de la constancia y del historial de auditoría.
