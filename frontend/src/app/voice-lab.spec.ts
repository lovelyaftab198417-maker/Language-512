import { TestBed } from '@angular/core/testing';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { VoiceLab } from './voice-lab';

describe('VoiceLab', () => {
  afterEach(() => {
    TestBed.resetTestingModule();
    vi.unstubAllGlobals();
  });

  it('dictates text and sends the transcript for translation', async () => {
    class FakeRecognition {
      static instance: FakeRecognition;
      continuous = false;
      interimResults = false;
      lang = '';
      onresult: ((event: { results: { transcript: string }[][] }) => void) | null = null;
      onerror: ((event: { error: string }) => void) | null = null;
      onend: (() => void) | null = null;
      start = vi.fn();
      stop = vi.fn();
      abort = vi.fn();
      constructor() { FakeRecognition.instance = this; }
    }
    vi.stubGlobal('SpeechRecognition', FakeRecognition);
    await TestBed.configureTestingModule({ imports: [VoiceLab] }).compileComponents();
    const fixture = TestBed.createComponent(VoiceLab);
    fixture.detectChanges();
    const lab = fixture.componentInstance;
    const emit = vi.spyOn(lab.transcriptReady, 'emit');

    lab.language.set('hi-IN');
    lab.toggleListening();
    expect(FakeRecognition.instance.lang).toBe('hi-IN');
    expect(FakeRecognition.instance.start).toHaveBeenCalledOnce();
    FakeRecognition.instance.onresult?.({ results: [[{ transcript: 'नमस्ते' }]] });
    fixture.detectChanges();
    const button = Array.from(fixture.nativeElement.querySelectorAll('button') as NodeListOf<HTMLButtonElement>)
      .find((element) => element.textContent?.includes('Use for translation'));
    button?.click();
    expect(emit).toHaveBeenCalledWith('नमस्ते');

    lab.toggleListening();
    expect(FakeRecognition.instance.stop).toHaveBeenCalledOnce();
    FakeRecognition.instance.onend?.();
    expect(lab.listening()).toBe(false);
    fixture.destroy();
    expect(FakeRecognition.instance.abort).toHaveBeenCalledOnce();
  });

  it('plays browser speech and reports playback errors', async () => {
    class FakeUtterance {
      rate = 1;
      pitch = 1;
      voice: SpeechSynthesisVoice | null = null;
      onend: (() => void) | null = null;
      onerror: (() => void) | null = null;
      constructor(readonly text: string) {}
    }
    const synthesis = {
      getVoices: () => [],
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      speak: vi.fn(),
      cancel: vi.fn(),
    };
    vi.stubGlobal('speechSynthesis', synthesis);
    vi.stubGlobal('SpeechSynthesisUtterance', FakeUtterance);
    await TestBed.configureTestingModule({ imports: [VoiceLab] }).compileComponents();
    const fixture = TestBed.createComponent(VoiceLab);
    fixture.detectChanges();
    const lab = fixture.componentInstance;
    lab.speechText.set('Hello');
    lab.rate.set(1.2);
    lab.toggleSpeech();
    const utterance = synthesis.speak.mock.calls[0][0] as FakeUtterance;
    expect(utterance.text).toBe('Hello');
    expect(utterance.rate).toBe(1.2);
    expect(lab.speaking()).toBe(true);
    utterance.onerror?.();
    expect(lab.speaking()).toBe(false);
    expect(lab.error()).toContain('Speech playback failed');
    fixture.destroy();
  });
});
