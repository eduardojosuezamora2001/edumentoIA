# Fase 4: estudiantes, matrícula y encargados

Las revisiones `eee9b5e4d5b9`, `b4a5c6d7e8f9` y `4d0a8ee09a21` están aplicadas en Supabase eduMentor. Crean identidad mínima `students`, expediente aislado `student_institution_records`, `enrollments`, vínculos `student_guardian_links` y el historial `student_record_revisions`. Las tablas tienen claves foráneas de ámbito institucional, RLS y acceso directo revocado para `anon` y `authenticated`. Las revisiones son aditivas y su descenso rutinario está bloqueado para preservar expedientes.

Una cuenta Supabase puede vincularse a un expediente solo con membresía y rol `student` activos en esa institución. El expediente existe sin cuenta. El registro global no contiene nombre ni búsqueda entre instituciones. Las modificaciones de nombre, estado y vinculación exigen motivo y generan una revisión con valores anteriores y nuevos. Desactivar un expediente retira sus matrículas activas y revoca el acceso al aula. No se permite sustituir directamente una cuenta vinculada.

## API

Prefijo `/api/v1/institutions/{institution_id}`. Todas las rutas exigen bearer token Supabase Auth.

| Ruta | Acceso y función |
| --- | --- |
| `POST /students`, `GET /students?search=&status=&limit=&offset=`, `GET /students/{record_id}` | Personal con `academic:manage`; alta, búsqueda y filtro por estado paginados, y consulta. |
| `PATCH /students/{record_id}`, `GET /students/{record_id}/revisions` | Personal con `academic:manage`; cambio con motivo y consulta de auditoría. |
| `POST /students/{record_id}/enrollments`, `GET /students/{record_id}/enrollments`, `POST /enrollments/{enrollment_id}/withdraw` | Personal con `academic:manage`; matrícula, historial y retiro. La matrícula valida grupo, oferta y período activos, cupo y duplicados. |
| `POST /students/{record_id}/guardians`, `GET /students/{record_id}/guardians`, `PUT /guardian-links/{link_id}`, `POST /guardian-links/{link_id}/revoke` | Personal con `academic:manage`; vínculo con evidencia, permisos explícitos de asistencia/notas y revocación. |
| `GET /guardians/me/students`, `GET /guardians/me/students/{record_id}/attendance`, `GET /guardians/me/students/{record_id}/grades` | Encargado con membresía activa, vínculo vigente y permiso específico; solo datos del expediente vinculado. |
| `GET /my/attendance`, `GET /my/grades` | Estudiante con membresía activa y expediente propio; solo notas publicadas. |
| `GET /students/{record_id}/history` | Personal autorizado; historial institucional de matrículas, niveles, materias, asistencia y resultados. |

La invitación a la membresía `guardian` usa el flujo institucional de personal ya existente. Este nombre técnico representa una relación de acceso, no un cargo administrativo oficial. La evidencia jurídica del vínculo debe verificarse fuera de la API antes de registrarla; `evidence_ref` solo guarda una referencia.

## Transferencias entre instituciones

El flujo de transferencia de expedientes permanece cerrado. No hay endpoint que copie información ni que conceda lectura a otra institución. Se definió una [política temporal de pruebas](../../../docs/transferencias-temporales.md) con funciones técnicas de solicitante, aprobador y receptor, sin asignarlas a roles actuales ni considerarlas cargos oficiales. Antes de habilitar datos reales se requiere política aprobada con fundamento, datos transferibles, competencia territorial, evidencia y confirmación de recepción. Ser `director` o `administrator` no concede estas funciones automáticamente. Una coincidencia de nombre jamás vincula expedientes.

## Verificación

Ejecutar desde `apps/api`: `.venv/Scripts/pytest.exe tests/test_classroom.py -q` y `.venv/Scripts/alembic.exe check`. Las pruebas de integración crean un esquema PostgreSQL temporal y lo revierten; no conservan datos demo. Consulte [ATTENDANCE.md](ATTENDANCE.md) y [GRADEBOOK.md](GRADEBOOK.md) para el resto de la fase.
# Matrícula presencial y activación de cuentas

En la interfaz institucional, abrí **Procesos → Matrícula presencial**. La gestión requiere permiso académico en una institución activa. Podés elegir una sección de un período activo o dejarla pendiente. Si queda pendiente, completá la asignación desde **Estudiantes → Buscar estudiantes → Ver matrículas → Secciones**. Al asignar una sección, el sistema sincroniza los grupos obligatorios.

Para menores, verificá presencialmente la identidad, el correo y el vínculo de la persona encargada. Se pueden registrar hasta diez estudiantes en un trámite. El correo contiene un usuario y un enlace individual por cuenta. El estudiante mayor de edad recibe el acceso en su propio correo. Cada enlace vence en 48 horas y se consume al establecer la contraseña. Los menores ingresan con el usuario individual indicado en el mensaje.

Configuración del backend:

1. Aplicá las revisiones Alembic hasta `8f07d3c2b51e` en el entorno correspondiente.
2. Configurá las variables `ENROLLMENT_*` descritas en `apps/api/.env.example`. El origen web debe estar en `CORS_ORIGINS`. El relay SMTP usa TLS implícito y el remitente debe estar autorizado por el proveedor.
3. Probá con un buzón controlado. Si falta configurar el correo o falla el envío, se conserva la matrícula. Podés reenviar los enlaces desde su pantalla de confirmación. Guardá la URL si necesitás volver al trámite.

Si el correo ya corresponde a una cuenta creada por otro flujo, la matrícula muestra un conflicto para revisión administrativa. El sistema reutiliza a una persona encargada registrada en esta sección de la misma institución cuando coinciden su identificación y correo.
