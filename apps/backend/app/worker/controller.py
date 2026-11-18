import os
import time
from pathlib import Path
from dotenv import load_dotenv
from app.worker.publisher import Publisher

def cycle(client, device_id):
    client.request("POST", f"devices/{device_id}/heartbeat")
    for command in client.request("GET", "gate-commands/pending"):
        # Server state is the durable simulator journal. Acknowledged commands
        # are not redelivered; uncertain execution fails closed after restart.
        client.request("POST", f"gate-commands/{command['id']}/ack", json={"status":"acknowledged","message":"Simulator accepted"})
        client.request("POST", f"gate-commands/{command['id']}/ack", json={"status":"executed","message":"SIMULATED gate opening; no hardware"})
        print("SIMULATED opening:", command["id"])

def main():
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    client = Publisher(os.getenv("API_BASE_URL", "http://127.0.0.1:8000/api/v1"), os.environ["CONTROLLER_API_KEY"])
    while True:
        try:
            cycle(client, os.getenv("CONTROLLER_DEVICE_ID", "controller-01"))
        except Exception:
            print("Controller communication failed; no unconfirmed command executed")
        time.sleep(1)

if __name__ == "__main__":
    main()
