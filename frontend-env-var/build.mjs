import { writeFileSync } from 'node:fs';
writeFileSync('bundle.js', 'globalThis.apiUrl = ' + JSON.stringify(process.env.VITE_API_URL ?? 'missing') + ';\n');
