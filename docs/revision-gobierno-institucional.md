# Revisión de gobierno institucional

## Alcance verificado

- Las membresías institucionales y de organización se vinculan con roles mediante claves compuestas. La asignación ordinaria de personal admite los roles delegables del centro y conserva los roles de una membresía activa al añadir otro. La verificación organizacional concede el rol de autoridad.
- Las autoridades necesitan membresía activa y verificada, permiso y coincidencia de organización y jurisdicción para administrar un centro. La publicación normativa exige un permiso independiente de plataforma.
- La sucesión conserva solicitud, aceptación, aprobación independiente, ejecución transaccional y auditoría. Una solicitud vencida deja de bloquear otra. La aprobación y la ejecución requieren un centro activo o pendiente de configuración. Al ejecutar se revalida el ámbito de las autoridades. Un candidato suspendido requiere resolver su suspensión primero.
- Una invitación ordinaria no restaura una membresía suspendida ni revocada. La suspensión se resuelve por el flujo existente de estado. La reincorporación de personal revocado necesita un procedimiento con revocación de invitaciones anteriores y aprobación explícita de los nuevos roles.
- El vínculo de encargado requiere verificación independiente. Las lecturas requieren centro activo, vínculo activo y los permisos de asistencia o calificaciones solicitados. Las calificaciones se limitan a las publicadas.
- En eduMentor de pruebas la revisión aplicada es `aa3f178b902e`. Las tablas de aplicación tienen RLS y se consultan mediante FastAPI. Las consultas de catálogo comprobaron que los buckets curriculares y de aula son privados, que no hay políticas de acceso directo a sus objetos y que no hay tablas de `public` en la publicación `supabase_realtime`. El monitoreo actual usa SSE con nueva comprobación del ámbito en cada actualización.

## Decisión pendiente sobre planeamientos

Los documentos fuente ya tienen revisión, aprobación y publicación. Los planeamientos generados tienen borrador, edición versionada y aprobación del docente responsable. La publicación de planeamientos y su política institucional aún no existen. La consulta de solo lectura en eduMentor de pruebas encontró cero planeamientos; falta verificar los datos del destino antes de preparar el despliegue.

Propuesta para aprobación funcional: conservar la aprobación del docente, admitir una segunda aprobación configurable por institución por un director o administrativo con permiso curricular de publicación, y dar acceso a la revisión publicada solo al personal docente asignado al mismo grupo. El acceso de estudiantes, encargados y otros centros requeriría una decisión de alcance independiente. Un planeamiento publicado seguiría siendo institucional. La normativa oficial mantiene su flujo y permiso propios.

La propuesta requiere extender los estados del planeamiento y persistir la política por institución. La cobertura curricular debe seguir reconociendo los planeamientos aprobados al introducir el estado publicado. No se aplicó ninguna migración en esta revisión.
