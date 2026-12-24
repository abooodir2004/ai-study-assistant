import {
  afterNextRender,
  Component,
  DestroyRef,
  effect,
  type ElementRef,
  inject,
  input,
  viewChild,
} from '@angular/core';
import { BarController, BarElement, CategoryScale, Chart, LinearScale, Tooltip } from 'chart.js';
import { PluralPipe } from '../core/format';
import type { Dashboard } from '../core/models';

// Register only what we use, so the rest of Chart.js is left out of the download.
Chart.register(BarController, BarElement, CategoryScale, LinearScale, Tooltip);

type Day = Dashboard['pages_by_day'][number];

const dayLabel = ({ day }: Day) =>
  new Date(`${day}T00:00`).toLocaleDateString('en', { day: 'numeric', month: 'short' });

@Component({
  selector: 'app-pages-chart',
  imports: [PluralPipe],
  template: `
    <div class="relative h-52" aria-hidden="true"><canvas #canvas></canvas></div>
    <table class="sr-only">
      <caption>
        Pages processed per day
      </caption>
      <tbody>
        @for (day of data(); track day.day) {
          <tr>
            <th scope="row">{{ label(day) }}</th>
            <td>{{ day.pages | plural: 'page' }}</td>
          </tr>
        }
      </tbody>
    </table>
  `,
})
export class PagesChart {
  readonly data = input.required<Day[]>();
  protected readonly label = dayLabel;
  private readonly canvas = viewChild.required<ElementRef<HTMLCanvasElement>>('canvas');
  private chart?: Chart<'bar'>;

  constructor() {
    afterNextRender(() => this.draw());
    effect(() => this.update(this.data()));
    inject(DestroyRef).onDestroy(() => this.chart?.destroy());
  }

  private draw() {
    const color = (name: string) =>
      getComputedStyle(document.documentElement).getPropertyValue(`--color-${name}`);
    const ticks = { color: color('muted'), font: { family: 'Instrument Sans Variable', size: 11 } };
    this.chart = new Chart(this.canvas().nativeElement, {
      type: 'bar',
      data: {
        labels: [],
        datasets: [
          { data: [], backgroundColor: color('primary'), borderRadius: 4, maxBarThickness: 22 },
        ],
      },
      options: {
        maintainAspectRatio: false,
        animation: matchMedia('(prefers-reduced-motion: reduce)').matches ? false : undefined,
        interaction: { mode: 'index', intersect: false },
        scales: {
          x: { grid: { display: false }, border: { display: false }, ticks },
          y: {
            beginAtZero: true,
            suggestedMax: 4,
            grid: { color: color('line') },
            border: { display: false },
            ticks: { ...ticks, precision: 0, maxTicksLimit: 6 },
          },
        },
        plugins: {
          tooltip: {
            displayColors: false,
            backgroundColor: color('panel'),
            borderColor: color('line'),
            borderWidth: 1,
            callbacks: { label: (item) => new PluralPipe().transform(item.parsed.y ?? 0, 'page') },
          },
        },
      },
    });
    this.update(this.data());
  }

  private update(days: Day[]) {
    if (!this.chart) return;
    this.chart.data.labels = days.map(dayLabel);
    this.chart.data.datasets[0].data = days.map((d) => d.pages);
    this.chart.update();
  }
}
