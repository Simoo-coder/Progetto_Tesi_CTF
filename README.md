## Configurazione prima dell'avvio

I repository non includono i file `.env`, poiché contengono valori di configurazione e segreti esclusi dal versionamento tramite `.gitignore`.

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