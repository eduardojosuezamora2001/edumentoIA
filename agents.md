
# EduMentor AI — Codex Instructions

## 1. Fuente principal de información

El archivo `planeamiento.md`, ubicado en la raíz del repositorio,
es el documento maestro del proyecto EduMentor AI.

Antes de implementar funcionalidades, modificar la arquitectura
o tomar decisiones importantes:

1. Leer `planeamiento.md`.
2. Revisar el código y las configuraciones existentes.
3. Verificar que la implementación respete el planeamiento.
4. Identificar posibles contradicciones o requisitos ambiguos.
5. Consultar antes de introducir cambios arquitectónicos importantes.

No asumir que una funcionalidad ya está implementada solo porque
aparece descrita en el planeamiento.

## 2. Tecnologías obligatorias

### Monorepo
- Turborepo.
- pnpm para JavaScript y TypeScript.
- uv para Python.

### Frontend
- React + Vite + TypeScript.
- React Router.
- Tailwind CSS.
- shadcn/ui.
- Hugeicons.
- Roboto como fuente principal.
- TanStack Query para estado del servidor.
- Zustand para estado global del cliente cuando sea necesario.
- Zod para validaciones.
- i18next + react-i18next para internacionalización.
- Temas Light, Dark y System.
- Accesibilidad WCAG 2.2 AA como objetivo.

### Backend
- Python + FastAPI.
- Pydantic v2.
- SQLAlchemy 2 con soporte async.
- Alembic para migraciones.
- PostgreSQL.
- Supabase Auth.
- Supabase Storage.
- pgvector para funcionalidades RAG.
- pytest para pruebas.
- Ruff para lint y formato.

## 3. Arquitectura del backend

Utilizar un monolito modular organizado por dominios.

Separación de responsabilidades:

Router -> Service -> Repository -> Database

- Router: endpoints HTTP, validación de entrada y dependencias.
- Service: reglas y procesos de negocio.
- Repository: consultas y persistencia.
- Schemas: contratos de entrada y salida con Pydantic.
- Models: entidades persistentes con SQLAlchemy.
- Policies: autorización y reglas de acceso.

Utilizar programación orientada a objetos cuando aporte
encapsulación, reutilización o claridad.

No crear clases innecesarias para funciones simples.

Preferir composición sobre herencia.

Utilizar inyección de dependencias mediante FastAPI.

Evitar lógica de negocio compleja en routers.

No realizar commits de transacciones dentro de repositorios
si la transacción pertenece a una operación de negocio
que involucra varios repositorios.

## 4. Seguridad y multiinstitución

EduMentor AI es un SaaS multiinstitución.

El sistema debe contemplar:

- Organizaciones rectoras como MEP, INA y otras.
- Instituciones educativas pertenecientes a organizaciones.
- Instituciones independientes.
- Autoridades superiores con permisos específicos.
- Directores institucionales.
- Equipos administrativos.
- Profesores, estudiantes y responsables legales.

Reglas obligatorias:

- Validar identidad y permisos en el backend.
- Verificar organización, institución y recurso.
- No confiar en roles enviados por el frontend.
- No permitir acceso entre instituciones sin autorización.
- Separar permisos administrativos de permisos normativos.
- Auditar operaciones privilegiadas.
- Proteger la sustitución de directores.
- Impedir eliminar al último administrador autorizado
  sin garantizar continuidad administrativa.
- Respetar los estados institucionales:
  pendiente, activa, suspendida y archivada.

Utilizar RLS en Supabase como defensa adicional cuando aplique.

## 5. Normativa educativa

No inventar reglamentos oficiales del MEP, INA
ni de otras organizaciones.

Distinguir entre:

- Reglas normativas oficiales verificadas.
- Configuraciones institucionales.
- Preferencias de los profesores.

Las normas oficiales deben estar versionadas
y ser administradas por autoridades habilitadas.

No permitir que un director institucional publique
normativa global por el simple hecho de ser director.

## 6. Frontend

- Utilizar componentes reutilizables.
- Priorizar los componentes existentes de shadcn/ui.
- Utilizar Hugeicons; no introducir otra librería
  de iconos sin justificación.
- Usar Roboto como fuente principal.
- Mantener diseño responsive.
- Implementar accesibilidad semántica y por teclado.
- No escribir textos de interfaz directamente
  cuando deban estar internacionalizados.
- Soportar español de Costa Rica e inglés.
- Implementar estados loading, error, empty y success.
- No duplicar datos del servidor en Zustand
  si TanStack Query ya administra ese estado.
- Evitar componentes excesivamente grandes.

## 7. Base de datos

- PostgreSQL como base de datos principal.
- SQLAlchemy 2 como ORM.
- Alembic para cambios de esquema.
- Definir claves foráneas, restricciones e índices.
- Utilizar transacciones para operaciones críticas.
- Evitar eliminaciones físicas de expedientes
  cuando deban conservarse por razones académicas.
- No modificar migraciones aplicadas en entornos
  compartidos; crear nuevas migraciones.

## 8. Inteligencia artificial y RAG

- Mantener la integración de IA desacoplada
  de proveedores específicos.
- Utilizar fuentes documentales autorizadas.
- Mantener trazabilidad de documentos y versiones.
- Registrar consumo y costos cuando corresponda.
- Exigir revisión humana para contenido académico
  generado por IA.
- No ejecutar procesos pesados de IA o generación
  de PDF dentro de solicitudes HTTP prolongadas.
- Delegar estos procesos al worker.

## 9. Calidad del código

- TypeScript en modo estricto.
- Tipado explícito en Python cuando corresponda.
- pytest para backend.
- Vitest y React Testing Library para frontend.
- Playwright para pruebas end-to-end.
- Ruff para Python.
- ESLint para frontend.
- Evitar duplicación innecesaria.
- Mantener funciones y métodos con responsabilidades claras.
- Documentar decisiones arquitectónicas importantes.

## 10. Flujo de trabajo obligatorio

Para cada tarea:

1. Leer las secciones relevantes de `planeamiento.md`.
2. Inspeccionar los archivos afectados.
3. Explicar brevemente el enfoque.
4. Implementar solamente el alcance solicitado.
5. Crear o actualizar pruebas.
6. Ejecutar las verificaciones disponibles.
7. Revisar posibles problemas de seguridad.
8. Resumir archivos modificados y resultados.

No implementar funcionalidades adicionales
que no hayan sido solicitadas.

No realizar refactorizaciones extensas sin autorización.

No eliminar funcionalidades existentes sin autorización.

No modificar `planeamiento.md` automáticamente.
Proponer cambios y esperar aprobación.

No afirmar que una prueba pasó si no fue ejecutada.

## 11. Gestión de dependencias y secretos

- Revisar dependencias existentes antes de instalar otras.
- Utilizar pnpm para paquetes JavaScript/TypeScript.
- Utilizar uv para dependencias Python.
- No guardar credenciales en el repositorio.
- Utilizar variables de entorno.
- Mantener archivos `.env.example`.
- No ejecutar comandos destructivos sin autorización.
- No desplegar a producción sin autorización.

## 12. Comunicación

Responder en español.

Utilizar nombres técnicos, variables, funciones
y clases en inglés.

Explicar decisiones importantes de forma breve
y justificar cambios que afecten la arquitectura.

Si falta información necesaria, preguntar antes
de asumir una decisión de alto impacto.

## 13. Uso de Skills

Antes de comenzar cada tarea:

1. Revisar las skills disponibles en el entorno de Codex.
2. Identificar cuáles son relevantes para la tarea solicitada.
3. Leer las instrucciones de las skills seleccionadas.
4. Aplicarlas respetando `planeamiento.md` y `AGENTS.md`.
5. No asumir que una skill está instalada sin verificarlo.

Priorizar skills relacionadas con:

- React, Vite, TypeScript y accesibilidad.
- FastAPI, Python y arquitectura backend.
- PostgreSQL, Supabase y seguridad multiinstitución.
- Testing y calidad del código.
- Diseño de interfaces y componentes.
- Seguridad de aplicaciones web.

Si una skill contradice una decisión explícita del
planeamiento, informar del conflicto antes de modificar
la arquitectura.

No instalar skills ni ejecutar scripts externos
sin revisar su procedencia y necesidad.

Al finalizar una tarea, indicar qué skills se utilizaron,
si corresponde