# Construir el índice vectorial en otro equipo (con GPU)

En la CPU del portátil, calcular los embeddings de los ~26.000 fragmentos con
Qwen3-Embedding-0.6B tarda días. En una GPU NVIDIA (p. ej. RTX 3090) son minutos. El índice
se construye allí y la carpeta resultante se copia al portátil. Es un paso de **ingesta**, previo
y separado de la app, así que no afecta a las reglas del enunciado: en la app, cada pregunta
se convierte en vector con el mismo modelo, en local.

## En el equipo con GPU

```powershell
git clone https://github.com/martanavarroguil5/caso-rag-IA.git rag-historia-economica
cd rag-historia-economica
python -m venv .venv; .\.venv\Scripts\Activate.ps1
```

1. **PyTorch con CUDA, antes que el resto.** En https://pytorch.org/get-started/locally elige
   *Windows · Pip · Python · CUDA* y ejecuta el comando que te da.
2. Resto de dependencias: `pip install -r requirements.txt`
   (`chromadb` va con versión fija: tiene que ser la misma en los dos equipos).
3. Comprueba la GPU: `python -c "import torch; print(torch.cuda.is_available())"` → `True`.
4. Opcional: en `config.yaml`, sube `embeddings.lote` de 16 a 64 o 128 (solo cambia la velocidad).
5. Copia del portátil `data/processed/chunks.jsonl` (el corpus no está en el repositorio; ver
   [`data/README.md`](../data/README.md)) a la misma ruta y construye el índice:

   ```powershell
   $env:PYTHONUTF8=1; python -m src.build_index
   ```

   El log debe decir `GPU: NVIDIA ...` y al final `Índice vectorial: 26378 fragmentos`.

## Traer el resultado al portátil

Copia estas dos cosas (pesan demasiado para git: usad OneDrive o un USB):

| En el equipo con GPU            | Al portátil, en el mismo sitio  |
| ------------------------------- | ------------------------------- |
| `data/chroma/` (carpeta entera) | `data/chroma/` (sustituye la existente) |
| `data/processed/bm25.pkl`       | `data/processed/bm25.pkl`       |

## Condiciones para que funcione

- **Mismo modelo y mismos prefijos** de `embeddings` en `config.yaml` en los dos equipos.
- **Mismos fragmentos**: no regeneres `chunks.jsonl` en un equipo sin llevarlo al otro (los
  identificadores `archivo#n` tienen que coincidir). Si se rehace el troceado, se vuelve a indexar.
- **Misma versión de chromadb** (fijada en `requirements.txt`).
- El reranker no se puede precalcular: puntúa cada fragmento frente a la pregunta, así que solo
  conviene activarlo (`reranker.activo`) si la app se ejecuta en el equipo con GPU.
