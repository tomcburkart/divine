# Web client

Minimal, framework-free TypeScript client. It only renders server state and sends actions.

```bash
cd web && npm install && npm run build   # compiles src/main.ts -> static/main.js
```

The compiled `static/main.js` is committed so the server works without Node installed.
The Python server serves this directory.
