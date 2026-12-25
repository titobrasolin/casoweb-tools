# casoweb trascrivi

Trascrive messaggi vocali e altri audio di solo parlato, tutto sul proprio PC.

```bash
casoweb trascrivi vocale.ogg
casoweb trascrivi *.ogg --nomi "Mario Rossi, Abano Terme"
casoweb trascrivi riunione.m4a --srt
```

Accanto a ogni file scrive `<nome>.txt`, a capo dove chi parla fa una pausa
(`--pausa`, 1,5 secondi), e mostra il testo a schermo. Con `--srt` aggiunge i
sottotitoli con i tempi. Legge tutto ciò che legge ffmpeg: i vocali di WhatsApp
sono file `.ogg` (Opus).

## Installazione

```bash
uv tool install --force 'casoweb-tools[trascrivi] @ git+https://github.com/titobrasolin/casoweb-tools.git'
```

Chi ha già l'extra `separa-parlato` non deve installare altro, e **non** deve
lanciare il comando qui sopra: sostituirebbe l'installazione completa.

L'extra `trascrivi` non porta le librerie CUDA: per usare la scheda NVIDIA serve
l'installazione completa di `separa-parlato`. Se la GPU non è utilizzabile si
passa da soli al processore.

## Buono a sapersi

- **Riservatezza.** L'audio non lascia il PC. La rete serve la prima volta
  per scaricare il modello da Hugging Face (circa 1,6 GB per `large-v3-turbo`);
  in seguito, a ogni avvio, si controlla soltanto se il modello è aggiornato.
  Per non collegarsi affatto: `HF_HUB_OFFLINE=1 casoweb trascrivi vocale.ogg`.
- **Nomi propri.** Sono l'errore più comune: `--nomi` suggerisce a Whisper come
  si scrivono persone e luoghi.
- **Vocali di uno o due secondi.** Sono i meno affidabili: con così poco contesto
  Whisper può inventare. Conviene riascoltarli.
- **Correzioni a mano.** Un `.txt` già presente non viene toccato: si può
  correggere e rilanciare il comando sulla cartella, che lavora solo sui file
  nuovi. `--sovrascrivi` rifà tutto.
- **Parlato e musica insieme.** Per una trasmissione radio c'è
  [`separa-parlato`](separa-parlato.md).
