import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Api, readLines } from './core/api';
import { live } from './core/live';
import { Answer } from './shared/answer';
import { renderAnswer } from './shared/answer-text';
import { NameDialog } from './shared/dialog';
import { Pipeline } from './shared/pipeline';

@Component({ template: '' })
class Reader {
  readonly source = live<{ busy: boolean }>(
    () => '/api/thing',
    (v) => v.busy,
  );
}

describe('frontend', () => {
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
  });

  it('never shows a stage without a measurement as done', async () => {
    const fixture = TestBed.createComponent(Pipeline);
    fixture.componentRef.setInput('steps', [
      { stage: 'extract', status: 'done', duration_ms: 12.4, detail: '3 pages' },
      { stage: 'clean', status: 'running', duration_ms: null, detail: null },
    ]);
    await fixture.whenStable();
    const stages: string[] = [...fixture.nativeElement.querySelectorAll('li')].map(
      (li: HTMLElement) => li.textContent,
    );
    expect(stages[0]).toContain('12 ms');
    expect(stages[1]).toContain('running');
    expect(stages.slice(2).every((text) => text.includes('not run'))).toBe(true);
  });

  it('shows the reason the backend gives when a request fails', async () => {
    const result = TestBed.inject(Api).createFolder('Maths');
    http
      .expectOne('/api/folders')
      .flush(
        { detail: 'A folder with this name already exists.' },
        { status: 409, statusText: '' },
      );
    await expect(result).rejects.toThrow('A folder with this name already exists.');
  });

  it('explains what to check when the backend is not running', async () => {
    const result = TestBed.inject(Api).loadSamples();
    http.expectOne('/api/samples').error(new ProgressEvent('error'));
    await expect(result).rejects.toThrow('Is it running on port 8000?');
  });

  it('asks again while the backend is busy and stops when it is done', async () => {
    const fixture = TestBed.createComponent(Reader);
    const settle = () => new Promise((resolve) => setTimeout(resolve, 900));
    fixture.detectChanges();
    http.expectOne('/api/thing').flush({ busy: true });
    await settle();
    http.expectOne('/api/thing').flush({ busy: false });
    await settle();
    http.expectNone('/api/thing');
    expect(fixture.componentInstance.source.data()).toEqual({ busy: false });
  });

  it('submits the name dialog when its button is clicked', async () => {
    HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
      this.open = true;
    };
    const saved: string[] = [];
    const fixture = TestBed.createComponent(NameDialog);
    fixture.componentRef.setInput('heading', 'New folder');
    fixture.componentRef.setInput('submitLabel', 'Create');
    fixture.componentRef.setInput('initial', ' Week 1 ');
    fixture.componentRef.setInput('action', async (name: string) => saved.push(name));
    document.body.append(fixture.nativeElement);
    await fixture.whenStable();
    fixture.nativeElement.querySelector('button[type=submit]').click();
    expect(saved).toEqual(['Week 1']);
  });

  it('joins streamed lines that arrive in pieces, also inside a character', async () => {
    const bytes = new TextEncoder().encode('{"a":"é"}\n{"b":2}\n{"c":3}');
    const cut = bytes.indexOf(0xc3) + 1; // é is two bytes: 0xC3 0xA9
    const stream = new ReadableStream({
      start(controller) {
        controller.enqueue(bytes.slice(0, cut));
        controller.enqueue(bytes.slice(cut, cut + 6));
        controller.enqueue(bytes.slice(cut + 6));
        controller.close();
      },
    });
    const lines: string[] = [];
    await readLines(new Response(stream), (line) => lines.push(line));
    expect(lines).toEqual(['{"a":"é"}', '{"b":2}', '{"c":3}']);
  });

  it('renders formulas and citations, and leaves vectors alone', () => {
    const html = renderAnswer('**Loss** $a_1*b_1$ for [1, 2, 2] costs $5 and $10 [S2][S3].');
    expect(html).toContain('<strong>Loss</strong>');
    expect(html).toContain('class="katex"');
    expect(html).toContain('[1, 2, 2] costs $5 and $10');
    expect(html.match(/data-source="\d"/g)).toEqual(['data-source="2"', 'data-source="3"']);
  });

  it('never lets an answer load, link to or run anything', () => {
    const html = renderAnswer(
      '<img src=x onerror=alert(1)> ![secret](https://evil.test/?q=1) [click](https://evil.test) <script>x</script>',
    );
    const page = document.createElement('div');
    page.innerHTML = html;
    expect(page.querySelectorAll('img, a, script').length).toBe(0);
    expect(page.textContent).toContain('click');
  });

  it('keeps found passages apart from the answer and marks an unsupported one', async () => {
    const fixture = TestBed.createComponent(Answer);
    fixture.componentRef.setInput('message', {
      ...{ id: 1, role: 'assistant', content: 'Because.', created_at: '', status: 'uncited' },
      ...{ provider: 'demo', model: null, steps: [], calls: [], sources: [] },
    });
    await fixture.whenStable();
    expect(fixture.nativeElement.textContent).toContain('treat it as unchecked');
    expect(fixture.nativeElement.textContent).toContain('Demo answer, copied sentences');
  });
});
