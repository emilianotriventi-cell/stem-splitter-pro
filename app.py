import streamlit as st
import os
import subprocess
import uuid
from pathlib import Path
from pydub import AudioSegment
import io
import shutil

# ------------------------------------------------
# CONFIGURAZIONE STREAMLIT
# ------------------------------------------------
st.set_page_config(
    page_title="🎛️ Stem Splitter Pro",
    layout="wide",
    initial_sidebar_state="expanded",
)

# CSS Personalizzato
st.markdown("""
<style>
    .main-title {
        text-align: center;
        color: #667eea;
        font-size: 3em;
        font-weight: bold;
        margin-bottom: 20px;
    }
    .subtitle {
        text-align: center;
        font-size: 1.2em;
        color: #666;
        margin-bottom: 40px;
    }
    .stButton>button {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        font-size: 1.3em;
        font-weight: bold;
        padding: 20px 50px;
        border-radius: 15px;
        border: none;
        box-shadow: 0 4px 20px rgba(102, 126, 234, 0.5);
        transition: all 0.3s;
    }
    .stButton>button:hover {
        transform: translateY(-3px);
        box-shadow: 0 6px 25px rgba(102, 126, 234, 0.7);
    }
</style>
""", unsafe_allow_html=True)

st.markdown('<h1 class="main-title">🎛️ Stem Splitter Pro</h1>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Separa ogni strumento dalla tua canzone preferita di YouTube! 🎸🎤🥁🎹</p>', unsafe_allow_html=True)

# ------------------------------------------------
# CARTELLE TEMPORANEE
# ------------------------------------------------
DOWNLOAD_DIR = "downloads"
OUTPUT_DIR = "stems"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ------------------------------------------------
# CHECK FFMPEG
# ------------------------------------------------
def check_ffmpeg():
    try:
        subprocess.run(["ffmpeg", "-version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return True
    except FileNotFoundError:
        return False

if not check_ffmpeg():
    st.error("❌ FFmpeg non trovato! Installalo per usare il mix personalizzato.")
    st.stop()

# ------------------------------------------------
# SCARICA AUDIO YT
# ------------------------------------------------
def download_audio_youtube(url, out_path):
    file_id = str(uuid.uuid4())
    output_template = os.path.join(out_path, f"{file_id}.%(ext)s")

    command = [
        "yt-dlp",
        "-x",
        "--audio-format", "wav",
        "--audio-quality", "0",
        "-o", output_template,
        url
    ]
    
    try:
        subprocess.run(command, check=True, capture_output=True, text=True)

        # Trova il file wav generato
        wav_files = list(Path(out_path).glob(f"{file_id}.wav"))
        if wav_files:
            return str(wav_files[0])
        return None

    except subprocess.CalledProcessError as e:
        st.error(f"Errore download: {e.stderr}")
        return None

# ------------------------------------------------
# SEPARAZIONE STEM DEMUCS
# ------------------------------------------------
def separate_stems(input_file, output_folder):
    try:
        command = [
            "demucs",
            "-n", "htdemucs",
            "-o", output_folder,
            input_file
        ]
        
        result = subprocess.run(command, capture_output=True, text=True)

        if result.returncode != 0:
            st.error(f"Errore Demucs: {result.stderr}")
            return None
        
        # Cerca automaticamente la cartella corretta
        demucs_root = Path(output_folder) / "htdemucs"
        candidates = list(demucs_root.glob("*"))
        if candidates:
            return candidates[-1]  # ultimo risultato
        return None

    except Exception as e:
        st.error(f"Errore separazione: {str(e)}")
        return None

# ------------------------------------------------
# MIX STEM
# ------------------------------------------------
def mix_stems(stem_files, volumes):
    try:
        combined = None
        
        for stem_file, vol in zip(stem_files, volumes):
            audio = AudioSegment.from_file(stem_file)
            audio = audio + vol
            
            combined = audio if combined is None else combined.overlay(audio)

        buffer = io.BytesIO()
        combined.export(buffer, format="mp3", bitrate="320k")
        buffer.seek(0)
        return buffer
        
    except Exception as e:
        st.error(f"Errore mix: {str(e)}")
        return None

# ------------------------------------------------
# INTERFACCIA
# ------------------------------------------------
st.markdown("### 🔗 Inserisci il Link di YouTube")
url = st.text_input("URL", placeholder="https://www.youtube.com/watch?v=dQw4w9WgXcQ", label_visibility="collapsed")

col1, col2, col3 = st.columns([1, 2, 1])
with col2:
    extract_button = st.button("🎸 🎤 🥁 🎹 ESTRAI & DIVIDI 🎺 🎻 🪕 🎷", use_container_width=True)

# ------------------------------------------------
# LOGICA
# ------------------------------------------------
if extract_button:
    if not url.strip():
        st.error("❌ Per favore, inserisci un URL valido.")
        st.stop()

    progress_bar = st.progress(0)
    status_text = st.empty()
    
    # STEP 1: Scarica
    status_text.info("📥 Scaricamento audio...")
    progress_bar.progress(10)

    audio_file = download_audio_youtube(url, DOWNLOAD_DIR)
    if audio_file is None:
        st.error("❌ Errore nel download audio.")
        st.stop()

    st.success("Audio scaricato!")
    progress_bar.progress(30)

    # STEP 2: Separate stems
    status_text.info("🔊 Separazione strumenti (5–10 min)...")
    progress_bar.progress(40)

    stems_path = separate_stems(audio_file, OUTPUT_DIR)
    if stems_path is None:
        st.error("❌ Errore nella separazione.")
        st.stop()

    st.success("🎉 Separazione completata!")
    progress_bar.progress(100)
    status_text.empty()

    # ORDINE stem
    order = ["vocals", "drums", "bass", "other"]
    stem_files = {p.stem.lower(): p for p in stems_path.glob("*.wav")}
    ordered_files = [stem_files[k] for k in order if k in stem_files]

    instrument_icons = {
        "vocals": "🎤 Voce",
        "bass": "🎸 Basso",
        "drums": "🥁 Batteria",
        "other": "🎹 Altri Strumenti"
    }

    st.markdown("---")
    st.markdown("## 🎛️ Regola il Volume")

    volumes = []
    for stem in ordered_files:
        name = stem.stem.lower()
        display = instrument_icons.get(name, name)

        vol = st.slider(display, -20, 20, 0, 1)
        volumes.append(vol)

    st.markdown("---")
    st.markdown("## 🎧 Ascolta il Mix Personalizzato")

    if st.button("🔄 Genera Mix", use_container_width=True):
        with st.spinner("🎵 Creazione mix..."):
            mixed = mix_stems(ordered_files, volumes)
            if mixed:
                st.audio(mixed, format="audio/mp3")
                st.success("Mix creato!")

    st.markdown("---")
    st.markdown("## 📥 Scarica i Singoli Stem")

    cols = st.columns(len(ordered_files))
    for col, stem in zip(cols, ordered_files):
        with col:
            with open(stem, "rb") as f:
                st.download_button(
                    label=instrument_icons.get(stem.stem.lower(), stem.stem),
                    data=f.read(),
                    file_name=f"{stem.stem}.wav",
                    mime="audio/wav",
                    use_container_width=True
                )

    # Pulizia
    st.markdown("---")
    if st.button("🗑️ Pulisci File Temporanei", use_container_width=True):
        shutil.rmtree(DOWNLOAD_DIR, ignore_errors=True)
        shutil.rmtree(OUTPUT_DIR, ignore_errors=True)
        os.makedirs(DOWNLOAD_DIR, exist_ok=True)
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        st.success("Pulizia completata! 🎉")
        st.balloons()


# FOOTER
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #999; padding: 30px;'>
    <strong>Made with ❤️</strong><br>
    Powered by Demucs & Streamlit<br>
    <small>Modello: htdemucs</small>
</div>
""", unsafe_allow_html=True)
