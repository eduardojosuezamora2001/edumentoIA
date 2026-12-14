# Supervisión y alta docente MEP

Estado revisado en código el 13 de diciembre de 2026.

## Supervisión académica

Supervisión abre los perfiles de estudiantes y empleados del MEP en una pestaña nueva. El directorio de cuentas docentes incluye altas pendientes y activadas, con o sin institución, y filtros de activación, asignación e institución. Las altas sin activar muestran su estado hasta que exista un perfil.

- Estudiantes: resumen institucional, aulas, asistencia y calificaciones publicadas.
- Empleados: correo de acceso, cargos y aulas dentro del alcance autorizado.
- Cuentas docentes: la autoridad central consulta las de su organización. La regional consulta las que creó o las asignadas a centros accesibles en su ámbito.

La interfaz usa las rutas de `apps/web/src/routes/AppRoutes.tsx` y `AcademicOversight.tsx`. La API valida la organización y el alcance en `apps/api/app/academic/oversight.py`.

## Alta temporal

El alta temporal permite a las autoridades centrales y regionales autorizadas crear una cuenta y enviar un enlace para definir la contraseña. La asignación institucional corresponde a una autoridad central autorizada. La institución y el cargo se eligen al asignar la cuenta.

- **Profesor o Administrador.** Se pueden elegir desde el alta o desde **Supervisión → Empleados del MEP → Perfil → Instituciones** para una cuenta activada sin centro. La membresía se habilita cuando coinciden activación y asignación. El cargo administrativo requiere el permiso de gestión institucional y está limitado a un centro activo. La administración del centro asigna las aulas.
- **Director.** La cuenta debe estar activada. Desde el perfil se inicia la designación formal, sujeta a los permisos, la aceptación y la aprobación del flujo de dirección.

El flujo vive en `apps/api/app/tenancy/mep_teacher_onboarding.py`. El identificador de acceso usa `@mep.go.cr` y el enlace de activación se envía al correo personal registrado.

## Asignación y traslado de profesores

En el perfil, la pestaña **Instituciones** permite **Asignar** a otro centro y conservar los cargos actuales o elegir **Traslado** para mover el cargo del centro de origen seleccionado. El traslado cierra las asignaciones de aula correspondientes en el centro de origen. Si la cuenta aún no tiene centro, la acción disponible es **Asignar**.

**Buscar institución de destino** abre un modal con filtro por nombre. Al seleccionar el centro, el modal muestra su ficha y enlaza a Google Maps cuando hay un punto registrado. Al confirmar, el nombre aparece en el botón. La operación se ejecuta al guardar la asignación.

## Ubicación de los centros

El formulario de registro tiene las pestañas **Datos** y **Ubicación**. En **Ubicación** se pueden indicar la provincia, el cantón y el distrito. Para guardar un punto preciso, mové o acercá el mapa y hacé clic sobre el lugar exacto. El mapa usa OpenStreetMap y la ficha de Supervisión y el selector de destino permiten abrir el punto guardado en Google Maps.

El buscador de **Ubicación** consulta Photon al presionar **Buscar** y limita los resultados a Costa Rica. Al elegir un resultado, el mapa se centra y marca sus coordenadas. El punto se puede ajustar antes de guardar. Por defecto se usa la instancia pública de Photon para búsquedas ocasionales. Para usar otra instancia compatible, configurá `VITE_PLACE_SEARCH_URL` con la URL de su endpoint de búsqueda.

Los selectores de **Ubicación** cubren San José (20 cantones y 123 distritos) y Puntarenas (13 cantones y 62 distritos). Elegir una zona acerca el mapa y filtra la búsqueda. Marcar un punto completa los selectores cuando coincide con un distrito del catálogo. Si el límite simplificado no permite identificarlo, el punto se conserva y los selectores se pueden completar manualmente. El catálogo local está basado en la DTA 2026 del IGN, distribuida por [PostalCR](https://github.com/ryze-cr/postalcr-api/tree/a8024253972834f17dc7580d0c2ac0024eb1ad39/public).

## Categorías docentes

En **Supervisión → Empleados del MEP → Perfil → Categorías docentes**, una autoridad central con permiso de gestión institucional puede agregar y quitar combinaciones de categoría y especialidad. Por ejemplo, un profesor puede tener **Profesor de Enseñanza Media · Español** y **Profesor de Enseñanza Media · Matemáticas**. Las combinaciones se guardan por organización y perfil, y cada actualización queda auditada.

La gestión de categorías y especialidades se incorporará a la DGTH. Sigue pendiente habilitar la movilidad de personal para la DGTH y las DRE según sus competencias. [Tarea de la DGTH en Trello](https://trello.com/c/8m6DVGHR).

## Migraciones

- `84c0e9ad513b` permite almacenar el cargo institucional elegido durante el alta.
- `94b6de203a18` crea el registro de categorías y especialidades docentes.
- `a3a98e2b610c` agrega provincia, cantón y distrito a las instituciones y conserva las coordenadas ya guardadas.

Las revisiones están en el repositorio. Verificá el estado de Alembic en el entorno antes de habilitar estas pantallas.

## Circuitos

La base territorial ya cuenta con DRE, circuitos y adscripciones históricas. El circuito sigue siendo opcional al crear una institución. Queda pendiente validar las correspondencias oficiales, resolver centros existentes sin adscripción y exigir un circuito válido en el alta MEP. [Tarea en Trello](https://trello.com/c/xxLJjCH5).
