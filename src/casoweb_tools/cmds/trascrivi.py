"""casoweb trascrivi: dai messaggi vocali al testo, senza mandarli a nessuno."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import click

from casoweb_tools import ambiente
from casoweb_tools.cmds.separa_parlato import requisiti_cpu

DIPENDENZE = ("numpy", "faster_whisper")
EXTRA = ambiente.Extra("trascrivi")


@click.command(
    "trascrivi",
    epilog="""\b
Esempi:
  casoweb trascrivi vocale.ogg
  casoweb trascrivi *.ogg --nomi "Mario Rossi, Abano Terme"
  casoweb trascrivi riunione.m4a --srt

\b
Per registrazioni in cui il parlato si alterna alla musica:
  casoweb separa-parlato""",
)
@click.argument("ingressi", nargs=-1, required=True,
                type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--outdir", type=click.Path(file_okay=False, path_type=Path),
              help="Cartella di uscita [default: accanto a ogni file].")
@click.option("--modello", default="large-v3-turbo", show_default=True,
              help="Modello Whisper (small, medium, large-v3-turbo...).")
@click.option("--device", type=click.Choice(["auto", "cuda", "cpu"]), default="auto", show_default=True,
              help="Dove eseguire Whisper: auto usa la GPU NVIDIA se disponibile.")
@click.option("--compute-type", default="auto", show_default=True,
              help="Precisione CTranslate2; auto = la migliore supportata dalla GPU, int8 su CPU.")
@click.option("--lingua", default="it", show_default=True, help="Codice della lingua, o auto per riconoscerla.")
@click.option("--nomi", help='Nomi propri da suggerire a Whisper, es. "Mario Rossi, Abano Terme".')
@click.option("--prompt", help="Testo iniziale libero per Whisper (sostituisce --nomi).")
@click.option("--srt", is_flag=True, help="Scrive anche i sottotitoli .srt, con i tempi.")
@click.option("--pausa", type=float, default=1.5, show_default=True,
              help="Secondi di pausa dopo cui andare a capo nel testo.")
@click.option("--sovrascrivi", is_flag=True,
              help="Rifà anche le trascrizioni già presenti (le correzioni a mano si perdono).")
def trascrivi(ingressi: tuple[Path, ...], **opzioni) -> None:
    """Trascrive messaggi vocali e altri audio di solo parlato.

    \b
    Accanto a ogni file scrive <nome>.txt e mostra il testo a schermo.
    L'elaborazione avviene tutta su questo PC: la rete serve solo a scaricare
    il modello la prima volta e a controllare se è aggiornato le successive.

    Richiede ffmpeg di sistema e l'extra "trascrivi" (o "separa-parlato", che lo comprende).
    """
    if (msg := ambiente.manca_cpu(requisiti_cpu(segmenta=False), ambiente.istruzioni_cpu())) is not None:
        raise click.ClickException(msg)
    mancanti = [m for m in DIPENDENZE if importlib.util.find_spec(m) is None]
    if mancanti:
        raise click.ClickException(ambiente.manca_extra(EXTRA, mancanti))
    from casoweb_tools import trascrivi as core

    if core.run(list(ingressi), core.Opzioni(**opzioni), click.echo):
        sys.exit(1)
