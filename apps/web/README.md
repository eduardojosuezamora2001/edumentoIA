# Frontend EduMentor AI

Desde la raíz, `pnpm dev` inicia web, API y worker. Para ejecutar solo Vite, usar `pnpm --filter web dev`. El frontend usa `VITE_API_URL` para conectarse a FastAPI y por defecto apunta a `http://localhost:8000`. Puedes partir de `.env.example` para configurar `apps/web/.env`. `VITE_SUPABASE_URL` es opcional y solo se usa para limpiar una clave de sesión antigua en el navegador. La URL local de redirección debe estar admitida en Supabase Auth.

La portada consulta `GET /api/v1/me/context` y muestra las organizaciones e instituciones de las membresías activas del usuario. Conserva la apertura por UUID para operaciones administrativas. La API vuelve a comprobar los permisos al abrir cada recurso. El contexto usa `@workspace/api-client`, generado desde OpenAPI, y valida la respuesta con Zod.

Rutas: `/`, `/requests`, `/admin`, `/organizations/:organizationId`, `/institutions/:institutionId`, `/institutions/:institutionId/academic/:resource`, `/institutions/:institutionId/my-groups`, `/institutions/:institutionId/students`, `/institutions/:institutionId/guardians`, `/institutions/:institutionId/my-record`, `/institutions/:institutionId/curriculum`, `/institutions/:institutionId/classrooms`, `/institutions/:institutionId/classrooms/:groupId`, `/institutions/:institutionId/classrooms/:groupId/attendance`, `/institutions/:institutionId/classrooms/:groupId/grades` y `/institutions/:institutionId/classrooms/:groupId/attempts/:attemptId`.

La revisión vigente de Supabase eduMentor es `4d0a8ee09a21`. Consulte [currículo/RAG](../api/CURRICULUM.md), [aula](../api/CLASSROOM.md), [estudiantes](../api/STUDENTS.md), [asistencia](../api/ATTENDANCE.md), [calificaciones](../api/GRADEBOOK.md) y [verificación de Fase 3](../../docs/phase-3-verification.md).

Comandos: `pnpm --filter web lint`, `pnpm --filter web typecheck`, `pnpm --filter web test`, `pnpm --filter web build` y `pnpm --filter web test:e2e`.

El frontend incluye vistas para estudiantes y matrícula, encargados, asistencia, justificaciones, calificaciones, cierres, reportes de grupo/período e historial institucional. Los botones son una ayuda visual; FastAPI comprueba cada permiso. Las transferencias de expedientes no se muestran ni se ejecutan hasta aprobar la política descrita en [STUDENTS.md](../api/STUDENTS.md#transferencias-entre-instituciones).
