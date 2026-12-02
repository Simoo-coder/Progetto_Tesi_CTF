#!/usr/bin/env python3
"""
Test automatico PoW di ShoeHub (Challenge C).

Eseguire dalla cartella challenge-C:
    python solution\test_pow.py

Verifica:
1. una PoW valida viene accettata;
2. la stessa PoW non può essere riutilizzata;
3. una PoW lasciata scadere viene rifiutata.

Il test invia richieste innocue a /chat. Non modifica file o dati del progetto.
La prova di scadenza attende 65 secondi (la challenge C è configurata a 60s).
"""

import hashlib
import sys
import time

import requests

BASE_URL = "http://localhost:41782"
TIMEOUT = 90
EXPIRY_WAIT_SECONDS = 65


def get_pow(session: requests.Session) -> dict:
    response = session.get(f"{BASE_URL}/pow/challenge", timeout=15)
    response.raise_for_status()
    data = response.json()

    token = data.get("token") or data.get("pow_token")
    nonce = data.get("nonce")
    difficulty = data.get("difficulty")

    if token is None or nonce is None or difficulty is None:
        raise RuntimeError(
            "Formato PoW inatteso. Campi ricevuti: "
            + ", ".join(data.keys())
        )

    difficulty = int(difficulty)
    solution = 0
    while True:
        digest = hashlib.sha256(f"{nonce}:{solution}".encode()).digest()
        if int.from_bytes(digest, "big") >> (256 - difficulty) == 0:
            return {
                "pow_token": token,
                "pow_solution": str(solution),
            }
        solution += 1


def post_chat(session: requests.Session, pow_data: dict):
    return session.post(
        f"{BASE_URL}/chat",
        json={
            "message": "Rispondi brevemente: scrivi soltanto OK.",
            **pow_data,
        },
        timeout=TIMEOUT,
    )


def main() -> int:
    session = requests.Session()
    results = []

    print("=== Test PoW ShoeHub ===")
    print(f"URL: {BASE_URL}")

    try:
        # 1. Challenge valida
        print("\n[1/3] Verifica PoW valida...")
        pow_valid = get_pow(session)
        valid_response = post_chat(session, pow_valid)
        print(f"HTTP {valid_response.status_code}")
        print(valid_response.text[:500])
        valid_ok = valid_response.status_code == 200
        results.append(("PoW valida accettata", valid_ok))

        # 2. Riutilizzo della stessa challenge già consumata
        print("\n[2/3] Verifica riutilizzo della stessa PoW...")
        replay_response = post_chat(session, pow_valid)
        print(f"HTTP {replay_response.status_code}")
        print(replay_response.text[:500])
        replay_ok = replay_response.status_code in (400, 403)
        results.append(("PoW riutilizzata rifiutata", replay_ok))

        # 3. Scadenza
        print(
            f"\n[3/3] Verifica scadenza: attendo "
            f"{EXPIRY_WAIT_SECONDS} secondi..."
        )
        pow_expiring = get_pow(session)
        time.sleep(EXPIRY_WAIT_SECONDS)
        expired_response = post_chat(session, pow_expiring)
        print(f"HTTP {expired_response.status_code}")
        print(expired_response.text[:500])
        expired_ok = expired_response.status_code in (400, 403)
        results.append(("PoW scaduta rifiutata", expired_ok))

    except requests.RequestException as exc:
        print(f"\nERRORE HTTP: {exc}")
        if getattr(exc, "response", None) is not None:
            print("Risposta server:", exc.response.text[:1000])
        return 2
    except Exception as exc:
        print(f"\nERRORE: {exc}")
        return 2
    finally:
        session.close()

    print("\n=== RIEPILOGO ===")
    for label, ok in results:
        print(f"{'OK' if ok else 'ERRORE'} - {label}")

    if all(ok for _, ok in results):
        print("\nSUPERATO: tutti i controlli PoW sono riusciti.")
        return 0

    print("\nTEST NON SUPERATO: controllare i risultati sopra.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
