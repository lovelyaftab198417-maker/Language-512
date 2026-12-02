import { isPlatformBrowser } from '@angular/common';
import { Component, EventEmitter, OnDestroy, OnInit, Output, PLATFORM_ID, inject, signal } from '@angular/core';

interface RecognitionResultEvent {
  results: ArrayLike<ArrayLike<{ transcript: string }>>;
}

interface RecognitionErrorEvent {
  error: string;
}

interface Recognition {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((event: RecognitionResultEvent) => void) | null;
  onerror: ((event: RecognitionErrorEvent) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}

type RecognitionConstructor = new () => Recognition;
type SpeechWindow = Window & {
  SpeechRecognition?: RecognitionConstructor;
  webkitSpeechRecognition?: RecognitionConstructor;
};

@Component({
  selector: 'app-voice-lab',
  templateUrl: './voice-lab.html',
  styleUrl: './voice-lab.css',
})
export class VoiceLab implements OnInit, OnDestroy {
  @Output() readonly transcriptReady = new EventEmitter<string>();

  private readonly platformId = inject(PLATFORM_ID);
  private recognition: Recognition | null = null;
  private synthesis: SpeechSynthesis | null = null;
  private utterance: SpeechSynthesisUtterance | null = null;
  private readonly updateVoices = () => this.voices.set(this.synthesis?.getVoices() ?? []);

  readonly recognitionSupported = signal(false);
  readonly synthesisSupported = signal(false);
  readonly listening = signal(false);
  readonly speaking = signal(false);
  readonly transcript = signal('');
  readonly speechText = signal('');
  readonly language = signal('en-US');
  readonly rate = signal(1);
  readonly pitch = signal(1);
  readonly voices = signal<SpeechSynthesisVoice[]>([]);
  readonly selectedVoice = signal('');
  readonly error = signal('');

  ngOnInit(): void {
    if (!isPlatformBrowser(this.platformId)) return;
    const speechWindow = window as SpeechWindow;
    const Recognition = speechWindow.SpeechRecognition ?? speechWindow.webkitSpeechRecognition;
    if (Recognition) {
      this.recognition = new Recognition();
      this.recognition.continuous = true;
      this.recognition.interimResults = true;
      this.recognition.onresult = (event) => {
        this.transcript.set(Array.from(event.results, (result) => result[0].transcript).join(' ').trim());
      };
      this.recognition.onerror = (event) => {
        this.error.set(`Speech recognition failed: ${event.error}. Check your microphone and permissions.`);
        this.listening.set(false);
      };
      this.recognition.onend = () => this.listening.set(false);
      this.recognitionSupported.set(true);
    }

    if ('speechSynthesis' in window && 'SpeechSynthesisUtterance' in window) {
      this.synthesis = window.speechSynthesis;
      this.updateVoices();
      this.synthesis.addEventListener('voiceschanged', this.updateVoices);
      this.synthesisSupported.set(true);
    }
  }

  ngOnDestroy(): void {
    if (this.recognition) {
      this.recognition.onresult = null;
      this.recognition.onerror = null;
      this.recognition.onend = null;
      this.recognition.abort();
    }
    if (this.synthesis) {
      this.synthesis.removeEventListener('voiceschanged', this.updateVoices);
      if (this.utterance) this.synthesis.cancel();
    }
  }

  updateText(event: Event, field: 'transcript' | 'speechText'): void {
    this[field].set((event.target as HTMLTextAreaElement).value);
  }

  updateLanguage(event: Event): void {
    this.language.set((event.target as HTMLSelectElement).value);
  }

  updateVoice(event: Event): void {
    this.selectedVoice.set((event.target as HTMLSelectElement).value);
  }

  updateSlider(event: Event, field: 'rate' | 'pitch'): void {
    this[field].set(Number((event.target as HTMLInputElement).value));
  }

  toggleListening(): void {
    if (!this.recognition) return;
    if (this.listening()) {
      this.recognition.stop();
      return;
    }
    this.error.set('');
    this.recognition.lang = this.language();
    try {
      this.recognition.start();
      this.listening.set(true);
    } catch {
      this.error.set('Could not start speech recognition. Check your microphone and try again.');
    }
  }

  toggleSpeech(): void {
    if (!this.synthesis) return;
    if (this.speaking()) {
      this.synthesis.cancel();
      this.utterance = null;
      this.speaking.set(false);
      return;
    }
    const text = this.speechText().trim();
    if (!text) return;
    this.error.set('');
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.rate = this.rate();
    utterance.pitch = this.pitch();
    utterance.voice = this.voices().find((voice) => voice.voiceURI === this.selectedVoice()) ?? null;
    utterance.onend = () => {
      if (this.utterance === utterance) {
        this.utterance = null;
        this.speaking.set(false);
      }
    };
    utterance.onerror = () => {
      if (this.utterance === utterance) {
        this.utterance = null;
        this.speaking.set(false);
        this.error.set('Speech playback failed. Check your browser audio settings.');
      }
    };
    this.utterance = utterance;
    this.speaking.set(true);
    try {
      this.synthesis.speak(utterance);
    } catch {
      this.utterance = null;
      this.speaking.set(false);
      this.error.set('Speech playback failed. Check your browser audio settings.');
    }
  }
}
