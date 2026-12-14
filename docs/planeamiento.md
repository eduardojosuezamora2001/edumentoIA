# EduMentor AI — Planeamiento maestro del proyecto

**Versión:** 4.7

**Fecha:** 26 de noviembre de 2026

**Estado:** Proyecto en Fase 5 — Supervisión y analítica. El flujo de catálogo y asignación guiada se describe en §33. La base territorial, la autorización y la navegación del MEP (3A) están implementadas. La gestión desde la interfaz y la activación quedan sujetas a las aprobaciones de §34.

**Tipo:** SaaS educativo multiinstitución, Full Stack, con RAG e IA generativa  
**Mercado inicial:** Costa Rica: instituciones adscritas al MEP y entidades independientes o de otros entes rectores (por ejemplo INA), con flujos diferenciados de alta y gobierno institucional

> Este documento define el alcance objetivo del producto y un orden incremental de implementación. No significa que todas las funcionalidades deban estar disponibles en la primera versión. No contiene código.

---

**Versión del documento:** 4.7 — Jerarquía territorial y ámbitos de gobierno del MEP. Véase §34 para el registro de cambios y las etapas de aprobación.

## 1. Resumen ejecutivo

EduMentor AI será una plataforma educativa SaaS para escuelas, colegios académicos, colegios técnicos profesionales, academias y centros de formación. Integrará administración académica, aula virtual, evaluaciones, asistencia, calificaciones, expediente longitudinal y un asistente pedagógico basado en **RAG (Retrieval-Augmented Generation)**.

Su diferenciador será convertir documentos curriculares (incluidos programas del MEP de aproximadamente 200 páginas o más) en conocimiento consultable y estructuras curriculares verificables, que puedan ser utilizados por varios profesores autorizados. La IA ayudará a planificar clases, crear prácticas, quizzes, exámenes y recursos, pero **no sustituirá la validación docente ni tomará decisiones académicas disciplinarias automáticamente**.

### 1.1 Objetivos

1. Centralizar la gestión educativa de múltiples instituciones con aislamiento de datos.
2. Soportar primaria (primero a sexto), secundaria académica, especialidades técnicas y cursos independientes de duración variable.
3. Ingerir, analizar, versionar y recuperar información de documentos curriculares oficiales e institucionales.
4. Facilitar planificación, enseñanza, evaluaciones, asistencia y seguimiento académico.
5. Mantener historial académico de los estudiantes entre años y períodos, con controles de privacidad para cambios de institución.
6. Ofrecer experiencias visuales educativas, claras, amigables, accesibles y adaptadas a cada rol, con temas claro y oscuro.
7. Habilitar supervisión de exámenes mediante eventos y, opcionalmente, visualización de pantalla con autorización y salvaguardas.

### 1.2 Fuera de alcance inicial

- Sustituir el criterio profesional del docente.
- Declarar oficialmente aprobado un currículo sin revisión humana.
- Garantizar la prevención absoluta del fraude académico.
- Vigilar de forma oculta cámaras, micrófonos, pantallas o aplicaciones del estudiante.
- Reconocer automáticamente un traslado entre instituciones por coincidencia de datos personales.
- Implantar de entrada un sistema completo de facturación, pagos, videoconferencias o integración con sistemas oficiales del MEP.

---

## 2. Usuarios, roles y experiencia

| Rol | Capacidades generales |
|---|---|
| Superadministrador SaaS | Administrar configuración global, instituciones, catálogos compartidos, planes y auditoría técnica; acceso excepcional a datos privados bajo procedimiento autorizado. |
| Director institucional | Máxima autoridad operativa de su institución: administrar equipo administrativo, delegar permisos y supervisar configuración académica; no puede autoasignarse autoridad global ni modificar la entidad rectora. |
| Administrador institucional | Configurar sedes, programas, períodos, grupos, matrículas, personal y documentos institucionales según delegación del director. |
| Autoridad MEP verificada | Ejercer los permisos de gobierno concedidos para todo el MEP o una jurisdicción delegada. El modelo territorial objetivo distingue personal central, dirección regional y supervisión de circuito. Véanse §31 y §34. |
| Administrador de organización rectora no MEP | Gestionar instituciones y designar autoridades solo dentro de su organización (por ejemplo, INA), según autorización y contrato. |
| Coordinador académico | Revisar versiones curriculares, supervisar avance, aprobar recursos y consultar reportes autorizados. |
| Profesor | Administrar sus grupos, clases, materiales, evaluaciones, asistencia, notas y asistente IA. |
| Estudiante | Consultar clases, materiales, actividades, evaluaciones, entregas, calificaciones y asistencia propia. |
| Encargado legal | Consultar información expresamente autorizada de estudiantes a su cargo. |

**Reglas de alta:** instituciones MEP creadas por autoridades verificadas con permiso de alta y alcance aplicable. La designación de dirección sigue un flujo separado. El director y el personal institucional habilitado administran el equipo con las facultades concedidas. Las instituciones no MEP siguen su flujo de organización rectora o alta verificada. Véanse §29, §31 y §34.

**Reglas de identidad:** una cuenta puede tener membresías en varias instituciones y varios roles por institución. Los roles se evalúan siempre junto con la institución y el recurso solicitado. El estudiante puede tener expediente sin cuenta de acceso.

---

## 3. Modalidades educativas

### 3.1 Estructura flexible

- **Institución:** escuela, colegio, colegio técnico, academia, instituto, etc.
- **Sede:** campus físico o virtual de una institución.
- **Programa formativo:** primaria, secundaria académica, especialidad técnica, curso libre, diplomado, etc.
- **Ciclo:** agrupación curricular de niveles cuando la modalidad o el currículo lo contemple.
- **Nivel o etapa:** primero a sexto, séptimo a undécimo, duodécimo donde aplique, módulo 1, etapa personalizada.
- **Asignatura, subárea o módulo:** Matemáticas, Ciencias, Redes, Desarrollo Web, Turismo, Inglés Técnico, etc.
- **Versión curricular:** edición específica del programa adoptado.
- **Oferta académica:** impartición concreta de un programa/asignatura en una institución y período.
- **Sección:** agrupación administrativa de estudiantes de un programa, nivel y período.
- **Grupo académico:** instancia de impartición de una asignatura, curso o módulo a cargo de uno o más docentes o instructores.
- **Período académico:** año, semestre, trimestre, cuatrimestre, bloque o intervalo personalizado.
- **Sesión:** clase impartida o programada en una fecha/hora.

No se debe codificar un conjunto fijo de grados o especialidades. Los programas, niveles, duraciones, subáreas, calendarios y criterios de evaluación deben ser configurables. Las estructuras oficiales se importarán de fuentes verificadas, no se asumirán como universales.

### 3.2 Casos de uso

1. **Escuela:** primero a sexto grado, asignaturas generales y asistencia por lección o jornada.
2. **Colegio académico:** niveles secundarios, materias, secciones, docentes y períodos lectivos.
3. **Colegio técnico:** asignaturas generales y especialidades con subáreas, unidades y docentes distintos; varias secciones pueden compartir currículo.
4. **Academia:** curso de Redes de 12 semanas o Desarrollo Web de 180 horas, sin necesidad de un grado MEP.

### 3.3 Modalidad por programa y relación entre secciones y grupos

Para la operación escolar regular, «grupo de estudiantes» y «sección» designan la misma unidad administrativa, por ejemplo 9-3. Cada materia impartida a esa unidad tiene su propia aula virtual. El modelo técnico conserva `class_groups` como unidad de impartición, vinculada a una sección en el flujo ordinario y a varias cuando una optativa o especialidad lo requiera. La administración puede usar la asignación guiada de §33 sin crear manualmente un grupo por materia.

- **MAC-01 — Configuración por programa.** Admitir programas basados en secciones (`section_based`), en cursos (`course_based`) e híbridos (`hybrid`); los nombres técnicos son orientativos. Una institución puede combinarlos simultáneamente. La modalidad es independiente de la organización rectora y complementa la clasificación formal o independiente del programa. Una escuela independiente puede organizarse en secciones y una academia puede matricular directamente en cursos.
- **MAC-02 — Escuelas y colegios.** Configurar períodos lectivos, programas, ciclos, niveles o grados, secciones, asignaturas por nivel, ofertas, grupos, docentes, horarios y matrículas. Ejemplos de plantillas configurables y con procedencia validada: I Ciclo (1.º–3.º), II Ciclo (4.º–6.º), III Ciclo (7.º–9.º) y Educación Diversificada (10.º–11.º y 12.º cuando corresponda). Estos ejemplos no fijan una estructura oficial universal.
- **MAC-03 — INA y otros centros de formación.** Admitir cursos, módulos, etapas opcionales y grupos con instructor, matrícula directa y duración por horas, semanas o fechas personalizadas. Los grados, ciclos y secciones se omiten cuando no aplican. Ejemplo ficticio: Desarrollo Web, grupo DW-2027-01, módulos de HTML y CSS, JavaScript y Bases de datos.
- **MAC-04 — Programas híbridos.** Permitir grupos independientes y grupos compartidos por varias secciones para especialidades técnicas, idiomas, optativas, laboratorios y cursos complementarios, con matrícula directa donde la modalidad la permita.
- **MAC-05 — Unidad administrativa y unidad de enseñanza.** Una sección puede relacionarse con varios grupos y un grupo con varias secciones. Se conservan `class_groups` y sus referencias como unidad de impartición. Una sección como 1-A agrupa a estudiantes que cursan Español, Matemáticas, Ciencias y Estudios Sociales en sus respectivos grupos, cada uno con sus asignaciones docentes, horarios, planeamientos, evaluaciones, asistencia, notas y referencias curriculares. La pertenencia efectiva sigue §10.4.

---

## 4. Arquitectura técnica

### 4.1 Stack propuesto

| Capa | Tecnología sugerida | Propósito |
|---|---|---|
| Frontend | React + Vite + TypeScript | SPA responsive, rutas protegidas, paneles por rol y carga diferida. |
| Monorepo | Turborepo + pnpm workspaces | Orquestación de tareas, caché y paquetes TypeScript compartidos. |
| Python | uv + pyproject.toml + uv.lock | Dependencias y entornos reproducibles para API y workers. |
| Navegación | React Router | Rutas anidadas, layouts por rol y lazy loading. |
| Contratos API | OpenAPI de FastAPI + cliente TypeScript generado | Tipos y cliente consistentes entre frontend y backend. |
| UI | Tailwind CSS + shadcn/ui + Hugeicons (ya instalado) | Componentes reutilizables, iconografía consistente y accesible; reutilizar la dependencia existente. |
| Tipografía | Roboto | Fuente principal para toda la interfaz, con pesos 400, 500 y 700 y alternativas locales. |
| Internacionalización | i18next + react-i18next | Traducciones de interfaz con namespaces, interpolación segura, persistencia de idioma y carga diferida. |
| Temas | Light / Dark / System | Tokens semánticos CSS, preferencia persistente y sincronización opcional por usuario. |
| Accesibilidad | WCAG 2.2 AA como objetivo | Navegación por teclado, lectores de pantalla, contraste, subtítulos/transcripciones y adecuaciones. |
| Formularios | React Hook Form + Zod | Formularios tipados y validación de entrada. |
| Datos cliente | TanStack Query; Zustand solo para estado UI global cuando haga falta | Caché de consultas y estado de interfaz. |
| Backend | FastAPI + Pydantic | API REST, autorización y reglas académicas. |
| ORM y migraciones | SQLAlchemy + Alembic | Persistencia y control de esquema. |
| Plataforma de datos | Supabase PostgreSQL | Base relacional multiinstitución. |
| Identidad | Supabase Auth | Autenticación y sesiones. |
| Almacenamiento | Supabase Storage | PDF, materiales y entregas privadas. |
| Búsqueda vectorial | pgvector en PostgreSQL | Embeddings y búsqueda semántica. |
| IA | Proveedor LLM configurable | Extracción, asistencia, generación y retroalimentación. |
| Orquestación RAG | Servicios Python; LangChain/LlamaIndex solo si aportan valor | Pipeline de recuperación y generación. |
| Trabajo asíncrono | Cola de tareas + workers; tecnología a elegir tras prueba de carga | Ingesta PDF, OCR, embeddings y reportes. |
| Tiempo real | Supabase Realtime o canal WebSocket controlado | Alertas de exámenes y estados en vivo. |
| Observabilidad | Logs estructurados, métricas y trazas | Diagnóstico, costos, latencia y seguridad. |
| Testing | Vitest/React Testing Library, Playwright, pytest | Pruebas unitarias, integración y E2E. |

**Enfoque de despliegue:** monorepo Turborepo con frontend React/Vite (SPA estática), API FastAPI como monolito modular y worker Python independiente cuando las cargas lo justifiquen. Desplegar web, API y workers como unidades separadas; Turborepo orquesta tareas pero no es un runtime ni sustituye uv. Evitar microservicios prematuros. Las versiones y capacidades concretas de Supabase se verificarán contra la documentación vigente antes de implementar.

### 4.2 Organización del monorepo y desarrollo

```text
edumentor-ai/
├── apps/
│   ├── web/                 # React + Vite + TypeScript
│   │   ├── src/
│   │   ├── package.json
│   │   └── vite.config.ts
│   ├── api/                 # FastAPI (Python)
│   │   ├── app/
│   │   ├── tests/
│   │   ├── pyproject.toml
│   │   ├── uv.lock
│   │   └── package.json     # Adaptador de tareas Turborepo
│   └── worker/              # Worker Python de PDF, RAG e imágenes (cuando aplique)
│       ├── pyproject.toml
│       └── package.json     # Adaptador de tareas Turborepo
├── packages/
│   ├── ui/                  # Componentes React reutilizables, si se requieren
│   ├── config/              # Configuración compartida de TS, lint y estilos
│   └── api-client/          # Cliente TypeScript generado desde OpenAPI
├── turbo.json
├── pnpm-workspace.yaml
├── package.json
└── README.md
```

- `pnpm` administra el workspace JS/TS; `uv` administra Python. No instalar dependencias Python con pnpm.
- `apps/api/package.json` expone scripts adaptadores (`dev`, `lint`, `test`) que invocan `uv run ...`; FastAPI sigue siendo Python.
- `pnpm turbo dev` inicia las aplicaciones configuradas; las tareas persistentes de desarrollo **no se cachean**. Configurar entradas/salidas e invalidación de caché para `pyproject.toml`, `uv.lock` y fuentes Python; no cachear efectos laterales ni operaciones sobre la base de datos.
- Mantener API y web con variables de entorno independientes. El frontend consume FastAPI por HTTPS; habilitar CORS solo para orígenes autorizados y gestionar correctamente credenciales y sesiones.
- Generar tipos/clientes TypeScript desde `/openapi.json` en un paso reproducible de CI; comprobar cambios incompatibles en los contratos.
- Separar despliegues: SPA estática en hosting/CDN; FastAPI en servicio Python; worker y cola según volumen. Configurar fallback a `index.html` para rutas cliente, sin exponer rutas API como fallback.
- Los paquetes compartidos `packages/*` son para código TS/React; no intentar importar módulos Python directamente en React.

### 4.3 Límites de confianza

- El navegador es un cliente no confiable; no define permisos, calificaciones ni tiempos oficiales.
- FastAPI valida tokens, institución activa, rol, pertenencia al grupo y autorización por recurso.
- PostgreSQL aplica restricciones, transacciones y RLS en esquemas expuestos.
- Las claves secretas, `service_role`, credenciales LLM y lógica privilegiada nunca se exponen en el frontend.
- Los documentos y mensajes de usuario son **datos no confiables** para el modelo; nunca deben poder alterar instrucciones de sistema o permisos.
- Las búsquedas RAG deben filtrar fuentes autorizadas **antes** de entregar contexto al LLM.

### 4.4 Módulos de backend

1. `identity_access`: perfiles, membresías, roles y permisos.
2. `tenancy`: instituciones, sedes, configuración, cuotas y suscripciones.
3. `catalog`: programas, niveles, materias, especialidades y catálogos.
4. `curriculum`: currículos, versiones, unidades y resultados de aprendizaje.
5. `academic`: períodos, ofertas, grupos, horarios, asignaciones y matrículas.
6. `students`: expedientes, encargados, historial y traslados.
7. `attendance`: sesiones, registros y justificaciones.
8. `planning`: planificaciones, sesiones y cobertura curricular.
9. `classroom`: materiales, tareas, anuncios y entregas.
10. `assessment`: bancos de preguntas, evaluaciones, intentos y respuestas.
11. `grading`: rúbricas, categorías, ponderaciones, notas y cierres.
12. `documents_rag`: documentos, procesamiento, fragmentos y recuperación.
13. `ai_assistant`: conversaciones, generación y fuentes.
14. `exam_monitoring`: eventos de supervisión, alertas y sesiones autorizadas.
15. `analytics`: indicadores y reportes.
16. `audit_notifications`: auditoría, avisos y preferencias.

---

## 5. Diseño de datos y relaciones

### 5.1 Convenciones

- Claves primarias UUID, marcas temporales (`created_at`, `updated_at`) y estado cuando corresponda.
- `institution_id` en los registros de propiedad institucional; claves compuestas o validaciones adicionales deben impedir referencias cruzadas entre instituciones.
- Tablas globales claramente separadas de las tablas institucionales.
- Historial mediante versiones y auditoría; evitar eliminación destructiva de notas o expedientes.
- Índices por `institution_id`, relaciones frecuentes, períodos, grupo y estados; índices vectoriales según volumen y patrón de consulta.
- Campos JSONB solo para estructuras flexibles; relaciones consultables y reglas críticas permanecen normalizadas.

### 5.2 Entidades por dominio

| Dominio | Tablas conceptuales |
|---|---|
| SaaS/identidad | `institutions`, `institution_campuses`, `profiles`, `institution_memberships`, `roles`, `membership_roles`, `institution_settings`, `subscriptions`, `governing_organizations`, `organization_memberships`, `organization_roles`, `institution_creation_requests`, `institution_director_assignments`, `institution_staff_invitations`, `role_grants`, `institution_lifecycle_events` |
| Catálogo/oferta | `education_programs`, `program_levels`, `subjects`, `program_subjects`, `institution_programs`, `academic_periods`, `course_offerings`, `class_groups`, `teaching_assignments`, `schedules` |
| Currículo | `curricula`, `curriculum_versions`, `curriculum_units`, `learning_outcomes`, `curriculum_contents`, `curriculum_criteria`, `institution_curricula`, `curriculum_sources` |
| Documentos | `documents`, `document_versions`, `document_chunks`, `document_processing_jobs`, `document_permissions` |
| Estudiantes | `students`, `student_institution_records`, `student_guardians`, `enrollments`, `academic_records`, `academic_transfers` |
| Planificación | `lesson_plans`, `lesson_plan_versions`, `lesson_sessions`, `lesson_activities`, `lesson_resources`, `lesson_curriculum_links`, `curriculum_progress` |
| Aula | `classroom_materials`, `assignments`, `assignment_submissions`, `announcements` |
| Evaluaciones | `question_banks`, `questions`, `question_versions`, `question_options`, `assessments`, `assessment_questions`, `assessment_assignments`, `assessment_attempts`, `student_answers` |
| Notas | `grading_schemes`, `grading_categories`, `grading_rubrics`, `grade_items`, `grades`, `grade_audit_logs` |
| Asistencia | `attendance_sessions`, `attendance_records`, `attendance_justifications` |
| IA | `ai_conversations`, `ai_messages`, `ai_generations`, `ai_source_references` |
| Supervisión | `exam_monitoring_sessions`, `exam_monitoring_events`, `exam_monitoring_alerts`, `screen_share_consents` |
| Plataforma | `audit_events`, `notifications`, `user_preferences`, `usage_metrics` |

### 5.3 Cardinalidades esenciales

- Institución **1:N** sedes, membresías, períodos, ofertas y documentos privados.
- Usuario **N:M** institución mediante membresías; membresía **N:M** roles.
- Programa **1:N** niveles; nivel **N:M** asignaturas mediante `program_subjects`.
- Institución **N:M** programas mediante `institution_programs`.
- Oferta académica **N:1** institución/programa/asignatura/período; oferta **1:N** grupos.
- Grupo **N:M** profesores mediante `teaching_assignments`.
- Grupo **N:M** estudiantes mediante `enrollments` (con vigencia y estado).
- Sección **N:M** grupos de impartición mediante vínculos con vigencia; sección **N:M** estudiantes a través de un historial de pertenencias. Las matrículas de grupo mantienen el origen según §10.4.
- Currículo **1:N** versiones; versión **1:N** unidades; unidad **1:N** resultados y contenidos.
- Institución **N:M** versiones curriculares mediante adopciones institucionales.
- Documento **1:N** versiones; versión documental **1:N** fragmentos.
- Planificación **1:N** versiones y sesiones; planificación **N:M** resultados curriculares.
- Evaluación **N:M** versiones de preguntas mediante `assessment_questions`.
- Evaluación asignada **1:N** intentos; intento **1:N** respuestas.
- Estudiante **1:N** matrículas y registros académicos; matrícula **1:N** calificaciones/asistencias asociadas.
- Sesión de examen **1:N** eventos y alertas de supervisión.

### 5.4 Identidad del estudiante

**Decisión inicial:** expediente institucional aislado con vinculación/traslado explícito y autorizado. No crear una búsqueda global de expedientes accesible a cualquier institución. Diseñar identificadores internos estables y un procedimiento de transferencia auditado que preserve la procedencia de cada registro.

### 5.5 Extensiones del modelo académico

**MAC-09 — Integridad y reutilización.** Extender los modelos y convenciones existentes antes de crear entidades. Reutilizar programas, niveles, materias del programa, períodos, ofertas, grupos, asignaciones, matrículas, estudiantes y expedientes. Revisar si las relaciones sugeridas para programas institucionales, ciclos, secciones, pertenencias, traslados, vínculos sección–grupo y horarios ya tienen un equivalente. Nombres conceptuales posibles: `institution_programs`, `education_cycles`, `sections`, `section_enrollments`, `section_transfers`, `class_group_sections` y `schedules`. Un nombre conceptual no exige una tabla nueva.

Aplicar las convenciones de §5.1: UUID, ámbito institucional, estados, vigencia, fechas de creación y modificación, claves foráneas compatibles, unicidad, índices, historial y auditoría. Impedir vínculos incompatibles por institución, programa, nivel y período, y pertenencias activas simultáneas que la modalidad no permita. Un módulo puede reutilizar el catálogo de asignaturas sin exigirle un grado escolar. Las relaciones críticas y su integridad son relacionales; JSONB puede conservar contenido extraído y metadatos auxiliares.

---

## 6. Gestión documental y motor RAG

### 6.1 Tipos y ámbitos de fuentes

1. **Global verificado:** programas oficiales con procedencia, versión, fecha y derechos de uso comprobados.
2. **Institucional:** documentos aprobados por una institución, accesibles solo a miembros autorizados.
3. **Personal:** materiales del profesor, privados salvo publicación o compartición explícita.

La subida de un PDF supuestamente oficial **no** lo publica automáticamente en el catálogo global.

### 6.2 Pipeline de ingestión

1. Carga del archivo en Storage privado; validar formato, tamaño, malware cuando aplique, hash y permisos.
2. Crear trabajo asíncrono con estado `uploaded → extracting → structuring → indexing → awaiting_review → published`, además de `failed` y `cancelled`.
3. Extraer texto, páginas, encabezados, tablas y metadatos; aplicar OCR cuando el PDF esté escaneado.
4. Dividir en fragmentos preservando jerarquía y referencias exactas a página/sección.
5. Generar embeddings y almacenarlos junto al texto y metadatos en PostgreSQL/pgvector.
6. Extraer una **propuesta** de estructura curricular: unidades, resultados de aprendizaje, contenidos, criterios y tiempos **solo si aparecen en la fuente**.
7. Validar consistencia y permitir revisión/edición por administrador o coordinador.
8. Registrar revisión, aprobación y publicación como acciones diferenciadas sobre versiones inmutables. Publicar después de la revisión humana y de los controles de ámbito aplicables (§6.5). El estado del trabajo asíncrono es independiente del estado editorial.
9. Registrar errores, reintentos, costos y trazabilidad del procesamiento.

### 6.3 Consultas RAG

- Resolver el contexto y los filtros de autorización y alcance según **MAC-19** (§6.7); combinar búsqueda semántica y léxica cuando mejore la precisión.
- Recuperar fragmentos relevantes, con opción de reranking.
- Generar respuesta con instrucciones pedagógicas y fuentes trazables.
- Mostrar documento, versión, sección y página; diferenciar hechos recuperados de sugerencias generadas.
- Indicar explícitamente cuando no hay evidencia suficiente.
- Medir calidad con un conjunto de preguntas de referencia y evaluación de citas, relevancia y alucinaciones.

### 6.4 Reutilización y versiones

Una versión oficial verificada puede ser adoptada por varias instituciones sin reprocesarse, cuando su licencia y permisos lo permitan. Las adaptaciones institucionales y materiales privados no se mezclan con la fuente global. Cambios curriculares generan nuevas versiones y no modifican planificaciones históricas.

### 6.5 Fuentes, alcance curricular y revisión

- **MAC-10 — Alcance multinivel.** Un documento oficial o institucional puede cubrir una o varias asignaturas, grados o niveles, uno o varios ciclos, un programa o varios módulos o etapas. Separar original, versión documental, currículo, versión curricular, alcance, contenidos extraídos, adopción institucional y asignación académica. Relacionar versiones documentales y curriculares en ambos sentidos: una fuente puede respaldar varias versiones curriculares y una versión puede reunir varias fuentes. Reutilizar un PDF y sus embeddings en los ámbitos permitidos. Ejemplos: Español para 1.º–3.º, una materia para 4.º–6.º, un programa que abarca III Ciclo y Educación Diversificada o formación INA con varios módulos.
- **MAC-11 — Clasificación con evidencia.** Identificar, cuando consten en la fuente, programa, asignatura, ciclo, grados/niveles, módulos, unidades, contenidos, resultados de aprendizaje, indicadores, criterios de evaluación, orientaciones metodológicas, distribución temporal y páginas/secciones de origen. Cada elemento debe admitir alcance de un grado, varios grados, un ciclo, varios ciclos, transversal al programa, pendiente de clasificación o desconocido. Conservar como común el contenido compartido por un ciclo. Distinguir alcance explícito, propuesta automática, clasificación validada y adaptación institucional. La ambigüedad pasa a revisión humana, sin inventar distribuciones oficiales. Conservar enlace al documento original, versión y páginas.
- **MAC-12 — Revisión administrativa.** Extender la pantalla actual para visualizar y recorrer el PDF, inspeccionar la extracción, identificar contenido compartido y sin clasificar, asignar uno o varios niveles, corregir propuestas de IA, validar el alcance y publicar versiones revisadas. Conservar versiones históricas. Publicación oficial, publicación institucional y adopción son acciones con los ámbitos de §24 y §31.1. El permiso institucional no concede publicación oficial global.

### 6.6 Adopción y resolución de la versión aplicable

La referencia inicial del catálogo se conserva por aula. Cuando la organización publica normativa para la materia y el nivel (§33), el aula muestra la versión vigente junto con el currículo y los planeamientos de la institución. La recuperación contextual de fragmentos conserva las reglas de autorización y clasificación de §6.7.

**MAC-13 — Asignación y vigencia.** Administración autorizada configura la adopción por programa, nivel, asignatura y oferta, y excepciones por grupo. Resolver sobre la cadena institucional autorizada: adopción de programa, especialización por nivel/asignatura (usar la más específica compatible), asignación de oferta, y excepción de grupo explícita y auditada. Una alternativa por nivel y otra por asignatura de igual prioridad requieren una regla explícita para su intersección. Validar publicación, vigencia, licencia y compatibilidad de programa, nivel, materia y período en cada paso. Si hay contradicción o varias candidatas empatadas, informar y bloquear la aplicación automática hasta resolución autorizada. Mostrar fuente, autoridad emisora, verificación, versión, publicación, vigencia, niveles cubiertos, procedencia y documentos asociados.

Adoptar una versión nueva por acción explícita y autorizada. Los planeamientos, evaluaciones y registros históricos conservan sus referencias de versión. Una excepción de grupo no anula silenciosamente la adopción de base.

### 6.7 RAG contextual y consulta general

**MAC-19 — Resolución en servidor.** Derivar usuario, institución, membresía, permisos, asignación docente vigente, grupo, asignatura, programa, nivel y ciclo cuando aplique a partir de relaciones verificadas. Resolver la versión curricular adoptada, la referencia institucional aplicable, el planeamiento docente seleccionado y el avance realmente registrado. Validar los identificadores del cliente contra ese contexto. Aplicar autorización y alcance curricular a los fragmentos **antes** de la recuperación para el LLM; el índice y sus relaciones deben permitir ese filtro. La similitud por sí sola no distingue niveles.

| Modo | Ámbito y resultado |
|---|---|
| Consulta contextual | Materia y nivel seleccionados, más ámbitos comunes aplicables. Es la base para generar planeamientos, clases, prácticas y evaluaciones. |
| Consulta curricular general | Otras partes de un documento autorizado, con su nivel identificado. Leerlas no cambia el contexto del grupo ni las incorpora a una generación contextual. |

**Caso obligatorio.** Con un PDF de Español para 1.º–3.º, Español de 1-A recupera contenido de primero, material común de I Ciclo, orientaciones generales aplicables, planeamiento institucional autorizado de primero y planeamiento docente aplicable. Excluye contenido exclusivo de segundo y tercero. Cambiar a 2-A resuelve segundo con el mismo original y reutiliza embeddings que siguen siendo válidos.

Además de las citas de §6.3, señalar evidencia insuficiente, incompatibilidades y contradicciones de fuentes. Distinguir material oficial, adaptaciones institucionales y sugerencias pedagógicas. Excluir borradores o versiones no autorizadas como referencias vigentes y aplicar la minimización de datos de §12 antes de enviar contexto al LLM.

### 6.8 Actualización incremental del procesamiento

**MAC-20 — Reclasificación.** Inventariar documentos procesados, fragmentos y embeddings; enriquecer metadatos y relaciones de alcance y clasificar fragmentos ya existentes. Reutilizar vectores si el contenido y el modelo compatible se mantienen. Reprocesar solo documentos o fragmentos necesarios; conservar el índice vectorial en operación. La clasificación pendiente o desconocida no otorga alcance universal; requiere revisión o evidencia aplicable antes de la recuperación contextual. Ejecutar la clasificación con trabajos persistentes, idempotentes, auditables y reintentables, con observabilidad, concurrencia acotada, cuotas y métricas de costos (§11.4 y §30.2).

---

## 7. Funcionalidades de enseñanza

### 7.1 Asistente docente

- Chat contextual por materia, nivel, grupo y versión curricular.
- Consultas sobre documentos con citas y navegación a las páginas originales.
- Generación de planes por sesión, semana, unidad o período.
- Objetivos, actividades, recursos, tiempos, estrategias y evaluación sugerida.
- Ajustes por duración, nivel de dificultad, recursos disponibles y necesidades del grupo sin revelar datos personales innecesarios al modelo.
- Editor manual, guardado de borradores, historial de versiones, plantillas y exportación a PDF/Word.
- Replanificación sugerida cuando se pierden clases o se detecta atraso; **requiere aprobación docente**.

### 7.2 Aula virtual

- Materiales por grupo y unidad, anuncios y calendario.
- Tareas y prácticas con fechas de entrega y archivos adjuntos.
- Retroalimentación del docente y estados de entrega.
- Seguimiento de contenidos realmente impartidos; no confundir contenido generado con contenido enseñado.

### 7.3 Referencias curriculares y planeamientos

Cada materia asignada muestra **Referencias curriculares** (o un nombre equivalente) con tres tipos de recursos claramente separados:

1. **MAC-14 — Programa oficial o autorizado.** Identificar emisor o fuente autorizada y metadatos; mostrar el PDF original, permitir descargarlo con permiso, recorrer contenidos extraídos, objetivos del nivel y contenidos comunes al ciclo. Mostrar páginas y apartados de origen y permitir consultas RAG con el alcance de §6.7.
2. **MAC-15 — Planeamiento institucional.** Referencia opcional, configurable por institución. Puede incluir distribución anual, planes trimestrales o mensuales, objetivos, metodologías, orientaciones, cronogramas y criterios de evaluación autorizados. Permitir cargarlo como documento o elaborarlo con el editor existente, según capacidades disponibles, y asociarlo con programas, niveles, asignaturas u ofertas y grupos compatibles. Solo una versión autorizada, publicada y vigente es referencia institucional. Reutilizar el flujo de revisión, aprobación y publicación que corresponda al tipo de recurso. Para documentos existe un flujo editorial; la política y publicación del planeamiento hecho en el editor requieren la decisión **MAC-D04**.
3. **MAC-16 — Planeamiento docente.** El docente planifica para sus asignaturas y grupos autorizados. Puede referenciar versiones curriculares y planeamientos institucionales, vincular objetivos y contenidos, partir de IA o edición manual, mantener historial de versiones, asociar grupos compatibles, registrar adaptaciones y medir cobertura. Se conserva la validación humana de §7.1 y RN-07.

### 7.4 Planeamiento base y ejecución por grupo

**MAC-18 — Reutilización controlada.** Permitir un planeamiento base versionado para varios grupos compatibles (p. ej., Español en 1-A, 1-B y 1-C). Comprobar institución, programa, asignatura, nivel, versión curricular, período, asignación docente y política institucional. Entre grados incompatibles se exige adaptación explícita revisada. Cada ejecución conserva la revisión base que utiliza, las sesiones realizadas, actividades impartidas, avance, fechas, adaptaciones, observaciones, evidencias y reprogramaciones. Dos clases perdidas en 1-A solo afectan la ejecución de ese grupo. Editar el base no reescribe ejecuciones existentes ni comparte registros académicos. Permitir actualizar explícitamente la versión o crear una adaptación independiente.

---

## 8. Motor de preguntas y evaluaciones

### 8.1 Tipos de pregunta

| Tipo | Comportamiento |
|---|---|
| Selección única / marque con X | Una opción correcta entre varias. |
| Selección múltiple | Varias opciones correctas; puntaje parcial configurable. |
| Pareo | Relacionar pares o elementos entre columnas. |
| Verdadero/falso | Afirmaciones con validación objetiva. |
| Respuesta corta | Texto breve; corrección exacta, normalizada o revisión docente. |
| Respuesta larga / desarrollo | Texto extenso evaluado mediante rúbrica y revisión humana. |
| Ordenamiento (posterior) | Reorganizar pasos o conceptos. |
| Completar espacios (posterior) | Respuestas insertadas en una frase. |

### 8.2 Modalidades

- **Práctica:** feedback inmediato, varios intentos, no necesariamente calificable.
- **Quiz:** duración y número de intentos configurables, preguntas aleatorias.
- **Examen:** publicación controlada, ventana de acceso, límite de tiempo, reglas de intentos y calificación formal.

### 8.3 Reglas de integridad

- **Mis actividades** reúne las actividades propias, manuales y generadas con IA, en la Biblioteca docente. Los resultados de IA se guardan como borrador tras la revisión del docente.
- Una actividad puede reutilizarse en varios grupos asignados de la misma institución, asignatura y nivel académico. Por ejemplo, una evaluación de 7-1 puede reutilizarse en 7-2.
- Cada grupo de destino recibe su propio borrador con las preguntas y materiales de la actividad. El docente configura y publica por grupo. Los intentos, entregas y calificaciones pertenecen a su aplicación original.
- Las evaluaciones publicadas referencian **versiones inmutables** de preguntas, soluciones y rúbricas.
- Aleatorizar preguntas/opciones sin perder el mapeo exacto de respuestas de cada intento.
- Guardar respuestas progresivamente y tolerar desconexiones breves; diseñar recuperación de sesión y resolución de conflictos.
- Tiempo oficial e intentos validados en servidor; reglas para interrupciones justificadas.
- La IA puede proponer preguntas y respuestas, pero el docente revisa antes de publicar.
- Preguntas objetivas pueden calificarse automáticamente; respuestas de desarrollo formal requieren revisión docente.
- Separar nota de un intento de la **nota oficial** registrada en el libro de calificaciones.
- Las categorías, ponderaciones, redondeos, recuperación y cierre se configuran por institución/programa/período conforme a las reglas aplicables; no fijar porcentajes universales.
- Auditoría de rectificaciones y publicación de notas.

---

## 9. Supervisión de exámenes

### 9.1 Nivel básico: eventos del navegador

Durante exámenes habilitados para supervisión, registrar eventos de:

- Cambio de visibilidad de pestaña (Page Visibility API).
- Pérdida/recuperación de foco, diferenciada de la visibilidad.
- Salida de pantalla completa, si se solicitó ese modo.
- Desconexión/reconexión y latidos de conexión.
- Inicio, pausa autorizada, entrega y finalización del intento.

Mostrar un panel en tiempo real al profesor con estudiantes activos, estado de conexión, alertas y duración estimada de incidencias. Usar timestamps del servidor y manejar latencia/limitaciones de pestañas en segundo plano.

**Advertencia:** cambiar de pestaña, perder foco o desconectarse **no demuestra fraude**. Registrar hechos observables, permitir explicaciones y revisión docente. Nunca reprobar, expulsar ni sancionar automáticamente por estos eventos.

### 9.2 Nivel avanzado: compartir pantalla opcional

- Evaluar WebRTC y `getDisplayMedia()` para transmisión en vivo **con acción y autorización explícita del estudiante**, sin captura oculta.
- Informar claramente alcance, propósito, duración, quién puede observar y si existe grabación.
- Permitir detener la transmisión y definir un procedimiento alternativo para estudiantes que no puedan compartir pantalla.
- Priorizar equipos institucionales, controles de acceso, consentimiento/autorización pertinente para menores y evaluación legal previa.
- No grabar pantallas por defecto; cualquier grabación requiere justificación, retención y medidas específicas.
- Considerar límites de ancho de banda, dispositivos, escalabilidad y que una web normal no puede inspeccionar todas las aplicaciones abiertas ni impedir por completo el cambio de pestaña.

### 9.3 Reducción de copia sin vigilancia invasiva

Banco amplio de preguntas, variaciones equivalentes revisadas, orden aleatorio, ventanas de tiempo razonables, preguntas contextualizadas y diseños de evaluación que valoren razonamiento. Evitar medidas que penalicen injustamente problemas de accesibilidad o conectividad.

---

## 10. Gestión académica y expediente

### 10.1 Asistencia

- Registro por sesión o jornada según modalidad.
- Estados configurables: presente, ausente, tardía, justificada, etc.
- Modificación con motivo y auditoría.
- Reportes por estudiante, grupo, materia y período.

### 10.2 Calificaciones

- Esquemas de evaluación configurables por institución/programa/período.
- Calificaciones provenientes de exámenes en línea o registradas manualmente.
- Rúbricas, ponderaciones, observaciones, publicación y cierre.
- Rectificaciones con autorización y trazabilidad.

### 10.3 Historial longitudinal

- Conservación de matrículas, niveles, materias, notas y asistencia por período.
- Visualizaciones de evolución académica y áreas de refuerzo.
- Transferencias entre instituciones **solicitadas y autorizadas**, con evidencia de procedencia y control de acceso.
- Reportes para profesores, administración, estudiantes y encargados según permisos.
- La IA puede recomendar refuerzos, pero no etiquetar estudiantes ni tomar decisiones disciplinarias automáticamente.

### 10.4 Administración, pertenencias y matrículas

**MAC-06 — Operaciones autorizadas.** Dirección, administración o personal explícitamente delegado administra ciclos, niveles, secciones y grupos; configura asignaturas por programa/nivel; matricula, asigna secciones o grupos directos, traslada estudiantes, asigna o reasigna a uno o varios docentes, administra horarios y consulta el historial de asignaciones. También adopta currículos, asigna documentos aplicables y publica planeamientos institucionales cuando tenga los permisos específicos de §6.6 y §7.3. El rol docente por sí solo no permite crear secciones, modificar o trasladar matrículas ni autoasignarse grupos. Un usuario con un rol administrativo adicional solo puede actuar con autorización en ese ámbito. FastAPI valida institución, vigencia, permiso y recurso en cada operación.

**MAC-07 — Matrícula materializada.** La pertenencia vigente a sección más sus vinculaciones obligatorias a grupos y las excepciones autorizadas son la fuente de verdad para la incorporación derivada. `enrollments` es el registro efectivo para accesos y referencias académicas. Resolver y sincronizar ambas perspectivas en una sola transacción al asignar, trasladar o ajustar vinculaciones, sin un segundo padrón editable e independiente. Registrar el origen o los orígenes aplicables (sección, directo o asignación especial). Conservar una sola matrícula activa por estudiante y grupo; si varias causas la justifican, preservar el acceso mientras quede una causa vigente.

Contemplar optativas, especialidades, exoneraciones autorizadas, adecuaciones, grupos compartidos, matrículas parciales e incorporaciones tardías. Las asignaciones directas o especiales deben ser explícitas y no perderse al recalcular las derivadas. Las matrículas pasadas conservan identificadores, vigencia y procedencia.

### 10.5 Traslado interno entre secciones o grupos

**MAC-08 — Historial y continuidad.** El administrativo autorizado opera desde el panel institucional. Para un traslado como 1-A → 1-B:

1. Validar institución, período, programa, nivel, compatibilidad de origen/destino y permisos. Mostrar vista previa de grupos que permanecen, se cierran o se incorporan, y conflictos detectados.
2. Registrar motivo, responsable y fecha efectiva. Revalidar al confirmar en una transacción con idempotencia y control de concurrencia. Finalizar la pertenencia anterior, crear la nueva y sincronizar matrículas y accesos conforme a MAC-07. Un traslado entre grupos sigue el mismo principio de cierre y alta con vigencia.
3. Mantener al estudiante en grupos compartidos cuando siga siendo elegible. Preservar asistencia, notas, intentos, entregas, observaciones, expediente, docentes responsables, fechas, identificadores y procedencia. Registrar auditoría. El historial queda asociado a sus referencias originales.
4. Resolver continuidad de notas mediante referencias, equivalencias o un procedimiento autorizado que impida duplicarlas. Definir el tratamiento de actividades pendientes y evaluaciones futuras. Si hay un examen activo, una nota cerrada o incompatibilidad académica, bloquear la confirmación ordinaria hasta una resolución segura y documentada. No alterar registros silenciosamente ni copiar el historial al grupo de destino.

Un traslado interno no equivale a un traslado entre instituciones. Este último sigue el procedimiento autorizado de §5.4 y §10.3.

### 10.6 Integración académica y métricas

**MAC-22 — Contratos y analítica.** Revisar dependencias de grupos y matrículas en asistencia, evaluaciones, entregas, calificaciones y expedientes. Conservar referencias históricas después de un traslado y mantener compatibilidad con aula, supervisión y analítica de fases previas. La analítica debe poder filtrar por institución, programa, ciclo, nivel, sección, asignatura, grupo, docente, período y versión curricular. Aplicar la vigencia de las relaciones según la fecha consultada y distinguir métricas actuales de históricas. Contar estudiantes únicos en métricas de población cuando participen en varios grupos o hayan pasado por varias secciones, sin suprimir conteos de actividad que legítimamente se midan por grupo. Dominios y etapas en §32.4.

---

## 11. Diseño UI/UX educativo

### 11.1 Identidad visual

**Objetivo:** interfaz educativa, amigable, moderna, confiable y no infantilizada. Debe resultar accesible para estudiantes de distintas edades y suficientemente profesional para docentes y administradores.

- Estilo visual: limpio, cálido, ordenado, con tarjetas suaves, esquinas moderadamente redondeadas y buen espaciado.
- Colores: azul como base de confianza, verde/teal para progreso y acentos cálidos discretos para motivación; los colores semánticos deben tener contraste suficiente.
- Tipografía oficial: **Roboto** en toda la aplicación (texto, navegación, formularios, tablas, editor, evaluaciones y paneles); pesos 400, 500 y 700 como base, tamaños escalables en `rem` y `font-family: Roboto, Arial, sans-serif` como fallback. Priorizar archivos WOFF2 autoalojados con licencias adecuadas y `font-display: swap`; evitar bloqueos de renderizado.
- Iconografía: **Hugeicons** como biblioteca oficial de iconos en toda la aplicación, con estilo consistente, etiquetas accesibles y sin depender únicamente del icono.
- Ilustraciones: educativas y discretas en onboarding, estados vacíos y logros; evitar exceso de decoración en exámenes.
- Microinteracciones: feedback inmediato y animaciones suaves; respetar `prefers-reduced-motion`.
- Diseño responsive: desktop para administración y docentes, móvil/tablet para consultas y tareas; exámenes adaptados al dispositivo y accesibilidad.

### 11.2 Iconos e imágenes en React/Vite

- **Hugeicons es obligatorio y ya está instalado en el proyecto base**: reutilizar la dependencia y la configuración existentes; no instalarlo de nuevo ni agregar Lucide u otra biblioteca de iconos por defecto. Confirmar los nombres y componentes exportados por la versión instalada. Usar etiquetas accesibles y consistencia de tamaño, estilo y significado; los iconos decorativos se ocultan a tecnologías asistivas.
- **No se utiliza Next.js ni `next/image`**. La configuración `images.unoptimized: true` deja de aplicar y debe eliminarse del proyecto y de las listas de tareas.
- Utilizar `<img>` o un componente React de imágenes propio con `width`, `height`, `loading="lazy"` cuando corresponda, `decoding="async"`, texto alternativo y variantes responsive mediante `srcset`/`sizes` cuando aporten valor.
- Optimizar las imágenes **antes de publicarlas o almacenarlas** mediante un pipeline controlado de conversión a WebP; no depender de una optimización automática del framework.
- Aplicar precarga únicamente a imágenes críticas (p. ej. LCP), no a toda la galería; respetar conexiones lentas y límites de transferencia.

### 11.3 Política obligatoria de imágenes WebP

- **Convertir a WebP con calidad objetivo del 90 %** todas las imágenes rasterizadas compatibles destinadas a la aplicación (fotografías, portadas, avatares y recursos educativos), preferiblemente **antes de almacenarlas en Supabase Storage**; evitar convertir repetidamente en cada solicitud.
- Procesar cargas en un worker o servicio confiable: validar tipo real, dimensiones y tamaño, aplicar límites de seguridad, corregir orientación, redimensionar según el uso y eliminar metadatos EXIF sensibles cuando no sean necesarios.
- Mantener las proporciones y generar tamaños adecuados por contexto (miniatura, tarjeta, vista completa); no entregar una imagen de resolución enorme para un avatar o una lista.
- El **90 % es la configuración de calidad por defecto, no una garantía de menor peso**: comparar tamaños con el original y controlar el resultado. Si el WebP pesa más, conservar una variante más eficiente sin sacrificar requisitos funcionales; documentar excepciones (SVG, GIF animado, diagramas con texto fino, transparencia, archivos originales necesarios).
- Almacenar tipo MIME, ancho, alto, tamaño, versión y ruta de cada variante; definir nombres únicos y caché de larga duración para recursos versionados.
- React/Vite no ofrece un optimizador de imágenes equivalente a `next/image`: la optimización se realiza en el pipeline de carga, build y almacenamiento, con variantes adecuadas al dispositivo.

### 11.4 Rendimiento y eficiencia como requisitos transversales

- Optimizar desde el diseño para **equipos escolares modestos, dispositivos móviles y redes lentas o inestables**, sin sacrificar seguridad ni accesibilidad.
- Reducir JavaScript enviado al navegador: división de código por rutas con React Router y `React.lazy`, importaciones dinámicas para editores/gráficos pesados, tree shaking de Vite y dependencias justificadas. No asumir componentes de servidor de Next.js.
- Usar paginación en servidor, filtros e índices PostgreSQL, consultas sin N+1, selección de columnas necesarias y cachés con invalidación correcta y aislamiento por institución.
- Aplicar lazy loading a imágenes y módulos fuera de pantalla, reservar dimensiones para evitar saltos visuales y priorizar recursos críticos; evitar precargar todos los avatares o archivos.
- Procesar PDF extensos, OCR, embeddings, generación de exámenes y conversión de imágenes en colas asíncronas con reintentos, idempotencia, límites de concurrencia y observabilidad.
- Optimizar el RAG mediante fragmentación adecuada, filtros de autorización previos a la recuperación, índices vectoriales, límites de contexto, medición de relevancia y control de tokens/costos.
- En supervisión de exámenes, transmitir **eventos** en lugar de capturas constantes; la transmisión de pantalla opcional debe tener límites de calidad, concurrencia y ancho de banda.
- Medir Core Web Vitals, tamaño de bundles, latencia p95 de API, tiempos de consulta, costo por operación IA, tamaño transferido y rendimiento en dispositivos de gama baja. Definir presupuestos medibles antes del piloto y monitorearlos en CI/producción.
- Evitar la optimización prematura: perfilar cuellos de botella y comprobar mejoras mediante pruebas de carga y métricas reales.


### 11.5 Temas Light y Dark

**Requisito obligatorio desde la primera fase.**

- Modos: `light`, `dark` y `system` (predeterminado recomendado).
- Selector visible en el menú de usuario y accesible por teclado.
- Preferencia persistente en el dispositivo y, para usuarios autenticados, sincronizable con `user_preferences`.
- Evitar destello de tema incorrecto al cargar la SPA (aplicar el tema antes de renderizar React; no depende de SSR).
- Usar **tokens semánticos** de color, no colores fijos en cada componente: fondo, superficie, texto, borde, primario, secundario, éxito, advertencia, error y foco.
- Gráficos, tablas, editores, exámenes, calendarios, modales y estados de hover/focus deben adaptarse a ambos temas.
- Mantener contraste conforme a WCAG 2.2 AA cuando corresponda; no usar únicamente color para expresar estados.
- Probar ambos temas con zoom 200 %, navegación por teclado y lectores de pantalla.

**Paleta inicial orientativa, no definitiva:**

| Token | Light | Dark |
|---|---|---|
| Fondo principal | `#F7FAFC` | `#0F172A` |
| Superficie | `#FFFFFF` | `#1E293B` |
| Texto principal | `#172033` | `#F1F5F9` |
| Texto secundario | `#475569` | `#CBD5E1` |
| Primario | `#2563EB` | `#60A5FA` |
| Acento | `#0F766E` | `#5EEAD4` |
| Borde | `#D7E0EA` | `#334155` |

Validar contrastes de combinaciones reales antes de fijar el sistema visual. No asumir que cualquier par de colores de la tabla cumple por sí solo todos los criterios.

### 11.6 Internacionalización (i18n) y traducciones

**Requisito obligatorio del frontend desde la primera fase.** Usar `i18next` con `react-i18next` sobre React/Vite/TypeScript. Idiomas iniciales: **español (`es-CR`) e inglés (`en`)**; el español de Costa Rica es la experiencia predeterminada para el lanzamiento inicial, con posibilidad de extender el catálogo sin reescribir componentes.

- Centralizar textos de interfaz en recursos de traducción (`common`, `auth`, `dashboard`, `academic`, `assessments`, `media`, `exports`, `accessibility`, `errors`), separados por idioma; no codificar textos visibles directamente en componentes salvo contenido generado por usuarios.
- Organizar recursos, por ejemplo, en `apps/web/src/i18n/config.ts` y `apps/web/src/i18n/locales/{es-CR,en}/{namespace}.json`; cargar namespaces por ruta cuando sea útil.
- Ofrecer selector de idioma en preferencias y acceso; resolver preferencia explícita antes del idioma del navegador y aplicar `es-CR` como fallback inicial. Persistir en dispositivo y opcionalmente sincronizar con `user_preferences` para cuentas autenticadas.
- Usar interpolación segura y pluralización de i18next; formatear fechas, horas, números y calificaciones con `Intl` y zona horaria institucional. No traducir identificadores, claves de API, nombres propios ni contenido académico de autor automáticamente.
- Traducir navegación, estados, validaciones Zod, mensajes de error de FastAPI mediante **códigos estables**, accesibilidad (`aria-label`, mensajes anunciados), notificaciones, exportación y reproductor multimedia. No usar mensajes del servidor como única fuente de texto localizado.
- Configurar `document.documentElement.lang` según el idioma activo; soportar textos largos y evitar truncamientos. Dejar preparada la arquitectura para lenguas RTL, sin afirmar soporte completo hasta probarlo.
- Mantener traducciones revisadas por humanos para flujos críticos (exámenes, privacidad, autorizaciones, instrucciones de audio). El contenido de exámenes en inglés se mantiene en su idioma original aunque la UI esté en español.
- Pruebas: ausencia de claves visibles, fallback, pluralización, cambio de idioma en tiempo de ejecución, lector de pantalla y captura visual de pantallas principales en ambos idiomas.

### 11.7 Accesibilidad transversal

- **Objetivo: WCAG 2.2 nivel AA**, con evaluación automatizada y pruebas manuales de teclado y lectores de pantalla; no declarar cumplimiento certificado sin auditoría.
- Usar componentes semánticos, encabezados jerárquicos, nombres accesibles, foco visible, orden lógico de tabulación, atajos sin interferir con tecnologías asistivas, mensajes de error vinculados a campos y anuncios `aria-live` apropiados.
- Mantener contraste de texto e indicadores en Light y Dark, escalado de texto, zoom 200–400 % según contexto, objetivos táctiles adecuados y respeto a `prefers-reduced-motion`.
- Para imágenes educativas, texto alternativo significativo; para gráficos complejos, descripción y/o datos tabulares equivalentes; no depender solo de color, forma o iconografía.
- Para audio: controles accesibles por teclado, indicador de reproducciones restantes anunciado correctamente, transcripción cuando proceda y **adecuaciones autorizadas** (reproducciones adicionales, tiempo extra u opciones equivalentes) sin alterar injustamente la evaluación. En pruebas de comprensión auditiva, gestionar transcripciones según el objetivo pedagógico y el procedimiento de adecuación, no exponer automáticamente respuestas.
- Para video: subtítulos, transcripción y controles accesibles; evaluar audiodescripción cuando el contenido visual sea esencial.
- Validar componentes shadcn/ui modificados, diálogos, formularios, editores, menús, calendarios y reproductores, no solo páginas estáticas. Ejecutar axe-core en pruebas y auditorías manuales con NVDA/VoiceOver cuando sea viable.
- En PDF: estructura legible, contraste, fuentes incrustadas cuando corresponda, alternativas textuales y proceso de revisión de accesibilidad del PDF generado; no asumir que un PDF visualmente correcto es accesible.

### 11.8 Implementación de temas y preferencias

- Implementar un `ThemeProvider` en React que soporte `light`, `dark` y `system`, observe `prefers-color-scheme` y actualice la clase `dark` o atributo acordado del elemento raíz antes de montar React.
- Definir variables CSS semánticas para fondo, texto, superficies, bordes, estados, foco, gráficos y reproductor; integrar shadcn/ui y Tailwind sin valores hardcodeados que rompan el tema.
- Mantener las preferencias **idioma y tema independientes**; persistir localmente para invitados y sincronizar de forma segura con `user_preferences` para usuarios autenticados, definiendo prioridad y resolución de conflictos.
- Evitar transiciones que causen parpadeos en la carga; aplicar `color-scheme` correctamente para controles nativos. Probar capturas de ambos temas en todos los roles, incluyendo exportaciones y vistas previas.
- La apariencia del PDF institucional se rige por la plantilla y requisitos de impresión; **no** debe invertirse automáticamente al activar Dark Mode en la aplicación.

### 11.9 Navegación por rol

**Profesor:** Inicio, Mis grupos, Planificaciones, Asistente IA, Biblioteca, Evaluaciones, Asistencia, Calificaciones, Calendario.

**Estudiante:** Mi inicio, Mis materias, Actividades, Exámenes, Materiales, Calendario, Mis resultados.

**Administración:** Resumen, Institución, Programas, Currículos, Personal, Estudiantes, Grupos, Reportes, Configuración.

**Encargado:** Estudiantes vinculados, Progreso, Asistencia, Comunicados.

### 11.10 Principios de experiencia

1. Mostrar primero las tareas prioritarias de cada rol, no todos los módulos.
2. Emplear lenguaje claro y consistente; evitar jerga técnica en vistas de estudiantes.
3. Mantener progreso visible, guardado automático y confirmación antes de acciones irreversibles.
4. Diseñar estados de carga, vacío, error, sin conexión y éxito.
5. Ofrecer navegación por teclado, etiquetas accesibles y mensajes de error útiles.
6. Priorizar una interfaz tranquila durante exámenes: cronómetro, guardado, progreso y ayuda técnica sin distracciones.
7. Para primaria, usar componentes más visuales y textos cortos; para secundaria y adultos, mayor densidad de información configurable.
8. Evitar rankings públicos de estudiantes o gamificación que exponga bajo rendimiento.

### 11.11 Pantallas iniciales a diseñar

- Landing y registro de institución.
- Login y selector de institución activa.
- Dashboard de administrador, docente y estudiante.
- Gestión de programas, niveles, materias y grupos.
- Carga de currículo con progreso, extracción y revisión.
- Chat RAG con fuentes y enlaces a páginas.
- Editor de planificación.
- Banco y editor de preguntas.
- Constructor y vista de examen.
- Panel de supervisión en vivo.
- Registro de asistencia y libro de calificaciones.
- Expediente e historial académico.
- Perfil, accesibilidad y selector Light/Dark/System.

### 11.12 Vistas académicas de administración y docencia

**MAC-17 — Vista docente por materia y grupo.** Al iniciar sesión, mostrar las asignaciones vigentes hechas por la administración (p. ej., Español de 1-A, 1-B y 2-A). Resolver institución activa, programa, período, asignatura, ciclo cuando aplique, nivel, sección si corresponde, grupo, matrícula, currículo adoptado, planeamientos institucionales y docentes pertinentes, y avance registrado. Centralizar resumen, referencias curriculares, planeamientos, asistente IA, estudiantes, materiales, actividades, evaluaciones, asistencia, calificaciones, avance y horarios disponibles. Reutilizar entradas, rutas, layouts y componentes de «Mis grupos», aula y currículo. La docencia no requiere un portal paralelo.

**MAC-21 — Gestión administrativa.** Adaptar las vistas existentes para modalidad, ciclos y niveles, secciones, grupos y vinculación sección–grupo; matrículas individuales y masivas, asignaciones docentes, traslados con vista previa de cambios e historial de pertenencia; revisión curricular, adopciones, referencias y publicación de planeamientos institucionales. Ajustar los formularios a la modalidad, sin exigir grado o sección donde no aplican. Incluir validación, confirmación y estados de carga, vacío y error.

**MAC-25 — Compatibilidad técnica y de interfaz.** Aplicar el stack de §4 y las convenciones de §30.4, incluidos React Hook Form y Zod para formularios y Zustand cuando proceda. Reutilizar componentes y patrones de filtrado y paginación. Mantener Light/Dark/System, `es-CR` y `en`, diseño responsive, objetivo WCAG 2.2 AA y rendimiento en equipos escolares modestos. Actualizar OpenAPI y regenerar el cliente TypeScript cuando cambien los contratos. Justificar cualquier dependencia nueva.

---

## 12. Seguridad, privacidad y cumplimiento

- RLS para todas las tablas expuestas; políticas por institución, membresía y propiedad del recurso, no solo `authenticated`.
- Roles y permisos de autorización basados en datos administrados por el servidor; nunca confiar en metadatos editables por usuarios.
- Buckets privados y acceso controlado a archivos; URLs firmadas de corta duración cuando sean necesarias.
- Cifrado en tránsito, gestión de secretos, copias de seguridad, restauración probada y monitoreo.
- Registro de auditoría para notas, asistencia, matrículas, traslados, permisos y publicación curricular.
- Minimización de datos personales enviados a proveedores de IA; políticas de retención y borrado documentadas.
- Evaluación legal y de privacidad en Costa Rica, incluyendo la Ley 8968 y normas aplicables a menores e instituciones educativas; revisión profesional antes de producción.
- Procedimientos de consentimiento/autorización y alternativas proporcionadas para supervisión visual.
- Protección contra prompt injection, filtración entre tenants, documentos maliciosos, abuso de carga de archivos y generación excesiva de costos.
- Límites por usuario/institución, cuotas, rate limiting y alertas de consumo.
- No exponer llaves privilegiadas de Supabase al navegador.

### 12.1 Gobernanza de datos y cumplimiento normativo costarricense

**Requisito de producto:** implementar un programa verificable de gobernanza y cumplimiento, no solo una declaración de privacidad. El cumplimiento concreto dependerá del tipo de institución, las operaciones, las versiones vigentes de las normas y la revisión de asesoría jurídica costarricense antes del despliegue.

- **Ley N.º 8968, Protección de la Persona frente al Tratamiento de sus Datos Personales, y su reglamentación aplicable:** definir finalidad, base de legitimación, información al titular, calidad y minimización de datos, seguridad, confidencialidad y mecanismos para ejercer derechos de acceso, rectificación y demás derechos que correspondan. Evaluar las obligaciones frente a PRODHAB.
- **Código de la Niñez y la Adolescencia (Ley N.º 7739) y normativa de protección de menores aplicable:** considerar interés superior de la persona menor de edad, acceso restringido a expedientes, participación/representación legal según corresponda y medidas reforzadas para vigilancia de exámenes.
- **Normativa educativa del MEP aplicable a cada modalidad e institución:** revisar los programas oficiales, el Reglamento de Evaluación de los Aprendizajes y demás disposiciones vigentes antes de configurar notas, asistencia, promociones, pruebas y conservación de expedientes. No codificar reglas universales sin validar su vigencia y ámbito de aplicación.
- **Ley N.º 8454 (Certificados, Firmas Digitales y Documentos Electrónicos):** evaluar su aplicación cuando el producto utilice documentos electrónicos con valor probatorio o firmas digitales; no confundir aceptación en interfaz con firma digital certificada.
- **Ley N.º 8148 y Ley N.º 7600, cuando correspondan, y estándares de accesibilidad pertinentes:** evaluar requisitos de acceso igualitario y adaptaciones razonables en la plataforma educativa.
- Identificar formalmente al **responsable del tratamiento** y a los **encargados/proveedores** en cada flujo (institución, operador SaaS, servicios de hosting, almacenamiento y LLM), con acuerdos contractuales, instrucciones y responsabilidades documentadas.
- Mantener inventario y clasificación de datos (identificación, expediente académico, notas, asistencia, datos de menores, capturas y registros de supervisión), finalidades, bases legales, acceso por rol, ubicación de almacenamiento y plazos de conservación por categoría.
- Diseñar avisos de privacidad comprensibles para docentes, estudiantes y encargados; registrar las autorizaciones cuando sean necesarias, incluyendo su alcance y revocación, sin asumir que el consentimiento es siempre la única base válida.
- Establecer políticas de retención, bloqueo, eliminación o anonimización y excepciones por deberes legales de conservación. Los traslados entre instituciones requieren procedimiento formal, trazabilidad y autorización aplicable.
- Evaluar **transferencias internacionales** y contratos con Supabase, proveedores de modelos y servicios externos; verificar ubicación, subprocesadores, medidas de protección y condiciones de uso de datos para entrenamiento.
- Aplicar privacidad por diseño: no enviar nombres, cédulas, notas o expedientes completos al LLM salvo necesidad justificada; usar seudonimización, redacción y controles de acceso por institución.
- Antes de habilitar captura de pantalla, grabación o analítica de conducta en exámenes, realizar evaluación documentada de necesidad, proporcionalidad, riesgos y alternativas menos intrusivas; no inferir fraude automáticamente.
- Definir procedimiento de incidentes: detección, contención, investigación, evidencias, responsables y notificaciones exigibles según la normativa y los contratos aplicables.
- Crear un **registro de decisiones de gobernanza**: norma/requisito, responsable, medida técnica u organizativa, evidencia de cumplimiento, fecha de revisión y estado.
- Revisar periódicamente cambios normativos con asesoría jurídica especializada. **El diseño propuesto no constituye certificación de cumplimiento legal.**

### 12.2 Autorización del modelo académico y curricular

**MAC-23 — Aislamiento por ámbito, recurso y vigencia.** Aplicar las reglas de gobierno de §29 y §31. Verificar membresía activa, roles múltiples, permisos delegados, institución, recurso, asignaciones docentes y matrículas vigentes. La consulta histórica requiere permiso expreso y debe resolver el ámbito correspondiente. Controlar documentos, RLS, Storage privado, canales autorizados de tiempo real y recuperación RAG. Compartir un documento autorizado no otorga acceso a estudiantes, consultas, planes privados, evaluaciones ni adaptaciones de otros grupos o instituciones. Solo la fuente global autorizada se comparte según su licencia y adopción. Al revocar una asignación, volver a comprobar el acceso e invalidar cachés y suscripciones; denegar nuevas URLs de descarga y limitar la vigencia o utilizar entrega mediada cuando se requiera revocación inmediata de acceso a archivos. Verificar SSE en el canal actual y Supabase Realtime si se habilita para estos recursos.

### 12.3 Migración compatible y no destructiva

**MAC-24 — Datos existentes.** Usar revisiones Alembic incrementales, sin borrar ni reescribir revisiones aplicadas. Antes de endurecer restricciones o ejecutar backfills, auditar inconsistencias, grupos de modalidad indeterminada, matrículas duplicadas, relaciones incompatibles y documentos pendientes de clasificación. Preservar identificadores y referencias cuando sea posible. Clasificar mediante evidencia; no inferir que los grupos previos son secciones escolares ni asignar arbitrariamente grado o ciclo. Admitir estados transitorios acotados con procedimiento, validación posterior y conciliación; preparar backfill verificable, idempotente y reversible o con corrección hacia adelante documentada. Probar sobre el esquema anterior en desarrollo/pruebas autorizado y verificar que los módulos actuales y sus registros históricos sigan funcionando. Durante esta actualización no operar sobre producción ni ejecutar cambios destructivos.


---

## 13. Reglas de negocio transversales

| ID | Regla |
|---|---|
| RN-01 | Toda operación institucional requiere contexto y autorización de institución. |
| RN-02 | Una cuenta puede pertenecer a varias instituciones con roles diferentes. |
| RN-03 | Una asignatura puede estar en varios programas y niveles. |
| RN-04 | Una oferta/grupo puede tener más de un profesor. |
| RN-05 | Un currículo oficial se publica solo tras validación de fuente y versión. |
| RN-06 | Documentos institucionales/personales son privados por defecto. |
| RN-07 | La IA propone; el docente valida planes y evaluaciones formales. |
| RN-08 | Preguntas de exámenes publicados quedan versionadas e inmutables para intentos existentes. |
| RN-09 | Tiempos, intentos, calificaciones y permisos se validan en servidor. |
| RN-10 | Una práctica no afecta notas oficiales salvo configuración y aprobación explícitas. |
| RN-11 | La nota formal y sus rectificaciones deben ser auditables. |
| RN-12 | Los expedientes se preservan entre períodos; traslados requieren autorización. |
| RN-13 | La IA no cambia notas, asistencia o expedientes sin una acción humana autorizada. |
| RN-14 | Eventos de cambio de pestaña son indicios técnicos, no prueba automática de fraude. |
| RN-15 | Compartir pantalla requiere autorización explícita y controles de privacidad. |
| RN-16 | Los programas independientes permiten fechas, semanas u horas personalizadas. |
| RN-17 | El cierre académico bloquea cambios ordinarios; rectificaciones siguen un flujo especial. |
| RN-18 | Una nueva versión curricular no altera automáticamente clases históricas. |
| RN-19 | El sistema debe funcionar en Light, Dark y System en todos los módulos. |
| RN-20 | Las fuentes RAG siempre se filtran por permisos y se muestran cuando respalden afirmaciones. |
| RN-21 | Roboto es la tipografía principal en todos los módulos web; debe cargar con fallbacks y sin bloquear la interfaz. |
| RN-22 | Hugeicons, ya instalado en el proyecto base, es la biblioteca de iconos oficial; no duplicar dependencias. |
| RN-23 | Toda interfaz del producto admite `es-CR` y `en` mediante i18next, con preferencia persistente y fallback. |
| RN-24 | La UI y los reproductores multimedia deben diseñarse y probarse con WCAG 2.2 AA como objetivo. |
| RN-25 | El usuario puede elegir Light, Dark o System; la preferencia no altera los PDF institucionales. |

---

## 14. Roadmap de desarrollo

### Fase 0 — Descubrimiento y diseño

- [ ] Validar tipos de institución y modalidades académicas con docentes reales.
- [ ] Definir alcance MVP, historias de usuario y criterios de aceptación.
- [ ] Diseñar ERD por dominios, diccionario de datos y matriz de permisos.
- [ ] Diseñar wireframes y sistema visual Light/Dark.
- [ ] Evaluar un programa MEP real (incluido PDF extenso) y derechos de uso.
- [ ] Definir estrategia de pruebas, seguridad, costos y despliegue.

**Salida:** especificación aprobada, prototipos, ERD y backlog priorizado.

### Fase 1 — Base SaaS y núcleo académico (MVP)

- [ ] Repositorio, CI, entornos y convenciones para monorepo híbrido TypeScript/Python.
- [ ] Crear monorepo Turborepo con `pnpm` y `uv`: `apps/web` (React/Vite), `apps/api` (FastAPI) y estructura preparada para `apps/worker`.
- [ ] Configurar scripts `dev`, `lint`, `test`, caché correcta y CI para frontend/backend.
- [ ] Integrar React Router, TanStack Query, Zod y cliente TypeScript generado desde OpenAPI.
- [ ] Conectar FastAPI y React de forma segura a Supabase; configurar CORS, variables de entorno y validación de JWT.
- [ ] Auth, perfiles, membresías, roles y RLS.
- [ ] Organizaciones rectoras MEP/no MEP, autoridades verificadas, altas institucionales, designación de director, invitaciones de personal y revocación segura.
- [ ] Aplicar RBAC + comprobación de organización rectora, institución, recurso y delegabilidad de permisos; probar intentos de escalamiento.
- [ ] Instituciones, sedes, programas, niveles, materias y períodos.
- [ ] Ofertas, grupos y asignaciones docentes.
- [ ] Dashboards básicos por rol.
- [ ] Sistema de diseño responsive y Light/Dark/System completo.
- [ ] Reutilizar Hugeicons ya instalado en el proyecto base; comprobar compatibilidad de la versión y accesibilidad de iconos.
- [ ] Configurar Roboto con archivos WOFF2, fallback y tokens tipográficos.
- [ ] Configurar i18next/react-i18next con `es-CR`, `en`, namespaces, selector de idioma y persistencia.
- [ ] Implementar ThemeProvider Light/Dark/System, tokens semánticos y persistencia.
- [ ] Crear checklist de accesibilidad WCAG 2.2 AA y pruebas con teclado/lector de pantalla, incluyendo multimedia.
- [ ] Implementar componente de imágenes React con dimensiones, carga diferida, variantes responsive y texto alternativo; no usar `next/image`.
- [ ] Implementar pipeline de imágenes WebP al 90 % (validación, dimensiones, variantes, metadatos y caché).
- [ ] Definir presupuestos de rendimiento, métricas y pruebas con redes lentas.
- [ ] Aprobar matriz de gobernanza de datos y revisión legal costarricense para el piloto.
- [ ] Auditoría básica y pruebas de aislamiento multiinstitución.

**Salida:** dos instituciones pueden operar sin acceso cruzado a sus datos.

### Fase 2 — Currículo, documentos y RAG (MVP)

- [ ] Storage privado y flujo de carga PDF.
- [ ] Procesamiento asíncrono, extracción/OCR, fragmentación y embeddings.
- [ ] Extracción curricular estructurada con revisión humana.
- [ ] Versionado, publicación y adopción institucional.
- [ ] Chat por materia/grupo con citas verificables.
- [ ] Generador y editor de planificaciones con historial.
- [ ] Evaluaciones de calidad RAG y límites de costos.

**Salida:** un administrador publica un programa extenso y dos profesores autorizados generan clases citando sus fuentes.

### Fase 3 — Aula y evaluaciones

- [ ] Materiales y tareas por grupo.
- [ ] Banco de preguntas y editor para selección, pareo, corta y desarrollo.
- [ ] Generación de preguntas por IA con revisión docente.
- [ ] Constructor de prácticas, quizzes y exámenes.
- [ ] Intentos, autosave, temporizador servidor y corrección.
- [ ] Vista de estudiante y resultados.
- [ ] Pruebas de concurrencia, integridad y accesibilidad.

**Salida:** un profesor publica un examen y estudiantes lo completan con resultados trazables.

### Fase 4 — Gestión académica

- [ ] Estudiantes, matrículas y encargados.
- [ ] Asistencia por sesión y justificaciones.
- [ ] Esquemas de notas, libro de calificaciones y cierres.
- [ ] Expediente longitudinal, reportes y transferencias autorizadas.
- [ ] Auditoría académica reforzada.

**Salida:** se consulta el rendimiento histórico autorizado de un estudiante entre períodos.

### Fase 5 — Supervisión y analítica

- [ ] Panel de eventos de examen en tiempo real.
- [ ] Registro de visibilidad, foco, pantalla completa y conectividad.
- [ ] Revisión humana de incidentes.
- [ ] Seguimiento de cobertura curricular y recomendaciones.
- [ ] Piloto opcional de pantalla compartida con revisión legal, accesibilidad y privacidad.
- [ ] Métricas institucionales y controles de costos.

**Salida:** supervisión informativa y analítica sin sanciones automatizadas.

### Fase 6 — Escalamiento comercial

- [ ] Planes, cuotas y suscripciones.
- [ ] Mejoras de rendimiento, colas y recuperación ante desastres.
- [ ] Integraciones institucionales aprobadas.
- [ ] Exportaciones, importaciones y herramientas de soporte.
- [ ] Operación multiinstitución a mayor escala.

---

## 15. Estrategia de pruebas y calidad

- **Unitarias:** validadores, permisos, cálculos de notas, reglas de intentos y transformaciones curriculares.
- **Integración:** FastAPI ↔ PostgreSQL/Supabase, RLS, Storage, colas y servicios de IA simulados.
- **E2E:** registro institucional, creación de grupo, carga curricular, planificación, examen, asistencia y consulta de expediente.
- **Seguridad:** aislamiento entre instituciones, IDOR/BOLA, acceso a archivos, permisos por rol y prompt injection.
- **Carga:** exámenes simultáneos, reconexión, procesamiento PDF de 200+ páginas y paneles en tiempo real.
- **Accesibilidad:** WCAG 2.2 AA como objetivo, teclado, lectores de pantalla, contraste, zoom y movilidad.
- **Visuales:** regresiones de componentes y pantallas en Light y Dark, móvil/tablet/desktop.
- **IA:** calidad de recuperación, precisión de citas, extracción de tablas, abstención sin evidencia y revisión pedagógica.

### Criterios de aceptación del MVP

1. Dos instituciones pueden usar la plataforma sin visualizar datos privados entre sí.
2. Un administrador crea programa, nivel, asignatura, período y grupo.
3. Un PDF curricular extenso se procesa en segundo plano con estado visible, reintentos y revisión humana.
4. Dos profesores del mismo programa acceden a una versión curricular compartida autorizada.
5. El asistente genera una planificación editable con referencias verificables.
6. Todos los paneles MVP son usables en móvil y escritorio y soportan Light/Dark/System sin pérdida de legibilidad.
7. Los cambios académicos relevantes generan registros auditables.

### 15.1 Aceptación de la actualización transversal

**MAC-27 — Evidencia obligatoria.** Incorporar pruebas unitarias, de integración y E2E con la infraestructura de §30.3. Ejecutar las pruebas disponibles en la implementación futura y registrar resultados reales, fallos, omisiones y entorno. Los casos siguientes son criterios por validar, salvo las capacidades de base indicadas en §32.2. La existencia de modelos o rutas no sustituye una prueba de funcionamiento integral.

| ID | Requisito | Resultado verificable |
|---|---|---|
| MAC-AT-01 | MAC-02 | Una escuela puede crear ciclos, grados y secciones. |
| MAC-AT-02 | MAC-03 | Un centro INA opera con cursos, módulos y matrículas directas sin secciones escolares. |
| MAC-AT-03 | MAC-01 | Una institución independiente puede utilizar secciones. |
| MAC-AT-04 | MAC-01, MAC-04 | Una institución combina modalidades en distintos programas. |
| MAC-AT-05 | MAC-06 | Administración autorizada asigna docentes a un grupo. |
| MAC-AT-06 | MAC-06, MAC-23 | Un docente sin permiso administrativo no crea ni traslada matrículas. |
| MAC-AT-07 | MAC-17, MAC-23 | Un docente solo accede a sus grupos autorizados. |
| MAC-AT-08 | MAC-05 | Una sección se relaciona con grupos de varias asignaturas. |
| MAC-AT-09 | MAC-04, MAC-05 | Un grupo admite estudiantes de varias secciones compatibles. |
| MAC-AT-10 | MAC-07 | La incorporación derivada no duplica matrículas obligatorias. |
| MAC-AT-11 | MAC-08 | El traslado preserva identificadores, procedencia y referencias históricas. |
| MAC-AT-12 | MAC-08, MAC-09 | El traslado rechaza pertenencias incompatibles. |
| MAC-AT-13 | MAC-08, MAC-22 | El traslado conserva notas y asistencia en las referencias originales. |
| MAC-AT-14 | MAC-07, MAC-08 | Reintentos y concurrencia no duplican matrículas ni traslados. |
| MAC-AT-15 | MAC-10 | Un solo documento puede cubrir varios grados. |
| MAC-AT-16 | MAC-10 | Un solo documento puede cubrir varios ciclos. |
| MAC-AT-17 | MAC-11, MAC-19 | Una consulta de grado recupera también el contenido común de su ciclo. |
| MAC-AT-18 | MAC-19 | Una generación para primero excluye contenido exclusivo de segundo. |
| MAC-AT-19 | MAC-11, MAC-12, MAC-20 | Los contenidos sin clasificación requieren revisión y no adquieren alcance universal. |
| MAC-AT-20 | MAC-14, MAC-17 | El docente consulta el documento autorizado desde su materia. |
| MAC-AT-21 | MAC-13, MAC-15 | El planeamiento institucional publicado aparece en los grupos autorizados y compatibles. |
| MAC-AT-22 | MAC-15, MAC-19 | Los borradores institucionales quedan fuera de las referencias vigentes. |
| MAC-AT-23 | MAC-16, MAC-18 | Un planeamiento docente se aplica a varios grupos compatibles. |
| MAC-AT-24 | MAC-18, MAC-22 | El avance y los ajustes de un grupo no cambian los de otro. |
| MAC-AT-25 | MAC-13, MAC-18 | Cambiar versiones no reescribe planeamientos, evaluaciones ni registros históricos. |
| MAC-AT-26 | MAC-10, MAC-19 | RAG conserva citas con documento, versión, sección y página. |
| MAC-AT-27 | MAC-23 | No se muestran datos privados de otra institución por API, RLS, Storage, tiempo real o RAG. |
| MAC-AT-28 | MAC-22 | Asistencia, evaluaciones, notas y analítica siguen funcionando con el modelo extendido. |
| MAC-AT-29 | MAC-23 | Al revocar una asignación docente cesa el acceso correspondiente, incluidas consultas RAG y suscripciones. |
| MAC-AT-30 | MAC-24 | Las migraciones se validan sobre el esquema anterior y preservan datos y referencias. |

---

## 16. Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Complejidad excesiva del alcance | Fases independientes, MVP acotado y backlog priorizado. |
| PDF escaneados o tablas difíciles | OCR, revisión humana, pruebas con documentos reales y estados de error. |
| Respuestas incorrectas de IA | RAG con citas, evaluación, abstención y aprobación docente. |
| Filtración entre instituciones | RLS, pruebas de autorización, consultas con tenant y auditoría. |
| Costo de embeddings y LLM | Cache de documentos, deduplicación, cuotas y métricas por institución. |
| Exámenes con conectividad irregular | Autosave, reconexión, tiempo de servidor y política de contingencia. |
| Supervisión invasiva o falsos positivos | Eventos descriptivos, revisión humana y pantalla compartida opcional. |
| Cambios en reglamentos del MEP | Reglas de evaluación configurables y versionadas. |
| Datos sensibles de menores | Minimización, permisos estrictos, retención y revisión legal. |
| Diseño demasiado infantil o complejo | Pruebas de usabilidad por edades y roles, componentes adaptativos. |

---

## 17. Backlog inicial priorizado

| Prioridad | Historia de usuario |
|---|---|
| P0 | Como administrador SaaS, quiero registrar una institución y asignar su administrador. |
| P0 | Como usuario, quiero ingresar y seleccionar la institución en la que trabajo. |
| P0 | Como administrador, quiero configurar programas, niveles, materias, períodos y grupos. |
| P0 | Como institución, quiero que mis datos estén aislados de otras instituciones. |
| P0 | Como usuario, quiero elegir Light, Dark o System y conservar mi preferencia. |
| P0 | Como administrador, quiero cargar un programa curricular y ver el progreso del análisis. |
| P0 | Como coordinador, quiero revisar y publicar la estructura curricular extraída. |
| P0 | Como profesor, quiero consultar el programa con citas y generar una planificación editable. |
| P1 | Como profesor, quiero crear preguntas y publicar prácticas, quizzes y exámenes. |
| P1 | Como estudiante, quiero responder una evaluación y recuperar respuestas guardadas. |
| P1 | Como profesor, quiero registrar asistencia y calificaciones por grupo. |
| P1 | Como estudiante, quiero consultar mis resultados y materiales. |
| P1 | Como administrador, quiero consultar historial académico autorizado. |
| P2 | Como profesor, quiero ver eventos técnicos de supervisión durante un examen. |
| P2 | Como coordinador, quiero consultar cobertura curricular y tendencias. |
| P3 | Como institución, quiero habilitar supervisión visual opcional tras cumplir requisitos legales y técnicos. |

La ampliación transversal de las fases existentes se sigue con los IDs MAC y las etapas internas de §32.4.

---

## 18. Decisiones abiertas

1. ¿Cuál será la primera institución piloto: escuela, colegio académico, colegio técnico o academia? ¿Quién verificará a la autoridad rectora y con qué evidencia?
2. ¿Qué programas reales del MEP se usarán para validar la extracción curricular?
3. ¿Qué reglas de evaluación y cierres deben configurarse por modalidad?
4. ¿Cómo se gestionarán encargados legales, autorizaciones y traslados?
5. ¿Qué proveedor LLM, modelo de embeddings y presupuesto mensual se seleccionarán?
6. ¿Qué sistema de colas y proveedor de despliegue se utilizarán?
7. ¿Qué funciones se ofrecerán en planes gratuitos y de pago?
8. ¿Qué requisitos legales/institucionales condicionarán la supervisión de exámenes?
9. ¿Qué política de retención y exportación de expedientes será aplicable?
10. ¿Qué componentes del currículo global podrán compartirse según su licencia y procedencia?

La política de revisión y audiencia de planeamientos institucionales creados con el editor se sigue en **MAC-D04** (§32.3). Las reglas concretas de continuidad de evaluaciones y actividades en un traslado interno se validan según **MAC-08**.

---

## 19. Primer sprint sugerido (sin implementar todavía)

**Objetivo:** cerrar decisiones fundamentales antes de crear tablas o endpoints.

- [ ] Elegir institución y modalidad piloto.
- [ ] Redactar matriz de permisos por rol y recurso.
- [ ] Definir el modelo entidad-relación de instituciones, programas, grupos y usuarios.
- [ ] Definir estrategia de identidad del estudiante y traslados.
- [ ] Crear mapa de navegación y wireframes de tres dashboards.
- [ ] Establecer tokens Light/Dark y prototipo de componentes básicos.
- [ ] Seleccionar un PDF curricular real y definir pruebas de extracción.
- [ ] Definir criterios de aceptación y escenarios de seguridad multiinstitución.

**Entregables del sprint:** ERD v1, matriz RBAC/RLS, mapa de navegación, sistema visual inicial, historias priorizadas y plan de validación RAG.

---

## 20. Criterios de arquitectura React + FastAPI + Turborepo

1. **React/Vite es el único frontend web principal**; no utilizar Next.js, sus Server Actions, `next/image` ni configuraciones de SSR específicas de ese framework.
2. **FastAPI concentra la lógica de negocio**: autorización, reglas académicas, validación de intentos, notas, servicios RAG y API REST documentada mediante OpenAPI.
3. **Supabase presta servicios de infraestructura**, pero la autorización debe mantenerse coherente entre API, RLS, Storage y Realtime. El cliente nunca recibe claves privilegiadas.
4. **Turborepo es un orquestador**, no un reemplazo de `uv`, del gestor de procesos Python ni del sistema de despliegue.
5. **El worker no bloquea solicitudes HTTP**: ingesta de PDF de 200+ páginas, extracción, embeddings, OCR opcional y conversión de imágenes se ejecutan como trabajos persistentes, idempotentes y reintentables.
6. **Despliegue y escalamiento independientes** para frontend, API y workers; métricas y límites de recursos por servicio.
7. **Contratos tipados**: OpenAPI es la fuente de verdad para el cliente TypeScript; validar tanto en frontend (Zod) como en backend (Pydantic).
8. **Optimización medible**: WebP al 90 % como calidad objetivo, variantes dimensionadas, lazy loading, bundles divididos, consultas paginadas y monitoreo de latencia/costos.
9. **Gobernanza costarricense desde el diseño**: minimización de datos, acceso por necesidad, protección reforzada de menores, trazabilidad, conservación definida y revisión legal previa al despliegue.

## 21. Decisión arquitectónica: FastAPI frente a Node.js + Hono

**ADR-001 — Estado: aceptada para la primera versión (revisable con métricas).**

Se evaluaron dos opciones para el backend: (A) Node.js + Hono + TypeScript y (B) Python + FastAPI. **Se adopta FastAPI como único backend de negocio principal** porque EduMentor AI combina operaciones académicas con extracción de currículos MEP, análisis de tablas, OCR eventual, procesamiento de PDF extensos, recuperación RAG y posibles modelos locales. No se adopta Hono en el MVP, ni se duplican endpoints académicos entre runtimes.

| Criterio | Hono + Node.js | FastAPI + Python | Decisión |
|---|---|---|---|
| CRUD académico y contratos web | Excelente con TypeScript/Zod | Excelente con Pydantic/OpenAPI | Ambos viables |
| RAG con APIs de embeddings | Excelente | Excelente | No determina la elección |
| PDF complejo, tablas y OCR | Factible | Ecosistema especializado más amplio | Favorece Python |
| Modelos ML locales y análisis curricular | Factible con servicios externos | Integración directa más flexible | Favorece Python |
| Compartir tipos con React | Directo | Generación de cliente desde OpenAPI | Aceptable con FastAPI |
| Operación de un único backend | Sí | Sí | FastAPI evita incorporar ambos |

**Condiciones de revisión:** si la ingesta documental pasa a ser un servicio externo y la aplicación se convierte principalmente en CRUD, o si métricas de carga/costos demuestran una ventaja relevante, reconsiderar Hono mediante un ADR nuevo. No migrar por benchmarks sintéticos aislados. El rendimiento real dependerá de consultas, índices, caché, concurrencia, workers y despliegue.

### 21.1 Flujo de extremo a extremo

1. React/Vite autentica mediante Supabase Auth y envía un token válido a FastAPI.
2. FastAPI valida el JWT con configuración verificable, resuelve la membresía institucional y aplica permisos por recurso.
3. FastAPI ejecuta transacciones académicas en PostgreSQL; el aislamiento se garantiza mediante autorización en servidor y políticas RLS pertinentes, con pruebas de cruce entre instituciones.
4. Al cargar un PDF, FastAPI valida metadatos y permisos, almacena el original en Storage privado y encola un trabajo persistente.
5. El worker Python extrae texto, tablas y metadatos de página; cuando sea necesario, usa OCR; segmenta por estructura curricular y crea embeddings por fragmento.
6. pgvector almacena los vectores junto a procedencia, páginas, versión curricular, ámbito de acceso y controles de integridad.
7. Las consultas RAG filtran documentos autorizados antes de recuperar fragmentos; la respuesta incluye referencias y advierte cuando falta evidencia.
8. El docente revisa y aprueba cualquier planificación, examen o calificación propuesta por IA antes de su publicación o aplicación formal.

### 21.2 Decisiones de implementación para el monorepo

- `apps/web`: React + Vite + TypeScript, React Router, TanStack Query, Zustand solo cuando sea necesario, Zod, Tailwind, shadcn/ui y Hugeicons.
- `apps/api`: FastAPI con módulos de dominio, Pydantic, SQLAlchemy 2, Alembic, endpoints versionados (`/api/v1`), OpenAPI y pruebas pytest.
- `apps/worker`: Python + uv; tareas de ingesta, OCR, embeddings, variantes WebP y reportes; compartir código Python mediante un paquete interno versionado cuando convenga.
- `packages/api-client`: cliente TypeScript generado automáticamente desde OpenAPI, verificado en CI.
- `pnpm` y Turborepo orquestan tareas JS/TS y comandos adaptadores; `uv` resuelve y bloquea dependencias Python. Mantener lockfiles en control de versiones.
- Despliegues independientes de SPA, API y workers, con variables de entorno segregadas y secretos solo en servidor.
- Requisitos de calidad: tests unitarios/integración/E2E, migraciones revisadas, análisis estático, control de dependencias y pruebas de autorización multiinstitución en CI.

### 21.3 Requisitos no funcionales medibles

- Definir objetivos de latencia p95 para consultas académicas, límites de tamaño de PDF y tiempos máximos de procesamiento tras medir un piloto real; no prometer cifras sin pruebas.
- Medir LCP, INP y CLS en equipos escolares modestos; establecer presupuestos de bundle y transferencia de imágenes.
- Convertir imágenes rasterizadas compatibles a WebP con calidad objetivo 90 %, validando tamaño final y conservando originales cuando lo exija el caso de uso.
- Establecer límites por institución para carga documental, tokens de IA, consultas y almacenamiento; alertar sobre costos y abusos.
- Definir RPO/RTO, backups, restauración ensayada, retención, borrado y respuesta a incidentes antes de producción.
- Instrumentar trazas y métricas por solicitud, trabajo asíncrono y búsqueda RAG, sin incluir datos personales sensibles en logs.

---

## 22. Principios no negociables

1. **La institución controla sus datos.**
2. **El currículo tiene procedencia y versión verificables.**
3. **La IA asiste; las decisiones académicas formales requieren responsables humanos.**
4. **Los estudiantes y docentes merecen interfaces accesibles, claras y respetuosas.**
5. **La supervisión de exámenes debe ser proporcional y transparente.**
6. **Light y Dark son requisitos del producto, no retoques posteriores.**
7. **La seguridad multiinstitución se prueba desde el primer módulo.**
8. **El producto crece por fases, manteniendo un modelo de dominio coherente.**

---

## 23. Aula virtual unificada: actividades digitales y presenciales

### 23.1 Principio funcional

Toda tarea, proyecto, práctica, quiz o examen nace como **actividad digital** dentro del aula virtual, con un identificador único y versiones. El docente puede publicarla para entrega/resolución en línea, descargarla en PDF e imprimirla, o utilizar ambas posibilidades. **No existe selector obligatorio de modalidad** y exportar nunca publica ni asigna automáticamente la actividad.

El aula gestiona instrucciones, fechas, adjuntos, rúbricas, grupos y estudiantes asignados, evidencias, entregas, estados, comentarios, calificaciones y retroalimentación. Las actividades físicas permiten marcar entregado presencialmente, registrar observaciones y notas sin exigir un archivo digital. Los proyectos admiten entregas individuales o grupales y exposiciones presenciales.

### 23.2 Reglas de negocio

- La actividad y sus versiones son la fuente única; PDF y vista digital son representaciones de la misma versión.
- Publicación, asignación, disponibilidad de respuestas, entrega física y exportación son acciones separadas y auditables.
- Un profesor solo administra aulas/grupos asignados en la institución correspondiente; administradores tienen permisos explícitos y delimitados.
- La calificación presencial se registra en la misma actividad y expediente académico, con historial de modificaciones.
- Los cambios posteriores no alteran intentos, entregas o documentos ya emitidos: se conserva la versión aplicada.

## 24. Gobierno normativo global y plantillas institucionales

### 24.1 Jerarquía de reglas

1. **Normativa global aplicable:** documentos oficiales y lineamientos técnicos, cargados y publicados por un **administrador normativo verificado**, con procedencia, vigencia, ámbito educativo y versiones. Este rol no se asigna por mera autodeclaración de pertenencia al MEP.
2. **Plantilla institucional:** subida y administrada por un administrador de la institución; logotipo, encabezado, campos, secciones y estilo, siempre subordinados a requisitos normativos obligatorios.
3. **Contenido del docente:** preguntas, puntuaciones, instrucciones, rúbricas y recursos, sujeto a validaciones técnicas y revisión pedagógica.

La normativa se almacena **una vez a nivel de plataforma**, no una copia por institución. La selección se realiza por alcance real (nivel, modalidad, tipo de evaluación, fecha de vigencia y otras condiciones verificadas). No asumir que todas las instituciones o pruebas están sujetas a reglas idénticas. La publicación de una nueva versión no reescribe exportaciones anteriores.

### 24.2 Gestión de documentos y reglas

- `regulatory_documents`: identificador, autoridad emisora, fuente verificable, documento original, estado y trazabilidad.
- `regulatory_versions`: versión, fecha de publicación, inicio/fin de vigencia, alcance, checksum, aprobación y reemplazo.
- `regulatory_rules`: identificador, versión, tipo de regla, severidad, parámetros estructurados, evidencia/página de origen, resultado verificable.
- `institution_templates`: institución, tipo de documento, nombre, estado y creador.
- `institution_template_versions`: versión inmutable, archivo original, plantilla normalizada, campos permitidos, fecha de activación, checksum.

Los archivos DOCX/PDF aportados como plantilla requieren registro y normalización: **no** asumir que cualquier archivo puede convertirse automáticamente a una plantilla editable con fidelidad perfecta. Mantener vista previa y aprobación institucional. Los documentos cargados son datos no confiables: validar tipo/tamaño, analizar archivos, aislar conversión y evitar ejecutar macros o instrucciones contenidas en ellos.

La IA puede extraer propuestas de reglas y advertencias, pero la normativa obligatoria debe convertirse, cuando sea posible, en validaciones determinísticas **revisadas y publicadas por responsables autorizados**. La IA no certifica por sí sola cumplimiento oficial.

## 25. Motor de exportación de evaluaciones a PDF

### 25.1 Configuración inicial definida

- **Una versión** de examen (sin variante A/B por defecto).
- Papel **carta (US Letter, 8.5 × 11 pulgadas)**, salvo disposición aplicable que exija otra cosa.
- Tres documentos separados: **evaluación para estudiantes**, **solucionario restringido** y **rúbrica**.
- Exportación desde actividad guardada, incluso sin publicar.
- Plantilla institucional y normativa global seleccionadas en servidor, nunca confiando en identificadores arbitrarios del cliente.
- Si no existe rúbrica suficiente, solicitar completarla o aprobarla; no inventar criterios definitivos.

### 25.2 Flujo operativo

1. El profesor abre la actividad digital y selecciona **Exportar PDF**.
2. React solicita la configuración aplicable (`GET .../export-config`) y muestra opciones permitidas y bloqueos.
3. FastAPI verifica JWT, membresía institucional activa, permiso `assessments:export` y acceso concreto a la actividad/grupo.
4. El servidor crea una **instantánea inmutable** de la versión de evaluación, plantilla, reglas normativas y configuración de exportación.
5. Se ejecutan validaciones determinísticas (campos obligatorios, suma de puntos, numeración, formato, compatibilidad de plantilla) y advertencias pedagógicas para revisión humana.
6. Una cola persistente envía el trabajo al worker Python; el worker renderiza PDF de evaluación, solucionario y rúbrica, verifica integridad y almacena en Storage privado.
7. El profesor revisa vista previa y aprueba, cuando aplique; obtiene enlaces temporales autorizados a cada archivo.
8. Se registra auditoría de creación, validación, aprobación y descarga, con versión normativa y de plantilla exactas.

Errores normativos bloqueantes impiden **emitir como validado**; las advertencias requieren revisión documentada. Distinguir estados `pending`, `validating`, `blocked`, `generating`, `ready_for_review`, `approved`, `failed`.

### 25.3 API REST de exportaciones

| Método | Ruta (`/api/v1`) | Descripción |
|---|---|---|
| GET | `/assessments/{assessment_id}/export-config` | Plantilla y normativa resueltas; opciones permitidas |
| POST | `/assessments/{assessment_id}/exports` | Crear exportación; responde `202 Accepted` |
| GET | `/assessments/{assessment_id}/exports` | Historial de exportaciones autorizadas |
| GET | `/exports/{export_id}` | Estado, validaciones, archivos y versiones |
| GET | `/exports/{export_id}/preview` | Vista previa autorizada |
| POST | `/exports/{export_id}/approve` | Registrar revisión/aprobación autorizada |
| GET | `/exports/{export_id}/files/{file_id}/download` | Descargar archivo específico, con permisos independientes |

**Solicitud inicial:**

```json
{
  "format": "pdf",
  "paper_size": "letter",
  "variant_count": 1,
  "include_answer_key": true,
  "include_rubric": true
}
```

**Respuesta de ejemplo (`202`):**

```json
{
  "export_id": "<uuid>",
  "status": "pending",
  "status_url": "/api/v1/exports/<uuid>"
}
```

El frontend muestra progreso, errores y vista previa. La solicitud usa clave de idempotencia para evitar duplicados por reintentos. El worker utiliza cola durable, reintentos controlados, deduplicación, registro de fallos y una estrategia transaccional de publicación de trabajos (p. ej., outbox).

### 25.4 Persistencia

- `assessment_versions`: instantáneas del contenido y configuración de la evaluación.
- `assessment_exports`: institución, evaluación/versión, plantilla/versión, normativa/versión, opciones, estado, solicitante, fecha, checksum.
- `assessment_export_files`: exportación, tipo (`assessment`, `answer_key`, `rubric`), ruta privada, hash, tamaño y metadatos.
- `assessment_validation_results`: exportación, regla/version, severidad, resultado, mensaje y evidencia.
- `assessment_export_audit_logs`: actor, institución, acción, instante y contexto mínimo.

El solucionario requiere autorización específica y jamás debe quedar incluido por defecto en un archivo o enlace accesible a estudiantes. El acceso a Storage debe ser privado, mediante validación previa y enlaces de corta duración; una URL temporal filtrada sigue siendo reutilizable durante su vigencia.

## 26. Preguntas multimedia: imágenes, audio y video

### 26.1 Modelo de contenido

Una versión de pregunta puede contener múltiples bloques ordenados de texto, imágenes, audios y videos. Cada recurso tiene propósito (enunciado, apoyo, estímulo, respuesta), posición, texto alternativo/transcripción cuando corresponda, estado de procesamiento y metadatos. Soportar formatos autorizados, tamaños máximos, duración, inspección MIME real, análisis de seguridad, conversión/transcodificación y miniaturas. Para imágenes compatibles, WebP con calidad objetivo 90 %, sin aumentar innecesariamente el tamaño.

El archivo original se guarda en Supabase Storage privado, referenciado por identificador; el cliente no elige rutas arbitrarias. Las versiones de preguntas conservan referencias inmutables a los recursos publicados. Los archivos se sirven con autorización por institución, recurso y contexto.

### 26.2 Configuración inicial de audio

**Caso obligatorio:** audio de inglés con **5 reproducciones máximas por estudiante, por intento y por recurso**, `allow_pause=true` y `allow_seek=false` como configuración de ejemplo. El docente puede configurar límites para otros recursos y evaluaciones, con validaciones y reglas de accesibilidad.

- Iniciar un audio desde el comienzo consume **una reproducción**.
- Pausar no consume otra; reanudar la **misma sesión vigente** tampoco.
- Repetir desde el comienzo abre una nueva sesión y consume otra reproducción.
- Actualizar la página no reinicia el contador; un nuevo intento autorizado obtiene su propio contador.
- No se permiten sesiones concurrentes para el mismo recurso/intento; una sesión activa se reanuda o cierra antes de otra.
- Las condiciones se congelan al iniciar el intento; cambios del profesor no afectan intentos activos salvo excepción autorizada y auditada.
- Fallos de red o reproducción deben poder recuperarse con política definida para no penalizar injustamente al estudiante; las excepciones por accesibilidad se gestionan con autorización y auditoría.
- **Limitación honesta:** la web puede contar inicios autorizados, pero no impedir totalmente grabaciones, capturas o reproducción fuera de la plataforma después de recibir el contenido.

### 26.3 Modelo relacional

| Entidad | Campos/relaciones principales |
|---|---|
| `media_assets` | `id`, `institution_id`, `storage_path`, `media_type`, `mime_type`, `size_bytes`, `duration_ms`, `checksum`, `status`, `created_by` |
| `question_media` | `id`, `question_version_id`, `media_asset_id`, `position`, `purpose`, `alt_text`, `transcript_ref` |
| `media_playback_policies` | `question_media_id`, `max_plays`, `allow_pause`, `allow_seek`, `session_ttl_seconds` |
| `attempt_media_allowances` | `id`, `institution_id`, `attempt_id`, `question_media_id`, `max_plays_snapshot`, `plays_used`, `extra_plays`, UNIQUE `(attempt_id, question_media_id)` |
| `attempt_media_sessions` | `id`, `allowance_id`, `play_number`, `idempotency_key`, `status`, `started_at`, `expires_at`, `completed_at`, `last_position_ms` |
| `media_playback_events` | `id`, `session_id`, `event_type`, `occurred_at`, `metadata` |
| `media_playback_exceptions` | `id`, `allowance_id`, `granted_by`, `extra_plays`, `reason`, `created_at` |

**Integridad:** claves foráneas y, cuando proceda, claves compuestas para asegurar coincidencia de `institution_id` y pertenencia de intentos/recursos; checks de límites no negativos; unicidad `(allowance_id, play_number)` y `(allowance_id, idempotency_key)`; índices por intento, recurso y expiración. `attempt_media_allowances` se crea a partir de la versión congelada de evaluación, no de valores arbitrarios del frontend.

**Concurrencia:** iniciar una reproducción dentro de una transacción PostgreSQL con `SELECT ... FOR UPDATE` sobre la fila de allowance, verificar propietario del intento y su estado, comprobar idempotencia, validar `plays_used < max_plays_snapshot + extra_plays`, incrementar exactamente una vez y crear la sesión. Reintentos con la misma clave devuelven la sesión original sin consumir otra reproducción. Bloquear o resolver sesiones activas antes de abrir otra. Registrar eventos sin exponer datos sensibles innecesarios.

### 26.4 API REST de multimedia

| Método | Ruta (`/api/v1`) | Propósito |
|---|---|---|
| POST | `/media/uploads` | Solicitar subida segura de archivo |
| POST | `/questions/{question_id}/media` | Asociar archivo a versión editable |
| PATCH | `/question-media/{question_media_id}/policy` | Configurar reproducción docente |
| DELETE | `/question-media/{question_media_id}` | Desasociar de borrador autorizado |
| GET | `/attempts/{attempt_id}/media/{question_media_id}/status` | Estado y reproducciones restantes |
| POST | `/attempts/{attempt_id}/media/{question_media_id}/sessions` | Consumir una reproducción e iniciar sesión |
| POST | `/media-sessions/{session_id}/pause` | Pausar sin nuevo consumo |
| POST | `/media-sessions/{session_id}/resume` | Reanudar misma sesión |
| POST | `/media-sessions/{session_id}/complete` | Finalizar sesión |
| POST | `/media-sessions/{session_id}/access` | Autorizar entrega temporal del medio |

**Política docente:**

```json
{
  "max_plays": 5,
  "allow_pause": true,
  "allow_seek": false,
  "session_ttl_seconds": 300
}
```

El TTL de 300 segundos es solo ilustrativo: se debe calcular según duración del recurso, pausas permitidas y adecuaciones educativas. Si la sesión vence durante una pausa, la experiencia debe explicar cómo solicitar recuperación o una excepción autorizada.

**Inicio de reproducción:** `POST /api/v1/attempts/{attempt_id}/media/{question_media_id}/sessions` con JWT y `Idempotency-Key` UUID. Responder `session_id`, `play_number`, `plays_used`, `plays_remaining`, `expires_at`, `allow_pause`, `allow_seek`. Al agotarse el límite, devolver `409` con código `PLAYBACK_LIMIT_REACHED`; acceso no autorizado `403` o `404` según política anti-enumeración.

### 26.5 Entrega de audio y controles reales

Una URL firmada de Supabase Storage no asegura cinco reproducciones: el cliente puede reutilizarla mientras siga válida. Para una **primera versión**, URLs efímeras + contador de inicios autorizados y documentación explícita de esa limitación. Para control más fuerte, un servicio de streaming/proxy valida la sesión y controla solicitudes de segmentos/rangos, con coste operativo adicional. Ninguna opción garantiza imposibilidad de grabación local.

El reproductor React usa una máquina de estados (`idle`, `authorizing`, `playing`, `paused`, `completed`, `expired`, `error`), sincroniza el contador desde FastAPI, conserva identificador de sesión para reanudación y evita permitir nuevas reproducciones solo por estado local. La posición del cliente no es prueba suficiente de progreso: el backend aplica límites temporales y transiciones autorizadas.

### 26.6 Exportación PDF de contenido multimedia

- **Imagen:** incrustar imagen optimizada con calidad de impresión suficiente y texto alternativo cuando proceda.
- **Audio:** incluir instrucciones, referencia y, si está autorizado, QR a un reproductor protegido; opcionalmente el profesor reproduce el audio en el aula. El límite digital de cinco reproducciones **no se impone automáticamente** a una sesión presencial: puede aparecer como instrucción para el docente.
- **Video:** miniatura, descripción y referencia/QR autorizado; el video no se incrusta como reproducción dentro del papel.
- Los QR no enlazan a objetos privados sin autorización ni permiten acceso ilimitado al solucionario.
- La plantilla institucional y las reglas globales siguen rigiendo la composición del documento; el docente revisa el resultado final.

## 27. Seguridad y permisos de las nuevas funciones

Autorización obligatoria: **JWT válido + membresía institucional activa + rol/permiso por institución + relación con aula/evaluación/recurso + estado de la operación**. El frontend solo presenta opciones; FastAPI impone las reglas. Aplicar RLS en PostgreSQL cuando la identidad/rol de conexión lo permita realmente; conexiones privilegiadas que omiten RLS requieren controles estrictos en el backend.

Permisos sugeridos: `assessments:export`, `assessments:approve_export`, `assessments:download_answer_key`, `questions:manage_media`, `media:upload`, `media:configure_playback`, `attempts:play_media`, `regulations:publish`, `institution_templates:manage`, `media:grant_exception`. Roles institucionales no equivalen a permisos globales normativos.

Auditar cambios de políticas, excepciones, publicación normativa, aprobación de documentos y descargas sensibles. Aplicar rate limiting, validación de archivos, controles de tamaño, CSP/CORS correctos, manejo de expiración y eliminación según retención aprobada. Revisar Ley 8968, derechos de menores y accesibilidad aplicable antes de producción.

## 28. Pruebas, fases y criterios de aceptación

### 28.1 Pruebas críticas

1. Dos peticiones concurrentes cuando queda una sola reproducción: **solo una autorizada**.
2. Cinco inicios consumidos; sexto inicio rechazado, incluso después de recargar o cambiar de dispositivo.
3. Pausar/reanudar sesión vigente sin consumir nueva reproducción.
4. Reintentar el mismo request/idempotency key sin doble consumo.
5. Acceso a intento ajeno, institución ajena, audio no asignado o sesión vencida: denegado.
6. Desconexión durante reproducción: recuperación controlada y registro de evento.
7. Cambio de límite docente: intentos iniciados conservan instantánea.
8. Evaluación no publicada exportable; exportación **no publica** actividad.
9. PDF carta contiene preguntas, imágenes y referencias multimedia correctas; solucionario y rúbrica separados.
10. Plantilla y normativa correctas según institución, ámbito y vigencia; errores bloqueantes detienen emisión validada.
11. Estudiante no puede descargar solucionario ni acceder a Storage privado por URL de otro usuario.
12. Versiones emitidas conservan contenido, plantilla, normativa y hash aun tras cambios posteriores.

### 28.2 Implementación incremental

- **Fase A — Dominio y permisos:** tablas/migraciones Alembic, membresías, roles, relaciones, versiones de evaluación y políticas RLS verificadas.
- **Fase B — Editor multimedia:** subida segura, metadatos, vista previa, asociación de recursos y configuración de audio.
- **Fase C — Reproducción:** transacciones, idempotencia, sesiones, reproductor React y pruebas de concurrencia.
- **Fase D — Gobierno documental:** carga/verificación normativa global, plantillas institucionales, versionado y reglas aprobadas.
- **Fase E — PDF:** worker, validaciones, vista previa, aprobación, Storage privado, auditoría y descargas separadas.
- **Fase F — Endurecimiento:** pruebas E2E, accesibilidad, carga, desconexiones, retención y revisión de cumplimiento.

### 28.3 Decisiones pendientes

- Verificar fuentes oficiales concretas del MEP y convertir sus requisitos en reglas aprobadas, sin presumir su alcance.
- Definir motor de plantillas (HTML/CSS→PDF o ReportLab) según pruebas de fidelidad con formatos reales.
- Decidir entrega de audio con URL temporal (control parcial) o streaming protegido (control más fuerte).
- Determinar políticas de pausa prolongada, fallos técnicos, ajustes de accesibilidad y excepciones.
- Precisar quién puede aprobar exportaciones y cómo se registra su conformidad.

---

**Alcance incorporado en v4.1 — React + FastAPI + Supabase + Turborepo; aula virtual unificada, exportación PDF y evaluaciones multimedia.**

---

## 29. Gobierno institucional: MEP, INA y organizaciones independientes (decisión v4.2)

### 29.1 Principio de gobierno y alcance

EduMentor AI es una plataforma **multi-organización y multiinstitución**. No debe suponer que todas las instituciones pertenecen al MEP ni que una autoridad MEP puede administrar instituciones de otros entes. Se distinguen **organización rectora**, **institución educativa** y **sede**. Una organización rectora puede supervisar varias instituciones; una institución pertenece a una organización rectora activa en el modelo inicial. Si se necesita dependencia compartida o múltiples entes, se revisará el modelo antes de implementarlo.

- **MEP:** los centros educativos se crean por una **autoridad MEP verificada** con permiso de alta institucional y alcance apropiado. En el modelo territorial de §34, el circuito vincula al centro con su regional. El permiso de designación inicial es independiente y el equipo administrativo se gestiona mediante permisos institucionales.
- **Dirección institucional:** el director puede **crear o invitar, asignar roles delegables, modificar, suspender y revocar** al personal administrativo de su propia institución. Puede delegar facultades específicas, pero no crear otros directores, modificar el ente rector, crear instituciones o adjudicarse permisos globales salvo procedimiento expresamente autorizado.
- **INA y otras entidades:** se configura una organización rectora **no MEP**, por ejemplo INA, con sus propios administradores de organización autorizados para crear sus instituciones y designar responsables. **No se presupone que INA esté subordinado al MEP** ni se le aplican automáticamente lineamientos específicos MEP.
- **Instituciones privadas, academias y organizaciones independientes:** alta por solicitud con validación de identidad, titularidad y aprobación de la plataforma o por administrador de una organización previamente verificada; posteriormente se designa un director o responsable institucional. No existe autocreación ilimitada de instituciones ni atribución automática de rol director.
- La figura «altos mandos del MEP» es un **perfil funcional del producto**, no una afirmación sobre la estructura legal o competencias reales del ministerio. Su habilitación exige acuerdos, verificación de identidad y autorización formal. Hasta contar con ello, los perfiles MEP y el onboarding oficial permanecen en modo piloto o deshabilitados.

### 29.2 Jerarquía de actores y permisos

| Actor | Alcance | Acciones permitidas | Restricciones |
|---|---|---|---|
| Operador SaaS | Plataforma | Verificar organizaciones, resolver incidencias técnicas, gestionar configuraciones | No se presume acceso a expedientes; acceso excepcional auditado |
| Autoridad MEP verificada | Organización MEP y jurisdicción asignada | Registrar centros, designar dirección o gestionar estados, según permisos aprobados | Acceso limitado al ámbito, propósito y operación autorizados. Véase §34. |
| Administrador de organización no MEP | Organización propia | Crear instituciones autorizadas, designar director, gestionar organización | No obtiene facultades MEP ni acceso transversal injustificado |
| Director | Una institución por membresía | Gestionar administrativos, roles delegables, sedes y operaciones institucionales | No cambia organización rectora, no eleva permisos más allá de su autoridad |
| Administrativo delegado | Institución y recursos asignados | Gestión de matrículas, horarios, personal o reportes según permisos | No puede conceder permisos superiores a los propios/delegables |
| Profesor / estudiante / encargado | Recursos vinculados | Acceso académico definido por asignaciones | Sin administración institucional por defecto |

Una misma persona puede ser director de una institución y profesor de otra: **las membresías, ámbitos y permisos se evalúan por separado**. Los roles de organización no equivalen a roles institucionales. Separar también **autoridad de creación institucional** de **administrador normativo global**: publicar lineamientos requiere un permiso distinto y proceso de revisión.

### 29.3 Ciclo de vida de instituciones y personal

**Alta MEP:** (1) organización MEP verificada y autoridad autenticada; (2) comprobar permiso y alcance; (3) validar código oficial institucional cuando exista fuente autorizada, evitar duplicados y, al activar la jerarquía territorial, verificar el circuito; (4) crear institución en `pending_setup`; (5) invitar/designar director inicial con el permiso correspondiente; (6) director acepta y activa su membresía; (7) institución pasa a `active` tras las verificaciones aplicables. El director o el personal institucional habilitado crea o invita al equipo administrativo según sus permisos. La creación y designación se auditan por separado.

**Alta no MEP:** (1) organización rectora existente y verificada, o solicitud de alta de organización; (2) validación documental y aprobación; (3) administrador autorizado crea institución; (4) designación del director/responsable; (5) invitaciones y activación. El flujo no requiere intervención de una autoridad MEP.

**Gestión del personal:** invitación por correo o identificación autorizada, token de un solo uso con expiración, aceptación por usuario autenticado, creación/activación de membresía, asignación de roles permitidos y registro de `granted_by`. El director puede editar o revocar administrativos, pero debe impedirse que elimine el **último director activo** sin transferencia aprobada. Desactivar membresías revoca acceso efectivo de forma inmediata, incluso si el JWT aún es válido: comprobar estado de membresía en servidor o mecanismo de invalidación equivalente.

**Estados:** organización `pending_verification`, `active`, `suspended`; institución `pending_setup`, `active`, `suspended`, `archived`; invitación `pending`, `accepted`, `expired`, `revoked`; membresía `invited`, `active`, `suspended`, `revoked`. Prohibir borrado físico de instituciones con expedientes; aplicar archivado y retención aprobada.

### 29.4 Modelo de datos adicional (PostgreSQL)

| Entidad | Campos esenciales / reglas |
|---|---|
| `governing_organizations` | `id`, `name`, `organization_type` (`MEP`, `INA`, `PRIVATE`, `OTHER`), `verification_status`, `status`, `created_at`; tipo no concede permisos por sí solo |
| `organization_memberships` | `id`, `organization_id`, `user_id`, `status`, `scope`, `verified_by`; UNIQUE lógico por organización/usuario |
| `organization_roles` y `organization_membership_roles` | Permisos y roles de organización; alcance jurisdiccional opcional, sin usar roles globales implícitos |
| `institutions` (ampliación) | `governing_organization_id` FK, `institution_type`, `official_code` nullable, `status`, `created_by`, `created_at`; índice único de código oficial cuando aplique y esté validado |
| `institution_creation_requests` | `id`, `requester_id`, `organization_id` nullable, `proposed_name`, `evidence_ref`, `status`, `reviewed_by`, `reviewed_at` |
| `institution_director_assignments` | `id`, `institution_id`, `membership_id`, `starts_at`, `ends_at`, `appointed_by`; trazabilidad de cambios de dirección |
| `institution_staff_invitations` | `id`, `institution_id`, `email_normalized`, `invited_by`, `role_set`, `token_hash`, `expires_at`, `status`; no almacenar token en claro |
| `role_grants` | `id`, `grantor_membership_id`, `grantee_membership_id`, `role_id`, `granted_at`, `revoked_at`, `reason`; evidencia de delegación |
| `institution_lifecycle_events` | `id`, `institution_id`, `actor_id`, `event_type`, `old_status`, `new_status`, `created_at`, `metadata` |

Definir FKs compuestas o validaciones transaccionales que garanticen que director, invitaciones, membresías y concesiones pertenecen a la **misma institución**; las autoridades de organización deben pertenecer a la organización rectora correspondiente. Usar UUID, timestamps UTC, restricciones únicas, índices y migraciones Alembic. Evitar duplicar usuarios: identidad global con membresías contextualizadas.

### 29.5 API FastAPI propuesta

| Método | Ruta | Permiso y comportamiento |
|---|---|---|
| `POST` | `/api/v1/organizations/requests` | Solicitar alta de organización no MEP, sujeto a verificación |
| `POST` | `/api/v1/organizations/{org_id}/institutions` | `institutions:create` en organización y alcance autorizado; para MEP solo autoridad MEP verificada |
| `GET` | `/api/v1/organizations/{org_id}/institutions` | Listado filtrado por organización y alcance |
| `POST` | `/api/v1/institutions/{id}/director-invitations` | Designación inicial por autoridad rectora o transferencia formal autorizada |
| `POST` | `/api/v1/institutions/{id}/staff-invitations` | Director o delegado con `staff:invite` y roles delegables |
| `POST` | `/api/v1/invitations/{token}/accept` | Aceptación autenticada; token de un uso y expiración |
| `GET` | `/api/v1/institutions/{id}/staff` | `staff:read` con alcance institucional |
| `PATCH` | `/api/v1/institutions/{id}/staff/{membership_id}` | `staff:manage`, solo roles y cambios delegables |
| `POST` | `/api/v1/institutions/{id}/staff/{membership_id}/revoke` | `staff:revoke`, prohibición de eliminar último director |
| `POST` | `/api/v1/institutions/{id}/director-transfer` | Flujo separado con aceptación, autorización y auditoría reforzada |
| `GET` | `/api/v1/institutions/{id}/audit-events` | Auditoría institucional para personal autorizado |

Los endpoints deben exigir JWT válido, pertenencia activa, permisos, alcance de organización, propiedad del recurso y estado compatible. La verificación de «autoridad MEP» no se basa en dominio de correo ni en selección de rol desde el cliente. La creación debe ser idempotente para evitar duplicados. Las invitaciones no deben revelar si un correo ya existe en el sistema.

### 29.6 Interfaces React

- **Consola de autoridad rectora:** instituciones bajo su alcance, alta institucional, designación de director, solicitudes, suspensiones y auditoría.
- **Panel del director:** equipo administrativo, invitaciones pendientes, asignación de permisos, historial de cambios, sedes y configuración institucional.
- **Panel de administración delegada:** únicamente los módulos concedidos.
- **Onboarding no MEP:** solicitud de organización, estado de verificación, alta institucional y designación de responsable.
- Todas las vistas utilizarán Roboto, Hugeicons existente, shadcn/ui, `i18next/react-i18next` (`es-CR`, `en`), accesibilidad WCAG 2.2 AA como objetivo y temas Light/Dark/System. Las pantallas no sustituyen la autorización FastAPI.

### 29.7 Pruebas de aceptación

1. Una autoridad MEP verificada crea una escuela MEP y designa a su director.
2. El director invita, modifica y revoca a un administrativo de su institución.
3. Una autoridad MEP no puede crear ni administrar una institución INA sin una autorización independiente.
4. Un administrador INA autorizado puede crear una institución INA sin depender de MEP.
5. Una academia independiente requiere verificación antes de crear y activar su institución.
6. Un administrativo no puede concederse rol director ni permisos que su delegador no pueda otorgar.
7. No se puede revocar al último director sin transferencia autorizada.
8. Usuarios con membresías en dos instituciones no pueden acceder a recursos de una mediante identificadores de la otra.
9. Una invitación vencida, reutilizada o revocada no puede activar membresías.
10. La revocación de un miembro bloquea el acceso aunque conserve un JWT aún vigente.

---

## 30. Ajustes de arquitectura, calidad y alcance inicial (decisión v4.2)

### 30.1 Arquitectura backend definitiva

Se adopta **monolito modular por dominios + arquitectura por capas + POO selectiva**, sin Clean Architecture rígida ni microservicios iniciales. FastAPI expone routers delgados; `service.py` coordina negocio y autorizaciones; `repository.py` encapsula persistencia; `models.py` define SQLAlchemy 2; `schemas.py` usa Pydantic v2; `dependencies.py` compone dependencias; `policies.py` implementa reglas contextuales. Agregar estos archivos **solo cuando el módulo los requiera**. `core/` incluye configuración, seguridad, excepciones y logging; `shared/` contiene contratos transversales justificados. Preferir composición sobre herencia y funciones puras para cálculos simples.

La transacción se controla en el límite del caso de uso (unidad de trabajo o dependencia explícita), no mediante `commit()` arbitrarios en repositorios. Para creación de instituciones, designaciones, calificaciones y consumo de reproducciones usar transacciones, bloqueo o restricciones según concurrencia. Integración con Supabase Auth: validar firma, audiencia, emisor y expiración del JWT; validar membresía activa y permisos en base de datos; comprobar efectivamente RLS bajo el tipo de conexión utilizado.

### 30.2 Trabajo asíncrono y eventos

Mantener `apps/worker` para extracción curricular, embeddings, procesamiento multimedia y exportaciones PDF. Utilizar cola **persistente** y trabajos idempotentes, reintentos acotados, estados explícitos y patrón outbox transaccional cuando el cambio en BD y la publicación del trabajo deban coordinarse. No usar `BackgroundTasks` de FastAPI como garantía única de ejecución de tareas críticas.

### 30.3 Calidad, seguridad y observabilidad desde el primer sprint

- Alembic para cada cambio de esquema; políticas de migración y rollback/forward fix.
- `pytest` + pruebas de integración FastAPI/PostgreSQL; `Vitest` + React Testing Library; Playwright para flujos críticos de alta, permisos, evaluaciones y audio.
- Ruff, Pyright (o mypy), ESLint, TypeScript estricto y CI en GitHub Actions con pruebas y controles de calidad.
- Logs estructurados, `request_id`, trazas de jobs, auditoría de cambios sensibles y métricas de errores/latencia; nunca registrar tokens, respuestas correctas ni datos personales innecesarios.
- Backups, restauración ensayada, cifrado en tránsito, secretos fuera del repositorio, límites de carga y tasa, antivirus/validación de multimedia y políticas de retención.
- Presupuestos por organización/institución para IA, almacenamiento, PDFs y procesamiento; medición de uso y cuotas sin afectar injustamente actividades académicas críticas.
- Cumplimiento de privacidad y protección de menores sujeto a revisión jurídica aplicable, sin asumir certificación automática.

### 30.4 Convenciones frontend consolidadas

Roboto; Hugeicons ya instalado (sin añadir biblioteca duplicada); Tailwind/shadcn con tokens semánticos; `i18next` + `react-i18next` (`es-CR` y `en`); `ThemeProvider` con `light`, `dark`, `system` y persistencia; WCAG 2.2 AA como objetivo. TanStack Query administra estado remoto; Zustand solo para estado global cliente genuino; React Hook Form + Zod para formularios. Formularios y errores accesibles, navegación por teclado, contraste y movimiento reducido. Contenido pedagógico del docente no se traduce automáticamente.

### 30.5 MVP y secuencia de entrega revisados

1. **Fundamentos:** Turborepo/pnpm/uv, CI, base visual, i18n, temas, PostgreSQL y Alembic.
2. **Gobierno e identidad:** organizaciones rectoras, verificación, instituciones, designación de director, personal administrativo, membresías, permisos y auditoría.
3. **Gestión académica mínima:** períodos, materias, grupos, docentes, estudiantes y matrícula.
4. **Primer flujo completo:** profesor crea actividad digital, la asigna, estudiante entrega o profesor registra entrega física, calificación y consulta de resultados.
5. **Evaluaciones:** preguntas versionadas, multimedia (audio 5 reproducciones por intento con pausa), rúbricas, exportación PDF carta con solucionario separado.
6. **IA y RAG:** fuentes autorizadas, procedencia, revisión docente y presupuestos de uso.
7. **Ampliaciones:** supervisión opcional, analítica avanzada, automatizaciones y despliegue a más organizaciones.

**Criterio de salida del MVP inicial:** una organización autorizada puede crear una institución y designar director; el director gestiona administrativos; se crean grupos y matrículas; un profesor asigna una actividad y registra una calificación; los datos de otras instituciones permanecen inaccesibles. IA y RAG no son requisito para validar este primer flujo.

### 30.6 Decisiones aún por confirmar

- Convenio, validación de autoridad y alcance real de usuarios MEP antes de habilitar altas oficiales.
- Quién verifica y aprueba organizaciones no MEP, qué documentos son necesarios y quién resuelve disputas.
- Para el MEP, el alcance territorial se define en §34. La posible necesidad de jerarquías distintas para otros entes queda abierta.
- Proceso legal y operativo de cambio de director, ausencia de director y recuperación institucional.
- Lineamientos aplicables por tipo de institución: no aplicar normativa MEP a INA o academias por defecto.
- Tecnología definitiva de cola, despliegue, backups, límites comerciales y proveedor de IA.


---

## 31. Decisiones de gobierno institucional consolidadas (v4.3)

Esta sección **amplía y precisa** las secciones 29 y 30; en caso de conflicto, prevalecen estas reglas. No presupone convenios vigentes ni atribuciones legales de personas concretas: las autoridades deben ser verificadas y habilitadas por los procedimientos aplicables.

### 31.1 Separación estricta: administración de organizaciones vs. autoridad normativa

**Principio:** poder registrar una institución o nombrar un director **no** concede poder para publicar normas curriculares, ni viceversa. Los permisos se asignan por ámbito y por función, sin roles globales implícitos.

| Permiso | Alcance | Operación permitida | Restricción |
|---|---|---|---|
| `institutions:create` | Organización rectora + jurisdicción delegada | Registrar institución dependiente | No crear fuera del ámbito ni publicar normativa |
| `institutions:assign_director` | Institución bajo organización autorizada | Iniciar designación o sucesión de director | Requiere validación, aceptación y auditoría |
| `organization:manage_members` | Organización rectora | Gestionar miembros y delegaciones organizacionales | No otorga acceso automático a expedientes ni normativa |
| `regulations:draft` | Autoridad normativa + ámbito regulatorio | Proponer reglas y versiones | No equivale a publicar |
| `regulations:review` | Autoridad normativa + ámbito regulatorio | Revisar y aprobar contenido propuesto | Separación de funciones cuando sea requerida |
| `regulations:publish` | Autoridad normativa verificada + ámbito regulatorio | Publicar versión aprobada de lineamientos | No autoriza crear instituciones ni modificar notas |
| `institutions:suspend` | Autoridad rectora o plataforma según procedimiento | Restringir operación institucional | Motivo, evidencia, notificación y trazabilidad |
| `institutions:archive` | Autoridad competente según política aprobada | Archivar institución | Retención y preservación de expedientes |

- **MEP:** autoridades MEP verificadas con permisos organizacionales podrán registrar escuelas/colegios de su ámbito y designar director; solo autoridades normativas específicamente habilitadas podrán publicar lineamientos MEP.
- **INA:** sus autoridades administran las instituciones de su organización y, cuando corresponda, sus propios documentos normativos; no heredan permisos MEP.
- **Academias y otros entes:** pueden gestionar sus centros bajo su organización verificada; solo se les aplican normas pertinentes a su ámbito y acuerdos.
- **Operador SaaS:** administra infraestructura y flujos de verificación; no se convierte automáticamente en autoridad curricular ni obtiene lectura indiscriminada de expedientes.
- Cada asignación registra `granted_by`, alcance, vigencia, evidencia de autorización y revocación; se prohíbe la autoelevación de privilegios. Para acciones de alto impacto, exigir autenticación reforzada y revisión de dos personas cuando la política lo determine.

### 31.2 Sucesión, ausencia y reemplazo del director

**Flujo formal de transferencia:**

1. Una autoridad rectora con `institutions:assign_director` inicia la solicitud sobre una institución de su ámbito, con motivo, fecha efectiva y candidato.
2. El sistema comprueba la identidad y elegibilidad del candidato, la institución, las incompatibilidades y el permiso vigente de quien solicita.
3. Se envía una invitación de un solo uso con vencimiento. El candidato acepta mediante sesión autenticada y, para acciones sensibles, autenticación reforzada.
4. La autoridad habilitada confirma la designación; la operación transaccional cierra el nombramiento anterior y activa el nuevo, con fechas no superpuestas según la política de dirección.
5. Se revisan los permisos del director saliente, se revocan las facultades administrativas que dependían de su cargo y se invalidan sesiones o accesos sensibles cuando corresponda.
6. Se genera auditoría inmutable: iniciador, aprobador, candidato, motivo, evidencia, fechas, roles antes/después y notificaciones.

**Invariantes:**

- El director puede administrar a su equipo administrativo, pero no nombrarse sucesor ni conceder `institutions:assign_director` sin una delegación formal expresa.
- No permitir la eliminación/revocación del **último director activo** mediante el flujo ordinario de personal. Una transferencia aprobada o un procedimiento excepcional de recuperación son las únicas vías.
- Para jubilación, fallecimiento, suspensión, ausencia prolongada o pérdida de acceso, una autoridad rectora competente activa un procedimiento de **recuperación institucional** con verificación reforzada, responsables, plazo y registro de decisiones. Puede designar un encargado temporal con facultades limitadas y vencimiento.
- Los cambios de dirección **no** alteran la propiedad institucional de grupos, notas, documentos, historiales ni auditorías; las acciones históricas siguen atribuidas al usuario original.
- Si la organización carece temporalmente de una autoridad válida, se eleva a revisión del operador/órgano competente conforme al contrato y la política aplicable; no se concede control automáticamente a quien lo solicite.

**Entidades sugeridas:** `director_transfer_requests` (`id`, `institution_id`, `requested_by`, `candidate_user_id`, `reason`, `status`, `effective_at`, `expires_at`, `approved_by`, `approved_at`), `institution_director_assignments` (historial de períodos), `institution_recovery_cases` (evidencias y resoluciones), `security_audit_events`.

**Estados de transferencia:** `requested → awaiting_acceptance → awaiting_approval → approved → executed`; alternativas `rejected`, `expired`, `cancelled`. No se considera efectivo el cambio antes de `executed`.

### 31.3 Ciclo de vida institucional y reglas operativas

| Estado | Entrada típica | Operaciones permitidas | Restricciones |
|---|---|---|---|
| `pending_setup` | Alta verificada, pendiente de director/configuración | Invitaciones, configuración inicial y verificación | Sin operación académica ordinaria hasta activación |
| `active` | Director aceptó y controles mínimos completos | Operación académica normal según roles | Todas las acciones sujetas a permisos y auditoría |
| `suspended` | Incidente, incumplimiento o decisión competente | Consulta/descarga mínima autorizada, resolución de incidencias, recuperación | Bloquear nuevas matrículas, evaluaciones y cambios sensibles según motivo; no borrar registros |
| `archived` | Cierre formal o baja institucional aprobada | Acceso histórico limitado y exportaciones autorizadas | Sin nuevas actividades ni cambios académicos ordinarios |

Transiciones autorizadas: `pending_setup → active`; `active → suspended`; `suspended → active` tras resolución; `active/suspended → archived` mediante cierre formal. Una reapertura desde `archived` **no** será automática: requerirá procedimiento específico y nueva autorización. Toda transición exige motivo, actor, fecha, ámbito, verificación de permiso y evento de auditoría.

- Una suspensión no revoca automáticamente el derecho a recuperar expedientes ni elimina datos. Definir accesos mínimos según fundamento legal, contrato, privacidad y continuidad educativa.
- Mantener historial de períodos, estudiantes, calificaciones, documentos, PDFs emitidos, versiones de normativa y auditorías conforme a una política de retención aprobada; evitar `DELETE CASCADE` destructivo sobre expedientes.
- Para cierre institucional, prever exportación autorizada y eventual traslado de expedientes mediante procedimiento validado; **nunca** fusionar registros de estudiantes entre instituciones por coincidencia de nombres.
- Las transiciones se aplican en backend y base de datos; deshabilitar botones en React es solo una ayuda de interfaz.

**Entidades sugeridas:** `institution_status_history` (`institution_id`, `from_status`, `to_status`, `reason`, `actor_id`, `approved_by`, `occurred_at`, `evidence_ref`), `institution_reactivation_requests`, `institution_archival_cases`.

### 31.4 Endpoints FastAPI nuevos o precisados

| Método | Ruta | Autorización y comportamiento |
|---|---|---|
| `POST` | `/api/v1/institutions/{id}/director-transfers` | Autoridad rectora con `institutions:assign_director`; crea solicitud, no cambia aún el director |
| `GET` | `/api/v1/institutions/{id}/director-transfers/{transfer_id}` | Consulta por actores autorizados, sin filtrar datos sensibles innecesarios |
| `POST` | `/api/v1/director-transfers/{id}/accept` | Candidato autenticado acepta invitación vigente |
| `POST` | `/api/v1/director-transfers/{id}/approve` | Aprobador autorizado; separación de funciones según política |
| `POST` | `/api/v1/director-transfers/{id}/execute` | Ejecución idempotente y transaccional, con bloqueo de nombramientos concurrentes |
| `POST` | `/api/v1/institutions/{id}/recovery-cases` | Inicia recuperación excepcional con evidencia y revisión reforzada |
| `POST` | `/api/v1/institutions/{id}/suspend` | `institutions:suspend`; motivo obligatorio y controles de alcance |
| `POST` | `/api/v1/institutions/{id}/reactivate` | Autoridad habilitada y resolución documentada |
| `POST` | `/api/v1/institutions/{id}/archive` | `institutions:archive`; verifica cierre y retención |
| `GET` | `/api/v1/institutions/{id}/status-history` | Historial accesible solo a autoridades autorizadas |
| `POST` | `/api/v1/regulatory-versions/{id}/publish` | `regulations:publish` y aprobación normativa previa, independiente de permisos institucionales |

**Contratos:** usar UUID, Pydantic v2, errores estructurados, claves de idempotencia para operaciones sensibles, transacciones SQLAlchemy 2, auditoría y `409 Conflict` para transiciones inválidas. No aceptar `organization_id`, permisos ni identidad del aprobador como fuente confiable si pueden derivarse de la sesión y el recurso.

### 31.5 Reglas de integridad, seguridad y pruebas

- `organization_memberships` y `institution_memberships` separadas; permisos con `scope_type`, `scope_id`, vigencia y delegador. Resolver pertenencia, rol, permiso, relación con recurso y estado institucional **en cada operación sensible**.
- Claves foráneas y restricciones de unicidad para impedir asignaciones cruzadas y nombramientos solapados; transacciones con bloqueo para impedir dos directores primarios simultáneos cuando el modelo exija uno solo.
- RLS de Supabase como defensa adicional cuando la conexión y el contexto de autenticación estén correctamente configurados; FastAPI sigue siendo responsable de la autorización.
- Pruebas obligatorias: una autoridad MEP no puede crear centros INA; una autoridad organizacional no puede publicar normas sin `regulations:publish`; un director no puede nombrarse sucesor; no se revoca al último director por el flujo ordinario; transferencias concurrentes no generan doble nombramiento; una institución suspendida no crea nuevas evaluaciones; el archivado conserva expedientes; reactivación y publicación normativa quedan auditadas.

### 31.6 Prioridad de implementación y criterios de salida

**Antes de las funcionalidades académicas:** implementar organizaciones, verificación de autoridades, membresías, permisos por ámbito, alta de instituciones, designación inicial de director, equipo administrativo y estados `pending_setup`/`active`. Diseñar desde el inicio las tablas y restricciones de sucesión, suspensión y archivado; las interfaces avanzadas de recuperación pueden desarrollarse después del MVP si existe un procedimiento operativo seguro.

**Criterio de salida de gobierno institucional:** (1) una autoridad MEP habilitada crea una escuela y designa director; (2) una autoridad INA gestiona únicamente su organización; (3) el director administra su equipo sin elevarse privilegios; (4) los permisos normativos son independientes; (5) el último director está protegido; (6) las transiciones de estado restringen operaciones y preservan historial; (7) las acciones sensibles tienen auditoría verificable.

**Pendiente de validación externa:** identidad y atribuciones reales de autoridades MEP/INA, convenio institucional, responsabilidades legales, aprobadores de sucesión, política de conservación de expedientes y reglas normativas efectivamente vigentes. Estas decisiones no deben inferirse de un cargo declarado por el usuario.

## 32. Modelo académico multimodal, gestión de secciones y alcance curricular multinivel

Esta actualización amplía las fases ya desarrolladas. **El proyecto permanece en la Fase 5** hasta validar las etapas internas de §32.4. El roadmap oficial de las fases 0 a 6 sigue en §14. Los requisitos MAC se definen en las secciones de dominio; §15.1 contiene los criterios de aceptación vinculados.

### 32.1 Registro de cambios

| Versión y fecha | Cambios | Estado |
|---|---|---|
| **4.5 · 24 de noviembre de 2026** | Catálogo académico de la organización, adopción institucional y creación o reutilización del aula desde la asignación docente. Sección y grupo de estudiantes tienen el mismo significado en el flujo habitual. | Flujo y controles definidos en §33. |
| **4.6 · 24 de noviembre de 2026** | La organización rectora publica planeamientos oficiales con vigencia inmediata por materia y nivel. Las instituciones rectoradas y las aulas compatibles consultan la versión vigente. | MAC-35 y MAC-36. Afecta gobierno institucional (Fase 1), currículo y documentos (Fase 2), aula (Fase 3) y oferta académica (Fase 4). El proyecto continúa en Fase 5. |
| **4.4 · 23 de noviembre de 2026** | Modalidad por programa; unidad administrativa separada del grupo; matrículas derivadas y traslados con vigencia; alcance curricular con procedencia, adopción por contexto y referencias por materia; planes reutilizables con ejecución independiente; RAG por alcance; compatibilidad, seguridad, seeds y aceptación. Se resolvieron las contradicciones de §32.3 y se añadieron IDs MAC y etapas A–G. | Planeamiento integrado. Implementación transversal y validación pendientes según §32.2. |
| **4.3 · 15 de noviembre de 2026** | Gobierno normativo separado, sucesión de directores y ciclo de vida institucional (§31). | Decisión anterior preservada. |

### 32.2 Inventario y brechas verificadas

**MAC-29 — Auditoría de partida.** Antes de implementar, leer completos `AGENTS.md` y este planeamiento, y revisar el estado del repositorio y el gobierno institucional vigente, incluidos roles, permisos y revocación. Contrastar entidades y flujos en modelos SQLAlchemy, migraciones Alembic, servicios, repositorios, endpoints, esquemas Pydantic, componentes React, workers y pruebas. Inventariar procesamiento documental, embeddings y recuperación, y dependencias de grupos y matrículas en los módulos consumidores. Confirmar las brechas con evidencia del repositorio antes de abrir tareas. Consultar [la revisión de gobierno institucional](revision-gobierno-institucional.md) al validar permisos y planeamientos.

**Estados de seguimiento:** **Existente** = se identificó una capacidad operativa de base en el repositorio; **Parcial** = hay una base que no satisface todo el requisito; **Pendiente** = falta la ampliación o su verificación integral; **Bloqueado** = falta resolver una decisión o dependencia; **Implementado** = cambio aplicado y validado integralmente con evidencia. Los estados de este inventario proceden de inspección de código y documentación; no certifican el resultado de pruebas nuevas.

| IDs | Implementación previa comprobada | Brecha de esta actualización | Estado |
|---|---|---|---|
| MAC-01–05, MAC-09 | `academic`: programas formales/independientes con duración en períodos, semanas u horas; niveles, materias por nivel, períodos, ofertas, grupos y asignaciones. Los períodos tienen fechas. `program_subjects.level_id` es obligatorio. | Modalidad por programa; ciclos y secciones diferenciados; grupos compartidos; horarios; ofertas por curso/módulo sin grado ficticio. | Parcial |
| MAC-06–08 | Alta académica autorizada, asignación docente y matrículas de grupo con estados, vigencia, FK por institución y unicidad activa. | Pertenencia administrativa, derivación por origen, cambios masivos, traslado interno con vista previa y sincronización, historial y reglas de continuidad. | Parcial |
| MAC-10–13, MAC-20 | `documents_rag`: PDF privado, versión documental, extracción y revisión, fragmentos con página/sección y vectores, adopción de versiones de documentos oficiales. Worker con jobs persistentes, leases, reintentos y métricas. | Identidad y versiones curriculares independientes de la fuente, alcance por contenido, revisión multinivel, resolución académica de adopciones y reclasificación selectiva de fragmentos. | Parcial |
| MAC-14, MAC-17, MAC-21 | Panel académico, «Mis grupos», aula, revisión documental y navegador RAG. | Vistas adaptadas por modalidad; referencias vigentes y asignadas desde cada materia; operaciones administrativas de sección y traslado. | Parcial |
| MAC-15 | El flujo editorial ya existe para documentos fuente. El editor de planeamientos guarda borrador y aprobación del docente. | Referencia institucional configurable y publicada desde PDF o editor con vínculos académicos. Sigue pendiente la política editorial del editor. | Parcial; publicación desde editor bloqueada por MAC-D04 |
| MAC-16, MAC-18 | `lesson_plans` ligado a un grupo, generación, edición, revisión aprobada e historial en `lesson_plan_revisions`. Cobertura existente por grupo. | Referencias y adaptaciones por ejecución; compartir una versión base entre grupos compatibles con avance independiente. | Parcial |
| MAC-19 | RAG con autorización de versiones, documentos privados u oficiales adoptados, embeddings y citas; la generación de planes verifica asignación docente. | Resolver la cadena académica completa, separar consultas general/contextual, filtrar por ámbito del fragmento antes de recuperar y distinguir versionado de planes. | Parcial |
| MAC-22, MAC-23 | Asistencia, aula y evaluaciones, calificaciones, expedientes, supervisión SSE y analítica por grupo. Gobierno con roles por ámbito, revocación, Storage privado y vínculos de encargados con accesos delimitados. | Compatibilidad con pertenencias históricas y métricas por nuevos ejes; vigencia, revocación efectiva y aislamiento verificados para las extensiones. | Parcial |
| MAC-24, MAC-25 | Cadena Alembic y stack modular presentes; contratos FastAPI/OpenAPI y cliente TypeScript exportable. | Auditoría del destino, migración/backfill y actualización de contratos cuando corresponda. Accesibilidad y rendimiento se validan sobre flujos nuevos. | Base existente; extensión pendiente |
| MAC-26–28, MAC-30 | Seeds y suites unitarias, de integración y E2E previos; roadmap oficial definido. | Escenarios nuevos, pruebas de aceptación y expediente de entrega de la actualización. | Pendiente |

### 32.3 Decisiones y contradicciones resueltas

| ID | Tensión entre el modelo previo y el objetivo | Decisión |
|---|---|---|
| MAC-D01 | «Grupo/sección» como unidad única; oferta con grado requerido; tipo de programa ligado a supuestos escolares. | Separar sección y grupo. La modalidad se configura por programa y no sustituye el tipo formal/independiente ni el ente rector. Admitir vínculo de curso/módulo sin grado donde la modalidad lo permita, con ajuste incremental del contrato previo. Véanse MAC-01, MAC-03, MAC-05 y MAC-24. |
| MAC-D02 | Operación existente por matrícula de grupo frente a incorporación automática por sección. | Materializar la matrícula usando la pertenencia y los vínculos autorizados como origen, conservar su identidad efectiva en los módulos consumidores y sincronizar en transacción. Cerrar y crear pertenencias con vigencia en vez de sobrescribir una sección del estudiante. Véanse MAC-07 y MAC-08. |
| MAC-D03 | Una adopción de versión documental por institución frente a currículo y contenidos de varios niveles. | Separar versiones y alcance curricular del archivo. Admitir fuentes múltiples y resolver la adopción por especificidad de contexto. Un alcance desconocido exige revisión; no se expande por similitud o por falta de clasificación. Véanse MAC-10–13 y MAC-19. |
| MAC-D04 | El encargo menciona un flujo previo de revisión, aprobación y publicación de planeamientos; el flujo completo existe para documentos, y el plan de editor llega hasta la aprobación docente. | Mantener la aprobación docente, los controles editoriales documentales y la separación normativa. Está pendiente aprobar la propuesta de segunda revisión configurable por institución, con dirección o administración con permiso de publicación y lectura limitada a docentes asignados a un grupo compatible vinculado al plan. Hasta resolverlo, la aprobación docente no equivale a publicación institucional y un borrador no es fuente vigente. Véase MAC-15 y la revisión de gobierno vinculada en §32.2. |
| MAC-D05 | Plan actual asociado a un grupo frente a reutilización entre grupos. | Separar versión base de ejecución por grupo. Los planes y ejecuciones anteriores conservan su referencia y el avance no se transfiere al reutilizar el plan. Véase MAC-18. |
| MAC-D06 | El encargo fuente pide implementar al terminar la auditoría; la instrucción de esta actualización autoriza solo el documento maestro. | En v4.4 se actualiza únicamente el planeamiento. La implementación, los cambios de esquema, los seeds, el frontend y las pruebas de producto se ejecutan en encargos posteriores. El orden de §32.4 complementa el roadmap oficial y no cambia la fase activa. |

### 32.4 Fases, módulos y etapas internas

**MAC-28 — Entrega incremental.** Las etapas A–G organizan esta extensión dentro de las fases existentes. Reutilizar implementaciones y convenciones, sin reiniciar el proyecto, reconstruir las fases 1–5, eliminar funcionalidades o historial, cambiar el stack ni duplicar módulos. No introducir microservicios o dependencias innecesarios. Conservar el aislamiento y las políticas de revisión/publicación; no universalizar la estructura MEP ni inventar fuentes oficiales. Una vez autorizada la implementación, continuar autónomamente con los cambios compatibles y no destructivos. Consultar antes de cambios irreversibles, pérdida material de datos, ruptura de contratos críticos o decisiones funcionales sin resolver.

| Etapa | Fases afectadas | Entrega y criterio de salida |
|---|---|---|
| **A · Auditoría y planeamiento** | 1–5 | Inventario, gobierno vigente, IDs, decisiones y alcance de la versión. Esta edición completa el documento; repetir la auditoría de datos y capacidades antes de programar o migrar. |
| **B · Modalidad y estructura académica** | 1 | Modalidades, ciclos, niveles, secciones y grupos compatibles. Validar secciones, cursos y programas híbridos sin grados ficticios. |
| **C · Matrículas, asignaciones y traslados** | 1, 4 | Derivación transaccional, asignaciones vigentes, vista previa y traslado interno. Validar unicidad, concurrencia, permisos y conservación de historial. |
| **D · Alcance documental y revisión** | 2 | Versiones y relaciones curriculares; reclasificación selectiva, revisión humana y adopciones autorizadas. Validar procedencia y reutilización de PDFs y vectores. |
| **E · Referencias y planeamientos** | 2, 5 | Referencias desde cada materia y versiones base con ejecuciones por grupo. Publicación del editor sujeta a MAC-D04; verificar cobertura independiente. |
| **F · RAG contextual** | 2 | Resolver contexto autorizado, distinguir consulta general y contextual, y comprobar el caso de Español de primero y segundo. |
| **G · Integración y regresión** | 1–5 | Adaptar frontend y módulos consumidores, completar analítica por vigencia y validar MAC-AT-01 a MAC-AT-30. Incluye semillas y migraciones ensayadas sobre el esquema anterior. |

**Módulos afectados** (§4.4). Identidad y gobierno: `identity_access`, `tenancy`, `audit_notifications`. Estructura y matrícula: `catalog`, `academic`, `students`. Referencias y generación: `curriculum`, `planning`, `documents_rag`, `ai_assistant` y worker. Integraciones: `attendance`, `classroom`, `assessment`, `grading`, `exam_monitoring`, `analytics`, frontend y cliente OpenAPI. Son dominios del planeamiento; adaptar su ubicación real en el repositorio, donde varios ya conviven en `academic`, `documents_rag`, `classroom`, `gradebook` e `insights`.

### 32.5 Datos de prueba y evidencia de entrega

**MAC-26 — Seeds idempotentes.** Solo para desarrollo y pruebas. Marcar PDFs y contenidos ficticios como material de prueba sin verificación oficial.

| Institución | Escenario mínimo |
|---|---|
| **A · Escuela** | I Ciclo con 1.º–3.º; secciones 1-A, 1-B y 2-A; Español y Matemáticas; un docente de Español en las tres secciones, estudiantes distribuidos, PDF curricular multinivel ficticio, planeamiento institucional de primero y plan docente reutilizable en los grupos compatibles de 1-A y 1-B. |
| **B · Centro de formación** | Desarrollo Web por cursos, grupo DW-01, módulos HTML, JavaScript y Bases de datos, instructor y matrícula directa sin grados ni secciones obligatorios. |
| **C · Colegio técnico** | Programa híbrido, dos secciones del mismo nivel, grupos de asignaturas generales y grupos de especialidad compartidos. |

**MAC-30 — Informe de implementación futura.** Registrar inventario inicial, funciones existentes y brechas, requisitos incorporados y decisiones. Detallar cambios de arquitectura si los hubiera, modelos, migraciones y compatibilidad, endpoints y contratos, frontend administrativo/docente, pipeline y recuperación RAG e integración con los módulos anteriores. Adjuntar comandos locales, pruebas ejecutadas y resultados reales, riesgos, limitaciones y pendientes. Entregar matriz por ID con evidencia, criterio de aceptación y estado de §32.2; demostrar los flujos completos antes de dar por implementado un requisito. La validación de la actualización no inicia automáticamente la Fase 6.

## 33. Catálogo de la organización y asignación de aulas

- **MAC-31 · Catálogo de la organización.** Una autoridad verificada con permiso de catálogo y ámbito sobre toda la organización registra materias, cursos y especialidades. Puede vincular durante la creación o después una versión oficial publicada cuyo documento se originó en una institución de esa organización. El vínculo usa una posición de nivel explícita (por ejemplo, 9 para Noveno si así se configuró en el programa, y 0 para un curso sin nivel). Una misma materia puede tener una versión diferente por nivel. La autorización de publicación normativa se conserva separada del permiso de catálogo.
- **MAC-32 · Adopción por la institución.** Administración académica selecciona una entrada del catálogo de su organización y la habilita para un programa y, cuando corresponda, un nivel. Puede vincular una materia local existente de forma explícita para conservar el historial y evitar duplicados. Los cursos de programas compatibles pueden habilitarse sin nivel.
- **MAC-33 · Asignación y aula.** Al seleccionar docente, materia adoptada, sección y sede, el sistema toma el período de la sección, crea o reutiliza la oferta y el aula, sincroniza las matrículas efectivas y activa la asignación. Ejemplo: Juan enseña Matemáticas en 9-3. Sus estudiantes pertenecen a esa sección y el aula **Matemáticas · 9-3** conserva sus propias actividades y calificaciones. Una segunda asignación utiliza la misma aula. Cursos con matrícula directa usan un período y un código de grupo. Los vínculos manuales siguen disponibles para optativas y aulas compartidas.
- **MAC-34 · Referencia y continuidad.** El aula conserva como antecedente la referencia seleccionada al asignarla. Mientras la organización no publique normativa para esa materia y nivel, el aula puede mostrar la referencia previa o «Planeamiento pendiente». Con normativa vigente, MAC-36 determina lo que se muestra primero. MAC-D04 sigue rigiendo los planeamientos creados en el editor institucional.
- **MAC-35 · Publicación normativa curricular.** Una autoridad verificada, con alcance sobre toda la organización y permiso `academic_catalog:publish_regulation`, revisa la fuente oficial y publica un PDF con título y referencia de evidencia desde una entrada del catálogo. El permiso se asigna al rol organizacional de autoridad y es específico del catálogo. La publicación queda auditada, registra autor y fecha, y crea una versión por materia y posición de nivel. La posición 0 corresponde a cursos sin nivel. Volver a enviar el mismo archivo y metadatos vigentes devuelve la misma versión. Los borradores y las referencias previas del catálogo conservan su condición editorial.
- **MAC-36 · Vigencia institucional.** La última publicación de la organización rectora entra en vigor de inmediato para las instituciones de su ámbito que imparten la materia en el nivel indicado. Las instituciones consultan dicha versión desde su catálogo y el docente asignado la recibe automáticamente en aulas existentes y nuevas. La organización conserva el historial de publicaciones y la institución no puede sustituir la versión oficial con un planeamiento propio. Las descargas requieren autorización y usan enlaces privados temporales. El PDF normativo solo se utiliza en RAG si sus fragmentos se incorporan por el proceso de clasificación y autorización correspondiente.

### 33.1 Criterios de aceptación

1. Una autoridad y una institución de otra organización no pueden administrar ni adoptar entradas ajenas.
2. Administración puede habilitar la materia para un nivel y asignarla a una sección de ese nivel. Repetir la asignación reutiliza oferta, aula y membresías.
3. El docente ve la materia y el código de la sección en Aula virtual. Puede abrir su referencia publicada y vigente con su asignación activa. Un docente de otro grupo no obtiene el archivo.
4. La autoridad publica la versión 1 y luego la versión 2 para el mismo nivel. Un aula existente y una nueva muestran la versión 2, la organización conserva las dos y los expedientes y referencias históricas permanecen intactos.
5. El esquema se amplía con una migración de Alembic que conserva materias, aulas, asignaciones y expedientes existentes.
6. Un director, un docente o una autoridad delegada o de otra organización no puede publicar para la organización rectora. Una institución ajena o un aula de otro nivel no recibe esa normativa.

## 34. Organización central y jerarquía territorial del MEP

### 34.1 Registro de cambios de la versión 4.7

El 26 de noviembre de 2026 se incorporan el organigrama de referencia, la estructura territorial, los permisos por ámbito y las etapas de aprobación. Se ajustan §2, §29 y §30 para distinguir jurisdicción, designación de directores y gestión del equipo administrativo. El alcance afecta los fundamentos de gobierno y membresías de Fase 1, la autorización normativa de Fase 2, la administración institucional de Fase 4 y la supervisión de Fase 5. La entrega es transversal dentro de la Fase 5 y conserva el roadmap de Fases 0 a 6 de §14. **Estado: etapas 1 y 2 implementadas en la API y aplicadas en eduMentor con las revisiones `9d7e2b4a6f31` y `5e1c8a4d2b73`. Las etapas 3 y 4 están pendientes de aprobación.**

### 34.2 Referencia institucional y alcance del producto

- **MEP-01 · Nivel central.** El Despacho Ministerial encabeza el MEP y conduce la política educativa en el marco que corresponde al Consejo Superior de Educación. El organigrama representa tres viceministerios: Académico (currículo, pedagogía y evaluación), Administrativo (gestión y soporte institucional) y de Planificación Institucional y Coordinación Regional (planificación, estadística y articulación territorial). Representar Oficialía Mayor como apoyo del Viceministerio Administrativo y las instancias asesoras o de fiscalización del Despacho mediante su dependencia documentada. Entre las instancias de referencia están Auditoría Interna, Asuntos Jurídicos, Contraloría de Servicios, Prensa y Relaciones Públicas y Asuntos Internacionales y Cooperación. Verificar la denominación y dependencia de la unidad de planificación sectorial propuesta antes de incorporarla al organigrama de referencia. Registrar fuente y fecha de cada edición. La referencia central documenta responsabilidades y relaciones. Los permisos del producto se definen por separado en MEP-03. [Organigrama oficial del MEP](https://mep.go.cr/transparencia-institucional/informacion-institucional/organigrama), [Oficialía Mayor](https://mep.go.cr/oficialia-mayor).
- **MEP-02 · Estructura territorial.** Modelar **MEP → Dirección Regional de Educación (DRE) → circuito educativo → centro educativo**. El circuito educativo es una **subdivisión administrativa y territorial interna de su DRE, sin personalidad jurídica propia**. La dirección regional conduce su jurisdicción, la supervisión de circuito coordina, asesora y da seguimiento a sus centros, y la dirección de centro conduce la operación administrativa y pedagógica local y su personal docente, técnico-docente, administrativo-docente y de apoyo. El catálogo oficial del MEP lista 27 DRE al momento de la consulta. La cantidad y los códigos de DRE, circuitos y centros serán datos con fuente y fecha, actualizables según la evidencia. La adscripción se aplica a escuelas, colegios y centros técnicos, nocturnos o de educación especial, entre otras modalidades. Una sede sigue siendo parte de su centro. [Directorio de Direcciones Regionales del MEP](https://juntas.mep.go.cr/direcciones-regionales-de-educacion-dre/), [Manual de supervisión de centros educativos del MEP](https://www.mep.go.cr/sites/default/files/2022-07/manual-supervision-ce-2020_0.pdf), que recoge el artículo 34 del Decreto Ejecutivo N.º 35513-MEP.

```mermaid
flowchart TD
    MEP[MEP · Despacho Ministerial] --> AC[Viceministerio Académico]
    MEP --> AD[Viceministerio Administrativo]
    MEP --> PR[Viceministerio de Planificación Institucional y Coordinación Regional]
    MEP --> AS[Instancias asesoras y de fiscalización]
    AD --> OM[Oficialía Mayor]
    PR --> DRE[Dirección Regional de Educación]
    DRE --> CIR[Circuito educativo · Subdivisión interna de la DRE]
    CIR --> CE[Centro educativo · Dirección]
    CE --> PE[Personal del centro]
```

### 34.3 Propuesta de autorización territorial

**MEP-03 · Permiso y ámbito.** Reutilizar las identidades, membresías, roles y permisos vigentes. Para cada operación, el servidor debe comprobar una misma concesión verificada y vigente que reúna el permiso y el ámbito del recurso. Una concesión para toda la organización se expresa de forma explícita en el modelo nuevo. La persona Directora Regional se limita a su DRE y sus circuitos y la persona Supervisora a su circuito. Una persona puede tener varias concesiones aprobadas con ámbitos distintos. Cada concesión registra quién autorizó, motivo o evidencia, inicio, vencimiento y revocación. Las operaciones sensibles preservan la aceptación, aprobación, continuidad y auditoría de §31.

La siguiente matriz define los permisos del piloto aprobados para la etapa 2. Los cargos públicos describen el organigrama. Cada concesión requiere verificación individual y la activación con datos oficiales corresponde a la etapa 4.

| Perfil del producto | Alcance | Permisos del piloto |
|---|---|---|
| Autoridad central verificada | Organización MEP | Gestionar adscripciones y delegaciones únicamente con permisos explícitos. Registrar centros, iniciar y aprobar designaciones según §31 si cuenta con las facultades y la separación de funciones exigida. |
| Autoridad normativa verificada | Organización MEP y ámbito normativo aplicable | Administrar o publicar normativa cuando tiene los permisos correspondientes de §31 y §33. |
| Dirección Regional | DRE asignada y sus circuitos | Consultar el directorio y el estado de los centros de su DRE. Proponer altas, adscripciones y designaciones para resolución central en el piloto. |
| Supervisión de Circuito | Circuito asignado y sus centros | Consultar el directorio, el estado y la dirección registrada de sus centros. Cualquier informe agregado adicional requiere definición y aprobación independiente. |
| Dirección de centro y personal delegado | Institución y recursos autorizados | Mantener la gestión institucional del equipo, asignaciones y demás módulos según los permisos existentes. |

**MEP-04 · Límites y trazabilidad.** Cada endpoint debe validar el ámbito tanto para listados y filtros como para operaciones sobre un recurso. La adscripción territorial por sí sola concede cero acceso a expedientes, notas, asistencia nominal, archivos privados, RAG o canales Realtime. El personal de una DRE o circuito que también opera en un centro requiere una membresía institucional autorizada para esa operación. Aplicar mínimo privilegio en Supabase: FastAPI valida cada acción, el rol de base de datos recibe solo las capacidades necesarias y las tablas expuestas tienen RLS y acceso explícito acorde al uso. Auditar cambio de adscripción, delegación, revocación y resolución de solicitudes. Registrar organización, ámbito, actor, fecha, motivo y valores anterior y nuevo en operaciones de cambio territorial.

### 34.4 Datos, compatibilidad e interfaz

- **MEP-05 · Modelo y migración incremental.** El código actual representa la jurisdicción como texto en `Institution` y `OrganizationMembership`. Ya existen el directorio con cursor, los permisos institucionales de personal y el flujo de designación de dirección. Registrar cada DRE bajo la organización MEP y cada circuito bajo una DRE obligatoria. MEP conserva la calidad de organización rectora en EduMentor. El circuito sirve como ámbito de supervisión y referencia para la adscripción vigente e histórica del centro. Obtener la regional por el circuito. Restringir la unicidad del identificador regional dentro de la organización y del identificador de circuito dentro de su DRE. Validar mediante claves foráneas que la cadena pertenece a la misma organización, e impedir dos adscripciones vigentes simultáneas del mismo centro. Mantener los identificadores, membresías y referencias académicas de los centros. Mantener el modelo directo de INA y otros entes. Gestionar los cambios con Alembic y verificar la revisión y el estado de los datos antes de aplicar cada migración.
- **MEP-06 · Transición y datos oficiales.** Mantener temporalmente las jurisdicciones de texto y migrarlas mediante correspondencias verificadas. Una equivalencia ambigua queda como **Sin adscripción verificada** y se resuelve en revisión autorizada. Durante la transición, una cuenta con jurisdicción de texto conserva como máximo el alcance previo hasta que se confirme la nueva concesión. Al activar el modelo para un centro, validar su alta, traslado territorial y designación por la cadena real consultada en base de datos. Revalidar las solicitudes pendientes y el acceso en ambos lados al cambiar un centro de circuito. El piloto utiliza datos ficticios identificados. La carga oficial posterior requiere catálogo con códigos, fuente y fecha, importación idempotente, informe de discrepancias y revisión de las correspondencias.
- **MEP-07 · Navegación.** Reutilizar la sección Organizaciones del sidebar y el directorio de Instituciones. Mostrar la ruta **MEP / Regional / Circuito / Centro** cuando corresponda, como navegación con foco y etiquetas accesibles. Añadir filtros dependientes de regional y circuito y aplicar paginación por cursor bajo el ámbito autorizado. En el alta MEP, elegir un circuito válido a través de la regional correspondiente. Mostrar solo las acciones disponibles para la cuenta y conservar los estados de carga, error, ausencia de resultados y adscripción pendiente. Mantener shadcn/ui, Hugeicons, Roboto, `es-CR` e `en`, y diseño adaptable. Las pruebas de interfaz cubren teclado y escritorio y móvil.

### 34.5 Etapas sujetas a aprobación

| Etapa | Cambios y dependencias | Criterio para cerrar la etapa |
|---|---|---|
| 1. Base territorial | MEP-02 y MEP-05. Migración aditiva de DRE, circuitos y adscripciones con historia. Probar con dos regionales, circuitos y centros ficticios. | Alembic y PostgreSQL validados. Cada circuito pertenece a una DRE. Se rechazan vínculos cruzados y adscripciones simultáneas. Los centros y sus referencias preexistentes se conservan. |
| 2. Permisos territoriales | MEP-03 y MEP-04. Aprobar la matriz del piloto. Integrar las políticas en el directorio, altas, designación de dirección y cambios de adscripción. Depende de la etapa 1. | Pruebas positivas y negativas en límites central, regional, circuito, centro y organización. Verificar revocación, traslado, protección del último director, concurrencia y permisos normativos y de personal independientes. |
| 3. Navegación y gestión | MEP-01 y MEP-07. Agregar la referencia del nivel central, ruta, filtros y formularios reutilizando componentes existentes. Depende de la etapa 2 para operaciones restringidas. | Una cuenta central, regional, de circuito y de centro puede completar sus tareas autorizadas. El directorio mantiene el cursor y los filtros y funciona con teclado y a distintos anchos. |
| 4. Conciliación y activación | MEP-06. Verificar catálogos, preparar informe de equivalencias, revisar accesos efectivos antes y después y validar cambios en un ambiente de prueba. Toda activación con datos oficiales o modificación de accesos vigentes queda sujeta a aprobación específica. | Conciliación aprobada y auditable. Las discrepancias están visibles, los permisos no se amplían por la migración y los flujos existentes de INA y otros entes pasan las pruebas de regresión. |

Las etapas son entregas de implementación dentro de la Fase 5. La configuración real de roles centrales, regionales y de supervisión requiere acreditar la identidad, el cargo, la delegación y el ámbito, según §31.6.

**Avance de etapa 3.** El bloque 3A implementa la navegación **MEP → Regional → centros educativos**, con filtro de circuitos, paginación por cursor y ruta territorial en la ficha. El catálogo académico oficial sigue en la página del MEP. Los centros aún sin adscripción se consultan en una vista de transición limitada al ámbito anterior. El bloque 3B cubre los formularios de gestión. Los bloques 4A y 4B cubren el piloto ficticio y la conciliación de datos oficiales, respectivamente.

**Supervisión y alta docente temporal.** Supervisión abre los perfiles de estudiantes y empleados del MEP en una pestaña nueva. El directorio de cuentas docentes incluye altas pendientes y activadas, con o sin institución, y filtros de activación, asignación e institución. Las altas sin activar muestran su estado hasta que exista un perfil. El alta docente temporal permite a autoridades centrales y regionales autorizadas registrar docentes, enviar un enlace para definir la contraseña y asignar directamente una institución dentro de su alcance. La membresía docente se habilita cuando coinciden activación y asignación. La administración institucional asigna las aulas. El módulo DGTH y la gestión formal de nombramientos y suplencias quedan pendientes.

**Estado del alta territorial.** La base territorial ya cuenta con DRE, circuitos y adscripciones históricas. El circuito sigue siendo opcional al crear una institución. Queda pendiente validar las correspondencias oficiales, resolver centros existentes sin adscripción y exigir un circuito válido en el alta MEP. Véase [Supervisión y alta docente MEP](implementation/mep-oversight-and-teacher-onboarding.md).

**Alta territorial y datos ficticios.** La revisión `2c8e4a1f7b96` agrega el permiso explícito de creación de DRE y circuitos para el nivel central. La interfaz ya ofrece ambas altas y el piloto usa cinco regionales ficticias, diez circuitos y diez centros con personal institucional de prueba. El catálogo académico sigue sujeto a permisos curriculares independientes. Las demás operaciones de gestión desde la interfaz y la activación con datos oficiales siguen su secuencia de aprobación.

**Gestión administrativa central del piloto.** Una concesión central vigente con `mep:manage_institution_admin` permite consultar la dirección y el equipo administrativo de los centros de su organización, invitar administradores y suspender, reactivar o revocar membresías exclusivamente administrativas. Las cuentas con funciones mixtas conservan la gestión institucional de sus demás roles y la dirección activa sigue el proceso formal de sucesión. Esta facultad queda auditada y es independiente de las atribuciones académicas, normativas y de supervisión de una DRE o un circuito. Los directorios aplican el circuito de inmediato y guardan filtros y tamaño de página en la URL mediante `nuqs`.
i
