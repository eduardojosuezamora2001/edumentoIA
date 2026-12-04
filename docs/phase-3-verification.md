# Fase 3: migración y pendientes completados

Fecha de verificación: 16 de noviembre de 2026, Costa Rica.

## Cambios funcionales

- Migración del aula aplicada en eduMentor con autorización expresa.
- Generador de preguntas integrado con fuentes RAG publicadas y permisos del docente/grupo.
- Trabajos persistentes para evitar generación pesada dentro de una solicitud HTTP.
- Cinco tipos: selección única, múltiple, pareo, respuesta corta y desarrollo; entre una y cinco propuestas por trabajo.
- Citas exactas verificadas, procedencia guardada desde el servidor y revisión humana explícita. El proveedor no aprueba preguntas ni decide la asignatura, identidad o permisos.
- El banco admite guardar/editarlas como borradores y aprobarlas después de revisión. Las evaluaciones siguen rechazando preguntas sin aprobación.
- Cola con solicitudes idempotentes, tres intentos, espera exponencial y lease con token de propiedad. Un docente no puede consultar trabajos de otro docente aunque comparta grupo.
- Bucket privado de adjuntos del aula creado y comprobado con una carga/URL firmada reales.
- Paginación de veinte elementos para actividades y banco de preguntas.
- Temporizador inicial basado en la hora del servidor para habilitar inmediatamente las respuestas de un intento vigente.

## Migraciones aplicadas

| Revisión | Padre | Cambio |
|---|---|---|
| `080235effdd6` | `97815df9815c` | Siete tablas del aula, RLS, permiso docente y rol estudiante |
| `c34e2901ab67` | `080235effdd6` | Cola privada `question_generation_jobs`, índices, idempotencia y RLS |

Revisión actual confirmada: **`c34e2901ab67`**. Los SQL están en `docs/classroom-migration.sql` y `docs/question-generation-migration.sql`. Las migraciones se validaron primero en un esquema sintético y no se modificaron después de aplicarlas. `alembic check` informó **No new upgrade operations detected**. Se confirmó que `anon` y `authenticated` carecen de acceso directo a la cola.

La verificación final confirmó ocho tablas de Fase 3 con RLS, cero instituciones sintéticas y cero esquemas de concurrencia restantes. El escaneo de archivos no ignorados no encontró coincidencias con las credenciales privadas configuradas; los `.env` siguen ignorados.

No se aplicó ninguna migración de Fase 4.

## Archivos principales

Backend:

- `apps/api/app/classroom/generation.py`, `generation_worker.py`: autorización, cola y generación con evidencia.
- `apps/api/app/classroom/{models,schemas,repository,router,service}.py`: persistencia, contratos y conservación de fuentes al guardar/versionar preguntas.
- `apps/api/app/documents_rag/worker.py`: atención de ambas colas mediante el worker existente.
- `apps/api/alembic/versions/c34e2901ab67_question_generation_jobs.py`.
- `apps/api/tests/test_generation.py`, `test_classroom_concurrency.py`, `test_documents_rag.py`, `test_classroom.py`.
- `apps/api/scripts/verify_question_generation.py`: prueba optativa con proveedores reales y rollback de todas las filas sintéticas.

Frontend:

- `apps/web/src/features/classroom/QuestionGenerator.tsx` y su prueba: selección de fuentes, progreso, citas y revisión.
- `QuestionEditor.tsx`, `ClassroomPage.tsx`, `AttemptPage.tsx`, `api.ts`: edición revisable, paginación y temporizador.
- `apps/web/src/i18n/locales/{es-CR,en}/classroom.json`.
- `apps/web/playwright.config.ts`, `apps/web/e2e/classroom.spec.ts`, `apps/web/vitest.config.ts`.
- `.gitignore`: artefactos de navegador ignorados.

Se actualizaron `apps/api/CLASSROOM.md`, `CURRICULUM.md`, `apps/worker/README.md` y las referencias de verificación. No se modificó `planeamiento.md` ni se instalaron dependencias de aplicación adicionales. Se descargó únicamente la versión Chromium headless requerida por el Playwright instalado.

## Endpoints nuevos

Prefijo: `/api/v1/institutions/{institution_id}/classrooms/{group_id}`.

- `POST /question-generations`: devuelve 202 con identificador y estado del trabajo. El cuerpo exige `request_id`, `version_ids`, `topic`, `kind`; admite `count`, `difficulty`, `language`.
- `GET /question-generations/{job_id}`: estado y propuestas del propietario autorizado. Se revalidan las fuentes.

El guardado usa el endpoint de preguntas existente con `generation_job_id` y `generation_index`. Las fuentes se copian del trabajo servidor y no se aceptan como texto arbitrario del cliente.

## Comandos y resultados

Desde `apps/api`:

| Comando | Resultado |
|---|---|
| `uv run alembic upgrade 080235effdd6` | Aplicado tras comprobar proyecto, revisión previa y SQL |
| `uv run alembic upgrade c34e2901ab67` | Aplicado después de probar upgrade/downgrade aislados |
| `uv run alembic check` | Sin diferencias entre esquema y modelos |
| `uv run ruff check .` | Correcto |
| `uv run ruff format --check .` | 67 archivos con formato correcto |
| `uv run pyright` | Cero errores |
| `uv run pytest -q --disable-warnings -p no:cacheprovider` | **31 pruebas aprobadas** en 270,37 segundos, una advertencia |
| `uv run pytest tests/test_generation.py -q` | Seis pruebas de tipos, citas y rechazo de respuestas inválidas aprobadas |
| `uv run pytest tests/test_documents_rag.py -q --disable-warnings -p no:cacheprovider` | Revalidación final: seis pruebas aprobadas, incluyendo contratos HTTP 202/200/422 del generador |
| `uv run pytest tests/test_classroom_concurrency.py -q -p no:cacheprovider` | Aprobada: ocho conexiones reales PostgreSQL |
| `uv run python scripts/verify_question_generation.py --run-live` | Los cinco tipos pasaron con DeepSeek y OpenRouter reales; citas y borradores guardados |

Desde la raíz:

| Comando | Resultado |
|---|---|
| `pnpm --filter web test` | 14 pruebas aprobadas |
| `pnpm --filter web lint` | Correcto |
| `pnpm --filter web build` | Correcto; advertencia existente de bundle mayor de 500 kB |
| `pnpm --filter web test:e2e` | Cuatro escenarios de Chromium de escritorio/móvil aprobados |

Los ejecutables locales del entorno uv/pnpm se utilizaron directamente cuando fue necesario. Los avisos de color de Playwright y de caché pytest en Windows no se presentaron como errores funcionales.

## Alcance de las verificaciones

**Concurrencia:** ocho conexiones independientes sobre tablas clonadas en un esquema sintético. Cuatro jobs fueron reclamados una sola vez; ocho inicios simultáneos recuperaron un único intento; un autosave con revisión cero pasó y siete recibieron 409. Este test aísla bloqueos y revisiones; las claves foráneas y migraciones completas se verifican en la integración transaccional separada. No es una prueba de capacidad bajo carga sostenida.

**Servicios reales:** DeepSeek/OpenRouter generaron los cinco tipos desde una fuente sintética autorizada, con citas verificadas y estado draft. Las filas de prueba se revirtieron y no se reclamaron trabajos reales ajenos. Storage recuperó por URL firmada un PDF sintético y se eliminó solo ese objeto temporal.

**Navegador:** sesiones Auth y respuestas HTTP sintéticas para comprobar las rutas privadas sin crear cuentas o enviar mensajes a usuarios. Se verificaron teclado, visibilidad por rol, borrador inicial, ausencia de soluciones docentes en la vista estudiantil, temas, diseño sin desbordamiento horizontal y contraste del aviso de revisión. Se inspeccionaron capturas reales en móvil y escritorio. Las imágenes quedan en `apps/web/test-results/` y no se versionan. Esto no sustituye una prueba de identidad real Supabase en el navegador ni certifica WCAG completo.

## Ejecución local

Reiniciar los procesos anteriores y ejecutar `pnpm dev` desde la raíz. El worker debe reiniciarse para cargar la atención de trabajos de preguntas. La ruta del aula es `/institutions/:institutionId/classrooms/:groupId`, pestaña Generador IA. Se necesita asignación docente activa, permisos curriculares y al menos una fuente publicada o adoptada.

## Límites antes de producción

Faltan pruebas de carga sostenida, recuperación ante caída de infraestructura, auditoría WCAG con tecnologías de asistencia, escaneo de malware, retención/conciliación de objetos y validación extensa con currículos reales. Se mantiene la finalización de intentos vencidos al acceder, sin un barrido automático de intentos abandonados. OCR y la evaluación ampliada de calidad documental siguen perteneciendo a la validación de Fase 2.

La configuración previa de Supabase Auth con protección de contraseñas filtradas deshabilitada se conserva documentada en el informe de Fase 2; no se cambió una política global de autenticación como efecto secundario de este módulo.

Skills utilizadas: Supabase, Supabase Postgres best practices, shadcn, Impeccable y React best practices. Se conservó la interfaz existente; el detector de Impeccable no encontró incidencias mecánicas en los componentes modificados.
