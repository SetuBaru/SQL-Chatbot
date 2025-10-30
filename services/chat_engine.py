import json
import os
from typing import Any, Dict, List, Tuple

from services.providers.gemini import GeminiProvider


class ChatEngine:
    def __init__(self) -> None:
        self.sessions: Dict[str, List[Dict[str, str]]] = {}
        self.provider_name = os.environ.get("PROVIDER", "gemini").strip().lower()
        self.model = os.environ.get("MODEL_NAME", "gemini-1.5-flash")
        if self.provider_name not in ("gemini",):
            self.provider_name = "gemini"
        self.provider = GeminiProvider(model=self.model)

    def chat(self, req) -> Dict[str, Any]:
        session = self.sessions.setdefault(req.session_id, [])
        system_prompt = _SYSTEM_PROMPT
        session_messages = [
            {"role": "system", "content": system_prompt},
        ] + session + [
            {"role": "user", "content": req.message},
        ]

        response_text, token_usage = self.provider.complete(session_messages)
        answer, sql = _parse_llm_json(response_text)

        # update session memory
        session.append({"role": "user", "content": req.message})
        session.append({"role": "assistant", "content": response_text})

        return {
            "natural_language_answer": answer,
            "sql_query": sql,
            "token_usage": token_usage,
            "provider": self.provider_name,
            "model": self.model,
        }


def _parse_llm_json(text: str) -> Tuple[str, str]:
    # Expecting JSON like: {"answer": str, "sql": str}
    cleaned = _strip_code_fences(text)
    data = _load_first_json_object(cleaned)
    if data is None:
        # If model returned natural text; degrade gracefully
        return text.strip(), "-- Model did not return JSON with SQL."
    answer = str(data.get("answer", ""))
    sql = str(data.get("sql", ""))
    if not answer:
        answer = "I could not determine an answer."
    if not sql:
        sql = "-- Unable to determine SQL for this question."
    return answer, sql


def _strip_code_fences(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        # remove opening fence line
        t = t[3:]
        # drop an optional language tag like 'json' or 'JSON'
        t = t.lstrip().split("\n", 1)
        t = t[1] if len(t) > 1 else ""
    if t.endswith("```"):
        t = t[:-3]
    return t.strip()


def _load_first_json_object(text: str) -> Any:
    # Try direct JSON first
    try:
        return json.loads(text)
    except Exception:
        pass
    # Find first balanced { ... } and parse
    start = text.find("{")
    if start == -1:
        return None
    depth = 0
    for i in range(start, len(text)):
        c = text[i]
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                candidate = text[start : i + 1]
                try:
                    return json.loads(candidate)
                except Exception:
                    return None
    return None


_SYSTEM_PROMPT = (
    "You are an inventory analytics assistant."
    " You must output a STRICT JSON object with keys 'answer' and 'sql'."
    " The 'answer' is a short natural language answer."
    " The 'sql' is the exact SQL Server query to retrieve the requested result."
    " Do not include extra commentary."
    "\n\n"
    "Data schema (SQL Server):\n"
    "Customers(CustomerId PK, CustomerCode UNIQUE, CustomerName, ... created/updated, IsActive)\n"
    "Vendors(VendorId PK, VendorCode UNIQUE, VendorName, ... IsActive)\n"
    "Sites(SiteId PK, SiteCode UNIQUE, SiteName, ... IsActive)\n"
    "Locations(LocationId PK, SiteId FK->Sites, LocationCode, LocationName, ParentLocationId self-FK, IsActive)\n"
    "Items(ItemId PK, ItemCode UNIQUE, ItemName, Category, UnitOfMeasure, IsActive)\n"
    "Assets(AssetId PK, AssetTag UNIQUE, AssetName, SiteId FK, LocationId FK, SerialNumber, Category, Status, Cost, PurchaseDate, VendorId FK)\n"
    "Bills(BillId PK, VendorId FK, BillNumber, BillDate, DueDate, TotalAmount, Currency, Status)\n"
    "PurchaseOrders(POId PK, PONumber UNIQUE, VendorId FK, PODate, Status, SiteId)\n"
    "PurchaseOrderLines(POLineId PK, POId FK, LineNumber, ItemId FK, ItemCode, Description, Quantity, UnitPrice)\n"
    "SalesOrders(SOId PK, SONumber UNIQUE, CustomerId FK, SODate, Status, SiteId)\n"
    "SalesOrderLines(SOLineId PK, SOId FK, LineNumber, ItemId FK, ItemCode, Description, Quantity, UnitPrice)\n"
    "AssetTransactions(AssetTxnId PK, AssetId FK, FromLocationId FK, ToLocationId FK, TxnType, Quantity, TxnDate, Note)\n"
    "\n"
    "Rules:\n"
    "- Assume Status <> 'Disposed' for active assets.\n"
    "- Prefer GROUP BY and ORDER BY when summarizing.\n"
    "- Use SQL Server date functions appropriately (e.g., YEAR(GETUTCDATE())).\n"
    "- Always output valid T-SQL compatible with SQL Server.\n"
    "\n"
    "Examples:\n"
    "Q: How many assets do I have?\n"
    "{\"answer\": \"You have {value} assets in your inventory.\", \"sql\": \"SELECT COUNT(*) AS AssetCount FROM Assets WHERE Status <> 'Disposed';\"}\n"
    "Q: How many assets by site?\n"
    "{\"answer\": \"Here’s the asset count by site.\", \"sql\": \"SELECT s.SiteName, COUNT(*) AS AssetCount FROM Assets a JOIN Sites s ON s.SiteId = a.SiteId WHERE a.Status <> 'Disposed' GROUP BY s.SiteName ORDER BY AssetCount DESC;\"}\n"
    "Now answer the user's question as JSON only."
)


