import json
from pathlib import Path

# Starter entries supplied for Language - 512.
# The remaining language lists must come from verified model language codes.
MADLAD_CORE = [
    ('eng', 'English', 'English', 'madlad', 'en', False),
    ('hin', 'Hindi', 'हिन्दी', 'madlad', 'hi', False),
    ('ben', 'Bengali', 'বাংলা', 'madlad', 'bn', False),
    ('mar', 'Marathi', 'मराठी', 'madlad', 'mr', False),
    ('tel', 'Telugu', 'తెలుగు', 'madlad', 'te', False),
    ('tam', 'Tamil', 'தமிழ்', 'madlad', 'ta', False),
    ('guj', 'Gujarati', 'ગુજરાતી', 'madlad', 'gu', False),
    ('urd', 'Urdu', 'اردو', 'madlad', 'ur', False),
    ('kan', 'Kannada', 'ಕನ್ನಡ', 'madlad', 'kn', False),
    ('ori', 'Odia', 'ଓଡ଼ିଆ', 'madlad', 'or', False),
    ('mal', 'Malayalam', 'മലയാളം', 'madlad', 'ml', False),
    ('pan', 'Punjabi', 'ਪੰਜਾਬੀ', 'madlad', 'pa', False),
    ('asm', 'Assamese', 'অসমীয়া', 'madlad', 'as', False),
    ('mai', 'Maithili', 'मैथिली', 'madlad', 'mai', False),
    ('sat', 'Santali', 'ᱥᱟᱱᱛᱟᱲᱤ', 'madlad', 'sat', False),
    ('kas', 'Kashmiri', 'कॉशुर', 'madlad', 'ks', False),
    ('nep', 'Nepali', 'नेपाली', 'madlad', 'ne', False),
    ('snd', 'Sindhi', 'سنڌي', 'madlad', 'sd', False),
    ('kok', 'Konkani', 'कोंकणी', 'madlad', 'gom', False),
    ('doi', 'Dogri', 'डोगरी', 'madlad', 'doi', False),
    ('mni', 'Manipuri', 'ꯃꯩꯇꯩꯂꯣꯟ', 'madlad', 'mni', False),
    ('brx', 'Bodo', 'बड़ो', 'madlad', 'brx', False),
    ('san', 'Sanskrit', 'संस्कृतम्', 'madlad', 'sa', False),
]
NLLB_EXTRA = [
    ('taq', 'Tamasheq', 'Tamasheq', 'nllb', 'taq_Latn', False),
    ('tzm', 'Central Atlas Tamazight', 'Tamaziɣt', 'nllb', 'tzm_Tfng', False),
    ('knc', 'Central Kanuri', 'Kanuri', 'nllb', 'knc_Latn', False),
    ('fuv', 'Nigerian Fulfulde', 'Fulfulde', 'nllb', 'fuv_Latn', False),
    ('dik', 'Southwestern Dinka', 'Thuɔŋjäŋ', 'nllb', 'dik_Latn', False),
]
OPUS_EXTRA = [
    ('kal', 'Kalaallisut', 'Kalaallisut', 'opus', 'Helsinki-NLP/opus-mt-kl-en', True),
    ('sme', 'Northern Sami', 'Davvisámegiella', 'opus', 'Helsinki-NLP/opus-mt-se-en', True),
    ('ido', 'Ido', 'Ido', 'opus', 'Helsinki-NLP/opus-mt-io-en', True),
    ('ina', 'Interlingua', 'Interlingua', 'opus', 'Helsinki-NLP/opus-mt-ia-en', True),
    ('vol', 'Volapük', 'Volapük', 'opus', 'Helsinki-NLP/opus-mt-vo-en', True),
]

# Languages that only ship an X->English OPUS-MT model (no en->X direction).
# Used to fill the registry with real, model-backed languages.
OPUS_X2EN_ONLY = ['ase', 'srn', 'tum', 've', 'wal', 'war', 'wls', 'yap', 'wa', 'kab']

# Valid MADLAD-400 target tags that have no data folder, so the folder loop skips them.
MADLAD_TAG_ONLY = ['an', 'bar', 'mwl', 'nds', 'wuu']

MAX_ENTRIES = 1024

HERE = Path(__file__).parent


def _parse_code(code):
    parts = code.replace('-', '_').split('_')
    base = parts[0]
    script = ''
    region = ''
    for part in parts[1:]:
        if len(part) == 4 and part[:1].isupper() and not script:
            script = part
        elif len(part) == 2 and part.isupper():
            region = part
    return base, script, region


def _key(code):
    base, script, region = _parse_code(code)
    try:
        import langcodes
        lang = langcodes.Language.get('-'.join(x for x in (base, script) if x))
        return (lang.to_alpha3() or base, str(lang.script or script or lang.maximize().script), region)
    except Exception:
        return (base, script, region)


def _names(code):
    base, script, _ = _parse_code(code)
    try:
        import langcodes
        lang = langcodes.Language.get('-'.join(x for x in (base, script) if x))
        name = lang.display_name()
        return name, lang.autonym() or name
    except Exception:
        return code, code


def _region(iso):
    # Approximate: continent of the language's most likely country; 'Other' if unknown.
    try:
        import langcodes
        import pycountry_convert as pc
        territory = langcodes.Language.get(iso.split('-')[0]).maximize().territory
        code = pc.country_alpha2_to_continent_code(territory)
        return {'AS': 'Asia', 'EU': 'Europe', 'AF': 'Africa', 'NA': 'Americas',
                'SA': 'Americas', 'OC': 'Oceania'}.get(code, 'Other')
    except Exception:
        return 'Other'


def build_512_registry():
    try:
        from transformers.models.nllb.tokenization_nllb import FAIRSEQ_LANGUAGE_CODES
    except Exception:
        FAIRSEQ_LANGUAGE_CODES = []

    madlad_data = json.loads((HERE / 'madlad_codes.json').read_text(encoding='utf-8'))
    madlad_tags = set(madlad_data['tags'])
    madlad_folders = sorted(set(madlad_data['folders']))
    opus_map = json.loads((HERE / 'opus_map.json').read_text(encoding='utf-8'))

    curated = MADLAD_CORE + NLLB_EXTRA + OPUS_EXTRA
    entries = []
    used_keys = set()
    used_iso = set()

    def add(engine, code, name=None, native=None, pivot=False, keycode=None):
        if len(entries) >= MAX_ENTRIES:
            return
        k = _key(keycode or code)
        if k in used_keys:
            return
        iso = k[0]
        if iso in used_iso:
            suffix = '-'.join(x.lower() for x in (k[1] or 'x', k[2]) if x) or 'var'
            variant = f"{k[0]}-{suffix}"
            if variant in used_iso:
                return
            iso = variant
        used_keys.add(k)
        used_iso.add(iso)
        if name is None:
            name, native = _names(keycode or code)
        entries.append({
            'id': len(entries), 'iso': iso, 'name': name, 'native': native or name,
            'engine': engine, 'code': code, 'pivot': pivot, 'region': _region(iso),
        })

    for iso, name, native, engine, code, pivot in curated:
        add(engine, code, name=name, native=native, pivot=pivot, keycode=iso)

    for code in FAIRSEQ_LANGUAGE_CODES:
        add('nllb', code)

    for folder in madlad_folders:
        if folder != 'zxx_xx_dtynoise' and folder in madlad_tags:
            add('madlad', folder)

    for tag in MADLAD_TAG_ONLY:
        if tag in madlad_tags:
            add('madlad', tag)

    for key, value in opus_map.items():
        _, suffix, name, native = value
        add('opus', f'Helsinki-NLP/opus-mt-en-{suffix}', name=name, native=native,
            pivot=True, keycode=key.split('|')[0])

    for suffix in OPUS_X2EN_ONLY:
        if len(entries) >= MAX_ENTRIES:
            break
        try:
            import langcodes
            lang = langcodes.Language.get(suffix)
            name = lang.display_name()
            native = lang.autonym() or name
            iso = lang.to_alpha3() or suffix
        except Exception:
            name = native = iso = suffix
        add('opus', f'Helsinki-NLP/opus-mt-{suffix}-en', name=name, native=native,
            pivot=True, keycode=iso)

    output = {
        'version': '1.0.0', 'target_count': MAX_ENTRIES,
        'actual_count': len(entries), 'languages': entries,
    }
    for path in (HERE / 'languages_512.json', HERE / 'backend-engine' / 'languages_512.json'):
        path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'Generated languages_512.json with {len(entries)} unique languages.')


if __name__ == '__main__':
    build_512_registry()
