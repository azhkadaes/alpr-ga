import logging
import time
import httpx

log = logging.getLogger("alpr.worker")
class Publisher:
    def __init__(self, base_url, key):
        self.client = httpx.Client(base_url=base_url.rstrip("/")+"/", headers={"X-Device-Key": key}, timeout=3)

    def close(self):
        self.client.close()

    def request(self, method, path, **kwargs):
        for attempt in range(4):
            try:
                response = self.client.request(method, path.lstrip("/"), **kwargs)
                if response.status_code < 500 and response.status_code != 429:
                    response.raise_for_status()
                    return response.json() if response.content else None
            except httpx.TransportError:
                pass
            if attempt < 3:
                time.sleep(min(0.25 * 2**attempt, 2))
        raise RuntimeError("Backend unavailable after bounded retries")
