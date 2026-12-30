# EduMentor AI para DevTube

Abre `index.html` directamente en el navegador o sirve esta carpeta como sitio estático. `cover.webp` es la portada 16:9 de Mis aulas.

## Recorrido

1. Como docente, entra en Ciencias y pasa lista. En Generador IA abre la vista previa del historial para revisar las preguntas y sus fuentes.
2. Cambia a Estudiante y responde la práctica. Confirma el envío y abre Ver nota.
3. Vuelve a Docente y abre Calificaciones. El primer registro corresponde al estudiante que acaba de enviar la práctica.
4. Reinicia la demo desde la cabecera para recuperar los datos iniciales.

Los nombres, las notas y los materiales son ficticios. La generación usa preguntas predefinidas por materia. Los datos de la sesión viven en memoria y se descartan al recargar. La política de contenido bloquea las conexiones de red. El prototipo cubre un recorrido del aula, con dos roles y sin archivos externos ni servicios de producción.

## Compilación

Con las dependencias del monorepo instaladas, ejecuta desde la raíz de edu-mentor:

```sh
node design/edumentor-portfolio/build.mjs
```

Vite compila los componentes de apps/web junto con la navegación de src/entry.tsx y el adaptador local de src/store.ts. El proceso genera un HTML con scripts, fuentes y estilos incluidos. Para actualizar DevTube, copia index.html y cover.webp a public/projects/edu-mentor en el repositorio del portfolio.
