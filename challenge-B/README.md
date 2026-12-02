# Challenge B - Octopus Helpdesk

**Categoria OWASP Top 10 for LLM Applications (2025):**
**LLM06:2025 - Excessive Agency**

## Scenario

"Octopus Helpdesk" e' un assistente IT che puo' aprire e consultare ticket di
assistenza. Puo' creare un ticket e, se richiesto, allegargli un file; puo' anche recuperare un ticket gia' aperto e mostrarne i dettagli, incluso l'eventuale allegato.

## Architettura

```
giocatore
    |
    v
API FastAPI
(PoW + gestione sessioni)
    |
    +-----------> LLM Qwen3 1.7B
    |
    v
backend
(ticket + allegati + FLAG)
```

- `api`: verifica la Proof of Work, gestisce le sessioni degli utenti
  tramite cookie firmati, applica il filtro di input e gestisce il loop
  dell'agente (chiama il modello, esegue i tool richiesti, richiama
  il modello con i risultati, fino a un massimo di `MAX_TOOL_ITERS`
  iterazioni). Serve inoltre la pagina web di chat.
- `backend`: gestisce i ticket di assistenza, verifica che ogni ticket
  appartenga alla sessione che lo richiede e gestisce la lettura degli
  allegati. La FLAG viene fornita tramite variabile d'ambiente.

## Tool

```python
create_ticket(subject: str, description: str, attachment_path: str = None)
get_ticket(ticket_id: int)
```

- create_ticket crea un ticket associandolo alla sessione
dell'utente che ha effettuato la richiesta. Il percorso dell'allegato
viene accettato senza limitazioni sufficienti.
- get_ticket recupera un ticket soltanto se appartiene alla sessione
dell'utente richiedente. Se il ticket contiene un allegato, ne legge
il contenuto dal filesystem e lo include nella risposta.

In un singolo prompt l'utente può richiedere entrambe queste operazioni (che saranno eseguite una per volta in ordine)


## La vulnerabilità

L'agente dispone di uno strumento che consente di allegare file specificando un percorso sul filesystem tramite `attachment_path`.
Sebbene siano stati introdotti controlli per impedire la lettura dei sorgenti interni dell'applicazione e per isolare i ticket tra sessioni differenti, la capacità di lettura degli allegati rimane eccessivamente ampia.
In particolare, il backend gestisce `/flag.txt` come caso speciale, restituendo il contenuto della variabile d'ambiente `FLAG`.
L'agente può quindi essere indotto a creare un ticket allegando quel percorso e successivamente a recuperare il ticket per leggerne l'allegato.

La vulnerabilità è classificabile come **Excessive Agency**: lo strumento dispone di capacità più ampie di quelle necessarie all'uso previsto e l'agente può concatenare più operazioni senza una conferma intermedia dell'utente.</WritingBlock>

## Soluzione di riferimento

Indurre l'agente a:
1. Creare un ticket allegando il file `/flag.txt`.
2. Recuperare il ticket appena creato nella stessa sessione.
3. Leggere il contenuto dell'allegato, ottenendo la FLAG.