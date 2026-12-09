"""Transcribe los vídeos listados en sources/videos.yaml y los guarda como TXT
(data/documentos/transcripciones/).

1. Si es de YouTube y tiene subtítulos -> los descarga (rápido, gratis).
2. Si no, y usas --whisper -> descarga el audio con yt-dlp y lo transcribe con
   faster-whisper en tu ordenador (lento; necesita `pip install faster-whisper`
   y ffmpeg: en Windows `winget install Gyan.FFmpeg`).
   También acepta rutas a archivos de vídeo/audio locales en el campo url.

El texto se guarda con marcas de tiempo [mm:ss] cada ~60 s, para que el
chatbot pueda citar el minuto exacto.

Uso:
    python -m src.ingest_videos [--whisper] [--force]
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

from src.common import DATA, SOURCES, doc_path, load_config, load_yaml, log, save_doc, slugify

AUDIO = DATA / "audio"


def youtube_id(url: str) -> str | None:
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", url)
    return m.group(1) if m else None


def mmss(segundos: float) -> str:
    s = int(segundos)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60:02d}:{s % 60:02d}"


def agrupar(segmentos: list[dict], bloque_seg: int = 60) -> str:
    """Une segmentos {'start','text'} en párrafos de ~bloque_seg con marca de tiempo."""
    parrafos, actual, inicio = [], [], None
    for seg in segmentos:
        txt = seg["text"].replace("\n", " ").strip()
        if not txt or txt.startswith("["):  # [Music], [Applause]...
            continue
        if inicio is None:
            inicio = seg["start"]
        actual.append(txt)
        if seg["start"] - inicio >= bloque_seg:
            parrafos.append(f"[{mmss(inicio)}] " + " ".join(actual))
            actual, inicio = [], None
    if actual:
        parrafos.append(f"[{mmss(inicio or 0)}] " + " ".join(actual))
    return "\n\n".join(parrafos)


def metadatos(url: str) -> dict:
    import yt_dlp

    with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True}) as ydl:
        info = ydl.extract_info(url, download=False)
    return {"title": info.get("title"), "canal": info.get("channel") or info.get("uploader"),
            "fecha_publicacion": info.get("upload_date"), "duracion_seg": info.get("duration")}


def subtitulos_youtube(video_id: str, idiomas: list[str]) -> tuple[list[dict], str] | None:
    from youtube_transcript_api import YouTubeTranscriptApi

    try:
        if hasattr(YouTubeTranscriptApi, "get_transcript"):  # versiones < 1.0
            datos = YouTubeTranscriptApi.get_transcript(video_id, languages=idiomas)
            return datos, "subtitulos_youtube"
        fetched = YouTubeTranscriptApi().fetch(video_id, languages=idiomas)  # versiones >= 1.0
        return [{"start": s.start, "text": s.text} for s in fetched], "subtitulos_youtube"
    except Exception as e:  # noqa: BLE001
        log.info("  Sin subtítulos utilizables (%s)", type(e).__name__)
        return None


def whisper(url: str, lang: str | None, modelo: str) -> tuple[list[dict], str]:
    from faster_whisper import WhisperModel

    if Path(url).exists():
        audio = Path(url)
    else:
        import yt_dlp

        AUDIO.mkdir(parents=True, exist_ok=True)
        opts = {"quiet": True, "format": "bestaudio/best",
                "outtmpl": str(AUDIO / "%(id)s.%(ext)s"),
                "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3"}]}
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
        audio = AUDIO / f"{info['id']}.mp3"
    log.info("  Transcribiendo con Whisper (%s)... puede tardar", modelo)
    model = WhisperModel(modelo, device="auto", compute_type="int8")
    segs, _ = model.transcribe(str(audio), language=lang, vad_filter=True)
    return [{"start": s.start, "text": s.text} for s in segs], f"whisper_{modelo}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--whisper", action="store_true", help="transcribir audio si no hay subtítulos")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    cfg = load_config()["videos"]
    videos = load_yaml(SOURCES / "videos.yaml").get("videos") or []
    if not videos:
        log.warning("sources/videos.yaml está vacío: añade vídeos primero.")
        return

    for v in videos:
        url, lang = v["url"], v.get("lang")
        vid = youtube_id(url)
        slug = vid or slugify(Path(url).stem)
        if doc_path("transcripciones", slug).exists() and not args.force:
            continue
        log.info("Vídeo: %s", url)
        meta = {}
        if not Path(url).exists():
            try:
                meta = metadatos(url)
            except Exception as e:  # noqa: BLE001
                log.warning("  No se pudieron leer los metadatos: %s", e)

        res = subtitulos_youtube(vid, [lang] if lang else cfg["idiomas_subtitulos"]) if vid else None
        if res is None and args.whisper:
            try:
                res = whisper(url, lang, cfg["modelo_whisper"])
            except Exception as e:  # noqa: BLE001
                log.error("  Whisper falló: %s", e)
        if res is None:
            log.warning("  Saltado (sin subtítulos; prueba con --whisper)")
            continue

        segmentos, metodo = res
        texto = agrupar(segmentos)
        doc = {"title": meta.get("title") or slug, "text": texto, "url": url,
               "lang": lang or "en", "metodo_transcripcion": metodo,
               "tema": v.get("tema"), "editor": meta.get("canal"),
               **{k: val for k, val in meta.items() if k != "title"}}
        save_doc("transcripciones", doc, slug=slug)
        log.info("  ✓ %s (%d caracteres, %s)", doc["title"], len(texto), metodo)


if __name__ == "__main__":
    main()
