# EduMentor AI · Libro de marca

**Propuesta 01 · Cuaderno de aula**  
Dirección visual aprobada. Pantalla de referencia: Aulas, vista administrativa de un centro educativo.

## Identidad

**Idea.** Una ficha de cuaderno identifica cada aula por asignatura y sección. El borde de encuadernación también da forma al símbolo de EduMentor: dos páginas abiertas. Las fichas usan un color tenue y el resto de la pantalla mantiene los datos y las acciones en primer plano.

**Marca.** Usar el símbolo de dos páginas junto al nombre **EduMentor AI** en la navegación. El símbolo solo sirve en espacios pequeños donde la aplicación ya esté identificada. En fondos claros va en jade oscuro y en fondos oscuros en menta. Mantener alrededor un margen equivalente a media página del símbolo.

**Voz.** Clara, cordial y concreta, con español de Costa Rica como referencia. Los verbos indican la acción que sigue: «Crear aula», «Abrir aula» y «Guardar horario». Nombrar la asignatura y la sección antes de mostrar identificadores técnicos.

## Paleta

| Función | Claro | Oscuro | Aplicación |
| --- | --- | --- | --- |
| Fondo | `#F3F5F4` | `#171B19` | Lienzo y navegación |
| Superficie | `#FFFFFF` | `#202623` | Tarjetas y controles |
| Texto | `#182D29` | `#EAF0EB` | Títulos y contenido |
| Texto secundario | `#50625C` | `#BAC9BF` | Contexto y etiquetas |
| Marca y acción principal | `#175E4D` | `#9DDBC1` | Símbolo y acción principal |
| Separador | `#D7DFDA` | `#394840` | División de superficies |
| Foco | `#97581D` | `#F5BB82` | Contorno de navegación por teclado |
| Portada jade | `#E5EEE7` | `#293D34` | Serie de fichas |
| Portada arcilla | `#F3E7DB` | `#443326` | Serie de fichas |
| Portada tinta azul | `#E4EBF2` | `#273641` | Serie de fichas |

El color de portada ayuda a distinguir fichas y el código identifica al grupo. Los estados funcionales conservan su significado en el sistema y siempre se acompañan de texto. El modo Sistema sigue la preferencia del dispositivo.

## Tipografía y componentes

- **Roboto Variable** en toda la interfaz. Título de página de 32 px, títulos de ficha de 17 px, texto operativo de 14–16 px y metadatos de 12–13 px.
- Espaciado basado en múltiplos de 4 px. Bordes finos, radios de 7–10 px y superficies planas.
- La ficha muestra el código, la asignatura y la acción correspondiente. En el navegador de aulas, la cuadrícula pasa de tres columnas a dos y después a una.
- El sidebar mantiene las entradas de cada rol. Configuración y la cuenta están al pie. La adaptación final usará los componentes compartidos de shadcn/ui y los iconos de Hugeicons.
- Los estados de carga, error y vacío conservarán el comportamiento del sistema. La muestra permite comprobar el vacío al buscar una asignatura inexistente.

## Correspondencia con el flujo actual

| Punto de entrada | Qué se representa |
| --- | --- |
| **Aulas** de un centro | Búsqueda por asignatura o código, fichas y navegación entre páginas. En un centro concreto el contexto institucional ya está definido. |
| **Crear aula** | Enlace al asistente de creación existente en el entorno local, que aplica sus permisos habituales. |
| **Abrir aula** | La ficha de demostración identifica el destino. En el producto, administración entra a supervisión y el profesorado a su aula asignada. |
| **Horario semanal** | Se conserva la pestaña y su posición. El editor existente permanece en el producto. |
| **Gestionar acceso** | Entrada a la gestión existente del centro. |
| **Configuración** | Conserva la ruta de Configuración. El selector de la muestra sirve para comparar las paletas con el mismo contenido. |

Abrí [la muestra](index.html) en el navegador. El directorio usa datos ficticios y se ejecuta por separado. Los enlaces al sistema requieren que el entorno local esté iniciado en el puerto 5173.

## Aplicación en la web

- La paleta y sus colores semánticos están en `packages/ui/src/styles/globals.css`. Los componentes compartidos de shadcn/ui consumen esos colores para tarjetas, botones, pestañas, formularios y navegación.
- La aplicación usa el símbolo de cuaderno en acceso y navegación. Las portadas se aplican a Aulas y al catálogo académico. El resto de los módulos usa las superficies y tipografía compartidas.
- La preferencia de tema sigue disponible en Configuración. Los colores de asistencia y otros estados conservan su función. La vista del documento de examen conserva su formato de impresión.
- Capturas de la web con datos de prueba: [modo claro](web-aulas-claro.png), [modo oscuro](web-aulas-oscuro.png) y [vista móvil](web-aulas-movil.png).
