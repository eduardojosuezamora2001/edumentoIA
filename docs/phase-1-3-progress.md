# Estado de los pendientes de fases 1–3

Actualizado el 17 de noviembre de 2026. El documento maestro `planeamiento.md` conserva sus casillas originales; este archivo registra lo verificado en el repositorio.

## Cerrado en esta iteración

- Fase 1: `GET /api/v1/me/context` deriva organizaciones verificadas e instituciones activas desde membresías del usuario autenticado. La portada ofrece enlaces por nombre y conserva la apertura administrativa por UUID. CORS permite `Idempotency-Key` para crear instituciones desde el navegador.
- Fase 1: paquete `@workspace/api-client` con rutas y contratos generados desde FastAPI. `pnpm generate:api-client` reproduce la generación; el selector de ámbitos lo utiliza. CI ejecuta lint, tipado, pruebas, build y comprueba que el contrato generado esté sincronizado.
- Fase 3: cada intento presenta un orden estable de preguntas y opciones, derivado de su identificador. Conserva los identificadores de respuesta y la corrección existente. No cambia la puntuación de intentos ya emitidos.

## Pendientes que aún requieren implementación

- Fase 1: detalles y edición institucional, transferencias de dirección en interfaz, permisos efectivos y paneles completos por rol; componente y pipeline de imágenes WebP con variantes; mediciones y presupuestos de rendimiento; auditoría completa de WCAG 2.2 AA.
- Fase 2: OCR ejecutable y probado en el entorno del worker, validación con currículos reales de 200+ páginas y tablas difíciles, conjunto amplio de evaluación RAG, exportación de planificaciones PDF/Word.
- Fase 3: política configurable de puntuación parcial con versionado de evaluación, recuperación automática de intentos vencidos y carga sostenida. La prueba E2E de navegador con Auth real ya se completó con las dos cuentas sintéticas; ver `docs/examen-e2e.md`.
- Transversal: revisión legal y gobernanza de datos para el piloto, cuentas reales verificadas y plan operativo de respaldo/retención/escaneo de archivos. Estas verificaciones requieren decisiones y materiales fuera del repositorio.

La CI sin secretos cubre pruebas locales; las integraciones con Supabase se ejecutan aparte con una base autorizada. No se aplicó ninguna migración nueva en esta iteración. Se asociaron dos cuentas Auth de estudiantes a expedientes DEMO y se crearon exámenes e intentos sintéticos para la verificación E2E.

## Verificaciones de esta iteración

Actualización del 17 de noviembre: el flujo E2E con Supabase Auth real se
describe en `docs/examen-e2e.md`. Esta ejecución aprobó pytest 36/36,
Vitest 28/28 y Playwright real 2/2. Ruff, Pyright, ESLint, TypeScript y
build de Vite terminaron correctamente. El build advirtió un paquete JS
principal de aproximadamente 897 kB antes de gzip.

- PostgreSQL Supabase: `tests/test_institutional.py` 1 aprobada (74 s), `tests/test_classroom.py` 7 aprobadas (54 s). Ambas usan datos de prueba revertidos por transacción.
- Backend: `tests/test_cors.py` 1 aprobada, Ruff sin incidencias, Ruff format 69 archivos correctos, Pyright 0 errores.
- Frontend: Vitest 14 pruebas aprobadas, ESLint y TypeScript correctos, Vite build correcto con aviso de bundle principal de aproximadamente 809 kB.
- Cliente OpenAPI: generación repetida con hash SHA-256 idéntico; TypeScript del paquete correcto.
- Los `.env` de API y web continúan ignorados por Git. Las acciones de CI fueron configuradas, pero todavía no se han ejecutado en GitHub Actions.
