# Cuentas sintéticas para pruebas de interfaz

Desde `apps/api`, con el `.env` del proyecto Supabase eduMentor y `APP_ENV=local`:

```powershell
uv run python -m scripts.create_demo_auth_users --project-ref zxpendmigmdjethanlwe
```

El script solicita la contraseña por la terminal, crea cinco usuarios confirmados (`authority-a`, `authority-b`, `director`, `teacher` y `administrator` bajo `edumentor.example.test`) y registra sus perfiles. No asigna permisos ni modifica usuarios ya existentes; si encuentra una de esas cuentas, se detiene. Usa exclusivamente datos sintéticos. Nunca guardes la contraseña en `.env`, comandos, Trello o el repositorio.

En la pantalla general de acceso, activa **Ingresar con contraseña** e inicia sesión con una de estas cuentas. Después, la cuenta verificadora puede asignar `authority-a` y `authority-b` como autoridades desde `/admin` usando sus correos. La designación de director y las invitaciones de personal conservan sus controles de autorización.

Estas identidades son temporales en el proyecto remoto. Al terminar las pruebas, revoca las membresías, elimina o desactiva las cuentas demo y rota la contraseña compartida. El seguimiento está en Trello.

## Datos institucionales sintéticos (2026)

En la organización MEP de prueba `41bdeb3f-df0c-4b17-a16f-78ad1a81df34` se cargaron:

| Centro | ID | Aulas | Matrículas |
| --- | --- | ---: | ---: |
| DEMO 2026 Colegio Piloto | `fc873e9b-1694-f3f5-a074-6176d1556782` | 5 | 75 |
| DEMO 2026 Escuela Piloto | `3c728604-99ca-880b-105c-fbfa6ecdbeb0` | 5 | 75 |

Cada aula tiene 15 expedientes sintéticos matriculados. Se asignaron dos autoridades de organización, un director, dos docentes y dos administrativos por centro. Las mismas cuentas demo pueden pertenecer a ambos centros. Las cuentas adicionales son `teacher-b@edumentor.example.test` y `administrator-b@edumentor.example.test`.

Los programas, materias y nombres están marcados como DEMO y no representan currículo ni nombramientos oficiales del MEP. Los 150 estudiantes son expedientes sintéticos sin cuentas de Supabase Auth; permiten probar listados y matrículas, pero no el inicio de sesión individual como estudiante. No se cargaron documentos ni contenido oficial.
