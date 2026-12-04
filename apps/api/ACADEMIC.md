# Núcleo académico

La migración `7daf86e91f7c` crea sedes, programas, niveles, asignaturas, vínculos programa/nivel/asignatura, períodos, ofertas, grupos y asignaciones docentes. También agrega el rol institucional `teacher`, el permiso `groups:read_own` y `academic:manage` a `director` y `administrator`. Se aplicó a `eduMentor` con autorización explícita. La revisión actual es `a28be06f1c92`, que conserva RLS y revoca el acceso de `anon` y `authenticated` a los metadatos de Alembic. Se verificaron las nueve tablas, RLS, los permisos de los roles y las claves foráneas de ofertas y asignaciones. Esto no sustituye las pruebas de integración del CRUD académico.

La conexión del backend usa `DATABASE_URL` de `apps/api/.env`; el frontend nunca recibe esa variable. Se valida la identidad con Supabase Auth y cada operación académica comprueba membresía, permiso y estado de la institución. Las claves foráneas compuestas impiden relaciones entre instituciones; en ofertas también obligan a que asignatura y período correspondan al mismo programa. La migración habilita RLS y no concede acceso directo a `anon` ni `authenticated`.

## API

Base: `/api/v1/institutions/{institution_id}`. Todos los endpoints requieren bearer token de Supabase Auth.

| Método | Ruta | Permiso | Resultado |
|---|---|---|---|
| GET | `/academic/capabilities` | Membresía con `academic:manage` o `groups:read_own` | `manage`, `my_groups` |
| GET | `/academic/{resource}` | `academic:manage` | Lista, `limit` 1–100, `offset` >= 0, `search` nombre/código, `status` |
| GET | `/academic/{resource}/{id}` | `academic:manage` | Recurso de la institución |
| POST | `/academic/{resource}` | `academic:manage` | Crea recurso, `201` |
| PUT | `/academic/{resource}/{id}` | `academic:manage` | Reemplaza los campos editables |
| DELETE | `/academic/{resource}/{id}` | `academic:manage` | Elimina configuración sin dependencias, `204` |
| POST | `/academic/teaching-assignments/{id}/end` | `academic:manage` | Finaliza asignación |
| GET | `/my-groups` | `groups:read_own` | Grupos con asignación activa del profesor autenticado |

`resource`: `campuses`, `programs`, `levels`, `subjects`, `program-subjects`, `periods`, `offerings`, `groups`, `teaching-assignments`. Los cuerpos se definen en `app/academic/schemas.py`; no se aceptan identificadores de institución, roles ni actor en el cuerpo. `program-subjects` no tiene actualización; una asignación docente se finaliza con su operación de ciclo de vida. Crear de nuevo una asignación finalizada la reactiva, con auditoría. El borrado físico de configuraciones requiere que no existan registros dependientes; las asignaciones se finalizan y los períodos, ofertas y grupos cerrados no se borran. Duplicados y referencias incompatibles devuelven `409` o `422`; falta de permiso devuelve `403`.

Los períodos se definen por programa y fechas propias. No hay regla universal de solapamiento, evaluación o calendario MEP: una regla institucional de incompatibilidad solo podrá imponerse cuando exista una configuración aprobada para ella. Los estados permiten archivar o cerrar sin borrar el historial que tenga dependencias.

## Verificación y despliegue

Desde `apps/api`:

```powershell
uv run ruff check app alembic tests
uv run ruff format --check app alembic tests
uv run pyright
uv run pytest -p no:cacheprovider
```

Para revisar el SQL sin conectar ni escribir en Supabase, use una URL ficticia válida y modo offline:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://unused:unused@localhost/unused"
uv run alembic upgrade head --sql
```

Antes de aplicar `uv run alembic upgrade head` en un entorno autorizado, revisar el SQL, comprobar la conexión y el rol PostgreSQL, planificar respaldo y ventana de despliegue y ejecutar pruebas de integración sobre una base PostgreSQL/Supabase separada. La suite académica actual cubre contratos y aislamiento a nivel de código; el CRUD extremo a extremo contra las nuevas tablas queda pendiente hasta disponer de ese entorno o autorización explícita para migrar.

## Datos de demostración

`scripts/seed_academic_demo.py` crea un conjunto ficticio e idempotente: una sede, un programa independiente, un nivel, dos asignaturas, un período, dos grupos y asignaciones a membresías docentes que ya existan. No crea perfiles, usuarios, roles ni instituciones. Requiere una institución activa, un actor con `academic:manage` y, opcionalmente, membresías docentes activas de esa misma institución. Cada identificador demo es determinista y queda bajo el prefijo `DEMO-`.

El seed valida `APP_ENV=local|test`, que `DATABASE_URL` y `SUPABASE_URL` apunten al mismo proyecto, que `--confirm-project-ref` coincida con el proyecto configurado y que todas las tablas existan. Antes de ejecutar se deben aplicar y revisar las migraciones de Fase 1 en el entorno que se usará para pruebas; el seed no aplica migraciones ni elimina datos. Ejemplo desde `apps/api`:

```powershell
uv run python scripts/seed_academic_demo.py `
  --institution-id <UUID_INSTITUCION_ACTIVA> `
  --actor-id <UUID_USUARIO_ADMINISTRADOR> `
  --confirm-project-ref <REF_SUPABASE> `
  --teacher-membership-id <UUID_MEMBRESIA_DOCENTE>
```

Se pueden repetir `--teacher-membership-id` para asignar varios docentes a ambos grupos. El script devuelve los UUID creados en JSON. Sin las migraciones institucional y académica aplicadas, termina antes de insertar filas.
