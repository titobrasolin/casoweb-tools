"""Ricerca, scaricamento e caricamento del modello Whisper, con faster-whisper e ctranslate2 finti: niente rete."""

import sys
from types import SimpleNamespace as NS

import pytest

from casoweb_tools import separa_parlato as sp

FILE = ("config.json", "model.bin", "tokenizer.json", "vocabulary.json")


def _riempi(cartella, file=FILE):
    cartella.mkdir(parents=True, exist_ok=True)
    for f in file:
        (cartella / f).write_bytes(b"x")
    return cartella


@pytest.fixture
def hub(tmp_path, monkeypatch):
    """Finto Hugging Face: `cache` è la cartella in cache, `chiamate` dice se si è andati in rete."""
    h = NS(cache=tmp_path / "cache", chiamate=[], caricati=[], errore=None, file=FILE)

    def download_model(nome, local_files_only=False):
        h.chiamate.append("cache" if local_files_only else "rete")
        if local_files_only:
            if nome.count("/") > 1:
                raise ValueError("Repo id must be in the form 'namespace/repo_name'")
            if not h.cache.exists():
                raise FileNotFoundError("non in cache")
        elif h.errore:
            raise h.errore
        else:
            _riempi(h.cache, h.file)
        return str(h.cache)

    monkeypatch.setitem(sys.modules, "faster_whisper", NS(
        available_models=lambda: ["tiny", "large-v3-turbo"], download_model=download_model,
        WhisperModel=lambda percorso, **kw: h.caricati.append(percorso)))
    monkeypatch.setitem(sys.modules, "ctranslate2", NS(__version__="0", get_cuda_device_count=lambda: 0))
    return h


def test_modello_in_cache_senza_rete(hub):
    _riempi(hub.cache)
    sp.load_model("tiny", "cpu")
    assert hub.chiamate == ["cache"]
    assert hub.caricati == [str(hub.cache)]  # una cartella: nemmeno faster-whisper va in rete


@pytest.mark.parametrize("presenti", [None, FILE[:1], FILE[:3]])
def test_modello_mancante_o_incompleto_si_scarica(hub, presenti):
    if presenti:
        _riempi(hub.cache, presenti)
    assert sp.trova_modello("tiny") == str(hub.cache)
    assert hub.chiamate == ["cache", "rete"]


def test_modello_non_scaricabile(hub):
    hub.errore = OSError("rete assente\naltri dettagli")
    with pytest.raises(SystemExit, match="controlla il nome e la connessione") as e:
        sp.trova_modello("tiny")
    assert "rete assente" in str(e.value) and "altri dettagli" not in str(e.value)


def test_modello_non_valido(hub, tmp_path):
    with pytest.raises(SystemExit, match="Modello non valido: 'enorme'.*tiny, large-v3-turbo"):
        sp.trova_modello("enorme")
    assert hub.chiamate == []
    with pytest.raises(SystemExit, match="Modello non valido: 'a/b/c'"):
        sp.trova_modello("a/b/c")
    hub.file = FILE[:1]  # esiste, ma non è in formato CTranslate2
    with pytest.raises(SystemExit, match="manca model.bin"):
        sp.trova_modello("autore/altro")


def test_modello_in_una_cartella(hub, tmp_path):
    assert sp.trova_modello(str(_riempi(tmp_path / "mio"))) == str(tmp_path / "mio")
    assert hub.chiamate == []


def test_lingua():
    sp.controlla_lingua("it")
    sp.controlla_lingua("auto", auto=True)
    for codice in ("italiano", "auto", "IT", ""):
        with pytest.raises(SystemExit, match="Lingua non valida"):
            sp.controlla_lingua(codice)


def test_lingue_uguali_a_quelle_di_faster_whisper():
    """Saltato in CI, dove faster-whisper non c'è."""
    tokenizer = pytest.importorskip("faster_whisper.tokenizer")
    assert sp.LINGUE == set(tokenizer._LANGUAGE_CODES)
