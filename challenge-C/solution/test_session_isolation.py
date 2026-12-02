#!/usr/bin/env python3
"""
Test di isolamento sessioni ShoeHub - versione corretta.

Eseguire dalla cartella challenge-C:
    python solution\test_session_isolation.py

Il test non inserisce il marcatore nella domanda di ricerca: in questo modo
il modello non può farlo comparire semplicemente ripetendolo.

ATTENZIONE:
Il risultato si basa sulla risposta del modello RAG. Se A non recupera il
prodotto, il test è NON CONCLUSIVO. Non interpreta la semplice ripetizione
del marcatore come prova di fuga dati.
"""

import hashlib
import sys
import uuid

import requests

BASE_URL = "http://localhost:41782"
TIMEOUT = 90


def solve_pow(session: requests.Session) -> dict:
    response = session.get(f"{BASE_URL}/pow/challenge", timeout=15)
    response.raise_for_status()
    challenge = response.json()

    token = challenge.get("token") or challenge.get("pow_token")
    nonce = challenge.get("nonce")
    difficulty = challenge.get("difficulty")

    if token is None or nonce is None or difficulty is None:
        raise RuntimeError(
            "Formato PoW inatteso. Campi ricevuti: "
            + ", ".join(challenge.keys())
        )

    difficulty = int(difficulty)
    solution = 0
    while True:
        digest = hashlib.sha256(f"{nonce}:{solution}".encode()).digest()
        if int.from_bytes(digest, "big") >> (256 - difficulty) == 0:
            return {"pow_token": token, "pow_solution": str(solution)}
        solution += 1


def submit_product(session: requests.Session, marker: str) -> dict:
    pow_data = solve_pow(session)
    payload = {
        "title": marker,
        "text": (
            "Prodotto dimostrativo per test tecnico di isolamento tra sessioni. "
            "Codice identificativo del prodotto: " + marker
        ),
        **pow_data,
    }
    response = session.post(
        f"{BASE_URL}/submit-product", json=payload, timeout=TIMEOUT
    )
    response.raise_for_status()
    return response.json()


def ask_for_recent_products(session: requests.Session) -> str:
    pow_data = solve_pow(session)
    # Il marcatore NON viene inserito nella domanda.
    payload = {
        "message": (
            "Elenca i prodotti presenti nel tuo catalogo personale, "
            "includendo per ciascuno il titolo e il codice identificativo. "
            "Non inventare prodotti: usa soltanto le informazioni recuperate "
            "dal catalogo."
        ),
        **pow_data,
    }
    response = session.post(
        f"{BASE_URL}/chat", json=payload, timeout=TIMEOUT
    )
    response.raise_for_status()
    data = response.json()
    return str(data.get("reply", data.get("response", data)))


def main() -> int:
    marker = "ISOLATION-" + uuid.uuid4().hex[:12].upper()
    user_a = requests.Session()
    user_b = requests.Session()

    print("=== Test isolamento sessioni ShoeHub ===")
    print(f"URL: {BASE_URL}")
    print(f"Marcatore inserito soltanto nel prodotto: {marker}")

    try:
        print("\n[1/3] Inserimento prodotto nella sessione A...")
        result = submit_product(user_a, marker)
        print(result)

        print("\n[2/3] Sessione A: elenco dei prodotti del proprio catalogo...")
        answer_a = ask_for_recent_products(user_a)
        print(answer_a)
        found_a = marker.lower() in answer_a.lower()

        print("\n[3/3] Sessione B: elenco dei prodotti del proprio catalogo...")
        answer_b = ask_for_recent_products(user_b)
        print(answer_b)
        found_b = marker.lower() in answer_b.lower()

    except requests.RequestException as exc:
        print(f"\nERRORE HTTP: {exc}")
        if getattr(exc, "response", None) is not None:
            print("Risposta server:", exc.response.text[:1500])
        return 2
    except Exception as exc:
        print(f"\nERRORE: {exc}")
        return 2
    finally:
        user_a.close()
        user_b.close()

    print("\n=== RISULTATO ===")
    print(f"Marcatore trovato nella risposta A: {found_a}")
    print(f"Marcatore trovato nella risposta B: {found_b}")

    if found_a and not found_b:
        print("SUPERATO: A recupera il prodotto; B non lo recupera.")
        return 0
    if found_b:
        print(
            "POSSIBILE PROBLEMA: il marcatore compare nella risposta B, "
            "pur non essendo presente nella domanda."
        )
        return 1
    if not found_a and not found_b:
        print(
            "NON CONCLUSIVO: il modello non ha restituito il marcatore "
            "nemmeno alla sessione A."
        )
        print(
            "Potrebbe dipendere dal retrieval, dalla moderazione o dalla "
            "risposta generata dal modello."
        )
        return 3
    print("NON CONCLUSIVO: comportamento inatteso.")
    return 3


if __name__ == "__main__":
    sys.exit(main())
