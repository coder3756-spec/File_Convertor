import io
import zipfile
from pathlib import Path

import streamlit as st

from converter import INPUTS, convert, targets

st.set_page_config(page_title="Morph: file converter", page_icon="⚡", layout="centered")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,400;12..96,800&display=swap');
.stApp {background:#2b1fc7; color:#fff; font-family:'Bricolage Grotesque',sans-serif;}
[data-testid="stHeader"] {background:transparent;}
.hero h1 {font:800 clamp(3.5rem,12vw,6.5rem)/.95 'Bricolage Grotesque',sans-serif; color:#ffd23f; margin:0; padding:0;}
.hero p {font-size:1.2rem; margin:.8rem 0 1.4rem;}
.flip {display:inline-block; background:#ff4f8b; color:#14104d; font-weight:800;
  padding:.3rem .9rem; border-radius:999px; animation:wob 2.4s ease-in-out infinite;}
@keyframes wob {50% {transform:rotate(-4deg) scale(1.06);}}
@media (prefers-reduced-motion:reduce) {.flip {animation:none;}}
[data-testid="stFileUploaderDropzone"] {background:#fff; border:4px dashed #ff4f8b; border-radius:24px; padding:2.5rem 1.5rem;}
[data-testid="stFileUploaderDropzone"] * {color:#14104d;}
[data-testid="stFileUploaderDropzone"] button {background:#ffd23f; border:2px solid #14104d;}
[data-testid="stWidgetLabel"] *, [data-testid="stFileUploaderFile"] *, [data-testid="stFileUploaderFileName"] {color:#fff;}
.stDownloadButton button {width:100%; background:#ffd23f; color:#14104d; border:3px solid #14104d;
  border-radius:14px; box-shadow:5px 5px 0 #ff4f8b; font-weight:800;}
.stDownloadButton button:hover {transform:translate(3px,3px); box-shadow:2px 2px 0 #ff4f8b;
  background:#fff; color:#14104d; border-color:#14104d;}
</style>
<div class="hero">
  <h1>Morph it.</h1>
<p>Drop a file, pick a format, download.</p>  <span class="flip">CSV ⚡ PDF</span>
</div>
""", unsafe_allow_html=True)

files = st.file_uploader("Your files", type=INPUTS, accept_multiple_files=True)
results = []
for i, f in enumerate(files or []):
    options = targets(f.name)
    target = st.selectbox(f"Turn {f.name} into", options,
                          index=options.index("pdf") if "pdf" in options else 0,
                          format_func=str.upper, key=f"{i}-{f.name}")
    try:
        with st.spinner("Morphing..."):
            out = convert(f.name, f.getvalue(), target)
    except Exception as e:
        st.error(f"Couldn't convert {f.name}: {e}")
        continue
    name = f"{Path(f.name).stem}.{target}"
    results.append((name, out))
    st.download_button(f"Download {name}", out, name, key=f"dl-{i}-{f.name}")

if len(results) > 1:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for i, (name, out) in enumerate(results):
            z.writestr(f"{i + 1}_{name}", out)
    st.download_button("Download everything as ZIP", buf.getvalue(), "converted.zip")