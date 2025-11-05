# Electron RAG App (Boilerplate)

UI come nel mockup: sinistra progetti + file + chat, destra chat; clic "Apri" mostra FileViewer con pulsante X per tornare alla chat.

## Dev
1. Python: `cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt && uvicorn main:app --reload` (opzionale: lo spawna Electron in auto)
2. Node: `npm i`
3. Avvio: `npm run dev`

## Build
- Renderer: `npm run build`, poi `npm start` (avvia Electron). Packaging non incluso in questo scheletro.
