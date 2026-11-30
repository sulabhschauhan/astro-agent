# web-ui

React + Vite + TypeScript single-page UI for the Astrologer FastAPI backend (`web/`).

The FastAPI backend must be running (default `http://localhost:8000`) and must allow
this origin via CORS (Vite dev default `http://localhost:5173`).

```
cp .env.example .env     # optional; set VITE_API_BASE
npm install
npm run dev              # dev server
npm run build            # type-check + production build into dist/
```
