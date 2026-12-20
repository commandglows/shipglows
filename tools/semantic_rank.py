"""Offline hybrid retrieval. Model installation is explicit and never runs at query time."""
import hashlib
import json
import math
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

MODEL = "minishlab/blink-multilingual-64M-int8"
REV = "6221f95907a4522e78e9e7663ec65bf86edcffa7"
# Public SHA-256 digests of the two artifacts at REV, verified before use.
WEIGHTS_SHA256 = "728507cfe6788644c6186c18d883c3804468cd14fa317d938a596c12b34df88d"
VOCAB_SHA256 = "ef35c27d219591f17dede1e0c14f4c5b9ccf5240faad4b1bb24bcbf51470b97d"
FILES = {
    "model.safetensors": WEIGHTS_SHA256,
    "tokenizer.json": VOCAB_SHA256,
}
CACHE = Path.home() / ".shipglows" / "models" / REV


def install():
    from urllib.request import urlopen
    from tempfile import NamedTemporaryFile
    CACHE.mkdir(parents=True, exist_ok=True)
    for name, digest in FILES.items():
        dest = CACHE / name
        if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() == digest:
            continue
        with urlopen(f"https://huggingface.co/{MODEL}/resolve/{REV}/{name}", timeout=60) as response:
            data = response.read(65_000_000)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Bad checksum for {name}")
        with NamedTemporaryFile(dir=CACHE, delete=False) as tmp:
            tmp.write(data)
        Path(tmp.name).replace(dest)

_STOP = set("le la de en et un au me te se il ce ma ta on je to of is in it or an my as at the for with from and that this about how les une sur dans des est aux pas pour avec que du par sans faire mon mes cette son ses moi plus notre nous toi ton vos vous ces comme".split())


def _words(text):
    return [w for w in re.findall(r"[^\W_]+", unicodedata.normalize("NFC", text[:4000]).lower().replace("sous-titr", "soustitr"))
            if len(w) > 1 and w not in _STOP][:96]


@lru_cache(maxsize=1)
def _load(stamp):
    raw = []
    for name, digest in FILES.items():
        data = (CACHE / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            return None
        raw.append(data)
    # Pinned tensor header: 88 bytes, followed by 250000 rows of 256 signed bytes.
    return memoryview(raw[0])[88:].cast("b"), json.loads(raw[1])["model"]["vocab"]


def _model():
    try:
        return _load(tuple((CACHE / name).stat().st_mtime_ns for name in FILES))
    except OSError:
        return None


# Product vocabulary bridges terms whose generic embeddings are ambiguous.
_GROUPS = [
    {"animation", "animations", "mouvement", "mouvements", "flottement", "motion", "movement"},
    {"authentification", "authentifier", "connexion", "login", "authentication", "signin"},
    {"tutoyer", "tutoiement", "tutoie"},
    {"sauvegarde", "sauvegarder", "backup", "backups"},
    {"soustitres", "soustitrage", "captions", "subtitles"},
]


def _concepts(words):
    return {i for i, group in enumerate(_GROUPS) if group.intersection(words)}


def _pieces(word, vocab):
    parts = []
    while word:
        prefix = "##" if parts else ""
        for end in range(len(word), 0, -1):
            idx = vocab.get(prefix + word[:end])
            if idx is not None:
                parts.append(idx)
                word = word[end:]
                break
        else:
            return []
    return parts


def _vector(words, model):
    table, vocab = model
    vector = [0] * 256
    for word in words:
        if len(word) > 64:
            continue
        for idx in _pieces(word, vocab):
            vector = [a + b for a, b in zip(vector, table[idx*256:(idx+1)*256])]
    norm = math.sqrt(sum(x*x for x in vector)) or 1
    return [x / norm for x in vector]


def rank_texts(query: str, texts: list[str], *, lexical_only=False) -> list[float]:
    """Batch rank in input order. No document, query or embedding is cached."""
    terms = _words(query)
    if not terms or not texts:
        return [0.0] * len(texts)
    model = None if lexical_only else _model()
    q = _vector(terms, model) if model else []
    keys = set(terms)
    concepts = _concepts(terms)
    scores = []
    for text in texts:
        words = _words(text)
        exact = len(keys.intersection(words)) / len(keys)
        similarity = sum(a*b for a, b in zip(q, _vector(words, model))) if model else 0
        related = 0.0
        if not lexical_only and concepts.intersection(_concepts(words)):
            related = 0.4 + 0.25 * max(0, similarity)
        scores.append(round(min(1.0, max(exact, related, similarity + 0.12 * exact)), 5))
    return scores


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", action="store_true")
    if parser.parse_args().install:
        install()
    print("hybrid" if _model() else "lexical")
