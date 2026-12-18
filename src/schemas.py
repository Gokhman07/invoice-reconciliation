import re
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, field_validator


class InvoiceExtraction(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)
    invoice_number: str
    supplier_id: str
    po_id: str | None
    sku: str
    quantity: int
    unit_cents: int
    total_cents: int

    @field_validator("invoice_number", "supplier_id", "po_id", "sku")
    @classmethod
    def identifier(cls, v):
        if v is not None and (
            not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./-]{0,63}", v)
            or v.lower() in {"none", "null", "unknown", "missing", "unreadable", "n/a"}
        ):
            raise ValueError("Missing or invalid identifier")
        return v

    @field_validator("quantity", "unit_cents", "total_cents")
    @classmethod
    def valid_number(cls, value, info):
        minimum = 1 if info.field_name == "quantity" else 0
        if not minimum <= value <= 999_999_999:
            raise ValueError("Invalid quantity or cents outside supported range")
        return value


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    note: str


def usd(cents: int | None, signed=False) -> str:
    if cents is None:
        return "—"
    sign = "-" if cents < 0 else "+" if signed and cents else ""
    return f"{sign}${abs(cents) // 100:,}.{abs(cents) % 100:02}"


def parse_usd(text: str) -> int:
    if not re.fullmatch(r"\d{1,7}(?:\.\d{1,2})?", text.strip()):
        raise ValueError("Enter a nonnegative USD amount with at most two decimal places.")
    return int(Decimal(text) * 100)
