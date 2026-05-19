import json
import os
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path

import streamlit as st

# ── page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Artículo Político — Transcriptor",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

TRANSCRIPTS_DIR = Path("transcripts")
PYTHON = sys.executable  # venv python


# ── helpers ────────────────────────────────────────────────────────────────────
def load_index() -> dict:
    f = TRANSCRIPTS_DIR / "index.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    return {"entries": [], "title": "", "description": "", "last_updated": ""}


def load_transcript(slug: str) -> dict | None:
    f = TRANSCRIPTS_DIR / f"{slug}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def yt_preview(url: str) -> dict | None:
    try:
        r = subprocess.run(
            ["yt-dlp", "--dump-json", "--no-playlist", url],
            capture_output=True, text=True, timeout=30,
        )
        if r.returncode == 0:
            return json.loads(r.stdout)
    except Exception:
        pass
    return None


def run_transcription(args: list[str], log_placeholder):
    cmd = [PYTHON, "cli.py", "transcribe"] + args
    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, bufsize=1,
    )
    lines = []
    for line in proc.stdout:
        lines.append(line.rstrip())
        log_placeholder.code("\n".join(lines[-30:]), language=None)
    proc.wait()
    return proc.returncode == 0


# ── sidebar nav ───────────────────────────────────────────────────────────────
st.sidebar.title("🎙️ Artículo Político")
st.sidebar.caption("Transcriptor de debates políticos colombianos")
page = st.sidebar.radio(
    "Navegación",
    ["📋 Índice", "➕ Nueva transcripción", "🔍 Ver transcript", "📤 Publicar"],
    label_visibility="collapsed",
)
st.sidebar.divider()
st.sidebar.markdown(
    "[GitHub](https://github.com/Asperjasp/Asperjasp-articulo-politico) · "
    "[GitHub Pages](https://asperjasp.github.io/Asperjasp-articulo-politico/)"
)


# ══════════════════════════════════════════════════════════════════════════════
# PAGE: ÍNDICE
# ══════════════════════════════════════════════════════════════════════════════
if page == "📋 Índice":
    index = load_index()
    entries = index.get("entries", [])

    st.title("Debates y Entrevistas Políticas — Colombia 2026")
    st.caption(index.get("description", ""))

    col1, col2, col3 = st.columns(3)
    col1.metric("Entrevistas", len(entries))
    candidates = len({e["candidate"] for e in entries})
    col2.metric("Candidatos", candidates)
    last = index.get("last_updated", "")[:10]
    col3.metric("Última actualización", last or "—")

    st.divider()

    if not entries:
        st.info("No hay transcripciones aún. Ve a **Nueva transcripción** para comenzar.")
    else:
        # Filter
        cands = sorted({e["candidate"] for e in entries})
        sel_cand = st.multiselect("Filtrar por candidato", cands, default=cands)
        filtered = [e for e in entries if e["candidate"] in sel_cand]

        for e in filtered:
            with st.expander(
                f"**{e['candidate']}** — {e['medium']} · {e['date']} · {e['duration_formatted']}",
                expanded=False,
            ):
                c1, c2, c3 = st.columns([2, 2, 1])
                c1.write(f"**Partido:** {e.get('party', '—')}")
                c2.write(f"**Tipo:** {e['type']}")
                if e.get("url_source"):
                    c3.link_button("▶ Ver video", e["url_source"])
                st.caption(f"Headline: {e['headline']}")

                dl1, dl2, dl3 = st.columns(3)
                substack_f = TRANSCRIPTS_DIR / e["substack_file"]
                medium_f = TRANSCRIPTS_DIR / e["medium_file"]
                if substack_f.exists():
                    dl1.download_button(
                        "⬇ Substack MD", substack_f.read_text(encoding="utf-8"),
                        file_name=e["substack_file"], mime="text/markdown",
                        key=f"sub_{e['slug']}",
                    )
                if medium_f.exists():
                    dl2.download_button(
                        "⬇ Medium MD", medium_f.read_text(encoding="utf-8"),
                        file_name=e["medium_file"], mime="text/markdown",
                        key=f"med_{e['slug']}",
                    )
                dl3.write(f"[Ver transcript →](/?page=ver&slug={e['slug']})")


# ══════════════════════════════════════════════════════════════════════════════
# PAGE: NUEVA TRANSCRIPCIÓN
# ══════════════════════════════════════════════════════════════════════════════
elif page == "➕ Nueva transcripción":
    st.title("Nueva transcripción")

    with st.form("meta_form"):
        url = st.text_input("URL de YouTube *", placeholder="https://youtube.com/watch?v=...")
        st.caption("Pega el enlace y presiona **Vista previa** para autocompletar los campos")

        preview_btn = st.form_submit_button("🔍 Vista previa del video")

    # Preview outside the form
    if preview_btn and url:
        with st.spinner("Obteniendo info del video..."):
            info = yt_preview(url)
        if info:
            st.success(f"**{info['title']}** — {info['channel']} · {int(info['duration'])//60} min")
            st.session_state["yt_preview"] = info
        else:
            st.error("No se pudo obtener info del video. Verifica la URL.")

    st.divider()
    st.subheader("Metadatos del candidato")

    preview = st.session_state.get("yt_preview", {})
    raw_date = preview.get("upload_date", "")
    default_date = (
        datetime.strptime(raw_date, "%Y%m%d").strftime("%Y-%m-%d")
        if raw_date else datetime.today().strftime("%Y-%m-%d")
    )

    c1, c2 = st.columns(2)
    candidate = c1.text_input("Candidato *", placeholder="Abelardo de la Espriella")
    medium = c2.text_input(
        "Medio *",
        value=preview.get("channel", ""),
        placeholder="Noticias Caracol",
    )
    c3, c4 = st.columns(2)
    date = c3.text_input("Fecha (YYYY-MM-DD) *", value=default_date)
    interview_type = c4.selectbox(
        "Tipo", ["entrevista", "debate", "rueda-de-prensa", "foro"]
    )
    c5, c6 = st.columns(2)
    party = c5.text_input("Partido", placeholder="Colombia Renaciente")
    interviewer = c6.text_input("Entrevistador", placeholder="Vicky Dávila")
    running_mate = st.text_input("Fórmula vicepresidencial", placeholder="")

    st.divider()
    skip_diarization = st.checkbox(
        "Omitir diarización de hablantes (más rápido, sin etiquetas de quién habla)",
        value=True,
    )

    start_btn = st.button("🚀 Iniciar transcripción", type="primary", use_container_width=True)

    if start_btn:
        missing = []
        if not url: missing.append("URL")
        if not candidate: missing.append("Candidato")
        if not medium: missing.append("Medio")
        if not date: missing.append("Fecha")
        if missing:
            st.error(f"Faltan campos requeridos: {', '.join(missing)}")
        else:
            args = [
                "--url", url,
                "--candidate", candidate,
                "--medium", medium,
                "--date", date,
                "--type", interview_type,
            ]
            if party: args += ["--party", party]
            if interviewer: args += ["--interviewer", interviewer]
            if running_mate: args += ["--running-mate", running_mate]
            if skip_diarization: args.append("--skip-diarization")

            st.info(f"Transcribiendo **{candidate}** en **{medium}**...")
            log_box = st.empty()
            success = run_transcription(args, log_box)

            if success:
                st.success("✅ ¡Transcripción completada! Ve al **Índice** para descargar o publicar.")
                st.session_state.pop("yt_preview", None)
            else:
                st.error("❌ Falló la transcripción. Revisa el log de arriba.")


# ══════════════════════════════════════════════════════════════════════════════
# PAGE: VER TRANSCRIPT
# ══════════════════════════════════════════════════════════════════════════════
elif page == "🔍 Ver transcript":
    st.title("Ver transcripción")

    index = load_index()
    entries = index.get("entries", [])
    if not entries:
        st.info("No hay transcripciones aún.")
    else:
        options = {
            f"{e['candidate']} — {e['medium']} ({e['date']})": e["slug"]
            for e in entries
        }
        chosen_label = st.selectbox("Selecciona una transcripción", list(options.keys()))
        slug = options[chosen_label]
        data = load_transcript(slug)

        if data:
            info = data["interview_info"]
            meta = data["metadata"]
            segments = data["segments"]

            st.subheader(meta["headline"])
            bc = meta["bias_context"]
            cols = st.columns(4)
            cols[0].metric("Medio", bc["medium"])
            cols[1].metric("Fecha", bc["recording_date"])
            cols[2].metric("Duración", bc["duration_formatted"])
            cols[3].metric("Segmentos", len(segments))

            if info.get("url"):
                st.link_button("▶ Ver video original en YouTube", info["url"])

            with st.expander("Entidades nombradas"):
                ne = meta.get("named_entities", {})
                for k, v in ne.items():
                    if v:
                        st.write(f"**{k.replace('_',' ').title()}:** {v}")

            st.divider()
            st.subheader("Transcripción")

            HEADING_INTERVAL = 180
            last_ts = -HEADING_INTERVAL
            current_speaker = None
            buffer = ""

            def flush(speaker, text):
                if text:
                    st.markdown(f"**{speaker}:** {text}")

            for seg in segments:
                if seg["start"] - last_ts >= HEADING_INTERVAL:
                    flush(current_speaker, buffer)
                    buffer = ""
                    current_speaker = None
                    h = int(seg["start"])
                    st.markdown(
                        f"<p style='color:#888;font-size:0.85em;border-top:1px dashed #ccc;"
                        f"padding-top:8px;margin-top:16px'>"
                        f"⏱ {h//3600:02d}:{(h%3600)//60:02d}:{h%60:02d}</p>",
                        unsafe_allow_html=True,
                    )
                    last_ts = seg["start"]

                spk = seg.get("speaker", "SPEAKER")
                if spk != current_speaker:
                    flush(current_speaker, buffer)
                    buffer = seg["text"]
                    current_speaker = spk
                else:
                    buffer += " " + seg["text"]

            flush(current_speaker, buffer)


# ══════════════════════════════════════════════════════════════════════════════
# PAGE: PUBLICAR
# ══════════════════════════════════════════════════════════════════════════════
elif page == "📤 Publicar":
    st.title("Publicar")

    index = load_index()
    entries = index.get("entries", [])
    st.metric("Transcripciones en índice", len(entries))

    st.subheader("1. GitHub Pages (sitio centralizado)")
    if st.button("🔨 Reconstruir sitio HTML", use_container_width=True):
        with st.spinner("Construyendo..."):
            r = subprocess.run(
                [PYTHON, "cli.py", "publish", "--skip-hf"],
                capture_output=True, text=True,
            )
        if r.returncode == 0:
            st.success("Sitio reconstruido en `docs/`")
            st.code(r.stdout)
        else:
            st.error(r.stderr)

    if st.button("📡 Git commit + push a GitHub", use_container_width=True):
        with st.spinner("Haciendo push..."):
            cmds = [
                ["git", "add", "transcripts/", "docs/"],
                ["git", "commit", "-m",
                 f"Update: {len(entries)} transcript(s) — {datetime.now().strftime('%Y-%m-%d %H:%M')}"],
                ["git", "push"],
            ]
            output = []
            ok = True
            for cmd in cmds:
                r = subprocess.run(cmd, capture_output=True, text=True)
                output.append(f"$ {' '.join(cmd)}\n{r.stdout or r.stderr}")
                if r.returncode != 0 and "nothing to commit" not in (r.stdout + r.stderr):
                    ok = False
                    break
            st.code("\n".join(output))
            if ok:
                st.success("✅ Push exitoso — GitHub Pages se redespliega en ~1 min")
                st.link_button(
                    "Ver sitio",
                    "https://asperjasp.github.io/Asperjasp-articulo-politico/",
                )

    st.divider()
    st.subheader("2. Substack / Medium")
    st.info(
        "Descarga los archivos `.substack.md` o `.medium.md` desde el **Índice** "
        "y pégalos en el editor de cada plataforma."
    )

    st.divider()
    st.subheader("3. HuggingFace Dataset")
    hf_token = st.text_input("HuggingFace token", type="password", placeholder="hf_...")
    if st.button("⬆ Subir dataset a HuggingFace", use_container_width=True):
        if not hf_token:
            st.error("Ingresa tu HF token")
        else:
            with st.spinner("Subiendo..."):
                r = subprocess.run(
                    [PYTHON, "cli.py", "publish", "--skip-github", "--hf-token", hf_token],
                    capture_output=True, text=True,
                )
            if r.returncode == 0:
                st.success("Dataset actualizado en HuggingFace")
                st.link_button(
                    "Ver dataset",
                    "https://huggingface.co/datasets/Asperjasp/colombia-debates-2026",
                )
            else:
                st.error(r.stderr or r.stdout)
