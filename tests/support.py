"""Small helpers shared by API tests (and QAForge-generated tests)."""


def as_user(name: str) -> dict:
    """Headers that make an API call as one of the demo users: alex, sam (employees), morgan, riley (managers)."""
    return {"X-User": name}


def valid_claim(**overrides) -> dict:
    body = {"amount": "250", "category": "other", "description": "Stationery for the team", "receipt_ref": ""}
    body.update(overrides)
    return body
