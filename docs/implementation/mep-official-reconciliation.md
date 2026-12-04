# Conciliación territorial del MEP

Verificación del 27 de noviembre de 2026 para la etapa 4 de §34 del planeamiento. La fuente consultada es la [Nómina de Centros Educativos por Dirección Regional y Circuito 2026](https://www.mep.go.cr/sites/default/files/2026-06/NominaCE2026.xlsx), publicada por el MEP. Huella SHA-256 del archivo revisado: `e08a7e788f2275f58024d2ef8434d668bf26567e2a6cd0ca1252247b21a0d436`.

| Comprobación | Resultado |
| --- | ---: |
| Direcciones regionales en la nómina | 27 |
| Combinaciones de regional y circuito | 208 |
| Códigos SABER distintos | 5.286 |
| Filas con datos territoriales incompletos | 0 |
| Centros en el MEP piloto de EduMentor | 10 |
| Centros ficticios excluidos de la conciliación | 10 |
| Correspondencias reales de centros elegibles para revisión | 0 |

## Repetir la revisión

Desde `apps/api`, con el archivo oficial descargado y la conexión PostgreSQL de EduMentor configurada:

```powershell
uv run python -m scripts.preview_mep_reconciliation ruta-a-NominaCE2026.xlsx
```

El comando genera un informe JSON de solo lectura. Compara el código oficial de cada centro con los códigos SABER y presupuestarios de la publicación y etiqueta como ambiguas las coincidencias múltiples. El informe excluye centros DEMO. Para revisar otro ámbito MEP se puede indicar `--organization <UUID>`. Los centros que carecen de código o tienen códigos discrepantes requieren verificación documental.

## Activación y control de accesos

El entorno revisado tiene únicamente centros ficticios. La activación institucional requiere identificar las entidades reales que ingresarán al sistema y aprobar sus correspondencias por código y circuito. Las delegaciones oficiales requieren verificación individual de identidad, cargo y ámbito. La autoridad habilitada registra la evidencia y realiza las operaciones aprobadas a través de los flujos territoriales. Antes de un cambio de circuito, se deben revisar los accesos del ámbito de origen y destino y las designaciones pendientes.

La aceptación de una designación, su aprobación por una segunda autoridad y su ejecución se gestionan desde **Solicitudes**. Una propuesta regional de dirección inicia ese procedimiento al aprobarse.
