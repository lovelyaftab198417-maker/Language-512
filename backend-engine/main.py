import json
import threading
import time
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

REGISTRY_PATH = Path(__file__).with_name("languages_512.json")
with REGISTRY_PATH.open(encoding="utf-8") as registry_file:
    REGISTRY_DATA = json.load(registry_file)

languages = REGISTRY_DATA.get("languages", [])
if REGISTRY_DATA.get("actual_count") != len(languages):
    raise ValueError("Registry actual_count does not match languages length")
if len({item["iso"] for item in languages}) != len(languages):
    raise ValueError("Registry has duplicate ISO codes")

BY_ISO = {item["iso"]: item for item in languages}
ENGLISH = BY_ISO.get("eng")

MODEL_DIR = Path(__file__).parent / "models_ct2"
NLLB_MODEL_PATH = next(
    (p for p in (MODEL_DIR / "nllb-200-600m-int8", Path(__file__).parent.parent / "models_ct2" / "nllb-200-600m-int8")
     if (p / "model.bin").exists()),
    None,
)
MADLAD_REPO = "SoybeanMilk/madlad400-3b-mt-ct2-int8_float16"


def _madlad_model_dir():
    local = MODEL_DIR / "madlad400-3b-mt-ct2-int8"
    if (local / "model.bin").exists():
        return local
    cache = (
        Path.home() / ".cache" / "huggingface" / "hub"
        / "models--SoybeanMilk--madlad400-3b-mt-ct2-int8_float16" / "snapshots"
    )
    if cache.exists():
        for snap in sorted(cache.iterdir()):
            if (snap / "model.bin").exists():
                return snap
    return local

app = FastAPI(title="Language-512 Pilot API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4200", "http://127.0.0.1:4200"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok", "actual_count": len(languages)}


@app.get("/api/languages")
def get_languages():
    return REGISTRY_DATA


class TranslateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    source: str = "eng"
    target: str


class TranslateResponse(BaseModel):
    source: str
    target: str
    engine: str
    output: str


_state_lock = threading.Lock()
_nllb = {"translator": None, "tokenizer": None}
_madlad = {"translator": None, "tokenizer": None}
_opus_cache = OrderedDict()  # model_id -> (tokenizer, model)
_OPUS_CACHE_MAX = 2
_NLLB_INDEX = None
_MADLAD_INDEX = None
_MADLAD_TAGS = None
_IDLE_UNLOAD_SECONDS = 300
_last_used = {"nllb": 0.0, "madlad": 0.0, "opus": 0.0}


def _touch(engine: str):
    _last_used[engine] = time.time()


def _evict_idle_models():
    """Drop model weights that have not been used recently to keep RAM bounded."""
    import gc

    now = time.time()
    if _nllb["translator"] is not None and now - _last_used["nllb"] > _IDLE_UNLOAD_SECONDS:
        _nllb["translator"] = None
        _nllb["tokenizer"] = None
    if _madlad["translator"] is not None and now - _last_used["madlad"] > _IDLE_UNLOAD_SECONDS:
        _madlad["translator"] = None
        _madlad["tokenizer"] = None
    if _opus_cache and now - _last_used["opus"] > _IDLE_UNLOAD_SECONDS:
        _opus_cache.clear()
    gc.collect()


def _load_nllb():
    if _nllb["translator"] is not None:
        return
    with _state_lock:
        if _nllb["translator"] is not None:
            return
        if NLLB_MODEL_PATH is None:
            raise HTTPException(status_code=503, detail="NLLB model files not found")
        import ctranslate2
        from transformers import AutoTokenizer

        _nllb["translator"] = ctranslate2.Translator(str(NLLB_MODEL_PATH), device="cpu", compute_type="int8")
        _nllb["tokenizer"] = AutoTokenizer.from_pretrained("facebook/nllb-200-distilled-600M")


def _madlad_ready():
    return (_madlad_model_dir() / "model.bin").exists()


def _load_madlad():
    if _madlad["translator"] is not None:
        return
    with _state_lock:
        if _madlad["translator"] is not None:
            return
        model_dir = _madlad_model_dir()
        if not (model_dir / "model.bin").exists():
            raise HTTPException(status_code=503, detail="MADLAD model is not downloaded yet")
        import ctranslate2
        from transformers import AutoTokenizer

        _madlad["translator"] = ctranslate2.Translator(str(model_dir), device="cpu", compute_type="int8")
        _madlad["tokenizer"] = AutoTokenizer.from_pretrained(str(model_dir))


def _load_opus(model_id: str):
    if model_id in _opus_cache:
        _opus_cache.move_to_end(model_id)
        return _opus_cache[model_id]
    from transformers import MarianMTModel, MarianTokenizer

    tokenizer = MarianTokenizer.from_pretrained(model_id)
    model = MarianMTModel.from_pretrained(model_id)
    model.eval()
    _opus_cache[model_id] = (tokenizer, model)
    while len(_opus_cache) > _OPUS_CACHE_MAX:
        _opus_cache.popitem(last=False)
    return _opus_cache[model_id]


def _nllb_index():
    global _NLLB_INDEX
    if _NLLB_INDEX is not None:
        return _NLLB_INDEX
    import langcodes
    from transformers.models.nllb.tokenization_nllb import FAIRSEQ_LANGUAGE_CODES

    index = {}
    for code in FAIRSEQ_LANGUAGE_CODES:
        parts = code.split("_")
        base, script = parts[0], parts[1] if len(parts) > 1 else ""
        try:
            lang = langcodes.Language.get("-".join(x for x in (base, script) if x))
            iso3 = lang.to_alpha3() or base
        except Exception:
            iso3 = base
        index.setdefault(iso3, []).append((script, code))
    _NLLB_INDEX = index
    return index


def _madlad_codes_path():
    for candidate in (
        Path(__file__).parent.parent / "madlad_codes.json",
        Path(__file__).parent / "madlad_codes.json",
    ):
        if candidate.exists():
            return candidate
    return None


def _madlad_index():
    """Map registry iso -> MADLAD-400 <2xx> target tag."""
    global _MADLAD_INDEX
    if _MADLAD_INDEX is not None:
        return _MADLAD_INDEX
    data_path = _madlad_codes_path()
    if data_path is None:
        return {}
    folders = json.loads(data_path.read_text(encoding="utf-8"))["folders"]
    import langcodes

    index = {}
    for folder in folders:
        if folder == "zxx_xx_dtynoise":
            continue
        parts = folder.replace("-", "_").split("_")
        try:
            lang = langcodes.Language.get("-".join(parts))
            iso3 = lang.to_alpha3() or parts[0]
        except Exception:
            iso3 = parts[0]
        index.setdefault(iso3, folder)
    _MADLAD_INDEX = index
    return index


def _iso3(iso: str) -> str:
    return iso.split("-")[0]


def _nllb_code_for(entry: dict):
    index = _nllb_index()
    iso = entry["iso"]
    base_iso = _iso3(iso)
    if entry["engine"] == "nllb" and "_" in entry["code"]:
        return entry["code"]
    candidates = index.get(base_iso) or index.get(iso)
    if not candidates:
        return None
    if "-" in iso:
        wanted = iso.rsplit("-", 1)[-1].capitalize()
        for script, code in candidates:
            if script.lower() == wanted.lower():
                return code
    try:
        import langcodes
        likely = str(langcodes.Language.get(base_iso).maximize().script)
        for script, code in candidates:
            if script == likely:
                return code
    except Exception:
        pass
    return candidates[0][1]


def _madlad_tag_for(entry: dict):
    if entry["engine"] == "madlad" and entry["code"] in _madlad_tags():
        return entry["code"]
    return _madlad_index().get(_iso3(entry["iso"]))


def _madlad_tags():
    global _MADLAD_TAGS
    if _MADLAD_TAGS is not None:
        return _MADLAD_TAGS
    data_path = _madlad_codes_path()
    if data_path is None:
        _MADLAD_TAGS = set()
    else:
        _MADLAD_TAGS = set(json.loads(data_path.read_text(encoding="utf-8"))["tags"])
    return _MADLAD_TAGS


def _opus_direction(entry: dict, want: str):
    """want='to_en' (X->en) or 'from_en' (en->X). Returns HF model id or None."""
    code = entry["code"]
    if not code.startswith("Helsinki-NLP/opus-mt-"):
        return None
    rest = code[len("Helsinki-NLP/opus-mt-"):]
    if want == "to_en" and rest.endswith("-en"):
        return code
    if want == "from_en" and rest.startswith("en-"):
        return code
    return None


def _choose_engine(entry: dict):
    """Pick the best available engine for this registry entry."""
    declared = entry["engine"]
    # The installed MADLAD model has produced unrelated text for Hindi input.
    # Prefer the locally installed NLLB model for Hindi in both directions.
    if entry["iso"] == "hin" and NLLB_MODEL_PATH is not None and _nllb_code_for(entry):
        return "nllb"
    if declared == "madlad" and _madlad_ready() and _madlad_tag_for(entry):
        return "madlad"
    if declared == "opus" and (_opus_direction(entry, "to_en") or _opus_direction(entry, "from_en")):
        return "opus"
    if _nllb_code_for(entry):
        return "nllb"
    if declared == "madlad" and _madlad_tag_for(entry):
        return "madlad"
    if declared == "opus":
        return "opus"
    return None


def _translate_nllb(text: str, source_code: str, target_code: str) -> str:
    _load_nllb()
    _touch("nllb")
    tokenizer = _nllb["tokenizer"]
    tokenizer.src_lang = source_code
    source_ids = tokenizer(text, return_tensors="pt")["input_ids"][0].tolist()
    source_tokens = tokenizer.convert_ids_to_tokens(source_ids)
    results = _nllb["translator"].translate_batch(
        [source_tokens],
        target_prefix=[[target_code]],
        beam_size=4,
        max_decoding_length=256,
    )
    hypothesis = results[0].hypotheses[0]
    cleaned = [tok for tok in hypothesis if tok not in ("</s>", target_code, "<s>")]
    return tokenizer.convert_tokens_to_string(cleaned).strip()


def _translate_madlad(text: str, target_tag: str) -> str:
    _load_madlad()
    _touch("madlad")
    tokenizer = _madlad["tokenizer"]
    source_tokens = tokenizer.tokenize(f"<2{target_tag}> {text}")
    results = _madlad["translator"].translate_batch(
        [source_tokens],
        beam_size=4,
        max_decoding_length=256,
    )
    hypothesis = results[0].hypotheses[0]
    return tokenizer.convert_tokens_to_string(
        [t for t in hypothesis if t not in ("</s>", "<s>", "<pad>")]
    ).strip()


def _translate_opus(text: str, entry: dict, want: str) -> str:
    model_id = _opus_direction(entry, want)
    if model_id is None:
        raise HTTPException(status_code=501, detail="This OPUS-MT direction is not available")
    _touch("opus")
    tokenizer, model = _load_opus(model_id)
    import torch

    inputs = tokenizer(text, return_tensors="pt", truncation=True, max_length=512)
    with torch.no_grad():
        output = model.generate(**inputs, max_new_tokens=256)
    return tokenizer.decode(output[0], skip_special_tokens=True).strip()


def _run_engine(engine: str, text: str, source: dict, target: dict) -> str:
    if engine == "nllb":
        return _translate_nllb(text, _nllb_code_for(source), _nllb_code_for(target))
    if engine == "madlad":
        return _translate_madlad(text, _madlad_tag_for(target))
    if engine == "opus":
        # OPUS entries are English-pivot pairs; caller guarantees the other side is English.
        if target["iso"] == "eng":
            return _translate_opus(text, source, "to_en")
        return _translate_opus(text, target, "from_en")
    raise HTTPException(status_code=501, detail="Unsupported engine")


@app.post("/api/translate", response_model=TranslateResponse)
def translate(request: TranslateRequest):
    _evict_idle_models()
    source = BY_ISO.get(request.source)
    target = BY_ISO.get(request.target)
    if source is None or target is None:
        raise HTTPException(status_code=404, detail="Unknown source or target language")
    if request.source == request.target:
        raise HTTPException(status_code=400, detail="Source and target languages are the same")

    source_engine = _choose_engine(source)
    target_engine = _choose_engine(target)

    if source_engine is None or target_engine is None:
        raise HTTPException(
            status_code=501,
            detail="This language is not supported by any installed model yet",
        )

    legs = []
    if source_engine == "nllb" and target_engine == "nllb":
        legs = [("nllb", source, target)]
    else:
        # Pivot through English for non-NLLB engines.
        if ENGLISH is None:
            raise HTTPException(status_code=500, detail="English pivot entry missing")
        text = request.text
        if request.source != "eng":
            if source_engine == "opus" and _opus_direction(source, "to_en") is None:
                raise HTTPException(status_code=501, detail="OPUS model for this direction is not available")
            legs.append((source_engine, source, ENGLISH))
        if request.target != "eng":
            if target_engine == "opus" and _opus_direction(target, "from_en") is None:
                raise HTTPException(status_code=501, detail="OPUS model for this direction is not available")
            legs.append((target_engine, ENGLISH, target))
        if not legs:
            return TranslateResponse(source=request.source, target=request.target, engine="identity", output=request.text)

    try:
        text = request.text
        used_engine = legs[0][0]
        for engine, src, tgt in legs:
            text = _run_engine(engine, text, src, tgt)
        output = text
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001 - surface model/runtime failures to the client
        raise HTTPException(status_code=500, detail=f"Translation failed: {exc}") from exc
    return TranslateResponse(
        source=request.source,
        target=request.target,
        engine=used_engine,
        output=output,
    )
