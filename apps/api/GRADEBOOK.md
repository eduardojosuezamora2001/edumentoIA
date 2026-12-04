# Fase 4: libro de calificaciones y cierres

La revisión `b7b5c70c683a` está aplicada en Supabase eduMentor. Crea `grade_schemes`, `grade_categories`, `grade_items`, `grade_entries`, `grade_revisions`, `gradebook_closures` y `grade_rectifications`, con claves de ámbito institucional, RLS y acceso directo revocado para `anon` y `authenticated`. No fija porcentajes, umbrales ni reglas oficiales universales.

Prefijo de API: `/api/v1/institutions/{institution_id}`. Todas las rutas requieren Supabase Auth. El personal autorizado configura esquemas y categorías; un profesor solo califica sus grupos. Las notas oficiales están separadas de los resultados de intentos digitales y requieren publicación explícita.

| Ruta | Función |
| --- | --- |
| `POST /grade-schemes`, `GET /grade-schemes/by-offering/{offering_id}`, `POST /grade-schemes/{scheme_id}/categories`, `GET /grade-schemes/{scheme_id}/categories`, `POST /grade-schemes/{scheme_id}/activate` | Configuración del esquema. Las categorías deben sumar 100 antes de activarlo. |
| `POST /groups/{group_id}/grade-items`, `GET /groups/{group_id}/grade-items`, `GET /groups/{group_id}/gradebook-config` | Vincular actividades publicadas con el libro y consultar configuración. |
| `POST /grade-items/{item_id}/grades`, `GET /groups/{group_id}/grades`, `POST /grades/{entry_id}/publish`, `GET /grades/{entry_id}/revisions` | Registrar manualmente o desde intento revisado, consultar, publicar e inspeccionar versiones. |
| `GET /groups/{group_id}/enrollments/{enrollment_id}/grade-result` | Calcular resultado con el esquema activo, sin inferir aprobación o promoción. |
| `POST /groups/{group_id}/close-gradebook`, `POST /periods/{period_id}/close` | Validar integridad y cerrar; bloquean edición ordinaria. |
| `POST /grades/{entry_id}/rectifications`, `GET /grades/{entry_id}/rectifications`, `POST /grade-rectifications/{request_id}/approve`, `/reject`, `/execute` | Rectificación con solicitante, aprobador independiente, motivo e historial. |
| `GET /groups/{group_id}/academic-report`, `GET /periods/{period_id}/academic-report?program_id=&level_id=&group_id=` | Resumen autorizado de matrícula, asistencia, notas y cierre. La ruta de período admite filtros opcionales, siempre dentro de la institución. |

El expediente histórico se consulta mediante `GET /students/{record_id}/history`. Los reportes se restringen a institución y grupo/período; la API no expone una búsqueda global de estudiantes. Ninguna generación de IA publica notas.
