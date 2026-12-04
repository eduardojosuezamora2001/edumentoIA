# EduMentor AI

Monorepo con React/Vite, FastAPI y worker Python. Incluye módulos institucional, académico, curricular/RAG, aula y gestión académica de Fase 4.

## Requisitos

- Node.js 20.19+ y pnpm 11.25
- Python 3.12+ y uv

## Preparación

```powershell
Copy-Item apps/web/.env.example apps/web/.env
Copy-Item apps/api/.env.example apps/api/.env
pnpm install
cd apps/api
uv sync
cd ../..
```

La base principal es PostgreSQL en Supabase. Configurar `DATABASE_URL` del mismo proyecto que `SUPABASE_URL` solo en `apps/api/.env`; nunca subir secretos. `/health` no necesita PostgreSQL.

`uv sync` genera `apps/api/uv.lock`. `pnpm install` actualiza el lockfile del workspace. Ambos deben quedar versionados antes de integrar cambios.

## Desarrollo

```powershell
pnpm dev
```

Web: `http://localhost:5173`. API: `http://localhost:8000`. Salud: `http://localhost:8000/health`.

## Calidad

```powershell
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

Para generar una nueva migración tras modificar modelos:

```powershell
cd apps/api
uv run alembic revision --autogenerate -m "descripcion"
```

Revisar siempre el SQL generado y aplicar solo la revisión validada. La revisión actual de eduMentor es `4d0a8ee09a21`. Los módulos y contratos se documentan en [API institucional](apps/api/README.md), [núcleo académico](apps/api/ACADEMIC.md), [currículo y RAG](apps/api/CURRICULUM.md), [aula](apps/api/CLASSROOM.md), [estudiantes](apps/api/STUDENTS.md), [asistencia](apps/api/ATTENDANCE.md) y [calificaciones](apps/api/GRADEBOOK.md).

El contrato TypeScript se regenera con `pnpm generate:api-client` después de cambiar los endpoints FastAPI. El comando requiere `uv` disponible en la terminal. La CI compara el archivo generado con el repositorio y ejecuta lint, tipado, pruebas y compilación. Las pruebas que requieren PostgreSQL/Supabase se omiten en CI sin `DATABASE_URL`; se ejecutan localmente contra el proyecto configurado.

El worker curricular se ejecuta con `pnpm --filter worker dev` y comparte el entorno Python de `apps/api`. `pnpm dev` también lo incluye. Configurar sus servicios según [apps/worker/README.md](apps/worker/README.md).

Las transferencias de expedientes entre instituciones requieren política de datos y cargos autorizados aún por definir; la API mantiene ese flujo cerrado. Consultar [la decisión](apps/api/STUDENTS.md#transferencias-entre-instituciones) antes de habilitarlo.
