# Supervisión y alta docente MEP

Estado revisado en código el 13 de diciembre de 2026.

## Supervisión académica

Supervisión abre los perfiles de estudiantes y empleados del MEP en una pestaña nueva. El directorio de cuentas docentes incluye altas pendientes y activadas, con o sin institución, y filtros de activación, asignación e institución. Las altas sin activar muestran su estado hasta que exista un perfil.

- Estudiantes: resumen institucional, aulas, asistencia y calificaciones publicadas.
- Empleados: correo de acceso, cargos y aulas dentro del alcance autorizado.
- Cuentas docentes: la autoridad central consulta las de su organización. La regional consulta las que creó o las asignadas a centros accesibles en su ámbito.

La interfaz usa las rutas de `apps/web/src/routes/AppRoutes.tsx` y `AcademicOversight.tsx`. La API valida la organización y el alcance en `apps/api/app/academic/oversight.py`.

## Alta temporal

El alta docente temporal permite a autoridades centrales y regionales autorizadas registrar docentes, enviar un enlace para definir la contraseña y asignar directamente una institución dentro de su alcance. La membresía docente se habilita cuando coinciden activación y asignación. La administración institucional asigna las aulas. El módulo DGTH y la gestión formal de nombramientos y suplencias quedan pendientes.

El flujo vive en `apps/api/app/tenancy/mep_teacher_onboarding.py`. El identificador de acceso usa `@mep.go.cr` y el enlace de activación se envía al correo personal registrado.

## Circuitos

La base territorial ya cuenta con DRE, circuitos y adscripciones históricas. El circuito sigue siendo opcional al crear una institución. Queda pendiente validar las correspondencias oficiales, resolver centros existentes sin adscripción y exigir un circuito válido en el alta MEP. [Tarea en Trello](https://trello.com/c/xxLJjCH5).
