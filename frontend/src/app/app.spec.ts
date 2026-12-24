import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Api } from './core/api';
import { live } from './core/live';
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

  it('never shows a stage that is not built as measured or done', async () => {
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
    expect(stages.slice(2).every((text) => text.includes('Phase 2'))).toBe(true);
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
});
