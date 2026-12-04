# Verificación de Fase 2 — 16 de noviembre de 2026

Este informe registra el cierre de Fase 2. Posteriormente se aplicó Fase 3 y se conectó su generador de preguntas al RAG; consultar `docs/phase-3-verification.md` para el estado actual, las nuevas migraciones y las verificaciones adicionales.

## Componentes

- API: `apps/api/app/documents_rag/{models,schemas,router,service,repository,providers,storage,pdf,worker}.py`.
- Worker: `apps/worker/run.py`, `package.json` y `README.md`; reutiliza el entorno uv de la API.
- Frontend: `apps/web/src/features/curriculum/`, ruta `/institutions/:institutionId/curriculum`, traducciones en español e inglés y enlace desde la institución.
- Seguridad de caché: `apps/web/src/features/auth/provider.tsx` y su prueba; se descartan datos privados al cambiar de identidad.
- Configuración: `apps/api/app/core/config.py`, `.env.example`, `pyproject.toml`, `uv.lock`, registro de router/modelos en FastAPI/Alembic y workspace pnpm.
- Documentación: `apps/api/CURRICULUM.md`, README y textos del aula que antes afirmaban que RAG no estaba implementado.

## Migración

Revisión `97815df9815c`, padre `a28be06f1c92`. SQL revisable en `docs/curriculum-migration.sql`, generado sin conectarse mediante:

```powershell
# Desde apps/api
uv run alembic upgrade a28be06f1c92:97815df9815c --sql
uv run alembic heads
```

Crea diez tablas, extensión vector, índice HNSW, restricciones, RLS y permisos curriculares. El downgrade elimina esos permisos y tablas; conserva la extensión porque puede ser compartida. No ejecutar downgrade sobre datos reales sin autorización.

El usuario autorizó expresamente aplicar solo Fase 2. Se comparó el SQL generado con el archivo revisado y se comprobó el proyecto y la revisión previa antes de ejecutar `alembic upgrade 97815df9815c`. El estado actual confirmado en eduMentor es **`97815df9815c`**. Se verificaron diez tablas con RLS, acceso directo revocado para `anon`/`authenticated`, permisos curriculares, pgvector 0.8.2 en `extensions` e índice HNSW.

**No usar `upgrade head` para activar solo Fase 2**: el head también incluye aula/Fase 3, revisión `080235effdd6`, cuya dependencia se ajustó antes de aplicarla. Se confirmó que `classroom_activities` no existe: la Fase 3 no se aplicó.

## Verificaciones ejecutadas

| Comando, desde su aplicación | Resultado |
|---|---|
| `uv run pytest -q --disable-warnings` | Revalidación posterior a la migración: **24 pruebas aprobadas** en 193,40 segundos, una advertencia; PostgreSQL de Supabase mediante pooler de sesión |
| `uv run ruff check .` | Correcto |
| `uv run ruff format --check .` | 61 archivos con formato correcto |
| `uv run pyright` | Cero errores |
| `uv run python -m compileall -q app ../worker` | Correcto |
| Arranque temporal de Uvicorn y consulta HTTP | `/health` 200, `{"status":"ok"}`; 17 rutas curriculares en OpenAPI |
| `pnpm --filter web test` | 12 pruebas aprobadas, cinco archivos |
| `pnpm --filter web lint` | Correcto |
| `pnpm --filter web build` | Correcto; advertencia de bundle principal mayor de 500 kB |
| `git diff --check` | Sin errores de espacios; avisos de normalización CRLF en Windows |

Los ejecutables locales del entorno uv y pnpm se utilizaron directamente cuando el sandbox no encontraba sus shims. Las pruebas PostgreSQL crean esquemas sintéticos y revierten la transacción externa. No utilizan SQLite. La prueba RAG procesa un PDF sintético real y ejecuta la migración, recuperación pgvector, revisión, publicación, adopción, aislamiento, cuotas, reintentos, contratos HTTP y revisiones de planes. Storage y generación se sustituyen exclusivamente dentro de estas pruebas.

Después de la suite completa se ejecutó `uv run pytest tests/test_documents_rag.py tests/test_config.py -q --disable-warnings`: **8 pruebas aprobadas en 83,39 segundos**. Incluye las nuevas comprobaciones de RLS, permisos directos, reversión de la migración y rechazo de claves como nombres de modelo.

Un escaneo de los 148 archivos no ignorados no encontró coincidencias con las credenciales privadas configuradas. `.env` está ignorado. Se redujo el traceback predeterminado de pytest y se ocultó `DATABASE_URL` en la representación de Settings para evitar diagnósticos que incluyan parámetros sensibles. Las credenciales expuestas en diagnósticos anteriores deben rotarse fuera del repositorio.

## Integraciones reales

- Supabase eduMentor está saludable. La conexión directa de esta red carece de IPv6. Se verificó el pooler de sesión IPv4 del mismo proyecto y se ajustó únicamente la configuración privada local para usarlo con TLS.
- OpenRouter respondió correctamente a una solicitud sintética de embeddings con 1536 dimensiones, modelo `openai/text-embedding-3-small`.
- Tras la actualización del usuario, DeepSeek respondió correctamente a la solicitud de chat con JSON válido. Quedó resuelto el bloqueo previo por HTTP 402.
- La nueva credencial de Storage funcionó. Faltaba el bucket, por lo que se creó `curriculum-private` mediante la API de Storage: privado, MIME PDF y límite de 30 MiB. No se modificaron buckets existentes.

Se ejecutó una verificación integrada con servicios reales: PDF sintético de dos páginas, carga/descarga y URL firmada, extracción en subproceso, embeddings OpenRouter, propuesta de cuatro elementos con DeepSeek, revisión/publicación y chat de dos docentes distintos. Ambos chats devolvieron dos citas válidas con versión y página correctas. La prueba invocó los servicios con perfiles sintéticos dentro de una transacción; no creó cuentas Auth ni validó un inicio de sesión real. Las filas de prueba se revirtieron y se eliminó únicamente el objeto Storage creado por esa ejecución.

La consulta posterior confirmó cero instituciones/documentos sintéticos restantes, cero objetos en el bucket curricular y cero trabajos en cola. La revisión automática bloqueó ejecutar `worker/run.py --once` sobre la cola compartida porque podría procesar un trabajo real que apareciera durante la comprobación. No se ejecutó ese comando ni se eludió el bloqueo. Se validó el procesamiento únicamente con el identificador del job sintético y se comprobó por separado la importación del lanzador sin invocar su bucle de reclamación.

Se separaron endpoint y secreto de embeddings (`AI_EMBEDDING_API_URL`, `AI_EMBEDDING_API_KEY`) del chat (`AI_API_URL`, `AI_API_KEY`). Los secretos solo permanecen en el archivo privado y no deben colocarse en nombres de modelo ni variables `VITE_*`.

## Pendientes externos y límites

La autorización, migración, saldo de DeepSeek y credencial de Storage quedaron resueltos. OCR requiere instalación operada de OCRmyPDF y validación; no se ha comprobado con PDF curriculares reales de 200+ páginas. La extracción conserva texto y páginas, sin garantizar fidelidad de tablas complejas.

Los asesores de seguridad de Supabase reportaron avisos informativos de RLS sin políticas. Es intencional para las tablas gestionadas exclusivamente por FastAPI, con acceso directo revocado. Referencia: [RLS sin políticas](https://supabase.com/docs/guides/database/database-linter?lint=0008_rls_enabled_no_policy). También reportaron protección de contraseñas filtradas deshabilitada en Auth; se conserva como configuración pendiente de endurecimiento antes de producción, sin cambiar las preferencias de autenticación del proyecto: [protección de contraseñas](https://supabase.com/docs/guides/auth/password-security#password-strength-and-leaked-password-protection).

El evaluador `apps/api/scripts/evaluate_rag.py` está preparado con tres preguntas sintéticas; la evaluación de calidad del modelo real y la QA autenticada del navegador siguen pendientes. Las pruebas actuales no demuestran rendimiento bajo carga, contención entre varios workers ni conformidad WCAG completa. La integración del generador de preguntas de Fase 3 no forma parte de esta corrección de Fase 2.

Skills aplicadas: Supabase, Supabase Postgres best practices, shadcn y las guías de frontend/React consultadas para esta implementación.
