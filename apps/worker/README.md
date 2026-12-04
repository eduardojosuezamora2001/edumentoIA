# Worker de documentos curriculares

Proceso separado del servidor HTTP. Comparte el código del monolito y el entorno Python bloqueado de `apps/api`; no crea un segundo entorno virtual ni otro backend.

Desde la raíz:

```powershell
pnpm --filter worker dev
```

Desde `apps/worker`:

```powershell
uv run --project ../api python run.py --once
```

El lanzador cambia al directorio de la API para leer su `.env`. Las migraciones deben estar aplicadas antes de iniciarlo. `pnpm dev` también incluye este proceso mediante Turborepo.

Los scripts de desarrollo usan `apps/api/.venv` directamente, por lo que `uv` no necesita estar en el `PATH` durante `pnpm dev`. Para crear o actualizar ese entorno, ejecutar `uv sync` desde `apps/api` una vez. El worker no crea otro entorno.

El worker atiende tanto `document_processing_jobs` como `question_generation_jobs`. La segunda cola genera propuestas de preguntas con las fuentes RAG autorizadas; nunca aprueba ni publica preguntas. Requiere la migración `c34e2901ab67`. Reiniciar el proceso tras actualizar el código. Las verificaciones sobre un proyecto compartido deben limitarse a trabajos sintéticos identificados; no ejecutar `--once` como prueba si podría reclamar un trabajo real ajeno.

La tabla `document_processing_jobs` es la cola persistente y se registra junto con la versión dentro de la misma transacción. La reclamación usa `FOR UPDATE SKIP LOCKED`, lease de veinte minutos, renovación por lote y token de propiedad. Tres intentos como máximo con espera exponencial; una recuperación vencida no puede sobrescribir el resultado del worker que tenga el token actual. Los errores no registran contenido del PDF ni secretos.

El PDF se descarga de un bucket privado, se extrae en un subproceso con timeout y límites de páginas/texto, se divide por página/párrafos y se generan embeddings de 1536 dimensiones. Los fragmentos y la propuesta se publican atómicamente en estado `awaiting_review`, nunca como currículo aprobado. Los PDF escaneados requieren `OCR_COMMAND` apuntando a OCRmyPDF con sus dependencias; sin él se informa `ocr_required`. No se instala ni ejecuta un binario OCR de procedencia desconocida.

Los límites internos y el timeout no sustituyen los límites de memoria/CPU del sistema operativo o contenedor. Configure esos límites en el despliegue y agregue análisis de malware antes de aceptar archivos no confiables en producción. Las tablas conservan el error, progreso y métricas; el administrador puede reintentar tras corregir la configuración.
