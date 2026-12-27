# File Converter

## Run in VS Code (Windows)
1. Unzip, then File > Open Folder > `file_converter`
2. Open the terminal (Ctrl + `) and run:

       python -m venv .venv
       .venv\Scripts\python -m pip install -r requirements.txt
       .venv\Scripts\python -m streamlit run app.py

Mac/Linux: use `.venv/bin/python` instead. The app opens at http://localhost:8501

## Formats
| Input | Output |
|---|---|
| csv, tsv, xlsx, json, xml, html | each other, plus md, txt, docx, pdf |
| txt, md, docx, pdf | txt, docx, pdf |
| png, jpg, webp, bmp, tiff, gif | other images, pdf |

## Limits
- No audio or video.
- docx and pdf input keeps plain text only, not layout or images.
- Urdu/Arabic text does not render correctly in generated PDFs.
