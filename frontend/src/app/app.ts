import { NgTemplateOutlet } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { LucideDynamicIcon, LucideMenu, LucideX } from '@lucide/angular';
import { CURRENT_PHASE, NAV } from './core/nav';

/** The frame around every page: sidebar, mobile menu and the place where pages appear. */
@Component({
  selector: 'app-root',
  imports: [
    LucideDynamicIcon,
    LucideMenu,
    LucideX,
    NgTemplateOutlet,
    RouterLink,
    RouterLinkActive,
    RouterOutlet,
  ],
  templateUrl: './app.html',
  host: { '(window:keydown.escape)': 'menuOpen.set(false)' },
})
export class App {
  protected readonly nav = NAV;
  protected readonly currentPhase = CURRENT_PHASE;
  protected readonly menuOpen = signal(false);

  constructor() {
    inject(Router)
      .events.pipe(takeUntilDestroyed())
      .subscribe((event) => event instanceof NavigationEnd && this.menuOpen.set(false));
  }

  protected skipToContent(event: Event, main: HTMLElement) {
    event.preventDefault(); // a plain #main link would leave the page because of <base href>
    main.focus();
  }
}
