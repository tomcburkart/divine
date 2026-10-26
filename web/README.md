# Web client

Minimal, framework-free TypeScript client. It only renders server state and sends actions.

```bash
cd web && npm install && npm run build   # compiles src/main.ts -> ../src/divine/web/static/main.js
```

The page (`index.html`, with the styles) and the compiled `main.js` live inside the Python
package, in `src/divine/web/`, so an installed copy of `divine` can serve them. `main.js` is
committed, so the server works without Node installed. This folder only holds the
TypeScript source and its build setup.
