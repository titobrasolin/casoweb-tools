"""
Dai messaggi vocali al testo.

Dato uno o più file audio di solo parlato (vocali di WhatsApp o Telegram, appunti
al registratore...) scrive accanto a ciascuno un .txt e, a richiesta, un .srt.
Usa lo stesso Whisper di `casoweb separa-parlato` (GPU se disponibile, altrimenti
processore), caricato una volta sola per tutti i file. Non segmenta parlato e
musica, quindi non richiede TensorFlow.

L'audio resta sul PC: la rete serve solo a scaricare il modello, se non è già in cache.

Interfaccia a riga di comando: `casoweb trascrivi` (vedi casoweb_tools.cmds.trascrivi).
"""

from __future__ import annotations

import logging
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from casoweb_tools import separa_parlato as sp
from casoweb_tools.ambiente import manca_programma

logger = logging.getLogger(__name__)

MIN_DURATA = 0.5  # secondi: sotto, Whisper inventa parole che nessuno ha detto


@dataclass
class Opzioni:
    outdir: Path | None = None
    modello: str = "large-v3-turbo"
    device: str = "auto"
    compute_type: str = "auto"
    lingua: str = "it"  # "auto" = la riconosce Whisper
    nomi: str | None = None
    prompt: str | None = None
    srt: bool = False
    pausa: float = 1.5
    sovrascrivi: bool = False


def destinazioni(ingressi: list[Path], outdir: Path | None) -> dict[Path, Path]:
    """File audio -> .txt da scrivere, senza doppioni e nell'ordine ricevuto."""
    dest: dict[Path, Path] = {}
    for p in dict.fromkeys(ingressi):
        dest[p] = (outdir or p.parent) / f"{p.stem}.txt"
        if dest[p] == p:
            raise SystemExit(f"{p.name} è un file di testo, non un audio.")
    if len(set(dest.values())) < len(dest):
        visti, doppi = set(), set()
        for t in dest.values():
            (doppi if t in visti else visti).add(t)
        raise SystemExit("Più file audio darebbero la stessa trascrizione: "
                         f"{', '.join(sorted(t.name for t in doppi))}. Trascrivili in cartelle diverse (--outdir).")
    return dest


def paragrafi(parole: list[dict], pausa: float = 1.5) -> str:
    """Testo continuo, a capo dove chi parla si ferma per almeno `pausa` secondi."""
    blocchi: list[str] = []
    prec = None
    for w in parole:
        if prec is None or w["s"] - prec >= pausa:
            blocchi.append("")
        blocchi[-1] += w["w"]
        prec = w["e"]
    testi = (re.sub(r"\s+", " ", b).strip() for b in blocchi)
    return "\n\n".join(t for t in testi if t)


def leggi_testo(txt: Path) -> str:
    """Una trascrizione già presente, solo da mostrare: un editor può averla salvata non in UTF-8."""
    return txt.read_text(encoding="utf-8-sig", errors="replace").strip()


def opzioni_whisper(o: Opzioni) -> sp.Opzioni:
    prompt = o.prompt or (f"Messaggio vocale. Nomi: {o.nomi}." if o.nomi else None)
    return sp.Opzioni(modello=o.modello, device=o.device, compute_type=o.compute_type,
                      lingua=None if o.lingua == "auto" else o.lingua, prompt=prompt)


def run(ingressi: list[Path], o: Opzioni, mostra: Callable[[str], None] = print) -> int:
    """Trascrive i file e passa ogni testo a `mostra`; restituisce quanti non sono riusciti."""
    if shutil.which("ffmpeg") is None:
        raise SystemExit(manca_programma("ffmpeg"))
    sp.controlla_lingua(o.lingua, auto=True)
    dest = destinazioni(ingressi, o.outdir)
    if o.outdir:
        o.outdir.mkdir(parents=True, exist_ok=True)
    whisper = opzioni_whisper(o)
    stato = {"model": None, "device": None}  # il modello si carica al primo file che serve
    falliti = 0

    for n, (audio, txt) in enumerate(dest.items(), 1):
        srt = txt.with_suffix(".srt")
        mancano = [f for f in ([txt, srt] if o.srt else [txt]) if o.sovrascrivi or not f.exists()]
        intestazione = f"== {audio.name}"
        if not mancano:
            logger.info(f"[{n}/{len(dest)}] {audio.name}: già trascritto (--sovrascrivi per rifarlo)")
            mostra(f"{intestazione}\n{leggi_testo(txt)}\n")
            continue
        try:
            mono = sp.load_mono16k(audio)
        except SystemExit as exc:  # un file illeggibile non deve fermare gli altri
            logger.error(str(exc))
            falliti += 1
            continue
        durata = len(mono) / 16000
        logger.info(f"[{n}/{len(dest)}] {audio.name} ({durata:.0f} s)")
        parole = []
        if durata >= MIN_DURATA:
            try:
                parole = sp.transcribe_intervals([(0.0, durata)], mono, whisper, stato)
            except Exception as exc:  # se è il modello a non caricarsi arriva SystemExit, e ci si ferma
                logger.debug("Trascrizione fallita", exc_info=True)
                logger.error(f"{audio.name}: Whisper non è riuscito a trascriverlo ({exc or type(exc).__name__}).")
                falliti += 1
                continue
        testo = paragrafi(parole, o.pausa)
        if not testo:
            logger.warning(f"{audio.name}: nessun parlato riconosciuto.")
        # un .txt già presente può essere stato corretto a mano: si scrive solo ciò che manca
        if txt in mancano:
            txt.write_text(testo + "\n" if testo else "", encoding="utf-8")
        else:
            testo = leggi_testo(txt)
        if srt in mancano:
            sp.write_srt(srt, sp.build_cues(parole, [(0.0, durata)]) if parole else [], None)
        mostra(f"{intestazione}\n{testo or '(nessun parlato)'}\n")
    return falliti
