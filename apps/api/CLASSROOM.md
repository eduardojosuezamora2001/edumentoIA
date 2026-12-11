# Aula y evaluaciones — Fase 3

## Estado real

Implementación integrada con RAG: aulas basadas en grupos existentes, acceso de estudiantes por membresía activa, equipos administrados, materiales, tareas/proyectos, banco manual y generación asistida de cinco tipos de preguntas, constructor, previsualización, publicación, intentos, guardado progresivo, temporizador servidor, corrección y resultados. Se reutilizan Supabase Auth, membresías, asignaciones docentes y auditoría. No se crean matrículas ni notas oficiales de Fase 4.

La migración `080235effdd6` se aplicó en **eduMentor** con autorización del usuario, después de `97815df9815c`. Crea siete tablas con RLS y revoca el acceso directo de `anon` y `authenticated`: `classroom_participants`, `question_versions`, `classroom_activities`, `activity_revisions`, `activity_submissions`, `assessment_attempts`, `classroom_attachments`. Agrega `classroom:teach` al rol docente y el rol `student` sin permisos globales. La nueva revisión `c34e2901ab67`, también aplicada, agrega `question_generation_jobs` con RLS, propietario, grupo, idempotencia y lease. El esquema actual es `c34e2901ab67`. El SQL está en `docs/classroom-migration.sql` y `docs/question-generation-migration.sql`.

El Generador IA reutiliza la autorización, recuperación pgvector, proveedor desacoplado y cuotas de Fase 2. La solicitud HTTP solo encola el trabajo; `apps/worker` genera entre una y cinco preguntas con fragmentos autorizados, valida citas exactas y guarda propuestas en estado de borrador. Revisa nuevamente permisos antes de guardar y al consultar el resultado. Un docente solo puede acceder a sus propios trabajos de grupos asignados. Las respuestas del proveedor nunca deciden institución, asignatura, rol o aprobación. El usuario revisa y edita el borrador antes de guardarlo; aprobar una pregunta IA requiere confirmación explícita. Las citas que se conservan en el banco se obtienen del trabajo servidor, no de campos libres del cliente.

La cola permite tres intentos con espera exponencial, lease de cinco minutos y token de propiedad para evitar que un worker vencido sobreescriba a otro. La falta de evidencia produce un fallo explícito sin preguntas ficticias. Los trabajos se recuperan mediante su identificador en la URL del aula. Las reservas y tokens reportados se registran; no equivalen a una factura monetaria exacta. Cambios de permisos invalidan el acceso a resultados pendientes de revisión.

## Acceso y reglas

- Un docente necesita membresía activa, asignación vigente al grupo y `classroom:teach`. Ser director o administrador no concede acceso a soluciones o entregas de todos los grupos.
- Solo `academic:manage` puede vincular o revocar acceso estudiantil y definir un `team_key`. El estudiante debe tener una membresía activa en esa institución; la vinculación es acceso al aula, no una matrícula ni expediente.
- Se admite invitar `student` mediante el flujo institucional existente y aceptar con correo verificado. No se crean credenciales por defecto. El estudiante registra su perfil autenticado con `/profiles/me`.
- El banco conserva versiones anexadas. Las actividades publicadas guardan snapshots de las versiones y puntajes elegidos. El contenido publicado no tiene endpoint de edición. Las revisiones previas de borrador se conservan.
- El inicio de intentos bloquea la actividad y valida fechas, pertenencia y límite; una segunda solicitud recupera el intento activo. Guardar/enviar bloquea el intento y exige su `revision`: los autosaves antiguos devuelven `409`.
- La fecha límite es el mínimo entre la duración desde el inicio y el cierre de disponibilidad. Leer, guardar o continuar un intento vencido finaliza las respuestas guardadas sin admitir respuestas tardías. No existe un worker que marque automáticamente intentos abandonados: la finalización ocurre al volver a acceder.
- Selección única, múltiple y pareo usan coincidencia exacta; no hay puntaje parcial automático. Respuesta corta y desarrollo requieren revisión humana. Los puntajes nunca los envía un estudiante. La publicación de resultados exige corrección completa y autorización docente; hasta entonces el estudiante no recibe calificaciones ni respuestas esperadas.
- Los resultados son puntajes de intentos; no modifican un libro de notas oficiales. Las correcciones y su publicación quedan auditadas. Los resultados de intentos publicados quedan cerrados para edición.
- Las entregas grupales usan la composición del equipo asignado. Los estudiantes no pueden inventar participantes ni entregar por miembros ajenos a su equipo. La primera entrega bloquea duplicados por actividad y estudiante. La entrega presencial es registrada por un docente y no exige archivo.

## Contratos HTTP

Prefijo común: `/api/v1/institutions/{institution_id}`. Todos requieren bearer token real de Supabase Auth. Los cuerpos se describen con Pydantic en `/docs`.

| Método | Ruta | Operación |
|---|---|---|
| GET | `/classrooms` | Grupos accesibles para la persona autenticada |
| GET | `/classrooms/{group_id}/access` | Capacidades del aula e integraciones disponibles |
| PUT | `/classrooms/{group_id}/participants` | Acceso estudiantil y equipo, administrador académico |
| GET/POST | `/classrooms/{group_id}/activities` | Listar o crear actividades |
| GET/PUT | `/activities/{id}` | Consultar o editar borrador con revisión |
| POST | `/activities/{id}/publish` | Publicar e inmovilizar contenido |
| GET | `/activities/{id}/preview` | Previsualización docente sin iniciar intento |
| GET | `/activities/{id}/revisions` | Historial de borradores, docente |
| GET/POST | `/classrooms/{group_id}/questions` | Banco manual docente |
| GET | `/teacher-library/activities` | Listar actividades propias de grupos con asignación docente activa, con paginación |
| POST | `/activities/{activity_id}/reuse` | Crear borradores de una actividad propia para grupos compatibles, mediante `group_ids` |
| POST | `/classrooms/{group_id}/question-generations` | Encolar generación con fuentes seleccionadas; devuelve 202 |
| GET | `/classrooms/{group_id}/question-generations/{job_id}` | Estado y propuestas privadas del docente |
| POST | `/classrooms/{group_id}/questions/{id}/versions` | Nueva versión de pregunta propia |
| GET/POST | `/activities/{id}/attempts` | Historial o inicio/recuperación |
| GET | `/attempts/{id}` | Intento autorizado y hora del servidor |
| PUT | `/attempts/{id}/answers` | Autosave con revisión |
| POST | `/attempts/{id}/submit` | Entrega definitiva |
| PUT | `/attempts/{id}/grades` | Corrección por pregunta con revisión y motivo |
| POST | `/attempts/{id}/release` | Publicar resultado corregido |
| GET/POST | `/activities/{id}/submissions` | Consultar o registrar entregas |
| PUT | `/submissions/{id}/grade` | Calificar entrega y publicar feedback opcionalmente |
| GET/POST | `/activities/{id}/attachments` | Listar o subir bytes de archivo autorizado |
| GET | `/activities/{id}/attachments/{id}/url` | URL firmada por 60 segundos tras validar acceso |

Los listados de actividades y preguntas aceptan `limit` (1–100) y `offset`. La interfaz incluye paginación de veinte elementos. El calendario básico muestra la fecha límite en cada actividad. Los recursos son enlaces HTTPS. La API rechaza preguntas sin opciones/respuestas válidas, fechas inconsistentes, puntajes no positivos por pregunta y evaluaciones cuya suma no coincida con el total.

## Frontend

- `/institutions/:institutionId/classrooms`: aulas accesibles y control de acceso estudiantil para administradores.
- `/teacher-library` → **Mis actividades**: abrir actividades propias o reutilizarlas en varios grupos de la misma institución, asignatura y nivel con permiso docente de edición.
- `/institutions/:institutionId/classrooms/:groupId`: actividades, formularios, banco, constructor, previsualización, entregas y revisión.
- El Generador IA permite guardar el resultado revisado como borrador en **Mis actividades**. La creación acepta `generation_id` para que los reintentos recuperen la actividad ya creada.
- La reutilización conserva contenido, versiones de preguntas y acceso a materiales docentes. Cada aplicación se configura y publica por separado. Un reintento hacia un grupo que ya tiene esa actividad devuelve la aplicación existente.
- `/institutions/:institutionId/classrooms/:groupId/attempts/:attemptId`: resolución, autosave, reloj y corrección/resultados según permisos.

Se enlaza desde la institución y Mis grupos. Temas y tipografía se heredan del proyecto; textos `es-CR`/`en`, formularios etiquetados y navegación por teclado. El autosave espera un segundo tras editar, indica cambios pendientes y reintenta al recuperar conexión. Una revisión conflictiva requiere recargar y reintroducir los cambios pendientes; no se sobreescriben silenciosamente respuestas de otro dispositivo. No se guardan respuestas en almacenamiento persistente del navegador.

## Adjuntos y configuración

`DATABASE_URL`, `SUPABASE_URL` y `SUPABASE_PUBLISHABLE_KEY` siguen en `apps/api/.env`. Para archivos agregar `SUPABASE_STORAGE_SECRET_KEY` (clave de servidor, nunca `VITE_*`) y `CLASSROOM_STORAGE_BUCKET=classroom-private`. Un operador debe crear ese bucket como **privado**, con límite de 10 MiB y MIME PDF/PNG/JPEG. La aplicación comprueba que sea privado antes de subir o firmar URLs. No concede permisos de Storage al cliente ni reemplaza archivos existentes.

El bucket `classroom-private` ya se creó y verificó en eduMentor con esos límites. Se comprobó una carga PDF real y su recuperación por URL firmada; el archivo sintético fue eliminado. La generación usa las variables DeepSeek/OpenRouter documentadas en `CURRICULUM.md`. Reiniciar el worker después de actualizar el código para que atienda ambas colas; `pnpm dev` ejecuta web, API y worker.

El backend usa IDs aleatorios para rutas, valida tamaño durante lectura y firmas de archivo; esto no equivale a analizar malware ni a validar toda la estructura PDF/imagen. Antes de uso con archivos no confiables en producción se requiere escaneo y validación profunda. Un fallo de base de datos después de una subida puede dejar un objeto huérfano privado; falta un proceso de conciliación y retención. El tamaño y número de descargas de una URL firmada no limitan su reutilización durante sus 60 segundos de vigencia.

## Verificaciones

```powershell
# apps/api
uv run ruff check app alembic tests
uv run ruff format --check app alembic tests
uv run pyright
uv run pytest -q -p no:cacheprovider
uv run alembic upgrade 97815df9815c:080235effdd6 --sql
# raíz
pnpm --filter web test
pnpm --filter web lint
pnpm --filter web build
```

La integración académica de aula crea un esquema aleatorio en Supabase dentro de una transacción externa. Ejecuta la migración real y verifica RLS, publicación, permisos, recuperación, conflictos, expiración, revisión humana y contratos HTTP; todo se revierte al terminar. Requiere una conexión PostgreSQL autorizada con permiso para crear esquemas y `APP_ENV=local|test`. No usa SQLite ni crea usuarios Auth reales. La identidad de prueba se sustituye solo mediante dependencias de FastAPI.

La suite completa posterior a la implementación aprobó 31 pruebas. La prueba de concurrencia usa ocho conexiones independientes en un esquema sintético: cuatro jobs se reclaman sin duplicación, ocho solicitudes de inicio recuperan el mismo intento y solo un autosave con revisión cero se acepta; los otros siete reciben 409. Los esquemas y datos sintéticos se eliminan al finalizar. `alembic check` no detectó diferencias entre los modelos y el esquema aplicado.

Playwright verifica docente/estudiante, teclado, temas claro/oscuro y ausencia de desbordamiento horizontal en Chromium de escritorio/móvil. Usa sesiones y respuestas HTTP sintéticas, sin afirmar que es una prueba completa de Supabase Auth en el navegador. Se inspeccionaron capturas reales de ambos tamaños. El script optativo `uv run python scripts/verify_question_generation.py --run-live` verificó los cinco tipos con DeepSeek/OpenRouter reales, incluyendo citas y guardado de borradores; consume crédito del proveedor y revierte sus filas sintéticas.

Pendientes de validación antes de producción: pruebas de carga sostenida, reconexiones y fallos de infraestructura, auditoría WCAG integral con tecnologías de asistencia, pruebas con PDF curriculares reales, análisis de malware y política de retención/conciliación de objetos. La verificación de ocho conexiones no constituye un benchmark de capacidad. No se implementó Fase 4.
