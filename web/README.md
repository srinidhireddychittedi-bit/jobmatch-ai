# JobMatch AI web app

The browser interface. Next.js 16, React 19, TypeScript, plain CSS.

```bash
npm ci
npm run dev          # http://localhost:3100, forwards /api/* to API_URL (default http://127.0.0.1:8000)
npm run lint && npm run typecheck && npm test && npm run build
npm run e2e          # Playwright browser tests (needs the Docker database and Chrome)
```

`API_URL` is read when the app is built: set it before `npm run build`. The app holds no keys.

How it works, the pages and the security choices: [docs/web.md](../docs/web.md).
Sign-in: [docs/auth.md](../docs/auth.md). Concepts from the beginning:
[docs/learning/phase-6a-fullstack.md](../docs/learning/phase-6a-fullstack.md).
