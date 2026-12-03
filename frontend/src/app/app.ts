import { isPlatformBrowser } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { Component, OnInit, PLATFORM_ID, inject, signal } from '@angular/core';
import { I18n, UI_LANGUAGES, UiKey } from './i18n';
import { VoiceLab } from './voice-lab';

interface LanguageItem {
  id: number;
  iso: string;
  name: string;
  native: string;
  engine: 'madlad' | 'nllb' | 'opus';
  code: string;
  pivot: boolean;
  region?: string;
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
const REGIONS = ['Asia', 'Europe', 'Africa', 'Americas', 'Oceania', 'Other'];

@Component({
  selector: 'app-root',
  imports: [VoiceLab],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App implements OnInit {
  private readonly http = inject(HttpClient);
  private readonly platformId = inject(PLATFORM_ID);
  readonly i18n = inject(I18n);
  readonly uiLanguages = UI_LANGUAGES;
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
  readonly speaking = signal(false);
  readonly largeText = signal(false);
  readonly highContrast = signal(false);

  ngOnInit(): void {
    if (isPlatformBrowser(this.platformId)) {
      this.largeText.set(localStorage.getItem('l512.largeText') === '1');
      this.highContrast.set(localStorage.getItem('l512.highContrast') === '1');
      this.loadLanguages();
    }
  }

  toggleLargeText(event: Event): void {
    const on = (event.target as HTMLInputElement).checked;
    this.largeText.set(on);
    localStorage.setItem('l512.largeText', on ? '1' : '0');
  }

  toggleHighContrast(event: Event): void {
    const on = (event.target as HTMLInputElement).checked;
    this.highContrast.set(on);
    localStorage.setItem('l512.highContrast', on ? '1' : '0');
  }

  speechSupported(): boolean {
    return isPlatformBrowser(this.platformId) && 'speechSynthesis' in window;
  }

  toggleListen(): void {
    if (!this.speechSupported()) return;
    const synth = window.speechSynthesis;
    if (this.speaking()) {
      synth.cancel();
      this.speaking.set(false);
      return;
    }
    const target = this.languageOptions().find((item) => item.iso === this.targetLang());
    const utterance = new SpeechSynthesisUtterance(this.outputText());
    // MADLAD codes are BCP-47 style; for other engines the ISO 639-3 code is the best hint.
    utterance.lang = target?.engine === 'madlad' ? target.code.replace('_', '-') : (target?.iso ?? '');
    utterance.onend = utterance.onerror = () => this.speaking.set(false);
    this.speaking.set(true);
    synth.speak(utterance);
  }

  loadLanguages(): void {
    this.loading.set(true);
    this.error.set('');
    this.http.get<LanguageRegistry>(`${API_BASE}/api/languages`).subscribe({
      next: (data) => {
        if (data.actual_count !== data.languages.length) {
          this.error.set(this.i18n.t('list.mismatch'));
          this.registry.set(null);
        } else {
          this.registry.set(data);
        }
        this.loading.set(false);
      },
      error: () => {
        this.error.set(this.i18n.t('list.apiDown'));
        this.loading.set(false);
      },
    });
  }

  updateUiLang(event: Event): void {
    this.i18n.setLang((event.target as HTMLSelectElement).value);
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

  languageOptionName(language: LanguageItem): string {
    const name = this.i18n.languageName(language.iso, language.name);
    return name === language.native ? name : `${name} (${language.native})`;
  }

  languageGroups(): { key: UiKey; items: LanguageItem[] }[] {
    const all = this.languageOptions();
    return REGIONS.map((region) => ({
      key: `region.${region}` as UiKey,
      items: all.filter((item) => (REGIONS.includes(item.region ?? '') ? item.region : 'Other') === region),
    })).filter((group) => group.items.length > 0);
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
            typeof detail === 'string' ? detail : this.i18n.t('tr.failed')
          );
          this.translating.set(false);
        },
      });
  }
}
