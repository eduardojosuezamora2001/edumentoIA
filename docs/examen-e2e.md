# Verificación E2E de exámenes DEMO

Actualizado el 17 de noviembre de 2026. Esta verificación usa exclusivamente los
dos centros y las cuentas sintéticas de `eduMentor` en Supabase. No modifica el
esquema ni utiliza contenido académico oficial.

## Alcance comprobado

En cada centro, una cuenta docente crea una pregunta aprobada y un examen, lo
publica, y una cuenta estudiante lo ve, inicia un intento, guarda una respuesta
y lo entrega. El backend lo corrige; el docente publica el resultado y el
estudiante lo consulta. La prueba también exige que un estudiante del otro
centro reciba 403 o 404 al intentar leer ese resultado. Playwright inicia
sesión con Supabase Auth en Chromium y abre el resultado publicado desde la
interfaz de cada centro.

| Centro | Cuenta estudiante de prueba | Institución | Aula |
| --- | --- | --- | --- |
| Colegio DEMO | `student-college@edumentor.example.test` | `fc873e9b-1694-f3f5-a074-6176d1556782` | `0685049a-a7d1-e99c-f29b-64e2be327637` |
| Escuela DEMO | `student-school@edumentor.example.test` | `3c728604-99ca-880b-105c-fbfa6ecdbeb0` | `fa8f7bbd-e14c-6f47-dc70-fbd65993826d` |

Las dos cuentas están asociadas a expedientes sintéticos existentes. Las demás
cuentas de estudiantes de la carga DEMO no tienen acceso Auth individual.

## Ejecución

1. Iniciar la API y el frontend con `pnpm dev` desde la raíz. En Windows, la
   API debe arrancar con el comando de desarrollo que incluye `--reload`; el
   servidor sin recarga puede usar un bucle incompatible con `psycopg` async.
2. Desde `apps/api`, ejecutar `uv run python -m scripts.verify_demo_exam`.
   El script solicita de forma interactiva la contraseña temporal de las
   cuentas DEMO. Cada ejecución crea dos exámenes e intentos sintéticos en
   Supabase; no se debe ejecutar en una institución real.
3. Desde `apps/api`, ejecutar `uv run python -m scripts.run_demo_browser`.
   El script solicita la misma contraseña y ejecuta la suite Playwright
   `apps/web/e2e/live/demo-exam.spec.ts` con la configuración
   `apps/web/playwright.live.config.ts`. El navegador lee los resultados
   publicados que forman parte de este conjunto de datos DEMO.

Las contraseñas y los tokens se introducen en memoria, no en archivos o
argumentos de proceso. La prueba de navegador requiere `apps/web/.env` con
`VITE_API_URL` y las variables públicas de Supabase; la API requiere su
configuración local en `apps/api/.env`.

## Calidad y operación

La prueba de carga de lectura, `uv run python -m scripts.load_smoke`, solicita
la contraseña interactiva, verifica Auth y consulta durante 10 segundos una
lista de actividades como estudiante DEMO. Admite `--duration` (1–60 s),
`--concurrency` (1–8) y `--base-url`. Reporta total, códigos HTTP y latencias
p50/p95/máxima. El volumen está acotado y **no constituye una prueba de
capacidad sostenida**. El 17 de noviembre, con dos clientes y ocho segundos,
respondió 8/8 HTTP 200, p50 2312 ms y p95 3281 ms. La latencia incluye la API
local y la base Supabase remota; se necesita un presupuesto y más muestras
antes de fijar un umbral de aceptación.

Las verificaciones automatizadas de código son Ruff, Pyright, ESLint,
TypeScript, pytest, Vitest y Playwright. La auditoría completa WCAG 2.2 AA,
pruebas sostenidas y de fallos, materiales curriculares reales extensos,
escaneo de malware y decisiones de respaldo/retención permanecen abiertas y
están registradas en Trello.

El build de Vite del 17 de noviembre pasó, pero advirtió que el paquete JS
principal pesa aproximadamente 897 kB antes de gzip. Falta fijar un presupuesto
de tamaño y dividir rutas para el piloto.

Resultados de esta iteración: pytest 36/36 (una advertencia de deprecación en
`starlette.testclient`), Vitest 28/28, Playwright con Auth real 2/2, Ruff y
formato correctos, Pyright sin errores, ESLint y TypeScript correctos, y build
de Vite correcto con la advertencia de tamaño indicada. Las pruebas de
integración de pytest usaron PostgreSQL de Supabase y finalizaron en 8 min 10 s.
