# Deployment Guide (GitHub + Render + Vercel)

No Docker is required. The backend Python services deploy natively on **Render**, and the Next.js console deploys on **Vercel**.

## 1. Push Repository to GitHub

Create an empty repository on GitHub (`https://github.com/new`, name it `agentic-soc-copilot`, do **not** initialize with README or `.gitignore`), then run:

```powershell
cd D:\remotion\agentic-soc-copilot
git remote add origin https://github.com/<your-username>/agentic-soc-copilot.git
git push -u origin main
```

*(`.env` and `*.db` are already in `.gitignore`, so your API keys and local SQLite DB will never be pushed.)*

## 2. Deploy Both Python Backends on Render

1. Open [Render Dashboard](https://dashboard.render.com) -> **New +** -> **Blueprint**.
2. Connect your `agentic-soc-copilot` GitHub repository — Render reads [`render.yaml`](../render.yaml) automatically and provisions:
   - `soc-copilot-agent`
   - `soc-copilot-detection`
3. When prompted for unsynced environment variables:
   - On `soc-copilot-agent`: set `GROQ_API_KEY` (and set `CORS_ORIGINS` once Vercel gives you your frontend URL).
   - On `soc-copilot-detection`: set `AGENT_API_URL` to your `soc-copilot-agent` Render URL (e.g. `https://soc-copilot-agent.onrender.com`).

## 3. Deploy the Next.js Dashboard on Vercel

1. Open [Vercel](https://vercel.com/new) -> import `agentic-soc-copilot`.
2. Set **Root Directory** to `apps/dashboard`.
3. Add **Environment Variables**:
   - `NEXT_PUBLIC_AGENT_API_URL` = `https://soc-copilot-agent.onrender.com`
   - `NEXT_PUBLIC_DETECTION_API_URL` = `https://soc-copilot-detection.onrender.com`
4. Deploy! Copy your Vercel URL (e.g. `https://agentic-soc-copilot.vercel.app`) and update `CORS_ORIGINS` on **both** Render services to `https://agentic-soc-copilot.vercel.app,http://localhost:3000`.
