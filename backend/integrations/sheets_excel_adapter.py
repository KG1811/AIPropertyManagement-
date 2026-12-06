"""CSV, Excel (.xlsx), and Google Sheets import/export adapter."""

from __future__ import annotations

import io
import logging
from typing import Any, Dict, List

import pandas as pd

from backend.config import settings

logger = logging.getLogger(__name__)


class SheetsExcelAdapter:
    """Handles CSV/Excel parsing, column validation, exports, and Google Sheets sync."""

    REQUIRED_COLUMNS = {
        "tenants": ["full_name", "email", "phone"],
        "properties": ["name", "address", "city", "state", "postal_code"],
        "maintenance": ["tenant_id", "property_id", "description"],
        "payments": ["tenant_id", "lease_id", "amount", "due_date"],
    }

    def parse_tabular_upload(self, content: bytes, filename: str, entity_type: str) -> Dict[str, Any]:
        """Parse CSV or Excel upload, validate required columns, and return records."""
        lower = filename.lower()
        if lower.endswith(".csv"):
            df = pd.read_csv(io.BytesIO(content))
        elif lower.endswith((".xlsx", ".xls")):
            df = pd.read_excel(io.BytesIO(content))
        else:
            raise ValueError("Unsupported file format. Provide .csv or .xlsx")

        df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
        required = self.REQUIRED_COLUMNS.get(entity_type, [])
        missing_cols = [c for c in required if c not in df.columns]
        if missing_cols:
            raise ValueError(f"Missing required columns for {entity_type}: {missing_cols}")

        records = df.fillna("").to_dict(orient="records")
        return {
            "row_count": len(records),
            "columns": list(df.columns),
            "records": records,
        }

    def export_to_excel_bytes(self, records: List[Dict[str, Any]], sheet_name: str = "Export") -> bytes:
        """Export a list of dictionaries to an Excel (.xlsx) byte payload."""
        df = pd.DataFrame(records)
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name=sheet_name[:31])
        buf.seek(0)
        return buf.getvalue()

    def sync_google_sheet(self, sheet_range: str, rows: List[List[Any]]) -> Dict[str, Any]:
        """Append or sync rows to Google Sheets when credentials exist; otherwise simulate."""
        if settings.effective_sheets_simulation():
            return {
                "status": "simulated",
                "simulation_mode": True,
                "spreadsheet_id": settings.google_spreadsheet_id or "simulated-sheet-id",
                "range": sheet_range,
                "rows_synced": len(rows),
                "note": "Configure GOOGLE_SERVICE_ACCOUNT_JSON and GOOGLE_SPREADSHEET_ID for live Google Sheets sync.",
            }

        try:
            from google.oauth2.service_account import Credentials
            from googleapiclient.discovery import build

            creds = Credentials.from_service_account_file(
                settings.google_service_account_json,
                scopes=["https://www.googleapis.com/auth/spreadsheets"],
            )
            service = build("sheets", "v4", credentials=creds)
            result = (
                service.spreadsheets()
                .values()
                .append(
                    spreadsheetId=settings.google_spreadsheet_id,
                    range=sheet_range,
                    valueInputOption="USER_ENTERED",
                    body={"values": rows},
                )
                .execute()
            )
            return {
                "status": "synced",
                "simulation_mode": False,
                "updates": result.get("updates", {}),
            }
        except Exception as exc:
            logger.error("Google Sheets sync failed: %s", exc)
            return {
                "status": "failed",
                "simulation_mode": False,
                "error": str(exc),
            }
