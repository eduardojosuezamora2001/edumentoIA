# Currículo, documentos y RAG — Fase 2

## Implementación y dependencias

Dominio `app/documents_rag`, SPA en `features/curriculum` y proceso en `apps/worker`. Se reutilizan Supabase Auth, PostgreSQL, Storage, membresías, roles, asignaciones docentes y auditoría. Solo se agregaron `pypdf` y `pgvector`, fijados en `uv.lock`. No hay un proveedor simulado en producción.

La migración `97815df9815c` parte de `a28be06f1c92` y habilita la extensión `vector`. Crea documentos, versiones, cola, fragmentos, adopciones, conversaciones/mensajes, planes/revisiones y cuotas diarias. Todas las tablas tienen RLS y acceso directo revocado para `anon` y `authenticated`. FastAPI autoriza cada recurso con la conexión privada del servidor. La migración de aula `080235effdd6` depende de esta revisión para respetar el orden Fase 2 → Fase 3.

La revisión `97815df9815c` se aplicó en **eduMentor** el 16 de noviembre de 2026 con autorización expresa. Se verificaron las diez tablas, RLS, permisos, pgvector 0.8.2 e índice HNSW. Posteriormente se aplicaron `080235effdd6` y `c34e2901ab67` para el aula y su generación de preguntas con RAG; ver `CLASSROOM.md`.

El adaptador HTTP admite proveedores compatibles para `/embeddings` y `/chat/completions`, salida JSON y embeddings de **1536 dimensiones**. Se pueden separar las credenciales y el endpoint de chat y embeddings. La configuración ausente devuelve `503`, sin generar contenido ficticio. El operador eligió DeepSeek para chat y OpenRouter para embeddings; estos servicios requieren credenciales y saldo propios.

## Variables y ejecución

En `apps/api/.env`:

| Variable | Uso |
|---|---|
| `DATABASE_URL` | PostgreSQL de Supabase; ya usada por SQLAlchemy |
| `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` | Validación de identidad existente |
| `SUPABASE_STORAGE_SECRET_KEY` | Clave privada de servidor, nunca `VITE_*` |
| `CURRICULUM_STORAGE_BUCKET` | `curriculum-private`; el bucket debe existir y ser privado |
| `AI_API_URL` | Base del proveedor de chat; por ejemplo `https://api.deepseek.com` |
| `AI_API_KEY` | Secreto del proveedor; opcional solo si el proveedor autorizado no lo requiere |
| `AI_EMBEDDING_API_URL` | Base opcional separada; OpenRouter: `https://openrouter.ai/api/v1` |
| `AI_EMBEDDING_API_KEY` | Secreto opcional de embeddings; nunca usarlo como nombre de modelo |
| `AI_EMBEDDING_MODEL`, `AI_CHAT_MODEL` | Nombres reales de modelos disponibles en el proveedor |
| `RAG_DAILY_CALLS` | Operaciones de IA por institución/día UTC; por defecto 100 |
| `RAG_DAILY_TOKENS` | Créditos de tokens reservados por institución/día; por defecto 2 000 000 |
| `RAG_DISTANCE_THRESHOLD` | Distancia coseno máxima; por defecto 0.35, requiere calibración |
| `DOCUMENT_MAX_PAGES`, `DOCUMENT_MAX_BYTES` | Por defecto 500 páginas y 30 MiB |
| `OCR_COMMAND` | Ruta opcional a OCRmyPDF instalado y administrado por el operador |

Para DeepSeek/OpenRouter: `AI_CHAT_MODEL=deepseek-chat` y `AI_EMBEDDING_MODEL=openai/text-embedding-3-small`. Este último produce los vectores de 1536 dimensiones utilizados por el índice. Si se cambia el modelo se deben reprocesar las fuentes; no se comparan vectores de modelos distintos.

Si el equipo no tiene IPv6, usar en `DATABASE_URL` el **Session pooler** del mismo proyecto, puerto 5432 y usuario `postgres.<project-ref>`, desde Connect en Supabase. No sustituir la base por otra tecnología. Referencia: [conexiones PostgreSQL](https://supabase.com/docs/guides/database/connecting-to-postgres).

Crear el bucket privado mediante Supabase Storage con límite igual al configurado y MIME PDF. La aplicación comprueba que siga siendo privado antes de cargar, descargar o firmar; nunca lo convierte en público. El bucket no se crea desde SQL ni a espaldas del operador. Las URLs duran 60 segundos y se emiten después de comprobar permisos.

```powershell
# apps/api: aplicar únicamente Fase 2 en un entorno autorizado
uv sync
uv run alembic upgrade 97815df9815c
uv run uvicorn app.main:app --reload
# raíz, otra terminal
pnpm --filter worker dev
pnpm --filter web dev
```

La API y el worker comparten el entorno de `apps/api`. Los nombres de modelos no son intercambiables sin reindexar: cada fragmento registra el modelo de embedding y la búsqueda exige coincidencia. Cambiar dimensiones requiere una migración nueva.

## Flujo y garantías

1. El usuario registra título, procedencia, licencia y asociaciones académicas válidas de su institución. El ámbito puede ser personal, institucional u oficial. Registrar algo como oficial requiere el rol normativo de plataforma verificado existente (`regulations:publish`); un director por sí solo no lo obtiene.
2. La carga binaria tiene límite durante lectura y firma PDF. El hash SHA-256 evita duplicar una versión del mismo documento y la numeración se asigna bajo bloqueo. El límite inicial es 500 MiB de documentos por institución. El almacenamiento precede a la transacción de versión+trabajo: un fallo de commit puede dejar un objeto privado huérfano, nunca un trabajo falsamente completado. Falta conciliación de esos objetos según la retención que se apruebe.
3. El worker valida estructura, cifrado y número de páginas con pypdf; ejecuta OCR si está configurado; conserva números de página y texto en disposición de tabla cuando es extraíble. No garantiza reconstrucción perfecta de tablas ni OCR perfecto. La carga HTTP no espera extracción, OCR o embeddings.
4. Se fragmenta por página/párrafos con encabezados heurísticos y un máximo de 2000 caracteres. El tope inicial es 2000 fragmentos y dos millones de caracteres por PDF. Los embeddings se generan en lotes, con límite de reintentos y progreso persistente.
5. La extracción propone hasta 100 elementos con tipo, etiqueta, ID de fragmento y cita literal. La API verifica esas citas contra el texto almacenado. Un administrador o el propietario de una fuente personal revisa, corrige, agrega desde fragmentos, aprueba o rechaza. Las versiones publicadas son inmutables mediante la API.
6. Una versión institucional publicada es compartida entre miembros autorizados. Una fuente personal solo es recuperable por su propietario. Una fuente oficial publicada puede ser adoptada explícitamente por otra institución conforme a la licencia y la verificación humana; la adopción no copia ni reprocesa el PDF.
7. La búsqueda combina selección explícita de versiones, estado publicado, ámbito/propiedad/adopción y modelo dentro del SQL antes de devolver contexto. Usa distancia coseno e índice HNSW. No hay búsqueda vectorial global sin permisos.
8. La IA recibe únicamente fragmentos autorizados. Preguntas, objetivos y documentos se mantienen como datos en el mensaje de usuario, separados de las instrucciones de seguridad. No se le conceden herramientas para consultar la base ni cambiar permisos. Las citas desconocidas o cuyo texto no coincida son rechazadas; la página, título y número de versión salen de PostgreSQL, nunca de un número inventado por el modelo. Sin fragmentos o citas válidas no se entrega una respuesta afirmativa sin evidencia.
9. Cada respuesta registra conversación privada, modelo, uso reportado y reserva de tokens. El usuario ve claramente la sugerencia IA y las citas extraídas. La validación literal de citas no demuestra por sí sola que toda la respuesta sea semánticamente correcta: requiere evaluación con el proveedor y revisión humana.
10. La generación de plan requiere asignación docente activa al grupo. Recupera fuentes publicadas y genera un borrador editable con referencias, duración y objetivos. Los cambios crean revisiones; la aprobación humana conserva el historial y las fuentes. No crea notas oficiales, exámenes ni decisiones disciplinarias.

Las reservas actuales son de 16 000 créditos de tokens por operación. Son un presupuesto conservador operativo, no una factura ni un límite monetario exacto del proveedor. Se registran tokens de generación reportados y métricas de páginas/fragmentos/tiempo; calcular moneda requiere precios contractuales y reconciliar uso de embeddings. Los fallos consumen reserva para limitar abuso. La selección de umbral, modelos y cuotas debe validarse con el corpus real.

El Generador IA del aula tiene su propio flujo de revisión. El docente puede previsualizar las preguntas y consultar las citas, y guardar el resultado en **Mis actividades** como borrador. La configuración, reutilización entre grupos y publicación se gestionan desde el aula y la Biblioteca docente. Véase [Aula y evaluaciones](CLASSROOM.md).

## API

Prefijo `/api/v1/institutions/{institution_id}/curriculum`. Los contratos de entrada/salida principales están definidos con Pydantic y disponibles en `/docs`.

| Método | Ruta | Operación |
|---|---|---|
| GET | `/capabilities` | Permisos de revisión e integraciones configuradas |
| GET/POST | `/documents` | Biblioteca paginada/búsqueda o registro de metadatos |
| GET/POST | `/documents/{id}/versions` | Historial o carga binaria PDF deduplicada |
| GET | `/versions/{id}` | Versión, propuesta, estado/progreso/error/métricas |
| POST | `/versions/{id}/retry` | Reintentar trabajo fallido |
| PUT | `/versions/{id}/review` | Editar/aprobar/rechazar con revisión optimista |
| POST | `/versions/{id}/publish` | Publicar versión humana aprobada |
| GET | `/official-sources` | Metadatos de fuentes oficiales publicadas |
| POST | `/versions/{id}/adopt` | Adopción institucional autorizada |
| GET | `/versions/{id}/source` | URL temporal del original autorizado |
| GET | `/versions/{id}/chunks?page=N` | Texto extraído de una página autorizada |
| POST | `/chat` | Recuperación, respuesta fundamentada o abstención |
| GET | `/conversations`, `/conversations/{id}` | Historial privado; revalida permisos de las fuentes |
| GET/POST | `/plans` | Historial o generación de borrador docente |
| PUT | `/plans/{id}` | Nueva revisión editable/aprobación humana |
| GET | `/plans/{id}/revisions` | Historial y referencias autorizadas |

No se envían claves de servidor a la SPA. Los permisos `curriculum:read` y `curriculum:upload` se asignan a docente/director/administrativo; `curriculum:publish` solo a director/administrativo. El ámbito oficial exige adicionalmente autoridad normativa de plataforma verificada.

## Pantallas y pruebas

Ruta `/institutions/:institutionId/curriculum`, enlazada desde la institución. Incluye biblioteca con paginación/búsqueda, carga/versiones/progreso, editor de propuesta por página, adopciones, chat e historial con citas/enlaces de página, generador/editor/historial de planificaciones. Hereda Roboto, temas, accesibilidad semántica y traducciones `es-CR`/`en`. La caché se limpia al cambiar de identidad.

Las pruebas automatizadas usan PDF genuino sintético, pgvector y migración real en un esquema Supabase aleatorio que se revierte. Solo dentro de tests se sustituyen Storage y el proveedor por adaptadores deterministas. Cubren revisión/publicación, dos profesores compartiendo versión, denegación entre instituciones y fuentes personales, adopción oficial, recuperación vectorial, ausencia de evidencia, reintentos/cuotas y versiones de planes. Vitest cubre la selección de fuentes, citas de página y ausencia de respuestas ficticias cuando no hay proveedor.

`tests/fixtures/rag_quality.json` y `scripts/evaluate_rag.py` permiten evaluar tres preguntas sobre el corpus sintético de redes con el proveedor real. Requiere una versión publicada de ese corpus y `RAG_EVAL_ACCESS_TOKEN` en el entorno del proceso. Consume cuota y puede generar costos del proveedor; no se ejecuta automáticamente sin credenciales ni se presenta como evaluación del modelo real si solo se usan adaptadores de prueba.

Se verificó el flujo alojado con un PDF sintético de dos páginas: carga/descarga y URL firmada en Storage privado, extracción, embeddings OpenRouter, propuesta estructurada DeepSeek, revisión/publicación y consultas fundamentadas de dos docentes distintos. Cada consulta devolvió dos citas verificadas contra la fuente. Los datos sintéticos se revirtieron y se eliminó únicamente el archivo temporal creado por esa verificación. No se crearon identidades en Supabase Auth ni se sustituyó la autenticación de producción; la prueba integrada invocó servicios con perfiles transaccionales sintéticos.

El bucket `curriculum-private` está creado como privado, limitado a PDF y 30 MiB. DeepSeek y OpenRouter respondieron correctamente con las credenciales actualizadas. Pendientes: OCR real, validación con PDF curriculares autorizados de 200+ páginas, evaluación ampliada de calidad y QA autenticada del navegador. La validación PDF y los timeouts no sustituyen escaneo de malware ni límites de recursos del despliegue. No hay fidelidad garantizada de OCR/tablas, acceso directo Data API ni publicación oficial automática. No se modificó `planeamiento.md`.
