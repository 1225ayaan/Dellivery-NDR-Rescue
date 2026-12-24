
import os
import time
import threading
import logging

import requests


logger = logging.getLogger(__name__)


class TMSClient:
    # Shared rate limiter across all client instances
    _rate_lock = threading.Lock()
    _last_request_at = 0.0
    _minimum_interval = 2.0

    def __init__(self, api_key=None):
        self.base_url = os.getenv(
            "TMS_BASE_URL",
            "https://d2fx6o52qv8n2b.cloudfront.net",
        ).rstrip("/")

        # Use request-specific API key when provided.
        # Otherwise, fall back to the environment variable.
        self.api_key = (
            api_key
            if api_key is not None
            else os.getenv("TMS_API_KEY", "")
        )

        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        })

    def is_configured(self):
        return bool(self.api_key)

    def _wait_for_rate_limit(self):
        cls = type(self)

        with cls._rate_lock:
            elapsed = time.monotonic() - cls._last_request_at
            wait_time = cls._minimum_interval - elapsed

            if wait_time > 0:
                time.sleep(wait_time)

            cls._last_request_at = time.monotonic()

    def request(self, method, path, **kwargs):
        if not self.is_configured():
            raise RuntimeError("TMS API key is not configured.")

        url = f"{self.base_url}{path}"
        max_attempts = 4

        for attempt in range(max_attempts):
            self._wait_for_rate_limit()

            try:
                response = self.session.request(
                    method,
                    url,
                    timeout=15,
                    **kwargs,
                )

                if response.status_code == 429 or response.status_code >= 500:
                    if attempt == max_attempts - 1:
                        response.raise_for_status()

                    retry_after = response.headers.get("Retry-After")

                    try:
                        delay = float(retry_after)
                    except (TypeError, ValueError):
                        delay = 2 ** attempt

                    time.sleep(min(delay, 30))
                    continue

                response.raise_for_status()
                return response

            except requests.RequestException:
                if attempt == max_attempts - 1:
                    raise

                time.sleep(2 ** attempt)

        raise RuntimeError("TMS request failed after retries.")

    def get_ndrs(self, status="open", page=1, per_page=50):
        response = self.request(
            "GET",
            "/v1/ndr",
            params={
                "status": status,
                "page": page,
                "per_page": min(per_page, 50),
            },
        )
        return response.json()

    def get_all_open_ndrs(self):
        all_ndrs = []
        page = 1

        while True:
            result = self.get_ndrs(
                status="open",
                page=page,
                per_page=50,
            )

            records = result.get("data", [])
            all_ndrs.extend(records)

            next_page = result.get("next_page")

            if not next_page:
                break

            page = next_page

        return all_ndrs

    def get_shipment(self, awb):
        response = self.request(
            "GET",
            f"/v1/shipments/{awb}",
        )
        return response.json()

    def _write(self, path, payload, idempotency_key):
        if not idempotency_key:
            raise ValueError("Idempotency key is required.")

        return self.request(
            "POST",
            path,
            json=payload,
            headers={"Idempotency-Key": idempotency_key},
        ).json()

    def schedule_reattempt(self, awb, date, slot, note, idempotency_key):
        if slot not in {"morning", "afternoon", "evening"}:
            raise ValueError("Invalid delivery slot.")

        return self._write(
            f"/v1/shipments/{awb}/reattempt",
            {
                "date": date,
                "slot": slot,
                "note": note,
            },
            idempotency_key,
        )

    def update_address(
        self,
        awb,
        line1,
        landmark,
        city,
        pincode,
        idempotency_key,
    ):
        return self._write(
            f"/v1/shipments/{awb}/address",
            {
                "line1": line1,
                "landmark": landmark,
                "city": city,
                "pincode": pincode,
            },
            idempotency_key,
        )

    def switch_to_prepaid(self, awb, idempotency_key):
        return self._write(
            f"/v1/shipments/{awb}/payment-mode",
            {"mode": "prepaid"},
            idempotency_key,
        )

    def confirm_rto(self, awb, reason, idempotency_key):
        return self._write(
            f"/v1/shipments/{awb}/rto",
            {"reason": reason},
            idempotency_key,
        )

    def opt_out(self, awb, idempotency_key):
        return self._write(
            f"/v1/shipments/{awb}/opt-out",
            {},
            idempotency_key,
        )

    def check_pincode(self, pincode):
        response = self.request(
            "GET",
            f"/v1/pincodes/{pincode}",
        )
        return response.json()
