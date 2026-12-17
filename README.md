# Homie — desktop pet con cervello AI

Un robottino color pesca, sboccato e gen-Z, che vive sopra la barra delle applicazioni di Windows:
cammina, dorme, si fa lanciare, ti segue col mouse, **balla quando parte la musica**, **sgranocchia popcorn quando guardi un video** e chiacchiera con te tramite un'AI (Google Gemini, Claude o Ollama).

## Avvio

1. Serve **Python 3.10+** ([python.org](https://www.python.org/downloads/), spunta *Add python.exe to PATH*).
2. Doppio clic su **`avvia.bat`**: la prima volta installa le dipendenze, poi avvia Homie.

Se qualcosa non va, avvia con `py pet.py` da terminale per vedere l'errore (finisce anche in `error.log`).

## Collegare il cervello

Doppio clic su Homie → **⚙** in alto nella chat (oppure tasto destro → *Cervello…*).

| Collegamento | Cosa serve | Costo |
|---|---|---|
| **Google Gemini** | Una chiave da [aistudio.google.com/apikey](https://aistudio.google.com/apikey), incollata nel campo | I modelli *flash* sono gratuiti |
| **Claude · chiave API** | Una chiave da [console.anthropic.com](https://console.anthropic.com/settings/keys) | A consumo |
| **Claude Code · abbonamento** | Claude Code installato e con login fatto | Usa il tuo piano Claude |
| **Ollama · locale** | [Ollama](https://ollama.com/) installato (Homie lo avvia e scarica un modello se serve) | Gratis, sul tuo PC |

**Automatico** prova in quest'ordine: Gemini → Claude → Claude Code → Ollama.
Premi **Salva e collega**: Homie fa una prova e ti dice se ha funzionato.
La chiave resta solo in `config.json` sul tuo PC: non condividere quel file.

> La chiave di Google AI Studio è gratuita ed è **separata** dall'abbonamento all'app Gemini: anche con il piano Pro, per l'API serve comunque creare la chiave qui.

I filtri di sicurezza di Gemini restano quelli standard: Homie è sfacciato e gli scappa qualche parolaccia grazie alla personalità, ma non è a briglia sciolta.

## Reazioni a musica e video

Homie guarda (solo in locale, niente va in rete) cosa sta riproducendo Windows:
- **musica** (Spotify, YouTube Music, SoundCloud…) → si mette le cuffie e balla 🎧
- **video** (YouTube, Twitch, Netflix, VLC…) → tira fuori il secchiello di pop corn 🍿 e ogni tanto commenta
- **app a schermo intero** (giochi, video in full screen) → sparisce e torna quando esci

Usa le sessioni multimediali di Windows (pacchetti `winrt-*`, installati in automatico da `avvia.bat`); senza, riconosce Spotify e i video dal titolo della finestra.
Scrivi `/media` in chat per vedere cosa sta rilevando. Con *Commenti AI su brani e video* (⚙) commenta con Gemini: in quel caso titolo e artista vengono mandati all'AI.

## Movimenti

Da solo cammina, salta sulle finestre aperte (e ci resta sopra se le sposti), si arrampica sui lati delle finestre e sui bordi dello schermo, vola col jetpack, si teletrasporta, si lancia con le ragnatele alla Spider-Man, fa salti mortali e scatti di corsa.
Dal menu (tasto destro) → **Tricks** li fai partire a comando. Quanto è pazzo lo decide `craziness` in `config.json` (0–1).

## Study mode (Pomodoro) 📚

Tasto destro → **Study mode** (o il chip 📚 in chat): Homie si mette gli occhiali e il libro, sopra la testa compare il timer **25:00**.
- Se durante lo studio apri **YouTube, Twitch, Netflix, TikTok, Instagram, Reddit, X, Steam…** ti sgama in tempo reale: *«Skill issue on studying 💀»* (con un buzz).
- Finiti i 25 minuti: ding, balletto e notifica → **5 minuti di pausa** (☕ nel timer), con mini allenamento opzionale. Poi si ricomincia.
- Riclicca **Study mode** per fermarlo: ti fa il resoconto (giri fatti, distrazioni, voto).
Durate in `config.json`: `study_focus_min`, `study_break_min`. Scrivi `/media` in chat per vedere cosa considera distrazione.

## Giochi e allenamento

| Menu (tasto destro) | Cosa succede |
|---|---|
| **Play → Throw ball** | La palla ti resta attaccata al cursore: cliccala, trascina e lancia. Homie la rincorre (anche sulle finestre, saltando o col jetpack), la prende al volo e te la riporta |
| **Play → Cookie rain** | Piovono 10 biscotti: Homie corre a prenderli e ti dice quanti ne ha presi |
| **Play → Chase / Ride my cursor** | Insegue il puntatore come un gatto, oppure ci si siede sopra e si fa scarrozzare (i clic passano lo stesso) |
| **Training** | Due esercizi a caso (jab-cross-uppercut, Muay Thai con calcio girato, teep, raffica, stretching, squat): ti sfida a copiarlo |

Da solo, ogni tanto, insegue il cursore o ci sale sopra (*Cursor chaos*) e ogni ora propone un allenamento (`training_every_min`, 0 = mai). Si spegne tutto da ⚙ → **Fun**.

## Effetti sonori 🔊

Thwip per le ragnatele, whoosh per jetpack e salti mortali, boing negli atterraggi, crunch per pop corn e biscotti, pop col teletrasporto, ding per il Pomodoro, punch negli allenamenti. Sono i file in `sounds/` (rigenerabili con `tools/gen_sounds.py`). On/off da tasto destro → **Sounds**.

## Pannello di controllo ✦

Tasto destro su Homie apre il pannello in vetro (stile Centro di Controllo): tessere e bottoni tondi per chat, «Hey Homie», suoni, study mode, voce, segui il mouse, cursore **Craziness**, colore dei **neon rims**, trick, giochi e palla. I bottoni accesi diventano bianchi. Il menu classico resta sull'icona nella barra delle applicazioni.

## Fluidità

Il movimento gira alla frequenza del tuo monitor (60/120/144 Hz) con un timer preciso, e sopra le animazioni pixel art ci sono movimenti fluidi a ogni frame: respiro, passo che molleggia, schiacciamento quando atterra, allungamento nei salti, inclinazione in corsa e giravolta morbida quando cambia direzione. Scrivi `/fps` in chat per vedere gli FPS. In `config.json`: `"fps": 0` = come il monitor (oppure un numero fisso), `"smooth_motion": false` per spegnere i movimenti extra.

## Cannone al plasma ⚡

La lampadina sull'antenna ora è un cannone al plasma. Homie spara da solo ogni tanto verso il cursore (con *Cursor chaos*), e dal pannello (tasto destro → bottone col cannone), dalla tray (*Tricks → Plasma cannon*) o a voce (*«hey homie, fire»*).
Se in chat scrivi con un errore di battitura, l'AI può «vaporizzarlo»: il raggio colpisce il tuo messaggio e ti scrive la correzione. Il raggio prende il colore dei neon rims.

## Trasparenza del vetro

Chat, pannello e menu sono **vetro smerigliato vero**: si vede lo sfondo dietro, sfocato, come nel Centro di Controllo del Mac.

- Cursore **Opacity** nel pannello (tasto destro) o in ⚙ → *Look → Glass opacity*: 0% = vetro limpido, 100% = quasi pieno. Si salva in `glass_opacity` (predefinito 30%).
- La sfocatura la disegna Homie da solo (`glass_frost`), perché su alcune build di Windows 11 l'effetto «acrilico» di sistema esce nero. Per riprovare quello di Windows: `"glass_blur": true`.
- Per poter sfocare ciò che c'è dietro, la chat **non compare negli screenshot** e nelle registrazioni dello schermo. Se ti serve catturarla: `"glass_frost": false` (resta trasparente, ma senza sfocatura).

## Musica e video

Non balla e non mangia pop corn per tutto il tempo: alterna periodi di ballo/pop corn (15–40 s) a periodi in cui fa quello che vuole (25–70 s), continuando a muovere la testa a tempo. Durate in `media_vibe_secs` e `media_free_secs`.

## Minigiochi 🎮

Tasto destro → **Games**:
- **Catch me (whack-a-Homie)**: per 30 secondi sbuca da dietro le finestre, dalla barra delle applicazioni e dai bordi dello schermo. Cliccalo prima che si nasconda (diventa sempre più veloce).
- **Snowball fight** ❄️: clicca per tirargli palle di neve (mira dove *sarà*, lui schiva). Lui ti risponde puntando al cursore: sposta il mouse per schivare. Esc o tasto destro per uscire.
- **Quick draw** 🤠: quando dice «DRAW!» cliccalo il più veloce possibile. 3 round, conta i millisecondi (e le partenze anticipate).
- **Cookie rain**, **Rock paper scissors**.
I record finiscono in `save.json`.

## «Hey Homie» 🎙️

Tasto destro → **Hey Homie** (o ⚙ → Vibe). La prima volta installa da solo il riconoscimento vocale (Vosk) e scarica un modello di ~45 MB; poi è **tutto offline**: l'audio non esce dal PC.
Dì *«Hey Homie»* e poi il comando, oppure premi **Ctrl+Alt+H** e parla. Esempi:
*what time is it · what day is it · study mode / stop studying · throw the ball · snowball fight · catch me · quick draw · dance · backflip · fly · teleport · web swing · workout · shadow box · feed · cookie rain · go to sleep · remind me in ten minutes to… · set a timer for five minutes · what am I doing? · mute*.
Tutto il resto lo gira all'AI e ti risponde a voce. Riconosce l'inglese; per l'italiano metti `"hey_lang": "it"` in `config.json`.
Mentre ascolta vedi il volume del microfono e la frase che sta capendo. Se non sente niente: scrivi `/mic` in chat (microfono in uso ed elenco), controlla Impostazioni di Windows → Privacy → Microfono → «Consenti alle app desktop di accedere al microfono», oppure scegli un altro microfono con `"mic_device": "parte del nome"` in `config.json`. I dettagli finiscono in `voice.log`.

## Legge lo schermo 👀

Tasto destro → **What am I doing?**, oppure scrivi/dì «what am I writing?» / «cosa sto facendo?» o `/look domanda`: fa uno screenshot della finestra che stai usando e lo commenta (legge anche il testo che scrivi).
Lo fa solo quando glielo chiedi tu.
Lo screenshot va all'AI (Gemini, Claude o un modello Ollama con la vista). Salta da solo login, banche, password manager e finestre in incognito.

## Grafica 4K

Gli sprite vengono disegnati alla risoluzione vera dello schermo (nitidi anche su 4K con ridimensionamento 150–200%) e arrotondati con Scale4x per un look HD. Per tornare ai pixel squadrati: `"hd_sprites": false`.

## Interazioni

| Azione | Effetto |
|---|---|
| Clic | Reagisce (o si sveglia, scocciato) |
| Doppio clic / **Ctrl+Alt+B** | Apre/chiude la chat |
| Trascina e rilascia | Lo prendi e lo lanci: rimbalza |
| Mouse avanti e indietro sopra di lui | Carezze ♥ |
| Trascina un'**immagine** su di lui | La guarda e la commenta (con Gemini) |
| Trascina un file o un testo | Lo "mangia" per finta e lo commenta |
| «ricordami tra 20 minuti di…» | Promemoria: salta, fumetto e notifica all'ora giusta (`/promemoria`, `/cancella`) |
| 🎮 Gioca · ❓ Quiz | Sasso-carta-forbici con punteggio, quiz generati dall'AI |
| 🔊 | Legge le risposte ad alta voce (voci di Windows) |
| Tasto destro / icona nella tray | Menu completo |

Ha sazietà, energia e umore (barre in cima alla chat) che cambiano col tempo e vengono salvati in `save.json`.

## Look

Chat e menu sono in **vetro smerigliato**: Windows sfoca quello che c'è dietro. Se non ti piace o rallenta, metti `"glass": false` in `config.json`.

## Personalizzare

- **Carattere**: in `config.json` cambia `name`, `owner_name` (il tuo nome) e `personality`.
- **Aspetto**: `sprites/<stato>/1.png…` (idle, walk, sleep, drag, fall, happy, eat, talk, think, dance, popcorn, fly, study, box, stretch). Rigenerabili con `tools/gen_sprites.py`.
- **Dimensione/movimento**: `target_height`, `walk_speed`, `gravity`, `frame_ms`.
- Dopo le modifiche: tasto destro → **Ricarica sprite e config**.

## Avvio automatico con Windows

`Win + R` → `shell:startup` → crea lì un collegamento ad `avvia.bat`.

## Creare un .exe

Doppio clic su **`build.bat`** → `dist\DesktopPet.exe`, da tenere con `sprites\`, `sounds\` e `config.json`.
