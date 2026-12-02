import { isPlatformBrowser } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { Component, OnInit, PLATFORM_ID, inject, signal } from '@angular/core';
import { VoiceLab } from './voice-lab';

interface LanguageItem {
  id: number;
  iso: string;
  name: string;
  native: string;
  engine: 'madlad' | 'nllb' | 'opus';
  code: string;
  pivot: boolean;
}

interface LanguageRegistry {
  version: string;
  target_count: number;
  actual_count: number;
  languages: LanguageItem[];
}

interface TranslateResponse {
  source: string;
  target: string;
  engine: string;
  output: string;
}

const API_BASE = 'http://127.0.0.1:8000';

@Component({
  selector: 'app-root',
  imports: [VoiceLab],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App implements OnInit {
  private readonly http = inject(HttpClient);
  private readonly platformId = inject(PLATFORM_ID);
  readonly registry = signal<LanguageRegistry | null>(null);
  readonly loading = signal(true);
  readonly error = signal('');
  readonly query = signal('');

  readonly sourceLang = signal('eng');
  readonly targetLang = signal('hin');
  readonly inputText = signal('');
  readonly outputText = signal('');
  readonly translating = signal(false);
  readonly translateError = signal('');

  ngOnInit(): void {
    if (isPlatformBrowser(this.platformId)) this.loadLanguages();
  }

  loadLanguages(): void {
    this.loading.set(true);
    this.error.set('');
    this.http.get<LanguageRegistry>(`${API_BASE}/api/languages`).subscribe({
      next: (data) => {
        if (data.actual_count !== data.languages.length) {
          this.error.set('Language list count does not match the data.');
          this.registry.set(null);
        } else {
          this.registry.set(data);
        }
        this.loading.set(false);
      },
      error: () => {
        this.error.set('Language API is not available. Start the backend on port 8000, then retry.');
        this.loading.set(false);
      },
    });
  }

  updateQuery(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }

  filteredLanguages(): LanguageItem[] {
    const query = this.query().trim().toLocaleLowerCase();
    return (this.registry()?.languages ?? []).filter((item) =>
      !query || [item.name, item.native, item.iso].some((value) => value.toLocaleLowerCase().includes(query))
    );
  }

  languageOptions(): LanguageItem[] {
    return this.registry()?.languages ?? [];
  }

  updateSource(event: Event): void {
    this.sourceLang.set((event.target as HTMLSelectElement).value);
  }

  updateTarget(event: Event): void {
    this.targetLang.set((event.target as HTMLSelectElement).value);
  }

  updateInput(event: Event): void {
    this.inputText.set((event.target as HTMLTextAreaElement).value);
  }

  swapLanguages(): void {
    const source = this.sourceLang();
    this.sourceLang.set(this.targetLang());
    this.targetLang.set(source);
  }

  translate(): void {
    const text = this.inputText().trim();
    if (!text || this.translating()) return;
    this.translating.set(true);
    this.translateError.set('');
    this.outputText.set('');
    this.http
      .post<TranslateResponse>(`${API_BASE}/api/translate`, {
        text,
        source: this.sourceLang(),
        target: this.targetLang(),
      })
      .subscribe({
        next: (res) => {
          this.outputText.set(res.output);
          this.translating.set(false);
        },
        error: (err) => {
          const detail = err?.error?.detail;
          this.translateError.set(
            typeof detail === 'string' ? detail : 'Translation failed. Check that the backend is running.'
          );
          this.translating.set(false);
        },
      });
  }
}
