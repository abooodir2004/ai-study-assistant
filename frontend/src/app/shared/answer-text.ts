import { Component, computed, inject, input, output } from '@angular/core';
import { DomSanitizer } from '@angular/platform-browser';
import DOMPurify from 'dompurify';
import katex from 'katex';
import { Marked, type TokenizerAndRendererExtension } from 'marked';

const escape = (text: string) =>
  text.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]!);

/** Markdown would treat _ and * inside a formula as formatting, so formulas come first. */
const math = (
  name: string,
  level: 'block' | 'inline',
  start: RegExp,
  rule: RegExp,
): TokenizerAndRendererExtension => ({
  name,
  level,
  start: (text) => text.match(start)?.index,
  tokenizer(text) {
    const match = rule.exec(text);
    if (!match) return undefined;
    return { type: name, raw: match[0], formula: match[1] ?? match[2] };
  },
  renderer: (token) =>
    katex.renderToString(token['formula'].trim(), {
      displayMode: level === 'block',
      throwOnError: false,
    }),
});

const markdown = new Marked({
  extensions: [
    math('mathBlock', 'block', /\$\$|\\\[/, /^(?:\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\])(?:\n|$)/),
    math(
      'mathInline',
      'inline',
      /\$|\\\(/,
      /^(?:\$\$?((?:\\.|[^$\\\n])+?)(?<!\s)\$\$?(?!\d)|\\\((.+?)\\\))/,
    ),
    {
      name: 'citation',
      level: 'inline',
      start: (text) => text.match(/\[S\d/)?.index,
      tokenizer(text) {
        const match = /^\[S(\d+)\]/.exec(text);
        return match ? { type: 'citation', raw: match[0], number: match[1] } : undefined;
      },
      renderer: ({ ['number']: n }) =>
        `<button type="button" class="citation" data-source="${n}" aria-label="Source ${n}">${n}</button>`,
    },
  ],
  renderer: {
    // A model can be tricked by a document into writing HTML, links or images. A link could
    // lead to a harmful site, and an image address could carry text out, so show only text.
    html: ({ text }) => escape(text),
    link({ tokens }) {
      return this.parser.parseInline(tokens);
    },
    image: ({ text }) => escape(text),
  },
});

export function renderAnswer(text: string): string {
  const html = markdown.parse(text, { async: false });
  return DOMPurify.sanitize(html, { FORBID_TAGS: ['img', 'a', 'style', 'form', 'input'] });
}

/** An answer with Markdown, formulas and numbered citations. */
@Component({
  selector: 'app-answer-text',
  template: `<div class="answer" dir="auto" [innerHTML]="html()" (click)="click($event)"></div>`,
})
export class AnswerText {
  readonly text = input.required<string>();
  readonly cite = output<number>();

  private readonly sanitizer = inject(DomSanitizer);
  // Angular's own sanitizer removes the styles KaTeX needs. DOMPurify has cleaned it already.
  protected readonly html = computed(() =>
    this.sanitizer.bypassSecurityTrustHtml(renderAnswer(this.text())),
  );

  protected click(event: Event) {
    const button = (event.target as HTMLElement).closest<HTMLElement>('[data-source]');
    if (button) this.cite.emit(Number(button.dataset['source']));
  }
}
