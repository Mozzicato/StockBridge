"""Low-friction capture: WhatsApp-style messages and photos of bin cards / delivery notes
become DRAFT ledger transactions. AI never writes stock directly — a human confirms.

AI: Claude Haiku 5.5 via OpenRouter (OPENROUTER_API_KEY). Without a key, or if the call
fails, a deterministic rule-based parser handles text messages.
"""
import base64
import json
import os
import re
from datetime import date, timedelta

import httpx
from pydantic import BaseModel, Field, ValidationError

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = os.getenv("OPENROUTER_MODEL", "anthropic/claude-haiku-5.5")
TX_TYPES = ["RECEIPT", "ISSUE", "DAMAGE", "EXPIRED", "COUNT", "UNMET"]


class DraftTx(BaseModel):
    type: str
    resource_id: str
    item_text: str = ""
    quantity: int = Field(ge=0)
    batch_no: str = ""
    expiry_date: str = ""
    department: str = ""
    occurred_on: str = ""
    confidence: float = Field(ge=0, le=1)
    uncertain_fields: list[str] = []


class Extraction(BaseModel):
    transactions: list[DraftTx]
    reply: str = ""
    notes: str = ""


def _schema(resource_ids: list[str]) -> dict:
    tx = {
        "type": "object",
        "properties": {
            "type": {"type": "string", "enum": TX_TYPES},
            "resource_id": {"type": "string", "enum": resource_ids + ["UNKNOWN"]},
            "item_text": {"type": "string"},
            "quantity": {"type": "integer"},
            "batch_no": {"type": "string"},
            "expiry_date": {"type": "string"},
            "department": {"type": "string"},
            "occurred_on": {"type": "string"},
            "confidence": {"type": "number"},
            "uncertain_fields": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["type", "resource_id", "item_text", "quantity", "batch_no", "expiry_date", "department",
                     "occurred_on", "confidence", "uncertain_fields"],
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {"transactions": {"type": "array", "items": tx}, "reply": {"type": "string"},
                       "notes": {"type": "string"}},
        "required": ["transactions", "reply", "notes"],
        "additionalProperties": False,
    }


def _system_prompt(catalog: list[dict], facility_name: str) -> str:
    items = "\n".join(f"- {c['id']}: {c['name']} (unit: {c['unit']}; also called: {c['keywords']})" for c in catalog)
    return f"""You turn messages and photos from a hospital store in Lagos, Nigeria into draft inventory transactions for StockBridge. Today is {date.today().isoformat()}. The store is {facility_name}.

Staff write quickly, often in Nigerian English or Pidgin, with abbreviations. A photo is usually a paper bin card (stock card) with rows like date / received / issued / balance, or a supplier delivery note.

Transaction types:
- RECEIPT: stock delivered into the store (from a supplier or delivery note)
- ISSUE: stock given out to a ward or department
- DAMAGE: stock found broken or unusable
- EXPIRED: stock removed because it expired
- COUNT: a physical count of what is on the shelf
- UNMET: a department asked for stock the store could not give

Catalogue (use these resource_id values; use UNKNOWN if the item is not in the list):
{items}

Rules:
- Quantities are in the catalogue unit. Convert packs when the message makes it explicit (for example "2 boxes of 100 capsules" of amoxicillin is 200 capsules). If the conversion is unclear, keep the number given and list "quantity" in uncertain_fields.
- Never invent a number, batch number or expiry date. Leave a field as an empty string when it is not stated or not legible, and list it in uncertain_fields.
- Dates are YYYY-MM-DD. "today" and "yesterday" are relative to today's date. For bin cards, read each row's date.
- On a bin card, each received or issued row is one transaction. The balance column is for checking, not a transaction; if the balances do not add up, say so in notes.
- confidence is 0 to 1 for how sure you are of the whole row (legibility and interpretation).
- reply is a short, friendly confirmation to send back to the storekeeper on WhatsApp, summarising what you understood and asking about anything uncertain. It must say the entries are drafts awaiting their confirmation.
"""


def ai_available() -> bool:
    return bool(os.getenv("OPENROUTER_API_KEY"))


def _call(messages: list, resource_ids: list[str]) -> Extraction:
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY not set")
    body = {
        "model": MODEL,
        "messages": messages,
        "max_tokens": 4000,
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": "stock_transactions", "strict": True,
                                            "schema": _schema(resource_ids)}},
    }
    r = httpx.post(OPENROUTER_URL, json=body, timeout=90,
                   headers={"Authorization": f"Bearer {key}", "X-Title": "StockBridge"})
    r.raise_for_status()
    data = r.json()
    if "choices" not in data:
        raise RuntimeError(f"unexpected response: {str(data)[:200]}")
    content = data["choices"][0]["message"]["content"] or ""
    m = re.search(r"\{.*\}", content, re.S)  # tolerate stray text around the JSON
    if not m:
        raise RuntimeError("model returned no JSON")
    try:
        ext = Extraction.model_validate(json.loads(m.group(0)))
    except (json.JSONDecodeError, ValidationError) as e:
        raise RuntimeError(f"model output failed validation: {e}") from e
    ext.transactions = [t for t in ext.transactions if t.type in TX_TYPES]
    return ext


def extract_text(text: str, catalog: list[dict], facility_name: str) -> tuple[Extraction, str]:
    if ai_available():
        try:
            msgs = [{"role": "system", "content": _system_prompt(catalog, facility_name)},
                    {"role": "user", "content": text}]
            return _call(msgs, [c["id"] for c in catalog]), MODEL
        except Exception as e:  # noqa: BLE001 — degrade to the rule parser, never block capture
            ext = rule_parse(text, catalog)
            ext.notes = f"AI unavailable ({type(e).__name__}); parsed with rules. " + ext.notes
            return ext, "rules"
    return rule_parse(text, catalog), "rules"


def extract_image(image: bytes, media_type: str, caption: str, catalog: list[dict], facility_name: str) -> tuple[Extraction, str]:
    if not ai_available():
        raise RuntimeError("Photo capture needs OPENROUTER_API_KEY")
    b64 = base64.standard_b64encode(image).decode()
    msgs = [{"role": "system", "content": _system_prompt(catalog, facility_name)},
            {"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": f"data:{media_type};base64,{b64}"}},
                {"type": "text", "text": caption or "Extract every transaction from this bin card / delivery note."},
            ]}]
    return _call(msgs, [c["id"] for c in catalog]), MODEL


# ---------------------------------------------------------------- rule-based fallback

_VERBS = [
    ("RECEIPT", r"\b(receiv|recev|deliver|supplied|came in|arriv|got)\w*"),
    ("ISSUE", r"\b(issu|gave|give|sent to|dispens|collect)\w*"),
    ("DAMAGE", r"\b(damag|broke|broken|spoil|spoilt|leak)\w*"),
    ("EXPIRED", r"\b(expir|exp\b)\w*"),
    ("COUNT", r"\b(count|balance|remain|left|dey)\w*"),
    ("UNMET", r"\b(no stock|out of stock|finish|we no get|couldn.?t|could not|unmet)\w*"),
]
_DEPTS = ["maternity", "emergency", "outpatient", "opd", "surgery", "theatre", "paediatric", "children", "ward", "labour"]


def rule_parse(text: str, catalog: list[dict]) -> Extraction:
    txs = []
    for clause in re.split(r"[\n;]+|\.\s+|,\s*(?=\d)|\band\b", text, flags=re.I):
        c = clause.strip().lower()
        if not c:
            continue
        res = None
        for item in catalog:
            words = [w for w in (item["keywords"] + " " + item["name"]).lower().split() if len(w) > 3]
            if any(w in c for w in words):
                res = item
                break
        qty = re.search(r"(\d+)", c)
        if not res or not qty:
            continue
        ttype = next((t for t, pat in _VERBS if re.search(pat, c)), "ISSUE")
        dept = next((d.title() for d in _DEPTS if d in c), "")
        when = date.today() - timedelta(days=1) if "yesterday" in c else date.today()
        batch = re.search(r"(?:batch|lot|bn)[:\s#]*([a-z0-9-]+)", c)
        txs.append(DraftTx(type=ttype, resource_id=res["id"], item_text=clause.strip(), quantity=int(qty.group(1)),
                           batch_no=batch.group(1).upper() if batch else "", expiry_date="", department=dept,
                           occurred_on=when.isoformat(), confidence=0.6,
                           uncertain_fields=["expiry_date"] if ttype == "RECEIPT" else []))
    summary = "; ".join(f"{t.type.lower()} {t.quantity} {t.resource_id}" for t in txs) or "nothing I could recognise"
    return Extraction(transactions=txs, reply=f"Got it: {summary}. These are drafts — please confirm in StockBridge.",
                      notes="Parsed with deterministic rules.")
