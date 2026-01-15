from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Any, Optional

import requests
from loguru import logger


@dataclass
class LexofficeUploadResult:
    document_id: str
    status: str
    raw: Dict[str, Any]


class LexofficeClient:
    def __init__(self, api_token: str, base_url: str = "https://api.lexoffice.io") -> None:
        self._base = base_url.rstrip("/")
        self._headers = {
            "Authorization": f"Bearer {api_token}",
        }

    def upload_pdf(self, pdf_path: Path) -> LexofficeUploadResult:
        url = f"{self._base}/v1/files"
        
        # Prepare headers according to the API specification
        headers = {
            "Authorization": f"Bearer {self._headers['Authorization'].split(' ')[1]}",
            "Accept": "application/json"
        }
        
        # Prepare form data with file and type
        with open(pdf_path, "rb") as f:
            files = {
                "file": (pdf_path.name, f, "application/pdf")
            }
            data = {
                "type": "voucher"  # Required field according to API spec
            }
            
            resp = requests.post(
                url, 
                headers=headers, 
                files=files, 
                data=data,
                timeout=60
            )
        
        resp.raise_for_status()
        response_data = resp.json()
        
        return LexofficeUploadResult(
            document_id=response_data.get("id") or response_data.get("documentId") or "",
            status=str(response_data.get("status", "uploaded")),
            raw=response_data,
        )

    def create_purchaseinvoice_voucher(
        self,
        *,
        voucher_number: Optional[str],
        voucher_date: str,
        shipping_date: Optional[str] = None,
        due_date: Optional[str] = None,
        total_gross_amount: float,
        total_tax_amount: float,
        tax_type: str = "gross",
        use_collective_contact: bool = False,
        contact_id: Optional[str] = None,
        remark: Optional[str] = None,
        voucher_items: Optional[list] = None,
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        """Create a purchaseinvoice voucher (Lexware API semantics).

        This mirrors the curl example provided and posts to /v1/vouchers with type "purchaseinvoice".
        """
        payload: Dict[str, Any] = {
            "type": "purchaseinvoice",
            "voucherNumber": voucher_number,
            "voucherDate": voucher_date,
            "totalGrossAmount": total_gross_amount,
            "totalTaxAmount": total_tax_amount,
            "taxType": tax_type,
        }

        if shipping_date:
            payload["shippingDate"] = shipping_date
        if due_date:
            payload["dueDate"] = due_date
        if remark:
            payload["remark"] = remark

        # Contact handling: prefer explicit contact_id; otherwise allow collective contact if requested
        if contact_id:
            payload["contactId"] = contact_id
        else:
            payload["useCollectiveContact"] = use_collective_contact

        if voucher_items:
            payload["voucherItems"] = voucher_items

        if dry_run:
            return {"dryRun": True, "payload": payload}

        url = f"{self._base}/v1/vouchers"
        resp = requests.post(
            url,
            headers={**self._headers, "Content-Type": "application/json", "Accept": "application/json"},
            json=payload,
            timeout=60,
        )
        logger.debug(f"Voucher creation response: {resp.text}")
        resp.raise_for_status()
        return resp.json()

    def attach_file_to_voucher(self, voucher_id: str, file_path: Path) -> Dict[str, Any]:
        """Attach a file (PDF/image) to an existing voucher."""
        url = f"{self._base}/v1/vouchers/{voucher_id}/files"
        headers = {
            "Authorization": f"Bearer {self._headers['Authorization'].split(' ')[1]}",
            "Accept": "application/json",
        }
        with open(file_path, "rb") as f:
            files = {"file": (file_path.name, f)}
            resp = requests.post(url, headers=headers, files=files, timeout=60)
        resp.raise_for_status()
        return resp.json()

    def list_vouchers(
        self,
        *,
        voucher_types: Optional[list[str]] = None,
        voucher_status: Optional[str] = None,
        voucher_date_from: Optional[str] = None,
        voucher_number: Optional[str] = None,
        params_extra: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Query the voucher list endpoint.

        This corresponds to GET /v1/voucherlist with query parameters.
        """
        url = f"{self._base}/v1/voucherlist"
        params: Dict[str, Any] = {}
        if voucher_types:
            params["voucherType"] = ",".join(voucher_types)
        if voucher_status:
            params["voucherStatus"] = voucher_status
        if voucher_date_from:
            params["voucherDateFrom"] = voucher_date_from
        if voucher_number:
            params["voucherNumber"] = voucher_number
        if params_extra:
            params.update(params_extra)

        headers = {"Authorization": self._headers["Authorization"], "Accept": "application/json"}
        resp = requests.get(url, headers=headers, params=params, timeout=60)
        resp.raise_for_status()
        return resp.json()

    def find_existing_voucher_by_number(
        self,
        *,
        voucher_number: Optional[str],
        voucher_types: Optional[list[str]] = None,
        voucher_status: str = "open",
        voucher_date_from: str = "2023-03-01",
    ) -> Optional[Dict[str, Any]]:
        """Search for an existing voucher with the given voucher (invoice) number.

        If API does not support direct filtering by number, we filter client-side.
        Returns the first matching voucher dict if found, else None.
        """
        if not voucher_number:
            return None
        voucher_types = voucher_types or ["purchaseinvoice", "invoice"]
        data = self.list_vouchers(
            voucher_types=voucher_types,
            voucher_status=voucher_status,
            voucher_date_from=voucher_date_from,
            voucher_number=voucher_number
        )
        items = data if isinstance(data, list) else data.get("items") or data.get("content") or []
        for item in items:
            num = item.get("voucherNumber") or item.get("number") or item.get("voucher_number")
            if str(num).strip() == str(voucher_number).strip():
                return item
        return None



