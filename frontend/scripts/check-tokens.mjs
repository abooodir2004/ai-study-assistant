// Fails when a color or text size is written by hand instead of using a design token.
// Run with: npm run check:tokens
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

const root = join(import.meta.dirname, '..', 'src');
const tokenFile = 'tokens.css';
const tokens = readFileSync(join(root, tokenFile), 'utf8');
const primitives = [...tokens.matchAll(/^\s*(--[a-z]+-\d+):/gm)].map((m) => m[1]);

const rules = [
  [/#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3,4})\b/gi, 'raw color'],
  [/\b(?:rgba?|hsla?|oklch|oklab)\([^)]*\)/gi, 'raw color'],
  [/\b(?:text|bg|border|shadow|rounded)-\[[^\]]+\]/g, 'one-off value in a class'],
  [
    /\b(?:text|bg|border|fill|stroke|from|to|via|ring|divide)-(?:slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose|white|black)(?:-\d+)?\b/g,
    'color name instead of a purpose',
  ],
  [new RegExp(`(?:${primitives.join('|')})\\b`, 'g'), 'primitive used outside tokens.css'],
];

const problems = [];
for (const file of readdirSync(root, { recursive: true })) {
  if (!/\.(css|html|ts)$/.test(file) || file === tokenFile || file.endsWith('.spec.ts')) continue;
  readFileSync(join(root, file), 'utf8')
    .split('\n')
    .forEach((line, i) => {
      if (line.includes('name="theme-color"')) return; // the browser cannot read a variable here
      for (const [pattern, reason] of rules)
        for (const [found] of line.matchAll(pattern))
          problems.push(`src/${file}:${i + 1}  ${reason}: ${found}`);
    });
}

console.log(problems.join('\n') || 'All colors and text sizes come from design tokens.');
process.exitCode = problems.length ? 1 : 0;
