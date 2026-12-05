# Cuentas de prueba — EduMentor AI

Estas cuentas son ficticias y pertenecen al proyecto Supabase eduMentor. Utiliza **Ingresar con contraseña** en `http://localhost:5173/`. La contraseña temporal compartida se acordó fuera de este archivo; no se guarda en el repositorio.

## Organización y centros

- Organización de prueba: **MEP**, ID `41bdeb3f-df0c-4b17-a16f-78ad1a81df34`.
- Colegio: **DEMO 2026 Colegio · San Luis Gonzaga**, ID `fc873e9b-1694-f3f5-a074-6176d1556782`.
- Escuela: **DEMO 2026 Escuela · Carlos Joaquín Peralta Echeverría**, ID `3c728604-99ca-880b-105c-fbfa6ecdbeb0`.

### Piloto territorial

En **Organizaciones → MEP** aparecen cinco regionales de prueba con nombres de referencia **Cartago, San Carlos, Liberia, Limón y Puntarenas**. Cada regional tiene dos circuitos ficticios. Los nombres de regionales y centros se basan en la [nómina 2026 del MEP](https://www.mep.go.cr/sites/default/files/2026-06/NominaCE2026.xlsx). El prefijo **DEMO** identifica registros de prueba. Las personas, asignaciones y adscripciones territoriales del piloto son ficticias.

`authority-a@edumentor.example.test` tiene el perfil central del piloto. En **Organizaciones → MEP → Crear institución**, elige una regional y un circuito antes de registrar el centro. Dentro de cada regional también puede crear circuitos, registrar centros e iniciar designaciones. Desde **Catálogos → MEP** puede registrar materias o cursos con su PDF.

Cada centro demo tiene una cuenta de dirección y una administrativa propias. Los colegios nuevos tienen al docente `teacher` y las escuelas nuevas a `teacher-b`. Cada cuenta docente tiene cinco aulas activas con 15 estudiantes ficticios por aula en esos centros.

## Cuentas y funciones

| Función | Correo de ingreso | ID de usuario | Alcance |
| --- | --- | --- | --- |
| Autoridad A | `authority-a@edumentor.example.test` | `c5cf6abd-04a4-40dc-a639-cdcaf3910b1c` | Organización MEP de prueba |
| Autoridad B | `authority-b@edumentor.example.test` | `e3970895-3a51-4ca9-b9b5-ee72a5bde03c` | Organización MEP de prueba |
| Dirección · Mariana Jiménez Rojas | `director@edumentor.example.test` | `cbbe4e3c-d1a8-4884-a8ad-4fc05731cbd6` | Colegio demo San Luis Gonzaga |
| Profesor A · Diego Chaves Araya | `teacher@edumentor.example.test` | `d7129eaa-c91d-483b-9bed-93f1e0610ba6` | Cinco aulas en cada centro original y en los colegios demo de San Carlos, Liberia, Limón y Puntarenas |
| Profesor B · Laura Méndez Salas | `teacher-b@edumentor.example.test` | `8f409e0a-308b-4e20-a0c6-357341cdf1dc` | Aulas 3, 4 y 5 de los dos centros originales y cinco aulas en cada escuela demo de San Carlos, Liberia, Limón y Puntarenas |
| Administrativo A | `administrator@edumentor.example.test` | `33879253-807c-491f-90c3-6aa674ddc5fa` | Colegio demo San Luis Gonzaga |
| Administrativo B · Natalia Hernández Soto | `administrator-b@edumentor.example.test` | `44c3741c-e8a2-4145-9d9f-f013a96d4c2a` | Escuela demo Carlos Joaquín Peralta Echeverría |

### Personal de los demás centros demo

Los nombres de las personas en esta tabla son ficticios. Usa la contraseña temporal del piloto.

| Centro | Dirección | Administración |
| --- | --- | --- |
| Escuela Carlos Joaquín Peralta Echeverría | Mónica Araya León · `director-cartago-escuela@edumentor.example.test` | Natalia Hernández Soto · `administrator-b@edumentor.example.test` |
| Liceo de San Carlos | Andrés Vega Salas · `director-san-carlos-colegio@edumentor.example.test` | Carolina Rojas Mora · `administrator-san-carlos-colegio@edumentor.example.test` |
| Escuela Aristides Romaín | Andrea León Vega · `director-san-carlos-escuela@edumentor.example.test` | Mauricio Vargas Soto · `administrator-san-carlos-escuela@edumentor.example.test` |
| Liceo Laboratorio de Liberia | Pablo Solano Montero · `director-liberia-colegio@edumentor.example.test` | Isabel Chaves Ureña · `administrator-liberia-colegio@edumentor.example.test` |
| Escuela Alba Ocampo Alvarado | Marcela Alfaro Castro · `director-liberia-escuela@edumentor.example.test` | Esteban Méndez Salas · `administrator-liberia-escuela@edumentor.example.test` |
| Colegio de Limón | Ricardo Gómez Vega · `director-limon-colegio@edumentor.example.test` | Patricia Mora Jiménez · `administrator-limon-colegio@edumentor.example.test` |
| Escuela Atilia Mata Freses | Verónica Chaves Salas · `director-limon-escuela@edumentor.example.test` | Felipe Castro León · `administrator-limon-escuela@edumentor.example.test` |
| Liceo de Chacarita | Eduardo Alvarado Soto · `director-puntarenas-colegio@edumentor.example.test` | Marta Salas Vega · `administrator-puntarenas-colegio@edumentor.example.test` |
| Escuela Arturo Torres Martínez | Daniela Vargas Alfaro · `director-puntarenas-escuela@edumentor.example.test` | Rodrigo Montero Mora · `administrator-puntarenas-escuela@edumentor.example.test` |

La cuenta verificadora de plataforma ya configurada se utiliza en `/admin` para registrar organizaciones y asignar autoridades. Su permiso de plataforma no equivale a una membresía de colegio o escuela.

Para probar una designación entre personas distintas, el verificador puede conceder el perfil territorial **Autoridad central** a una segunda cuenta demo verificada desde `/admin`, en **Organizaciones**. Quien recibe la designación la acepta desde **Solicitudes**, otra autoridad la aprueba y una autoridad habilitada confirma el nombramiento. Las delegaciones centrales se revocan desde `/admin`.

## Piloto de traslados

| Rol | Correo de ingreso | Centro |
| --- | --- | --- |
| Administración de origen · Gabriela Méndez Castro | `administrator@edumentor.example.test` | Colegio San Luis Gonzaga |
| Administración de destino · Camila Rojas Alvarado | `traslado-admin-destino@edumentor.example.test` | Liceo de San Carlos |
| Madre · Valeria Vargas Jiménez | `traslado-tutora@edumentor.example.test` | Colegio San Luis Gonzaga |
| Padre · Andrés Mora Solano | `andres.mora@edumentor.example.test` | Colegio San Luis Gonzaga |
| Estudiante · Sofía Mora Vargas | `traslado-estudiante-1@edumentor.example.test` | Colegio San Luis Gonzaga |
| Estudiante · Mateo Mora Vargas | `traslado-estudiante-2@edumentor.example.test` | Colegio San Luis Gonzaga |

Usa la contraseña habitual de las cuentas de prueba. El centro que se indica para cada estudiante corresponde a su matrícula inicial en el piloto.

Valeria y Andrés tienen un vínculo verificado con Sofía y Mateo. Para solicitar un traslado, selecciona a cualquiera de esos estudiantes desde la cuenta administrativa de origen y elige a la persona encargada que recibirá la solicitud.

## Qué probar con cada cuenta

- **Crear un aula:** con `administrator@edumentor.example.test` (Gabriela Méndez Castro), abrir **Aulas → Crear aula**. Para una prueba directa, elegir **Taller de Matemáticas**, **Sede de prueba**, el período disponible y un código de grupo libre. Continuar a **Estudiantes**, luego a **Docentes**, seleccionar a Diego Chaves Araya y confirmar con **Crear aula**. El docente encontrará el resultado desde **Mis aulas**.
- **Consultar aulas y horarios como administrativo:** abrir **Aulas** para ir directamente al listado de San Luis Gonzaga. La pestaña **Horario semanal** abre el horario del colegio.
- **Supervisión académica MEP:** con una cuenta que tenga el perfil central o regional verificado, abrir **Organizaciones → MEP → Supervisión académica**. Buscar estudiantes por nombre o abrir un centro para consultar sus aulas y horarios. Una cuenta regional obtiene resultados únicamente de sus regionales autorizadas.

- **Autoridades:** abrir `/organizations/41bdeb3f-df0c-4b17-a16f-78ad1a81df34`, consultar los centros y probar acciones de organización. No verán aulas si no tienen una asignación docente o matrícula.
- **Director:** abrir cualquiera de los centros para probar administración institucional y los accesos que su rol permita.
- **Profesores:** abrir `/institutions/{institution_id}/classrooms` desde uno de los centros asignados y entrar a **Asistencia** para consultar los 15 estudiantes por aula. Desde `apps/api`, verificar colegios con `uv run python -m scripts.seed_teacher_demo_classrooms --verify-only` y escuelas con `uv run python -m scripts.seed_teacher_demo_classrooms --schools --verify-only`.
- **Administrativos:** abrir cualquiera de los centros y comprobar sus permisos institucionales. El rol administrativo no recibe aulas docentes por defecto.

Los 150 expedientes de los dos centros piloto son sintéticos, y dos están vinculados a cuentas Auth individuales para la [prueba E2E de exámenes](examen-e2e.md). Los cuatro colegios y las cuatro escuelas adicionales contienen 600 expedientes ficticios sin cuenta Auth. Los programas y materias DEMO se crearon para las pruebas. Al finalizar las pruebas, deben retirarse las cuentas y rotarse la contraseña temporal compartida, según el [pendiente de Trello](https://trello.com/c/TYqhJa9d/7-retirar-acceso-de-prueba-por-contrase%C3%B1a-compartida).
