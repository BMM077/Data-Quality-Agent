from __future__ import annotations
import base64
import httpx
from loguru import logger
from core.config import settings

class APIParser:
    async def fetch_report(self, report_id: str) -> bytes:
        endpoint = settings.agentflow_endpoint.strip()
        api_key = settings.agentflow_api_key.strip().strip('"').strip("'")

        if not api_key:
            raise ValueError("AGENTFLOW_API_KEY is empty. Set it in backend/.env")

        headers = {
            "x-api-key": api_key,
            "Accept": "application/json",
        }

        logger.info(f"Fetching report '{report_id}' from AgentFlow endpoint: {endpoint}")
        logger.debug(f"AgentFlow auth header present: {'yes' if api_key else 'no'}")

        async with httpx.AsyncClient(timeout=60) as client:
            # Keep payload minimal and include common key variants expected by orchestrators.
            payload = {
                "reportId": report_id,
                "report_id": report_id,
                "id": report_id,
            }
            resp = await client.post(endpoint, json=payload, headers=headers)
            if resp.status_code == 401:
                raise ValueError("AgentFlow unauthorized (401). Verify AGENTFLOW_API_KEY in backend/.env")
            resp.raise_for_status()
        return self._extract_excel(resp.json())

    def _extract_excel(self, data: dict) -> bytes:
        url = data.get("output",{}).get("download_url") or data.get("download_url","")
        if url and ";base64," in url:
            return base64.b64decode(url.split(";base64,",1)[1])
        for key in ("file_base64","content","excel_file_base64"):
            val = self._deep_get(data, key)
            if val: return base64.b64decode(val)
        for val in self._iter_strings(data):
            try:
                raw = base64.b64decode(val)
                if raw[:4] == b"PK\x03\x04": return raw
            except Exception: continue
        raise ValueError("Could not extract Excel bytes from API response")

    def _deep_get(self, obj, key):
        if isinstance(obj, dict):
            if key in obj: return obj[key]
            for v in obj.values():
                r = self._deep_get(v, key)
                if r: return r
        elif isinstance(obj, list):
            for item in obj:
                r = self._deep_get(item, key)
                if r: return r
        return None

    def _iter_strings(self, obj):
        if isinstance(obj, str) and len(obj) > 100: yield obj
        elif isinstance(obj, dict):
            for v in obj.values(): yield from self._iter_strings(v)
        elif isinstance(obj, list):
            for item in obj: yield from self._iter_strings(item)
