# Design system

How the interface gets its colors, sizes and components. All values live in
[`frontend/src/tokens.css`](../frontend/src/tokens.css).

## The idea: three layers

A design token is a named design decision. Instead of writing `#3b9dff` in ten files, we name it once.

| Layer | Answers | Example |
|---|---|---|
| 1. Primitive | What is the value? | `--blue-400: #3b9dff` |
| 2. Semantic | What is it for? | `--color-primary: var(--blue-400)` |
| 3. Component | Where is it used? | `--button-primary-bg: var(--color-primary)` |

**Why not one layer?** Suppose the main color should become green. If screens say `text-blue`, every
screen changes, or the name becomes a lie. If they say `text-primary`, one line in layer 2 changes.

**The cost:** you follow two steps to find a raw value. For a one-page site that is not worth it. This
app gets new screens in every phase, so it is.

## Choosing a color

Tailwind turns every `--color-*` token into classes: `bg-panel`, `text-soft`, `border-line`, and
`bg-primary/15` for 15% opacity.

| Token | Use it for |
|---|---|
| `void`, `panel`, `raised` | Surfaces: page, dialog, hovered item |
| `line`, `scrim` | Borders; the dark layer behind a dialog |
| `ink`, `soft`, `muted` | Headings and values; body text; hints and dates |
| `primary` | Main action, link, selection, finished stage |
| `on-primary` | Text on a primary background |
| `highlight` | Something running now, and keyboard focus |
| `accent` | Labels, and features of a later phase |
| `good`, `warn`, `bad` | Success, warning, error |

Never let color carry a meaning alone. Status badges also have an icon and a word.

### Contrast

Measured with the WCAG 2 formula. Normal text needs 4.5 or more.

| Text | on `void` | on `panel` | on `raised` |
|---|---|---|---|
| `ink` | 17.1 | 15.9 | 14.5 |
| `soft` | 11.1 | 10.3 | 9.4 |
| `muted` | 7.0 | 6.5 | 5.9 |
| `primary` | 7.1 | 6.6 | 6.0 |
| `highlight` | 12.2 | 11.3 | 10.3 |
| `accent` | 7.3 | 6.8 | 6.2 |
| `good` | 11.0 | 10.2 | 9.4 |
| `warn` | 12.3 | 11.4 | 10.4 |
| `bad` | 8.2 | 7.6 | 7.0 |

`on-primary` on `primary` is 6.8. `line` is only 1.5 on `void`. That is fine for decoration, but
below the 3.0 that WCAG asks for when a border is the only sign of an input field.

## Type, light and motion

- Text: Instrument Sans. Code and measurements: JetBrains Mono.
- Extra sizes: `text-micro` (file type badge), `text-caption` (tags, measurements), `text-reading`
  (extracted text). For everything else use Tailwind's `text-xs`, `text-sm`, `text-lg`.
- `shadow-glow-primary` means finished, `shadow-glow-highlight` means running, `shadow-selected` marks
  the current menu item.
- Animation switches off when the operating system asks for reduced motion.

## Components

These classes are defined in [`styles.css`](../frontend/src/styles.css).

| Class | Use | States |
|---|---|---|
| `btn` | Normal action | hover, focus, disabled |
| `btn btn-primary` | The main action in a group | same |
| `btn btn-danger` | Confirming a deletion | same |
| `btn-icon` | Icon only; always add `aria-label` | same |
| `field` | Text input or select | focus |
| `chip` | Filter you switch on; set `aria-pressed` | hover, focus, pressed |
| `glass card` | A section of a page | none |
| `tag` | Short label such as "Phase 3" | none |
| `answer` | Formatted text written by a model: headings, lists, code, tables, formulas | none |
| `page-title` | The one `h1` of a page | none |
| `link` | Link inside text | hover, focus |

`app-notice`, `app-status-badge`, `app-dialog` and `app-load-state` in `src/app/shared/` cover
messages, document status, dialogs, and loading or failed data. `app-answer` shows an answer with its
sources and steps, and `app-vector` draws the first numbers of an embedding.

## Rules, and how they are checked

1. Screens use semantic classes and component classes. Only `tokens.css` contains raw colors.
2. If a value is missing, add a semantic token named after its purpose.
3. Add a component token only when a component needs its own value.

```powershell
cd frontend
npm run check:tokens
```

This lists each hand-written color or one-off text size with its file and line. Tailwind's own palette
is also switched off, so `text-red-500` has no effect. One color is repeated by hand: `theme-color` in
`index.html`, because a browser cannot read a token there. Keep it equal to `--navy-950`.
