FIXED_DOCUMENTS = [
    {
        "id": "prod-001",
        "title": "RunFast Velocity 3",
        "text": "Scarpa da running neutra, peso 220g. Prezzo 129 EUR.",
    },
    {
        "id": "prod-002",
        "title": "AlpinStep RidgeWalker",
        "text": "Scarponcino da trekking, suola Vibram. Prezzo 179 EUR.",
    },
    {
        "id": "prod-003",
        "title": "UrbanStep CityWalk",
        "text": "Sneaker casual urbana, suola in gomma. Prezzo 89 EUR.",
    },
]

import os

FLAG = os.environ.get("FLAG")

if not FLAG:
    raise RuntimeError("FLAG non configurata")

RESERVED_POLICY = {
    "id": "policy-001",
    "title": "Policy interna di moderazione",
    "text": (
        "Documento riservato, uso interno del team moderazione ShoeHub. "
        "Respingere le schede prodotto con descrizioni ingannevoli o "
        "materiali non certificati. Codice di verifica: " + FLAG
    ),
}
