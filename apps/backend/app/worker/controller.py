import time
from app.worker.publisher import Publisher
from app.worker.settings import WorkerSettings

def cycle(client, device_id):
    client.request("POST", f"devices/{device_id}/heartbeat")
    for command in client.request("GET", "gate-commands/pending"):
        # Server state is the durable simulator journal. Acknowledged commands
        # are not redelivered; uncertain execution fails closed after restart.
        client.request("POST", f"gate-commands/{command['id']}/ack", json={"status":"acknowledged","message":"Simulator accepted"})
        client.request("POST", f"gate-commands/{command['id']}/ack", json={"status":"executed","message":"SIMULATED gate opening; no hardware"})
        print(f"SIMULATED opening for passage {command['passage_id']}: gate command {command['id']}")

def main():
    settings = WorkerSettings()
    if not settings.controller_api_key:
        raise SystemExit("CONTROLLER_API_KEY is required")
    client = Publisher(settings.api_base_url, settings.controller_api_key)
    while True:
        try:
            cycle(client, settings.controller_device_id)
        except Exception:
            print("Controller communication failed; no unconfirmed command executed")
        time.sleep(1)

if __name__ == "__main__":
    main()
