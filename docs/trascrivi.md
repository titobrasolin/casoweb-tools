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

- **Riservatezza.** L'audio non lascia il PC. La rete serve solo a scaricare
  il modello da Hugging Face (circa 1,6 GB per `large-v3-turbo`) se manca o è
  incompleto; poi si lavora anche senza connessione.
- **Aggiornare il modello.** Il comando usa sempre quello già scaricato e non
  cerca versioni nuove (escono di rado). Per aggiornarlo:
  `uvx --from huggingface_hub hf download mobiuslabsgmbh/faster-whisper-large-v3-turbo`.
- **Errori.** Se un file non si legge o Whisper non riesce a trascriverlo, il
  comando lo segnala, prosegue con gli altri e alla fine esce con codice 1; per
  quel file non scrive nulla, quindi basta rilanciare. Se invece non si carica il
  modello, si ferma subito.
- **Nomi propri.** Sono l'errore più comune: `--nomi` suggerisce a Whisper come
  si scrivono persone e luoghi.
- **Vocali di uno o due secondi.** Sono i meno affidabili: con così poco contesto
  Whisper può inventare. Conviene riascoltarli.
- **Correzioni a mano.** Un `.txt` già presente non viene toccato: si può
  correggere e rilanciare il comando sulla cartella, che lavora solo sui file
  nuovi. `--sovrascrivi` rifà tutto.
- **Parlato e musica insieme.** Per una trasmissione radio c'è
  [`separa-parlato`](separa-parlato.md).
