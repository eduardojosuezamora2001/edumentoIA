# Rendimiento del aula y sus consultas

## Cambios

| Flujo | Cambio |
| --- | --- |
| Editor y previsualización | Los archivos nuevos se muestran mediante su dirección local. Los archivos guardados se cargan solo para la pregunta visible. El editor y el modal comparten los enlaces privados durante 40 segundos en memoria. La clave incluye usuario, institución, aula, pregunta y adjuntos. La caché se limpia al cambiar de cuenta o cerrar sesión. |
| Firma de adjuntos | FastAPI reutiliza un cliente HTTP por proceso. Con dos o más adjuntos se verifican los permisos de aula y autor y la pertenencia de todos los adjuntos a la pregunta; se comprueba la privacidad del bucket y se hace una única llamada de firma a Storage. Los enlaces siguen teniendo 60 segundos de vigencia. |
| Calificación de la previsualización | Se comprueba una sola pregunta. Si el examen tiene una instantánea publicada, se usa esa versión. En borradores se consulta únicamente la fila referenciada dentro de la institución. |
| Banco y resultados | El editor solicita por ID las preguntas ya seleccionadas. Al abrir el banco, pide la página y el filtro al servidor, con una pausa breve al escribir. Los intentos del examen se cargan al desplegar Resultados y la API devuelve solo las columnas necesarias. |
| Adjuntos de actividades | Descargar un adjunto consulta su ID directamente. La revisión docente obtiene las referencias de los envíos en una consulta, con comprobación del dueño de cada archivo. |
| Calificaciones y supervisión | Ambas vistas comparten una lista breve de actividades. Las notas individuales se consultan al abrir una actividad evaluable y se filtran por ese elemento. |
| Navegación | El contexto de la sesión incluye la capacidad de gestión académica por institución. La barra lateral y el selector la usan para evitar solicitudes de capacidades por cada centro. Los endpoints de operación vuelven a verificar los permisos. |
| Carga inicial de la web | Administración, catálogos, creación de aulas, asistencia, calificaciones y portales de expedientes se descargan al abrir su ruta. |

La política `Cache-Control: no-store` sigue aplicándose a la API. La comprobación de privacidad del bucket se mantiene por operación de firma o subida. Los intentos reales usan su mecanismo original de autorización y conteo de reproducciones.

## Comprobaciones

- En el examen demo de 60 preguntas, un plan de lectura ejecutado en Supabase devolvió 60 filas para el conjunto de preguntas. El plan de lectura puntual devolvió una fila usando `question_versions_id_institution_id_key`. Son consultas diagnósticas, no una medición del tiempo total de la interfaz.
- Para dos adjuntos, la prueba con Storage simulado verifica dos llamadas externas en total, una para comprobar el bucket y una para firmar los dos archivos. Una solicitud con un identificador ajeno no llega a Storage.
- La respuesta de la API incluye `Server-Timing: app`. En la pestaña Red, comparar la apertura inicial del aula, la navegación entre preguntas y la reapertura de una pregunta, con una sesión autorizada. Registrar cantidad de solicitudes, tamaño de respuesta y tiempo de FastAPI por separado del tiempo de descarga del adjunto.

## Siguiente diagnóstico

Los informes por período calculan resultados por grupo y los historiales por estudiante calculan resultados por matrícula. Se deben medir con centros grandes antes de agrupar esos cálculos, porque aplican reglas de autorización y conservación histórica. La conversión de originales a variantes WebP se evalúa cuando las mediciones de descarga muestren que el tamaño de las imágenes es el cuello de botella. La revisión no justifica índices nuevos para la lectura puntual comprobada.
