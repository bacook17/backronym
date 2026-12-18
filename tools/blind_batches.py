"""Prepare two private JSON forms and join independent first-batch verdicts offline."""

from hashlib import sha256
import hmac
import json

from backronym.review import _unique_keys
from tools.first_batches import _checked_batch, _inputs


def _tag(seed: bytes, *fields) -> str:
    # Lengths and boundaries matter, including non-ASCII IDs and names.
    try:
        data = json.dumps(fields, ensure_ascii=False, separators=(",", ":")).encode()
    except UnicodeEncodeError:
        raise ValueError("Use valid UTF-8 text for the review.") from None
    return hmac.digest(seed, data, "sha256").hex()[:32]


def _prepare(rows: list[dict], seed: bytes):
    if not isinstance(seed, bytes) or not seed:
        raise ValueError("Supply the private shuffle seed as nonempty bytes.")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected a nonempty list of requests.")

    key = sha256(seed).digest()
    packets = ({}, {})
    aliases = []
    seen = set()
    for row in rows:
        req, systems = _inputs(row, "description")
        if row["id"] in seen:
            raise ValueError("Request IDs must be unique.")
        seen.add(row["id"])
        if systems.keys() != rows[0]["systems"].keys():
            raise ValueError("Include the same systems on every request.")

        # Include hidden names, even if review failed. Use an observed spelling
        # independent of which system appeared first when only the case differs.
        pool = {}
        for batch in systems.values():
            _, _, _, names, _ = _checked_batch(req, batch)
            for name in names:
                folded = name.casefold()
                pool[folded] = min(name, pool.get(folded, name))
        roster = sorted(pool.values())
        pair = []
        for seat, packet in enumerate(packets):
            alias = _tag(key, seat, row["id"], req.target, req.description, req.max_internal, roster)
            if any(alias in existing for existing in packets):
                raise ValueError("Review IDs collided. Use a fresh seed.")
            pair.append(alias)
            shuffled = sorted(roster, key=lambda name: _tag(key, alias, name))
            packet[alias] = dict(target=req.target, description=req.description,
                                 verdicts=dict.fromkeys(shuffled, ""))
        aliases.append(pair)
    return packets, aliases


def forms(rows: list[dict], *, seed: bytes) -> tuple[str, str]:
    """Return one shuffled JSON string per reader. Keep rows and seed private."""
    (left, right), _ = _prepare(rows, seed)

    def render(packet):
        return json.dumps(dict(sorted(packet.items())), ensure_ascii=False, indent=2) + "\n"

    return render(left), render(right)


def _read(text: str, expected: dict) -> dict:
    if not isinstance(text, str):
        raise ValueError("Expected a completed JSON form as text.")
    try:
        form = json.loads(text, object_pairs_hook=_unique_keys)
    except (ValueError, RecursionError):
        raise ValueError("Expected valid JSON with no duplicate keys.") from None
    if not isinstance(form, dict) or form.keys() != expected.keys():
        raise ValueError("The form does not match the expected reader and requests.")
    for alias, original in expected.items():
        card = form[alias]
        if (not isinstance(card, dict) or card.keys() != original.keys()
                or card["target"] != original["target"] or card["description"] != original["description"]):
            raise ValueError("Keep the original target, brief and fields on each form.")
        votes = card["verdicts"]
        if not isinstance(votes, dict) or votes.keys() != original["verdicts"].keys():
            raise ValueError("Keep exactly the original names on each form.")
        if any(value not in ("Y", "M", "N", "V") for value in votes.values()):
            raise ValueError("Give each name one verdict from Y, M, N and V.")
    return form


def restore(rows: list[dict], first: str, second: str, *, seed: bytes) -> list[dict]:
    """Match both readers by request and wording. Return report rows without briefs."""
    (left, right), aliases = _prepare(rows, seed)
    a, b = _read(first, left), _read(second, right)
    results = []
    for row, (one, two) in zip(rows, aliases, strict=True):
        votes = a[one]["verdicts"]
        pairs = {name: code + b[two]["verdicts"][name] for name, code in votes.items()}
        results.append(dict(id=row["id"], target=row["target"], max_internal=row["max_internal"],
                            systems=row["systems"], verdicts=pairs))
    return results
