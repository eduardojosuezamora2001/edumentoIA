# Cuentas de prueba de EduMentor AI

Las cuentas del entorno de desarrollo usan la contraseña compartida `root123`. Los perfiles, estudiantes y personal son ficticios; los nombres de instituciones corresponden a centros educativos de Costa Rica. El contenido académico es sintético y sirve para probar flujos, no para calificar estudiantes reales.

## Instituciones

| Institución | Tipo y oferta | Ubicación | Código MEP |
| --- | --- | --- | --- |
| [Liceo de Pavas](https://www.mep.go.cr/sites/default/files/2022-08/estudio-casos-sobre-prestacion-servicio-de-alimentacion.pdf#page=10) | Colegio académico, 7.º–11.º | Pavas, San José, San José | 3968 |
| [Colegio Técnico Profesional de Acosta](https://die.mep.go.cr/sites/all/files/diee_mep_go_cr/adjuntos/dvm-a-die-aut-0030-2021-_ctp_de_acosta-autorizacion-sp.pdf#page=1) | CTP, 7.º–12.º | San Ignacio, Acosta, San José | 4162 |
| [Colegio Técnico Profesional de Puriscal](https://mep.go.cr/noticias/curso-lectivo-2021-arranca-modelo-educacion-combinada-atencion-estricta-protocolos?page=223) | CTP, 7.º–12.º | Santiago, Puriscal, San José | — |

## Organización MEP

| Rol | Nombre | Correo |
| --- | --- | --- |
| Autoridad | Adriana Vargas Mora | `autoridad-mep@edumentor.example.test` |

## Liceo de Pavas

| Rol | Nombre | Correo |
| --- | --- | --- |
| Dirección | Gabriela Brenes Morales | `director-pavas@edumentor.example.test` |
| Administración | Javier Chaves León | `administrator-pavas@edumentor.example.test` |
| Docente de Español | Mariana Solano Rojas | `teacher-espanol-pavas@edumentor.example.test` |
| Docente de Matemáticas | Andrés Chacón Vega | `teacher-matematicas-pavas@edumentor.example.test` |
| Docente de Ciencias | Daniela Alfaro Soto | `teacher-ciencias-pavas@edumentor.example.test` |
| Docente de Estudios Sociales | Lucía Calderón Mora | `teacher-sociales-pavas@edumentor.example.test` |
| Docente de Inglés | Verónica Mora Vega | `teacher-ingles-pavas@edumentor.example.test` |
| Estudiante de 9.º | Sofía Herrera Brenes | `student-pavas@edumentor.example.test` |
| Encargada legal | Patricia Brenes Mora | `guardian-pavas@edumentor.example.test` |

## Colegio Técnico Profesional de Acosta

| Rol | Nombre | Correo |
| --- | --- | --- |
| Dirección | Esteban Quesada Araya | `director-acosta@edumentor.example.test` |
| Administración | Natalia Vargas Rojas | `administrator-acosta@edumentor.example.test` |
| Docente de Español | Mauricio Vega Brenes | `teacher-espanol-acosta@edumentor.example.test` |
| Docente de Matemáticas | Carolina Arias Salas | `teacher-matematicas-acosta@edumentor.example.test` |
| Docente de Ciencias | Ricardo Campos Soto | `teacher-ciencias-acosta@edumentor.example.test` |
| Docente de Estudios Sociales | Mateo Jiménez Castro | `teacher-sociales-acosta@edumentor.example.test` |
| Docente de Inglés | Paola Castro León | `teacher-ingles-acosta@edumentor.example.test` |
| Estudiante de 9.º | Isabel Vega Vargas | `student-acosta@edumentor.example.test` |
| Encargada legal | Claudia Brenes Rojas | `guardian-acosta@edumentor.example.test` |

## Colegio Técnico Profesional de Puriscal

| Rol | Nombre | Correo |
| --- | --- | --- |
| Dirección | Valeria Ureña Núñez | `director-puriscal@edumentor.example.test` |
| Administración | Silvia Núñez Vargas | `administrator-puriscal@edumentor.example.test` |
| Docente de Español | Laura Chaves Arias | `teacher-espanol-puriscal@edumentor.example.test` |
| Docente de Matemáticas | Gabriel Porras Solís | `teacher-matematicas-puriscal@edumentor.example.test` |
| Docente de Ciencias | Melissa León Vargas | `teacher-ciencias-puriscal@edumentor.example.test` |
| Docente de Estudios Sociales | Samuel Solís Araya | `teacher-sociales-puriscal@edumentor.example.test` |
| Docente de Inglés | Rebeca Solís Araya | `teacher-ingles-puriscal@edumentor.example.test` |
| Estudiante de 9.º | Sebastián Porras Ureña | `student-puriscal@edumentor.example.test` |
| Encargada legal | María Chaves Rojas | `guardian-puriscal@edumentor.example.test` |

## Datos incluidos

- 17 secciones activas: 7.º–11.º en el liceo y 7.º–12.º en cada CTP.
- Español, Matemáticas, Ciencias, Estudios Sociales e Inglés, cada una asignada a su docente.
- 460 actividades entre tareas, proyectos, quizzes y exámenes; incluyen intentos de evaluación y notas publicadas.
- Historial académico sintético de 2024 y 2025 para los tres estudiantes vinculados, además de sus registros de 2026.
- En **Recursos académicos → Períodos → Historial de secciones**, filtrá por año lectivo o por una fecha dentro del período. Cada sección enlaza al libro de calificaciones de sus materias.
- Como estudiante, abrí **Mi historial académico** y seleccioná 2025. Desde esa pantalla podés solicitar el resumen de desempeño con IA cuando el worker y el proveedor estén disponibles.
- Como encargada legal, abrí **Mis hijos → Calificaciones** y seleccioná 2025 en el filtro **Año lectivo**.
- 115 sesiones de asistencia y vínculos con los encargados legales de los tres estudiantes.

La limpieza reemplazó las cuentas y los datos anteriores, y vació los archivos de Storage. Por eso los planeamientos, lineamientos, documentos cargados y fragmentos RAG previos ya no están; deben publicarse de nuevo para probar el generador con fuentes documentales.
