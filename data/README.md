# data/

El corpus **no se guarda en el repositorio**: son descargas de terceros (unos 55 MB de texto y
series, más el índice vectorial, que pesa varios cientos de MB) y se regeneran con los scripts de
ingesta a partir de las listas de `sources/`. En git solo están los ficheros hechos por el equipo:

| En git | Qué es |
| --- | --- |
| `inventario_fuentes.json` | Procedencia de cada archivo descargado: URL, fecha de descarga, editor y tipo |
| `fechas_clave.json` | Fechas clave del periodo y su estado de verificación |
| `series/manual/` | Series propias en CSV/Excel (indicador, ámbito, año, unidad, valor, fuente, url, fecha_descarga) |

## Qué se genera aquí

| Carpeta o archivo | Lo crea | Contenido |
| --- | --- | --- |
| `documentos/` | `src.ingest_wikipedia`, `src.ingest_web`, `src.ingest_pdfs` | TXT y PDF del corpus (355 documentos) |
| `series/descargas/` | `src.download_series` (+ Excel descargados a mano, ver `sources/descargas_manuales.yaml`) | CSV, JSON y Excel en bruto de 6 fuentes estadísticas |
| `economia.db` | `src.load_series` | Base relacional SQLite: fuentes → indicadores → series → observaciones (50 series, 273.392 datos) |
| `processed/chunks.jsonl` | `src.chunk` | Fragmentos con su procedencia (26.378) |
| `chroma/`, `processed/bm25.pkl` | `src.build_index` | Base vectorial (Qwen3-Embedding-0.6B) e índice de palabras clave |
| `hechos/` | `src.hechos` | Hechos contrastados entre fuentes (consenso y discrepancias) |

## Cómo regenerarlo

```powershell
python -m src.pipeline --sin-prensa   # todo de una vez; el informe queda en entregables/diagnostico.md
```

El índice vectorial conviene construirlo en un equipo con GPU y copiarlo: ver
[`docs/indexar_en_gpu.md`](../docs/indexar_en_gpu.md).
