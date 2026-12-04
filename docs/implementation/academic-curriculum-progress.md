# Progreso académico y curricular

Esta actualización corresponde a la Fase 5. Las migraciones se ejecutaron exclusivamente en PostgreSQL local. [Planeamiento v4.4](../planeamiento.md#32-modelo-académico-multimodal-gestión-de-secciones-y-alcance-curricular-multinivel)

## A · Auditoría

- El monolito ya tiene gobierno por ámbito, permisos académicos, programas, niveles, materias, períodos, grupos, asignaciones docentes y matrículas directas. `Program.modality` es texto libre y `ProgramSubject.level_id` es obligatorio. No hay ciclos ni secciones administrativas.
- Asistencia y notas referencian matrículas por ID; aula y supervisión usan grupo, participante y asignación vigente. `students.service` materializa el acceso al aula cuando se matricula o se retira al estudiante.
- El pipeline ya registra versiones, fragmentos con página/sección, embeddings, trabajos con reintentos y adopciones documentales. El asistente autoriza documentos, pero no distingue alcance de cada fragmento. El plan docente tiene revisión y dueño por grupo; falta una aplicación independiente que reutilice una revisión base.
- La publicación institucional desde el editor requiere la decisión explícita MAC-D04. El catálogo reutiliza la publicación documental y la aprobación docente conserva su alcance.

| Etapa / dependencia | Requisitos | Criterios de aceptación pendientes al iniciar | Estado |
|---|---|---|---|
| A | MAC-29 | Auditoría, inventario, dependencias, registro | Auditoría inicial realizada |
| B / A | MAC-01–05, 09, 24 | MAC-AT-01–04, 08–09, 30. Modalidad por programa, ciclos, secciones y grupos compartidos, cursos sin grado obligatorio, compatibilidad de datos | Configuración y matrícula verificadas en PostgreSQL. Validación de migración completada en entorno local |
| C / B | MAC-06–08, 22–23 | MAC-AT-05–07, 10–14, 27, 29. Asignaciones, procedencia, matrícula, traslado y accesos | Traslados de sección y de grupo directo, sincronización de vínculos y conservación de IDs verificados. Véase la matriz para los casos pendientes |
| D / B | MAC-10–13, 20 | MAC-AT-15–19, 25–26. Alcance, revisión, reutilización del archivo y adopción contextual | Ediciones, alcances y asignaciones en API y panel. Inventario de fragmentos existentes ejecutado por el worker |
| E / C, D | MAC-14–18 | MAC-AT-20–25. Referencias accesibles, aplicaciones y cobertura por grupo | Referencias por grupo y planes con progreso independiente en API y panel. Publicación desde el editor bloqueada por MAC-D04 |
| F / D, E | MAC-19, 23 | MAC-AT-17–19, 22, 26–27, 29. RAG contextual y general, aislamiento y citas | Filtro de fragmentos anterior al ranking, verificado en PostgreSQL. Cobertura de aislamiento integral pendiente |
| G / B–F | MAC-21–28, 30 | MAC-AT-01–30. UI, integración, analítica, seeds y regresión antes de declarar cumplimiento | Contratos regenerados, pruebas de regresión y conteo de población con vigencia. Quedan tareas en la matriz |

Los criterios completos están en §15.1 del documento maestro. El estado de cada etapa se actualizará con resultados reales.

## B · Configuración académica

- La revisión `c732bd940ea1` introduce modos, ciclos, secciones y sus vínculos con grupos. Los programas anteriores quedan sin modalidad hasta que se configuren. Los identificadores de grupos y matrículas conservan su significado y el historial incluye los cursos que carecen de grado.
- La lectura del catálogo compartido antes del cambio confirmó la revisión `aa3f178b902e`, 2 programas, 2 niveles, 10 materias por programa, 10 grupos y 150 matrículas.
- Ruff, la compilación SQL de Alembic y el chequeo TypeScript inicial del frontend pasaron. Pytest de los contratos de academia y estudiantes reportó 18 pruebas aprobadas. Se habilitó posteriormente un PostgreSQL desechable con pgvector para la integración.

## C–F · Matrícula, currículo y docencia

- `d844bc6b70a2` introduce pertenencias con vigencia y enlaces a las matrículas efectivas. La transferencia entre secciones conserva las matrículas compartidas, registra sucesión y motivo, y bloquea la operación ordinaria si detecta intentos activos, calificaciones publicadas, grupos cerrados o falta de cupo.
- `e961a3f4c2b7` añade ediciones curriculares, alcance de fragmentos, asignación contextual y aplicaciones docentes. El alcance explícito se registra sobre fragmentos ya indexados; no se vuelven a generar sus vectores. Lo pendiente o ambiguo permanece fuera de la recuperación contextual.
- La resolución aplica primero la excepción de grupo, luego la oferta, luego nivel y materia, luego una de esas dimensiones, y finalmente el programa. Un empate de ediciones a la misma prioridad bloquea la resolución. El asistente general conserva su ruta y las consultas contextuales verifican grupo, asignación y documentos también tras la latencia del proveedor.
- En la ejecución offline desde la raíz, pytest reportó 61 aprobadas y 5 omitidas por requerir PostgreSQL autorizado. La primera ejecución detectó que una aserción anterior prohibía cualquier ruta con la palabra «transfer». Se actualizó para verificar que las únicas rutas de traslado del expediente son las internas de sección y exigen identidad.
- `f076cd2e4b9a` registra los traspasos directos entre grupos de una misma oferta. El motivo y la fecha se guardan en un registro que referencia matrícula de origen y de destino. Un reintento idéntico devuelve el resultado previo.
- `04e8fd29c6b1` amplía los trabajos de documentos. El inventario analiza los encabezados de fragmentos existentes, marca sugerencias para revisar y deja los casos ambiguos como desconocidos. Conserva el estado publicado y los embeddings. La clasificación efectiva requiere validación explícita en una edición.
- `15f6c2c0a9d7` da vigencia por intervalo a los orígenes de sección. Crear, cambiar o quitar un vínculo actualiza las matrículas efectivas dentro de la misma transacción. Cuando queda una causa directa o especial, la matrícula conserva el ID y el acceso.

## Contratos y decisiones

| Área | Contrato relativo a `/api/v1/institutions/{institution_id}` |
|---|---|
| Configuración | CRUD existente en `/academic/{resource}` con `cycles`, `sections` y `section-groups`. Programas exponen `organization_mode` y `allow_direct_enrollment`. Las materias de programa admiten nivel nulo para cursos e híbridos. |
| Matrícula | `/students/{record_id}/sections` y `/students/{record_id}/sections/transfer[/preview]`. Las excepciones se registran mediante selecciones explícitas de optativas y exclusiones en el contrato. `/enrollments/{id}/transfer[/preview]` cubre matrículas directas entre grupos de la misma oferta. |
| Catálogo | `/curriculum/catalog`, `/curriculum/catalog/{id}/editions`, `/curriculum/editions/{id}/publish`, `/curriculum/assignments` y `/curriculum/versions/{id}/scope-review`. Se conservan los flujos documentales de publicación y adopción oficial. |
| Docencia y RAG | `/curriculum/groups/{id}/references`, `/curriculum/plans/{id}/applications`, `/curriculum/groups/{id}/plan-applications` y `/curriculum/plan-applications/{id}`. El chat acepta `group_id` para el modo contextual. El generador de preguntas y las planificaciones exigen fuentes compatibles con el grupo en el servidor. |
| Analítica | `/periods/{id}/academic-report` amplía filtros y devuelve `unique_students` a la fecha `as_of`. Los grupos siguen reportando sus agregados existentes. El filtro docente usa asignaciones vigentes y la API rechaza combinarlo con una fecha histórica. |

- Un programa con modalidad configurada conserva esa modalidad. Un programa previo sin clasificar conserva su matrícula directa anterior hasta que administración lo configure. La duración, la forma de impartición y el tipo formal o independiente conservan sus campos.
- El traslado ordinario se confirma con efecto inmediato, conserva los registros previos y requiere resolución administrativa por separado ante intentos activos, notas publicadas o períodos cerrados.
- Preparar una edición y publicar el documento original son operaciones separadas. Una adaptación institucional adopta sus propios alcances sobre fuentes autorizadas. El planeamiento docente aprobado puede aplicarse a grupos compatibles y mantiene su revisión base y el avance de cada grupo.
- Las migraciones se corrigieron hacia adelante. Sus funciones de downgrade rechazan operaciones que borrarían historial.

## Auditoría por requisito

| ID | Evidencia y alcance comprobado | Estado |
|---|---|---|
| MAC-01 | Programas por secciones, cursos e híbridos en tres instituciones sintéticas. MAC-AT-03 y 04. | Verificado |
| MAC-02 | Ciclos, niveles, períodos, secciones y aulas en PostgreSQL. MAC-AT-01. Faltan horarios y plantillas completas. | Parcial |
| MAC-03 | Curso sin grado ni sección, con matrícula directa. MAC-AT-02. | Verificado para el caso de aceptación |
| MAC-04 | Grupo compartido y matrícula directa compatibles con el modelo. MAC-AT-09. | Verificado para el caso de aceptación |
| MAC-05 | Secciones administrativas independientes del grupo, vínculos múltiples y materialización. MAC-AT-08 queda sin prueba de varias asignaturas. | Parcial |
| MAC-06 | Permisos administrativos y denegación a docentes probados. MAC-AT-05 y 06. Faltan historial temporal de asignaciones docentes y horarios. | Parcial |
| MAC-07 | Origen directo, especial o por sección, alta y cierre transaccionales y conservación del origen. MAC-AT-10 y 14. Falta una prueba concurrente específica del traslado. | Parcial |
| MAC-08 | Traslado entre secciones y traslado directo entre grupos, vista previa, reintento e historial. MAC-AT-11–14. Falta evidencia específica de conservación de notas y de resolución de casos bloqueados. | Parcial |
| MAC-09 | Claves foráneas compuestas, restricciones de unicidad y validación de compatibilidad. MAC-AT-12 y 30. | Verificado para las relaciones nuevas |
| MAC-10 | Mismo documento vinculado a alcances de grado y ciclo. MAC-AT-15 y 16. Falta la prueba de una edición con varios ciclos. | Parcial |
| MAC-11 | Alcance explícito, evidencias textuales, propuesta para revisión y adaptación. MAC-AT-17 y 19. | Verificado para grado, ciclo e incertidumbre |
| MAC-12 | Revisión del PDF y clasificación explícita en el panel. MAC-AT-19. Falta la prueba de navegación completa del catálogo en Playwright. | Parcial |
| MAC-13 | Precedencia por grupo, oferta, nivel y materia; edición publicada y fecha. MAC-AT-21 y 25. Faltan pruebas de sustitución, empates y vencimientos. | Parcial |
| MAC-14 | Referencias desde el aula y PDF autorizado. MAC-AT-20 en Playwright con API interceptada e integración del resolver con PostgreSQL. | Verificado en local |
| MAC-15 | Implementado el flujo de documento institucional publicado y su asignación. MAC-AT-21 y 22. Publicar desde el editor requiere MAC-D04. | Parcial |
| MAC-16 | Plan docente generado, revisado y aplicado a dos grupos compatibles. MAC-AT-23. | Verificado |
| MAC-17 | Aula y referencias preservan la asignación docente como condición. MAC-AT-07 y 20. Faltan el resumen completo de contexto académico y los horarios. | Parcial |
| MAC-18 | Aplicaciones de una revisión y avance independiente por grupo. MAC-AT-23 y 24. Falta vincular cobertura por objetivo a cada ejecución y probar sustitución de versión. | Parcial |
| MAC-19 | Recuperación por grado y ciclo previa al ranking, exclusión de otro grado y de alcance desconocido, citas. MAC-AT-17–19 y 26. Falta enriquecer la consulta general con etiquetas por nivel y añadir el avance docente a la generación. | Parcial |
| MAC-20 | Trabajo persistente de inventario sobre fragmentos publicados con 0 solicitudes de embeddings. MAC-AT-19. | Verificado para inventario y reclasificación humana |
| MAC-21 | Panel de configuración, expedientes, traslados, optativas, exclusiones y catálogo. Falta matrícula masiva. | Parcial |
| MAC-22 | Historial de matrícula y asistencia conservado, población única por fecha y filtros curriculares. MAC-AT-13 y 28. Faltan métricas históricas por docente y agregados históricos de notas. | Parcial |
| MAC-23 | Regresión local de permisos, RLS, aislamiento curricular y restricciones de aula. MAC-AT-27 y 29. Falta verificación integral con Storage y suscripciones reales. | Parcial |
| MAC-24 | Alembic desde `aa3f178b902e` sobre PostgreSQL local con registros previos. Matrícula y vínculo de asistencia conservados. MAC-AT-30. | Verificado en local |
| MAC-25 | Stack y dependencias existentes, dos idiomas, OpenAPI, cliente TypeScript y pruebas de interfaz. Falta auditoría de accesibilidad integral del catálogo y expedientes. | Parcial |
| MAC-26 | Datos ficticios construidos por pruebas de integración. Falta un comando de seed idempotente con los tres escenarios y el PDF completos de §32.5. | Pendiente |
| MAC-27 | Ruff, Pyright, TypeScript, Vitest, Playwright y pytest con PostgreSQL local. Los casos pendientes de aceptación están identificados en esta matriz. | Parcial |
| MAC-28 | Etapas y migraciones incrementales dentro de las fases existentes. | Verificado |
| MAC-29 | Auditoría previa, dependencias y verificación de solo lectura del esquema existente. | Verificado |
| MAC-30 | Informe de cambios, decisiones, pruebas y límites en este registro. | Entregado |

## Verificaciones ejecutadas

| Comando o ensayo | Resultado |
|---|---|
| `python -m alembic upgrade aa3f178b902e`, datos sintéticos y `python -m alembic upgrade head` en PostgreSQL 16 con pgvector | Cadena completa hasta `15f6c2c0a9d7`. Se conservó la matrícula histórica, su relación con asistencia y el programa original sin modalidad inferida. |
| Consulta de RLS y privilegios de PostgreSQL | 12 de 12 tablas nuevas con RLS activo y lectura directa denegada a `anon` y `authenticated`. |
| `python -m pytest -q -p no:cacheprovider` con PostgreSQL local | 67 aprobadas, 0 omitidas. Una advertencia de obsolescencia de Starlette TestClient. |
| `python -m ruff check app tests alembic/versions` y `python -m pyright` | Ruff aprobó. Pyright reportó 0 errores y 0 advertencias. |
| `python apps/api/scripts/export_openapi.py packages/api-client/openapi.json` y `pnpm --filter @workspace/api-client generate` | Contrato exportado y declaraciones en `packages/api-client/src/schema.d.ts` regeneradas. `pnpm --filter @workspace/api-client typecheck` aprobó. |
| `pnpm --filter web exec tsc -b --pretty false` y `pnpm --filter web lint` | Ambos aprobaron. |
| `pnpm --filter web exec vitest run --maxWorkers=2` | 32 aprobadas en 17 archivos. Incluye la vista previa y confirmación de traslado con optativa y exclusión. |
| `pnpm --filter web exec playwright test e2e/classroom.spec.ts e2e/institution-directory.spec.ts --workers=2` | 6 aprobadas en escritorio y móvil, con API interceptada. El conjunto de examen sobre el entorno compartido quedó fuera de esa ejecución. |

Se pueden repetir las pruebas con un PostgreSQL de desarrollo configurado en la terminal, roles de Supabase y esquema `extensions` habilitado. Ejecutar Alembic y pytest desde `apps/api`. Los comandos de pnpm se ejecutan desde la raíz.

El directorio `apps/api` conserva carpetas temporales de algunas corridas. Windows restringió su eliminación. Los archivos de datos pertenecen a fixtures sintéticos.
