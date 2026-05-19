import json
from datetime import datetime
from pathlib import Path


TOOL_REPO = "https://github.com/Asperjasp/Asperjasp-articulo-politico"
TOOL_NAME = "Artículo Político Transcriptor"


def _ts_to_hms(seconds: float) -> str:
    s = int(seconds)
    h, m, sec = s // 3600, (s % 3600) // 60, s % 60
    return f"{h:02d}:{m:02d}:{sec:02d}"


def build_index_html(index: dict, docs_dir: Path) -> None:
    entries = index["entries"]
    rows = ""
    for e in entries:
        rows += f"""
        <tr>
          <td>{e['date']}</td>
          <td><strong>{e['candidate']}</strong></td>
          <td>{e['party']}</td>
          <td>{e['medium']}</td>
          <td>{e['type']}</td>
          <td>{e['duration_formatted']}</td>
          <td><a href="{e['slug']}.html">Ver transcript</a></td>
        </tr>"""

    last_updated = index.get("last_updated", "")[:10]
    html = f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{index['title']}</title>
  <meta name="description" content="{index['description']}">
  <style>
    body {{ font-family: Georgia, serif; max-width: 900px; margin: 40px auto; padding: 0 20px; color: #222; }}
    h1 {{ font-size: 1.6em; border-bottom: 2px solid #333; padding-bottom: 10px; }}
    .meta {{ color: #666; font-size: 0.9em; margin-bottom: 30px; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 20px; }}
    th {{ background: #333; color: white; padding: 10px; text-align: left; }}
    td {{ padding: 9px 10px; border-bottom: 1px solid #ddd; }}
    tr:nth-child(even) {{ background: #f9f9f9; }}
    a {{ color: #1a0dab; }}
    .tool-box {{ background: #f0f4ff; border-left: 4px solid #3366cc; padding: 15px 20px; margin-top: 40px; font-size: 0.88em; }}
    .tool-box h3 {{ margin-top: 0; }}
  </style>
</head>
<body>
  <h1>{index['title']}</h1>
  <p class="meta">
    {index['description']}<br>
    <strong>Última actualización:</strong> {last_updated} &nbsp;·&nbsp;
    <strong>Entrevistas indexadas:</strong> {len(entries)}
  </p>

  <table>
    <thead>
      <tr>
        <th>Fecha</th><th>Candidato</th><th>Partido</th><th>Medio</th>
        <th>Tipo</th><th>Duración</th><th>Transcript</th>
      </tr>
    </thead>
    <tbody>{rows}
    </tbody>
  </table>

  <div class="tool-box">
    <h3>Sobre este archivo</h3>
    <p>
      Las transcripciones son generadas automáticamente con
      <strong><a href="{TOOL_REPO}">{TOOL_NAME}</a></strong>, una herramienta de código abierto.
      Metodología: {index['methodology']}.
    </p>
    <p>
      Este archivo se actualiza dentro de los <strong>15 días</strong> posteriores a cada debate o entrevista relevante.
      Para contribuir una nueva transcripción o reportar un error,
      <a href="{TOOL_REPO}/issues">abrir un issue en GitHub</a>.
    </p>
  </div>

  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@type": "DataCatalog",
    "name": "{index['title']}",
    "description": "{index['description']}",
    "url": "https://asperjasp.github.io/Asperjasp-articulo-politico/",
    "dateModified": "{last_updated}",
    "inLanguage": "es",
    "license": "https://creativecommons.org/licenses/by/4.0/"
  }}
  </script>
</body>
</html>"""

    docs_dir.mkdir(parents=True, exist_ok=True)
    (docs_dir / "index.html").write_text(html, encoding="utf-8")
    print(f"Built: {docs_dir}/index.html")


def build_transcript_html(transcript_json_path: str, docs_dir: Path) -> None:
    data = json.loads(Path(transcript_json_path).read_text(encoding="utf-8"))
    info = data["interview_info"]
    meta = data["metadata"]
    segments = data["segments"]
    slug = Path(transcript_json_path).stem

    # Group segments into blocks with timestamp headings every 3 min
    HEADING_INTERVAL = 180
    last_heading = -HEADING_INTERVAL
    blocks_html = ""
    current_speaker = None

    for seg in segments:
        if seg["start"] - last_heading >= HEADING_INTERVAL:
            blocks_html += f'\n<h3 class="ts">{_ts_to_hms(seg["start"])}</h3>\n'
            last_heading = seg["start"]
            current_speaker = None

        speaker = seg.get("speaker", "SPEAKER")
        text = seg["text"]

        if speaker != current_speaker:
            if current_speaker is not None:
                blocks_html += "</p>\n"
            blocks_html += f'<p><strong class="speaker">{speaker}:</strong> {text}'
            current_speaker = speaker
        else:
            blocks_html += " " + text

    if current_speaker is not None:
        blocks_html += "</p>\n"

    ne = meta.get("named_entities", {})
    entities_html = "".join(
        f"<li><strong>{k.replace('_', ' ').title()}:</strong> {v}</li>"
        for k, v in ne.items() if v
    )

    schema = json.dumps(meta.get("schema_org", {}), ensure_ascii=False, indent=2)
    headline = meta["headline"]
    bc = meta["bias_context"]

    html = f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{headline}</title>
  <meta name="description" content="Transcripción verbatim: {info['candidate']} en {info['medium']}, {info['date']}">
  <style>
    body {{ font-family: Georgia, serif; max-width: 800px; margin: 40px auto; padding: 0 20px; color: #222; line-height: 1.7; }}
    h1 {{ font-size: 1.5em; border-bottom: 2px solid #333; padding-bottom: 10px; }}
    .meta-bar {{ background: #f5f5f5; padding: 10px 15px; border-radius: 4px; font-size: 0.88em; color: #555; margin-bottom: 24px; }}
    h2 {{ font-size: 1.1em; border-bottom: 1px solid #ddd; padding-bottom: 5px; }}
    h3.ts {{ color: #888; font-size: 0.95em; font-weight: normal; margin-top: 28px; border-top: 1px dashed #ddd; padding-top: 10px; }}
    .speaker {{ color: #1a0dab; }}
    ul {{ padding-left: 20px; }}
    .tool-box {{ background: #f0f4ff; border-left: 4px solid #3366cc; padding: 14px 18px; margin-top: 40px; font-size: 0.87em; }}
    .tool-box h3 {{ margin-top: 0; font-size: 1em; }}
    a {{ color: #1a0dab; }}
    nav {{ font-size: 0.88em; margin-bottom: 20px; }}
  </style>
</head>
<body>
  <nav><a href="index.html">← Volver al índice</a></nav>
  <h1>{headline}</h1>
  <div class="meta-bar">
    <strong>Medio:</strong> {bc['medium']} &nbsp;·&nbsp;
    <strong>Fecha:</strong> {bc['recording_date']} &nbsp;·&nbsp;
    <strong>Duración:</strong> {bc['duration_formatted']} &nbsp;·&nbsp;
    <strong>Tipo:</strong> {bc['interview_type']} &nbsp;·&nbsp;
    <a href="{info.get('url', '#')}" target="_blank">Ver video original</a>
  </div>

  <h2>Entidades nombradas</h2>
  <ul>{entities_html}</ul>

  <hr>
  <h2>Transcripción</h2>
  {blocks_html}

  <div class="tool-box">
    <h3>Sobre esta transcripción</h3>
    <p>
      Generada automáticamente con <strong><a href="{TOOL_REPO}">{TOOL_NAME}</a></strong>
      (código abierto). Método: {bc['transcription_method']} + {bc['diarization_method']}.
      Los errores en nombres propios, siglas o tecnicismos son posibles — verificar contra
      <a href="{info.get('url', '#')}" target="_blank">el video fuente</a>.
    </p>
    <p>
      Este archivo de debates se actualiza dentro de los <strong>15 días</strong> posteriores
      a cada transmisión relevante.
      <a href="{TOOL_REPO}">Contribuir en GitHub</a>.
    </p>
  </div>

  <script type="application/ld+json">
  {schema}
  </script>
</body>
</html>"""

    (docs_dir / f"{slug}.html").write_text(html, encoding="utf-8")
    print(f"Built: {docs_dir}/{slug}.html")
