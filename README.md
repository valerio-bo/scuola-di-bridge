# Scuola di Bridge

Per imparare e giocare a bridge dal browser, in italiano. Funziona su iPhone, iPad, Android e computer, senza installare nulla.

**Gioca:** https://TUO-NOME.github.io/scuola-di-bridge/

- **100 livelli** in dieci gruppi: 350 mani in cui si decide solo nei momenti chiave, con stelle, prove finali e ripasso degli errori
- **Lezioni:** dieci, dalle regole al punteggio
- **Esempi guidati:** nove mani commentate passo per passo
- **Quiz:** otto categorie più un quiz misto, con la spiegazione di ogni risposta
- **Partite** contro il computer, con consigli e significato di ogni dichiarazione

Il sistema di licita è naturale con quinta nobile: 1SA 15-17, 2♣ forte, sottoaperture a 2♦/2♥/2♠, Stayman e transfer.

## Metterla sulla schermata Home

- **iPhone e iPad:** apri il link in Safari, tocca Condividi, poi "Aggiungi alla schermata Home".
- **Android:** apri il link in Chrome, poi menu e "Aggiungi a schermata Home".

Dopo la prima visita funziona anche senza rete. I progressi restano solo sul dispositivo: il sito non raccoglie dati e non richiede un account.

## Pubblicarla con GitHub Pages

1. Crea un repository pubblico chiamato `scuola-di-bridge`.
2. Carica tutti i file di questa cartella: `index.html` deve stare al primo livello.
3. Vai in Settings, Pages. In "Build and deployment" scegli "Deploy from a branch", poi `main` e `/ (root)`, e salva.
4. Dopo qualche minuto il sito è all'indirizzo qui sopra, con il tuo nome utente al posto di `TUO-NOME`.

## Come sono verificati i livelli

- **Licita:** la risposta esatta è quella del sistema descritto nelle lezioni. Le alternative proposte sono dichiarazioni che la mano non rispetta.
- **Gioco:** ogni carta è stata provata su 40 distribuzioni delle carte coperte, compatibili con la licita, con un risolutore a carte viste ([DDS](https://github.com/dds-bridge/dds)). Sono rimaste solo le mani con una differenza netta. Le percentuali mostrate vengono da lì: sono stime, perché suppongono che da quel momento tutti giochino in modo perfetto.

## File

| File | Contenuto |
| --- | --- |
| `motore.js` | regole, licita, punteggio e gioco del computer |
| `contenuti.js` | lezioni, esempi, glossario e domande fisse |
| `livelli.js` | i 100 livelli (file generato) |
| `quiz.js` | generatore delle domande |
| `app.js`, `stile.css` | interfaccia |
| `worker.js` | calcolo delle carte in secondo piano |
| `sw.js`, `manifest.webmanifest` | uso senza rete e installazione |
| `versione-python/` | versione per computer (Python 3.8+ con tkinter) |

Sono file statici, senza dipendenze né compilazione. Per provarla in locale: `python3 -m http.server`, poi apri http://localhost:8000. Dopo una modifica pubblicata, chi ha già l'app vede la nuova versione alla seconda apertura.
