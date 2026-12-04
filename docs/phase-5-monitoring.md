# Fase 5: supervisión y analítica

## Alcance y decisiones

- La supervisión usa los intentos de evaluación existentes. El profesor asignado al grupo puede ver identificador, nombre institucional, estado, progreso, tiempo restante calculado por servidor y última señal; **no** se envían respuestas ni calificaciones sin publicar.
- La API expone un flujo SSE autenticado en `/monitoring/activities/{activity_id}/stream`. Revalida el acceso al grupo en cada actualización de 3 segundos y cierra el flujo a los 5 minutos para renovar el JWT. El frontend consulta el endpoint REST cada 15 segundos como respaldo. Se eligió SSE porque el control de autorización por intento y grupo ya reside en FastAPI; una suscripción directa a Supabase Realtime requeriría políticas de canal y filtrado adicional antes de exponer datos de menores. No se publican las tablas nuevas a Realtime.
- Los eventos `started`, `submitted`, `expired` y `released` provienen de la auditoría existente del servidor. Los eventos de conectividad, pestaña, foco y pantalla completa son señales del navegador, pueden perderse o manipularse y nunca alteran el estado, la nota ni la matrícula. Los metadatos aceptados son un código de error limitado y la fecha declarada por el cliente. `observed_at` siempre lo fija el servidor.
- El registro del navegador permite 60 eventos por intento y minuto y usa `client_event_id` para reintentos idempotentes. La cola del navegador tiene capacidad de 20 señales en memoria; se pierde al cerrar la pestaña. Las revisiones humanas son append-only y generan auditoría.
- Analítica y costos se calculan al consultar, desde datos de evaluación, asistencia, documentos y llamadas ya persistidas. Los resultados de evaluación solo contribuyen a los promedios después de la publicación. Los costos son estimados y permanecen sin cifra hasta configurar tarifas por millón de tokens en variables de entorno. El worker cuenta llamadas de embeddings y generación de nuevos documentos; los trabajos anteriores a esta instrumentación carecen de ese desglose y los tokens de embeddings sin respuesta de uso del proveedor no entran en el costo. Las comparaciones entre períodos no se muestran porque el modelo actual no identifica grupos académicamente comparables de manera fiable.
- La cobertura es **documental**: relaciona objetivos de una versión publicada y autorizada con planes aprobados o actividades publicadas del mismo grupo. No prueba aprendizaje. La IA recibe solo objetivos publicados y cifras agregadas, produce propuestas no vinculantes y requiere revisión humana. Nunca altera notas, expedientes o matrículas.

## Endpoints

Base: `/api/v1/institutions/{institution_id}`; todos requieren JWT Supabase válido.

| Método | Ruta | Acceso |
| --- | --- | --- |
| GET | `/monitoring/activities/{activity_id}` | Profesor asignado al grupo |
| GET | `/monitoring/activities/{activity_id}/stream` | Profesor asignado; autorización repetida por actualización |
| POST | `/monitoring/attempts/{attempt_id}/events` | Estudiante dueño del intento activo |
| GET | `/monitoring/attempts/{attempt_id}/events` | Profesor asignado o estudiante dueño; filtros `kind`, `since`, `until`, `limit` |
| GET/POST | `/monitoring/attempts/{attempt_id}/reviews` | Profesor asignado |
| GET | `/analytics/groups/{group_id}` | Profesor asignado o administración autorizada |
| GET | `/coverage/groups/{group_id}/versions` | Profesor o administración con currículo autorizado |
| GET | `/coverage/groups/{group_id}?version_id=…` | Profesor o administración con currículo autorizado |
| POST | `/coverage/groups/{group_id}/links` | Profesor con escritura sobre el grupo |
| POST/GET | `/recommendations/groups/{group_id}` | Profesor asignado; creación requiere escritura |
| GET | `/recommendations/{job_id}` | Profesor asignado al grupo del trabajo |
| POST | `/recommendations/{job_id}/review` | Profesor con escritura sobre el grupo |
| GET | `/operations/usage?since=…&until=…` | Administración institucional autorizada; período máximo de 90 días |

El worker existente procesa también la cola `educational_recommendation_jobs`. Para probar generación real hacen falta el proveedor AI configurado y cuota disponible. Los fallos del proveedor se codifican sin almacenar secretos en `error_code`.

La interfaz se abre desde el aula en `/institutions/{institution_id}/classrooms/{group_id}/insights` y contiene Supervisión, Analítica, Cobertura, Sugerencias y Operación. Las etiquetas están disponibles en `es-CR` y `en`; conserva los temas Light, Dark y System existentes.

## Migración y despliegue

La revisión Alembic `6b8f4a2c9d10` añade cuatro tablas, claves foráneas compuestas para grupos/intentos/recursos, índices, RLS y revocación de acceso directo `anon`/`authenticated`. La API usa su conexión de servidor y vuelve a validar membresías y recursos. **No se debe aplicar a eduMentor compartida sin autorización explícita para esta revisión.** La app debe desplegarse junto con el worker y la migración para que los endpoints nuevos funcionen.

En `eduMentor` se aplicó la revisión `6b8f4a2c9d10` el 18 de noviembre de 2026 con autorización del propietario. La lectura posterior confirmó la revisión, RLS activo en las cuatro tablas y ausencia de privilegio `SELECT` directo para `anon` y `authenticated`.
Una consulta autenticada de solo lectura con la cuenta docente demo obtuvo `200` en la analítica de su grupo. Una solicitud sintética al proveedor de IA configurado devolvió JSON válido y datos de uso; no se enviaron datos de estudiantes.

Desde `apps/api`, ejecutar `uv run alembic upgrade head` solo sobre la base autorizada y `uv run pytest tests/test_insights.py -q`. Desde la raíz, `pnpm --filter web typecheck`, `pnpm --filter web lint`, `pnpm --filter web test` y `pnpm --filter web build`. La prueba de integración Python crea un esquema sintético dentro de una transacción y lo revierte; nunca usa datos académicos reales.

Variables opcionales: `AI_INPUT_COST_PER_MILLION_USD`, `AI_OUTPUT_COST_PER_MILLION_USD`, `MONITORING_EVENT_RETENTION_DAYS`. No se almacenan tarifas ni claves en el repositorio. El esquema no concede acceso directo a clientes Supabase a las tablas nuevas.

## Privacidad, retención y pantalla compartida

La retención de eventos y revisiones debe fijarse mediante una política institucional de conservación aprobada, con finalidad, base aplicable, acceso, eliminación y tratamiento de solicitudes de titulares. **No hay borrado automático ni plazo presumido por defecto.** Tras aprobar una política se puede fijar `MONITORING_EVENT_RETENTION_DAYS`: el worker elimina por lotes solo señales del navegador que no tengan revisión humana. Las revisiones y las señales asociadas se conservan hasta definir una política separada. Hasta esa decisión se debe limitar el acceso y evitar capturar contenido de respuestas o pantalla. La Ley 8968 y demás requisitos aplicables requieren revisión jurídica de la institución; este documento no certifica cumplimiento.

La pantalla compartida permanece **deshabilitada**. Un piloto requeriría: finalidad y necesidad documentadas, autorización explícita informada y revocable, alternativa equivalente para estudiantes que no puedan compartir, evaluación de proporcionalidad frente a señales menos intrusivas, roles de acceso, límites de ancho de banda/concurrencia, accesibilidad y política de retención. El diseño técnico posible es una sesión WebRTC de duración limitada iniciada por el estudiante con indicador visible y botón de detener; no se implementa captura, transmisión ni grabación en esta fase sin revisión legal y de producto.
