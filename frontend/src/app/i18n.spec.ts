import { I18n } from './i18n';

describe('I18n', () => {
  it('switches to Hindi and interpolates translated text', () => {
    const i18n = new I18n();
    i18n.setLang('hi');

    expect(i18n.lang()).toBe('hi');
    expect(i18n.t('hero.goal', { count: 519 })).toBe('V1 लक्ष्य: 519');
    expect(i18n.dir()).toBe('ltr');
  });

  it('falls back to English for an unsupported language', () => {
    const i18n = new I18n();
    i18n.setLang('de');

    expect(i18n.lang()).toBe('en');
    expect(i18n.t('tr.button')).toBe('Translate');
  });

  it('localizes language names while preserving a fallback', () => {
    const i18n = new I18n();
    i18n.setLang('hi');

    expect(i18n.languageName('eng', 'English')).toBe('अंग्रेज़ी');
    expect(i18n.languageName('invalid-code', 'Unknown language')).toBe('Unknown language');
  });

  it('switches to Bengali and Urdu, including Urdu text direction', () => {
    const i18n = new I18n();
    i18n.setLang('bn');
    expect(i18n.t('tr.button')).toBe('অনুবাদ করুন');

    i18n.setLang('ur');
    expect(i18n.t('tr.button')).toBe('ترجمہ کریں');
    expect(i18n.dir()).toBe('rtl');
  });

  it('localizes the creator credit', () => {
    const i18n = new I18n();
    i18n.setLang('hi');

    expect(i18n.t('credit.by', { name: 'Aftab Inayat khan' })).toBe('Aftab Inayat khan द्वारा बनाया गया');
    expect(i18n.t('credit.contributed')).toBe('Devin AI का योगदान');
    expect(i18n.t('credit.copilot')).toBe('GitHub Copilot का योगदान');
  });

  it('switches to Spanish, French, and Arabic, including RTL for Arabic', () => {
    const i18n = new I18n();

    i18n.setLang('es');
    expect(i18n.t('tr.button')).toBe('Traducir');
    expect(i18n.dir()).toBe('ltr');

    i18n.setLang('fr');
    expect(i18n.t('tr.button')).toBe('Traduire');
    expect(i18n.dir()).toBe('ltr');

    i18n.setLang('ar');
    expect(i18n.t('tr.button')).toBe('ترجم');
    expect(i18n.dir()).toBe('rtl');
  });

  it('switches to Simplified Chinese, Portuguese, and Russian', () => {
    const i18n = new I18n();

    i18n.setLang('zh');
    expect(i18n.t('tr.button')).toBe('翻译');

    i18n.setLang('pt');
    expect(i18n.t('tr.button')).toBe('Traduzir');

    i18n.setLang('ru');
    expect(i18n.t('tr.button')).toBe('Перевести');
  });
});
