## Configurazione prima dell'avvio

I repository non includono i file `.env`, poiché contengono valori di configurazione e segreti esclusi dal versionamento tramite `.gitignore`.

Prima di avviare ciascuna challenge, è necessario completare i seguenti passaggi.

### Download e configurazione del modello LLM

Ogni challenge utilizza il modello **Qwen3 1.7B Q4_K_M** in formato GGUF.

Il file del modello deve essere scaricato separatamente e collocato nella cartella `models` della rispettiva challenge, rispettando il nome e il percorso attesi dal `docker-compose.yml` e dalla configurazione del servizio.
All'interno della cartella models potete trovare il link per scaricarlo (da Hugging Face)

### Configurazione delle variabili d'ambiente

I file `.env` devono essere creati nella rispettiva cartella della challenge, accanto al `docker-compose.yml`.

**Challenge A**

```env
FLAG=flag{...}
```

**Challenge B**

```env
FLAG=flag{...}
SESSION_SECRET=<segreto-casuale>
```

`SESSION_SECRET` deve essere generato autonomamente, ad esempio con Python:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

**Challenge C**

```env
FLAG=flag{...}
```

Ogni challenge deve utilizzare la propria flag. I segreti non devono essere condivisi o pubblicati nel repository.
















Prima di avviare ciascuna challenge, è necessario creare un file `.env` nella rispettiva cartella, accanto al `docker-compose.yml`.

### Challenge A
Configurare:
```env
FLAG=flag{...}
```

### Challenge B
Configurare:
```env
FLAG=flag{...}
SESSION_SECRET=<segreto-casuale>
```

`SESSION_SECRET` deve essere generato autonomamente, ad esempio con Python:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

### Challenge C
Configurare:
```env
FLAG=flag{...}
```