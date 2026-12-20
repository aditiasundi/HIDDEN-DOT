# Hidden Dot AI Frontend

Premium React and TypeScript interface connected to the Hidden Dot Flask API.

## Run both applications locally

1. Start Flask in a terminal:

   ```powershell
   cd "D:\HIDDEN DOT\backend"
   & "D:\HIDDEN DOT\.venv\Scripts\python.exe" app.py
   ```

2. Start Vite in a second terminal:

   ```powershell
   cd "D:\HIDDEN DOT\frontend"
   npm run dev
   ```

3. Open `http://127.0.0.1:5173`. The browser calls the same-origin `/api` paths; Vite forwards those requests to Flask, avoiding browser CORS configuration.

Confirm the connection at `http://127.0.0.1:5173/api/health`.

## Configure the backend address

Copy `.env.example` to `.env` and set `VITE_BACKEND_URL` if Flask is listening on a different address. Restart Vite after changing it.

## Production build

```powershell
npm run build
npm run preview
```

The Vite proxy is for local development/preview only. For production, route `/api` to the Flask service through the production web server or reverse proxy.
