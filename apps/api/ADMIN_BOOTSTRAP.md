# Cuenta inicial de verificación para pruebas

El rol `platform/verifier` ya existe en la migración institucional. Autoriza verificar solicitudes y registrar organizaciones, pero no concede acceso a expedientes, administración de instituciones ajenas ni publicación normativa. La ruta web `/admin` consulta `GET /api/v1/me/platform-capabilities`; cada operación sensible vuelve a validar el permiso en FastAPI.

La cuenta de prueba solicitada usa `eduardojzv@gmail.com` en Supabase eduMentor. Ese usuario Auth ya existía y estaba confirmado al preparar este flujo. El script `scripts/bootstrap_platform_admin.py` es idempotente para la membresía: crea el usuario si falta, actualiza su contraseña mediante Supabase Auth Admin, crea el perfil si falta y activa únicamente el rol `verifier`. Registra el bootstrap en la auditoría. La contraseña se solicita por terminal y nunca se incluye en el comando ni en el repositorio.

Ejecutar desde `apps/api` con `APP_ENV=local`, `DATABASE_URL`, `SUPABASE_URL` y `SUPABASE_STORAGE_SECRET_KEY` configurados en `.env` para el **mismo proyecto**:

```powershell
uv run python -m scripts.bootstrap_platform_admin --email eduardojzv@gmail.com --project-ref zxpendmigmdjethanlwe
```

El script comprueba el identificador del proyecto remoto antes de cualquier cambio. Requiere acceso privado al proyecto; nunca debe ejecutarse desde el navegador ni exponer la clave de servidor en `apps/web`. Después, abrir `http://localhost:5173/admin` e ingresar con la contraseña indicada en la terminal. El resto de la aplicación mantiene el acceso por enlace de correo.

Para verificar el inicio de sesión y el permiso desde la API local sin imprimir el token:

```powershell
uv run python -m scripts.verify_admin_login --email eduardojzv@gmail.com
```

Para retirar el acceso de prueba, revocar la membresía de plataforma y revisar las sesiones Auth. No eliminar el perfil ni los eventos de auditoría.
