import shutil
import subprocess

import numpy as np
import pytest
from click.testing import CliRunner

from casoweb_tools import separa_parlato as sp
from casoweb_tools import trascrivi as tr
from casoweb_tools.cli import main

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="serve ffmpeg")


def _parole(testo, inizio=0.0, passo=0.4):
    return [{"s": inizio + k * passo, "e": inizio + k * passo + 0.3, "w": " " + w}
            for k, w in enumerate(testo.split())]


@pytest.fixture
def whisper_finto(monkeypatch):
    """Al posto del modello: registra le chiamate e restituisce sempre le stesse parole."""
    chiamate = []

    def finto(todo, mono, args, stato):
        chiamate.append((todo, args, id(stato)))
        return _parole("ciao Tito.") + _parole("A presto!", 3.0)

    monkeypatch.setattr(sp, "transcribe_intervals", finto)
    monkeypatch.setattr("casoweb_tools.cmds.trascrivi.DIPENDENZE", ("numpy",))
    return chiamate


def _vocale(path, durata=5):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=d={durata}", str(path)], check=True)
    return path


def test_paragrafi_a_capo_dopo_una_pausa():
    parole = _parole("prima frase.") + _parole("seconda frase.", 5.0)
    assert tr.paragrafi(parole) == "prima frase.\n\nseconda frase."
    assert tr.paragrafi(parole, pausa=10) == "prima frase. seconda frase."
    assert tr.paragrafi([]) == ""


def test_destinazioni(tmp_path):
    a, b = tmp_path / "a.ogg", tmp_path / "b.ogg"
    assert tr.destinazioni([b, a, b], None) == {b: tmp_path / "b.txt", a: tmp_path / "a.txt"}
    assert tr.destinazioni([a], tmp_path / "out")[a] == tmp_path / "out" / "a.txt"
    with pytest.raises(SystemExit, match="a.txt"):
        tr.destinazioni([a, tmp_path / "a.mp3"], None)
    with pytest.raises(SystemExit, match="file di testo"):
        tr.destinazioni([tmp_path / "a.txt"], None)


def test_opzioni_whisper():
    o = tr.opzioni_whisper(tr.Opzioni(nomi="Mario Rossi", lingua="auto"))
    assert o.lingua is None and o.prompt == "Messaggio vocale. Nomi: Mario Rossi."
    assert tr.opzioni_whisper(tr.Opzioni(nomi="x", prompt="libero")).prompt == "libero"


@needs_ffmpeg
def test_piu_vocali_un_solo_modello(tmp_path, whisper_finto):
    files = [str(_vocale(tmp_path / f"WhatsApp Ptt {n}.ogg")) for n in (1, 2)]
    res = CliRunner().invoke(main, ["trascrivi", *files, "--srt", "--nomi", "Tito"])
    assert res.exit_code == 0, res.output
    assert (tmp_path / "WhatsApp Ptt 1.txt").read_text(encoding="utf-8") == "ciao Tito.\n\nA presto!\n"
    assert "ciao Tito." in (tmp_path / "WhatsApp Ptt 2.srt").read_text(encoding="utf-8")
    assert "== WhatsApp Ptt 1.ogg" in res.output and "A presto!" in res.output
    assert len(whisper_finto) == 2 and whisper_finto[0][2] == whisper_finto[1][2]  # stesso stato, stesso modello
    assert whisper_finto[0][0][0][1] == pytest.approx(5.0, abs=0.1)


@needs_ffmpeg
def test_non_tocca_le_correzioni(tmp_path, whisper_finto):
    src = _vocale(tmp_path / "v.ogg")
    txt = tmp_path / "v.txt"
    txt.write_text("corretto a mano\n", encoding="utf-8")
    res = CliRunner().invoke(main, ["trascrivi", str(src)])
    assert res.exit_code == 0 and not whisper_finto and "corretto a mano" in res.output
    res = CliRunner().invoke(main, ["trascrivi", str(src), "--srt"])  # manca solo l'srt
    assert "corretto a mano" in res.output and "ciao Tito." not in res.output
    assert txt.read_text(encoding="utf-8") == "corretto a mano\n" and (tmp_path / "v.srt").exists()
    CliRunner().invoke(main, ["trascrivi", str(src), "--sovrascrivi"])
    assert txt.read_text(encoding="utf-8").startswith("ciao Tito.")


@needs_ffmpeg
def test_correzione_salvata_non_in_utf8(tmp_path, whisper_finto):
    src = _vocale(tmp_path / "v.ogg")
    originale = "perché no\n".encode("cp1252")
    (tmp_path / "v.txt").write_bytes(originale)
    res = CliRunner().invoke(main, ["trascrivi", str(src), str(_vocale(tmp_path / "w.ogg"))])
    assert res.exit_code == 0, res.output
    assert "perch" in res.output and (tmp_path / "w.txt").exists()
    assert (tmp_path / "v.txt").read_bytes() == originale


@needs_ffmpeg
def test_un_file_rotto_non_ferma_gli_altri(tmp_path, whisper_finto):
    rotto = tmp_path / "a.ogg"
    rotto.write_bytes(b"non sono un audio")
    res = CliRunner().invoke(main, ["trascrivi", str(rotto), str(_vocale(tmp_path / "b.ogg"))])
    assert res.exit_code == 1 and "a.ogg" in res.output
    assert (tmp_path / "b.txt").exists() and not (tmp_path / "a.txt").exists()


@needs_ffmpeg
def test_audio_troppo_corto_non_arriva_a_whisper(tmp_path, whisper_finto):
    src = _vocale(tmp_path / "v.wav", 0.2)
    res = CliRunner().invoke(main, ["trascrivi", str(src)])
    assert res.exit_code == 0 and not whisper_finto and "nessun parlato" in res.output
    assert (tmp_path / "v.txt").read_text(encoding="utf-8") == ""


@needs_ffmpeg
def test_motore_vero_di_separa_parlato(tmp_path, monkeypatch):
    """Tutto il percorso tranne il modello: tempi e opzioni devono arrivare a Whisper come attesi."""
    from types import SimpleNamespace as NS

    visto = {}

    class Modello:
        def transcribe(self, audio, **kw):
            visto.update(kw, campioni=len(audio), tipo=audio.dtype)
            return iter([NS(end=1.0, words=[NS(start=0.2, end=0.8, word=" ciao")])]), None

    monkeypatch.setattr(sp, "load_model", lambda *a: (Modello(), "cpu"))
    testi = []
    tr.run([_vocale(tmp_path / "v.ogg")], tr.Opzioni(nomi="Abano"), testi.append)
    assert testi == ["== v.ogg\nciao\n"]
    assert visto["language"] == "it" and visto["tipo"] == np.float32
    assert visto["initial_prompt"] == "Messaggio vocale. Nomi: Abano."
    assert visto["campioni"] == pytest.approx(5 * 16000, abs=1600)


def test_dipendenze_mancanti_suggerisce_l_extra(tmp_path, monkeypatch):
    monkeypatch.setattr("casoweb_tools.cmds.trascrivi.DIPENDENZE", ("modulo_che_non_esiste",))
    src = tmp_path / "v.ogg"
    src.write_bytes(b"")
    res = CliRunner().invoke(main, ["trascrivi", str(src)])
    assert res.exit_code == 1 and "extra 'trascrivi'" in res.output


@needs_ffmpeg
def test_errore_di_whisper_su_un_file_non_ferma_gli_altri(tmp_path, monkeypatch, whisper_finto):
    files = [_vocale(tmp_path / f"{n}.ogg") for n in "abc"]
    (tmp_path / "b.txt").write_text("versione precedente\n", encoding="utf-8")
    finto, giri = sp.transcribe_intervals, []

    def a_volte_fallisce(*args):
        giri.append(1)
        if len(giri) < 3:
            raise RuntimeError("guasto di prova")
        return finto(*args)

    monkeypatch.setattr(sp, "transcribe_intervals", a_volte_fallisce)
    res = CliRunner().invoke(main, ["trascrivi", *map(str, files), "--srt", "--sovrascrivi"])
    assert res.exit_code == 1 and "a.ogg: Whisper non è riuscito" in res.output and "guasto di prova" in res.output
    assert not (tmp_path / "a.txt").exists() and not (tmp_path / "a.srt").exists()
    assert (tmp_path / "b.txt").read_text(encoding="utf-8") == "versione precedente\n"
    assert (tmp_path / "c.txt").exists() and (tmp_path / "c.srt").exists()


@needs_ffmpeg
def test_modello_che_non_si_carica_ferma_tutto(tmp_path, monkeypatch):
    monkeypatch.setattr("casoweb_tools.cmds.trascrivi.DIPENDENZE", ("numpy",))
    tentativi = []

    def load_model(*a):
        tentativi.append(a)
        raise RuntimeError("file rovinato")

    monkeypatch.setattr(sp, "load_model", load_model)
    files = [str(_vocale(tmp_path / f"{n}.ogg")) for n in "ab"]
    res = CliRunner().invoke(main, ["trascrivi", *files])
    assert res.exit_code == 1 and isinstance(res.exception, SystemExit)
    assert "non si carica: file rovinato" in res.output
    assert len(tentativi) == 1 and not list(tmp_path.glob("*.txt"))


@needs_ffmpeg
def test_lingua_non_valida(tmp_path, whisper_finto):
    src = _vocale(tmp_path / "v.ogg")
    res = CliRunner().invoke(main, ["trascrivi", str(src), "--lingua", "italiano"])
    assert res.exit_code == 1 and "Lingua non valida: 'italiano'" in res.output and "auto" in res.output
    assert not whisper_finto and not (tmp_path / "v.txt").exists()
