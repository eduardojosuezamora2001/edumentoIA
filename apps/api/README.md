# API institucional

El módulo académico y sus migraciones aplicadas se documentan en [ACADEMIC.md](ACADEMIC.md).
El alta inicial del verificador de plataforma y la ruta `/admin` se documentan en [ADMIN_BOOTSTRAP.md](ADMIN_BOOTSTRAP.md).
El aula y evaluaciones de Fase 3, sus contratos y dependencias pendientes están en [CLASSROOM.md](CLASSROOM.md).
La gestión académica de Fase 4 está en [STUDENTS.md](STUDENTS.md), [ATTENDANCE.md](ATTENDANCE.md) y [GRADEBOOK.md](GRADEBOOK.md).
La implementación de currículo y RAG de Fase 2 está en [CURRICULUM.md](CURRICULUM.md), con configuración del worker, Storage y proveedor de IA.

Esta fase implementa gobierno de organizaciones e instituciones. Usa Supabase Auth para verificar cada bearer token mediante `GET /auth/v1/user`; los permisos se leen de PostgreSQL en cada operación sensible. El navegador no recibe credenciales de base de datos.

## Configuración

Copiar `.env.example` a `.env` y completar `DATABASE_URL`, `SUPABASE_URL` y `SUPABASE_PUBLISHABLE_KEY`. La clave publicable no equivale a una conexión PostgreSQL. `DATABASE_URL` debe apuntar al mismo proyecto que `SUPABASE_URL` y permanecer solo en el servidor. Se acepta el formato estándar `postgresql://`, que la aplicación adapta a `postgresql+psycopg://` para SQLAlchemy asíncrono. Para migraciones Supabase recomienda conexión directa; si la red local solo tiene IPv4, se puede usar el pooler en modo sesión. La contraseña debe codificarse para URL si contiene caracteres especiales.

```powershell
uv sync
uv run alembic current
uv run uvicorn app.main:app --reload
uv run pytest
uv run ruff check .
uv run pyright
```

Consultar la revisión aplicada en Supabase `eduMentor` con `uv run alembic current`. Para cambios futuros, revisar el SQL y las políticas antes de ejecutar una revisión concreta de Alembic. Las pruebas de integración requieren `DATABASE_URL`. Si falta la variable, pytest omite las pruebas que requieren PostgreSQL.

## Base territorial del MEP

La revisión `9d7e2b4a6f31` agrega Direcciones Regionales de Educación, circuitos internos de cada DRE y el historial de adscripción de los centros. MEP es la organización rectora. Cada centro puede tener períodos sucesivos en distintos circuitos de su organización. PostgreSQL rechaza períodos solapados mediante `btree_gist`. Las tablas tienen RLS y están reservadas para acceso desde la base de datos del servidor. Esta etapa prepara el esquema para los permisos y pantallas de §34 del [planeamiento](../../docs/planeamiento.md).

Para validar la migración con datos ficticios en un esquema temporal que se revierte al finalizar, ejecutar `uv run pytest -q tests/test_mep_territorial_migration.py` desde `apps/api` con un `DATABASE_URL` de pruebas.

## Permisos territoriales del MEP

La revisión `5e1c8a4d2b73` define los perfiles `mep_central`, `mep_regional` y `mep_circuit`. El perfil central se concede por verificación de plataforma, con ámbito explícito de organización. El nivel central puede conceder o revocar los perfiles regional y de circuito con evidencia. Cada concesión tiene su propio ámbito y vigencia. La prueba territorial usa personas y centros ficticios en un esquema PostgreSQL que se revierte al finalizar.

| Ruta bajo `/api/v1/organizations/{organization_id}` | Uso |
| --- | --- |
| `GET` y `POST /territorial-grants` | Consultar y conceder perfiles según el alcance del verificador o de la autoridad central. |
| `POST /territorial-grants/{grant_id}/revoke` | Revocar una concesión con motivo. |
| `GET` y `POST /territorial-proposals` | Consultar la bandeja o proponer `register`, `assign` o `director` dentro de una DRE. |
| `POST /territorial-proposals/{proposal_id}/review` | La autoridad central aprueba o rechaza. Si cambió la adscripción de origen o expiró la concesión regional, una aprobación requiere una propuesta válida. |
| `POST /institutions/{institution_id}/circuit-assignment` | La autoridad central cambia el circuito y conserva el historial. |
| `POST /institutions` | Enviar `circuit_id` para un alta territorial con permiso central. |

`GET /api/v1/me/institution-directory` admite `regional_directorate_id` y `circuit_id` además del cursor y los demás filtros. Supervisión puede consultar el estado y la dirección registrada dentro de su circuito. La aprobación central de una propuesta de dirección inicia la designación existente, que exige aceptación de la persona candidata y aprobación independiente. Los centros que todavía carecen de adscripción siguen usando la regla previa de jurisdicción; una vez adscrito, el centro usa las concesiones territoriales vigentes. La gestión local sigue a cargo de las membresías institucionales. La autorización normativa conserva sus propios permisos.

### Navegación territorial del MEP (3A)

- `GET /api/v1/organizations/{id}/regional-directorates` devuelve las regionales visibles y las capacidades de acceso al catálogo académico y a los centros sin adscripción verificada.
- `GET /api/v1/organizations/{id}/regional-directorates/{region_id}` devuelve una regional visible con los circuitos autorizados. Los identificadores de otra organización o fuera del ámbito se tratan como no disponibles.
- La ficha de un centro devuelve su ruta territorial vigente y señala si la cuenta puede abrir el directorio regional. El frontend usa el listado anterior de centros en una vista de transición para las autoridades que conservan ese acceso. El catálogo oficial permanece en la organización MEP.

### Creación territorial y piloto ficticio

La revisión `2c8e4a1f7b96` concede `mep:manage_territory` solo al perfil central explícito. `POST /api/v1/organizations/{id}/regional-directorates` crea una DRE. `POST /api/v1/organizations/{id}/regional-directorates/{region_id}/circuits` crea un circuito dentro de esa DRE. Ambos endpoints registran auditoría y rechazan los códigos repetidos en su ámbito.

`scripts.seed_mep_territorial_demo` valida el proyecto específico de eduMentor y requiere el identificador de una cuenta verificadora. Ejecutarlo sin `--apply` para inspeccionar la carga y revertir la transacción. Añadir `--apply` para guardar el piloto autorizado. El script conserva las cuentas existentes, los dos centros piloto y cualquier adscripción o dirección preexistente incompatible con la carga.

### Gestión administrativa desde el nivel central

La revisión `46a7d218f5c3` añade `mep:manage_institution_admin` al perfil territorial central verificado. El backend comprueba la organización desde el centro consultado. La autoridad puede listar dirección y administradores, invitar administradores y suspender, reactivar o revocar membresías exclusivamente administrativas. Las invitaciones conservan la validación del destinatario y el permiso del emisor al aceptarse. El API de personal entrega las acciones permitidas por fila y `GET /api/v1/institutions/{institution_id}/staff-capabilities` informa qué roles se pueden invitar.

## Activación controlada

La migración crea los roles `platform/verifier`, `platform/normative_publisher`, `organization/authority`, `institution/director` e `institution/administrator`. No asigna ninguno a usuarios. Un operador debe verificar externamente a la primera persona responsable y registrar manualmente su `platform_membership` con rol `verifier` mediante un procedimiento administrativo auditado. La aplicación no concede privilegios iniciales por correo ni por un parámetro enviado desde el cliente.

Una persona debe iniciar sesión en Supabase y llamar `POST /api/v1/profiles/me` antes de poder ser designada. Una solicitud independiente se presenta con `POST /api/v1/organization-requests`; un verificador distinto del solicitante la aprueba o rechaza con motivo. El solicitante **no recibe autoridad automáticamente**: el verificador registra el alcance y la evidencia al conceder `organization/authority`.

La persona candidata a dirección debe aceptar la designación desde una sesión autenticada con correo verificado. La aceptación no activa el cargo: requiere aprobación independiente y ejecución por una autoridad de la organización competente.

Las autoridades MEP/INA requieren verificación y evidencia reales fuera de la aplicación antes de habilitarse. El campo `evidence_ref` registra la referencia a esa evidencia; la API no certifica su autenticidad.

## Endpoints principales

Todos excepto `/health` requieren `Authorization: Bearer <token de Supabase Auth>`.

| Método | Ruta | Acción |
|---|---|---|
| POST | `/api/v1/profiles/me` | Registrar perfil de identidad autenticada |
| GET | `/api/v1/me/context` | Descubrir organizaciones verificadas e instituciones activas propias |
| POST | `/api/v1/organization-requests` | Solicitar alta independiente |
| GET | `/api/v1/organization-requests` | Revisar solicitudes pendientes, verificador de plataforma |
| POST | `/api/v1/organization-requests/{id}/approve` | Aprobar solicitud, verificador de plataforma |
| POST | `/api/v1/organization-requests/{id}/reject` | Rechazar solicitud con motivo, verificador de plataforma |
| POST | `/api/v1/organizations` | Registrar organización verificada, verificador de plataforma |
| POST | `/api/v1/organizations/{id}/authorities` | Habilitar autoridad con evidencia y jurisdicción |
| POST | `/api/v1/organizations/{id}/authorities/{membership_id}/revoke` | Revocar autoridad |
| GET/POST | `/api/v1/organizations/{id}/institutions` | Listar o crear instituciones dentro del alcance |
| POST | `/api/v1/institutions/{id}/director-transfers` | Iniciar designación o sucesión |
| POST | `/api/v1/director-transfers/{id}/accept` | Aceptación del candidato |
| POST | `/api/v1/director-transfers/{id}/approve` | Aprobación por otra autoridad habilitada |
| POST | `/api/v1/director-transfers/{id}/execute` | Ejecución transaccional |
| POST | `/api/v1/institutions/{id}/staff-invitations` | Invitar administrador |
| POST | `/api/v1/staff-invitations/accept` | Aceptar token en cuerpo JSON |
| GET | `/api/v1/institutions/{id}/staff` | Listar personal autorizado |
| PATCH | `/api/v1/institutions/{id}/staff/{membership_id}` | Suspender o reactivar personal |
| POST | `/api/v1/institutions/{id}/staff/{membership_id}/revoke` | Revocar personal, salvo director activo |
| POST | `/api/v1/institutions/{id}/suspend`, `/reactivate`, `/archive` | Cambiar estado con motivo |
| GET | `/api/v1/institutions/{id}/audit-events` | Consultar auditoría institucional |

La creación de instituciones requiere `Idempotency-Key` UUID. Repetir la misma clave con el mismo contenido devuelve la institución existente; usarla con contenido distinto devuelve `409`. Las invitaciones duran siete días; solo se almacena el hash del token. El token se devuelve una sola vez al emisor para entrega por un canal seguro. No hay envío de correo en esta fase.

Las tablas se crean en `public` con RLS habilitado y sin políticas de acceso directo. Las operaciones están mediadas por FastAPI, que comprueba identidad, rol, organización, jurisdicción, institución, estado y recurso. La conexión PostgreSQL del backend debe mantenerse privada y limitada operacionalmente; si usa un rol que omite RLS, la autorización efectiva depende de FastAPI. Antes de habilitar acceso directo mediante Data API o Storage se requieren políticas RLS específicas y pruebas con los roles reales.

## Límites actuales

La migración está aplicada en `eduMentor`. Alembic y la prueba de integración SQLAlchemy se verificaron contra esa base; la prueba usa una transacción externa que se revierte al terminar. No se implementaron correo transaccional, verificación documental automática, recuperación excepcional de dirección, políticas de retención ni publicación normativa. Esas operaciones requieren definiciones y validaciones externas antes de producción.

### Browser authentication

Browser requests use a host-only HttpOnly cookie containing an opaque session
identifier. The API stores its SHA-256 digest and Supabase credentials in a
restricted PostgreSQL table. Refresh is serialized by row lock. Sessions expire
after 30 minutes without API activity or eight hours from login. Logout deletes
the server-side session. Existing API clients can continue using Supabase bearer
tokens. Configure PostgreSQL disk and backup encryption and restrict database
operator access because the table holds Supabase credentials.

Before starting the updated API, apply Alembic revision `aa3f178b902e` to the
target database. For local HTTP use `APP_ENV=local`, open the frontend at
`http://localhost:5173` and use `http://localhost:8000` for the API. Use the
same hostname for both services. For a deployment set `APP_ENV=production`, serve
both through HTTPS on the same site and put only trusted frontend origins in
`CORS_ORIGINS`. Keep auth responses out of CDN caches.

CORS accepts exact origins (scheme, host and optional port). Set
`CORS_ORIGINS` to a JSON array. Use HTTPS outside local development and omit
paths, trailing slashes and wildcards. An empty array disables cross-origin
access and browser writes until a trusted origin is configured.

Browser authentication and API writes with a session cookie require a trusted
`Origin` and `X-EduMentor-Request: 1`. The frontend sends that header
automatically. Authenticated writes using the cookie also check
`X-EduMentor-User` against the session identity. Scripts using Bearer tokens
without cookies can make requests without an `Origin` header.

For magic links, add the frontend origin to Supabase Auth's redirect allowlist
and use a template with the standard confirmation URL. Open the link in the
browser that requested it so the API can complete the PKCE exchange. Previously
issued links and browser token sessions need a fresh sign-in.

### Assessment question media

The private classroom Storage bucket must accept PNG, JPEG, MP3 (`audio/mpeg`),
WAV (`audio/wav`) and MP4 (`video/mp4`), in addition to existing PDF
attachments. The question upload endpoint accepts up to 10 MiB per file.

Each listening question stores its playback limit in the published question
snapshot. FastAPI locks the attempt before authorizing an audio start. Pausing
and resuming the current player uses the same authorization. Retrying a start
with the same request ID during its 60-second lease does not spend another
play. The allowance counts authorizations within the application. A signed
Storage URL remains usable until it expires.
