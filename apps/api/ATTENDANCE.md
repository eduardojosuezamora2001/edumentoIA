# Fase 4: asistencia y justificaciones

La revisión `f480c4a1b2d3` está aplicada en Supabase eduMentor. Crea `class_sessions`, `attendance_entries`, `attendance_revisions` y `attendance_justifications`, con ámbito institucional, restricciones, RLS y acceso directo revocado para `anon` y `authenticated`.

Prefijo de API: `/api/v1/institutions/{institution_id}`. Todas las rutas requieren Supabase Auth; los profesores operan solo en sus grupos asignados y la administración requiere `academic:manage`.

| Ruta | Función |
| --- | --- |
| `POST /groups/{group_id}/sessions`, `GET /groups/{group_id}/sessions` | Crear y listar sesiones dentro de un período activo. |
| `GET /groups/{group_id}/roster`, `GET /groups/{group_id}/attendance/summary` | Matrículas y resumen por grupo. |
| `POST /sessions/{session_id}/attendance`, `GET /sessions/{session_id}/attendance` | Registrar y consultar asistencia de matrículas activas. |
| `PATCH /attendance/{entry_id}`, `GET /attendance/{entry_id}/revisions` | Corregir con motivo y consultar cambios históricos. |
| `POST /attendance/{entry_id}/justification`, `GET /attendance/{entry_id}/justification` | Presentar y consultar justificación. |
| `POST /attendance/{entry_id}/justification/decision` | Decisión por administrativo autorizado distinto del solicitante. |

Los estados básicos son `present`, `absent` y `late`. La justificación aceptada se registra aparte; no reescribe el estado original de la asistencia. Las correcciones mantienen las versiones previas. El cierre del grupo/período bloquea cambios ordinarios.
