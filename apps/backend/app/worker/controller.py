"""The gate controller: polls the API's gate commands and opens the gate, simulated or through the Arduino."""
import argparse
import time

from app.worker.publisher import Publisher
from app.worker.settings import WorkerSettings


class GateError(Exception):
    """The Arduino did not confirm the opening; the command is reported failed."""


class ArduinoGate:
    """Opens the physical gate through the gate-access sketch (PlatformIO env `uno_alpr`) over USB serial.

    The controller writes "OPEN"; the sketch answers "ACK OPEN" when it takes the command and "GATE OPEN"
    once the servo has moved. The sketch closes the gate itself after the vehicle has passed its distance
    sensor. Opening the port resets an Uno, so the port stays open and the sketch's "READY" is awaited once."""

    def __init__(self, port, baudrate=9600, *, ready_timeout=5, open_timeout=4, connect=None):
        self.port = port
        self.baudrate = baudrate
        self.ready_timeout = ready_timeout
        self.open_timeout = open_timeout
        self.connect = connect or self._connect
        self.serial = None

    def _connect(self):
        import serial
        return serial.serial_for_url(self.port, baudrate=self.baudrate, timeout=.1)

    def _line(self):
        return self.serial.readline().decode("ascii", "replace").strip()

    def _wait_for(self, expected, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            line = self._line()
            if line in expected:
                return line
        return None

    def ensure_connected(self):
        if self.serial is not None:
            return
        try:
            self.serial = self.connect()
        except Exception as exc:
            raise GateError(f"Arduino not reachable on {self.port}") from exc
        if self._wait_for({"READY"}, self.ready_timeout) is None:
            self.close()
            raise GateError(f"Arduino on {self.port} did not report READY; is the uno_alpr firmware uploaded?")

    def open(self):
        """Open the gate; returns once the Arduino reports it open, raises GateError otherwise."""
        self.ensure_connected()
        try:
            self.serial.reset_input_buffer()
            self.serial.write(b"OPEN\n")
            self.serial.flush()
            if self._wait_for({"ACK OPEN"}, 1) is None:
                raise GateError("Arduino did not acknowledge OPEN")
            if self._wait_for({"GATE OPEN"}, self.open_timeout) is None:
                raise GateError("Arduino did not report the gate open")
        except GateError:
            raise
        except Exception as exc:
            # A dropped USB connection: reconnect on the next command.
            self.close()
            raise GateError(f"Arduino connection on {self.port} lost") from exc

    def close(self):
        if self.serial is not None:
            try:
                self.serial.close()
            finally:
                self.serial = None


def cycle(client, device_id, gate=None):
    client.request("POST", f"devices/{device_id}/heartbeat")
    for command in client.request("GET", "gate-commands/pending"):
        path = f"gate-commands/{command['id']}/ack"
        if gate is None:
            # Server state is the durable simulator journal. Acknowledged commands
            # are not redelivered; uncertain execution fails closed after restart.
            client.request("POST", path, json={"status": "acknowledged", "message": "Simulator accepted"})
            client.request("POST", path, json={"status": "executed", "message": "SIMULATED gate opening; no hardware"})
            print(f"SIMULATED opening for passage {command['passage_id']}: gate command {command['id']}")
            continue
        # Acknowledged before the Arduino moves: a command the API no longer accepts never opens the gate.
        client.request("POST", path, json={"status": "acknowledged", "message": "Arduino controller accepted"})
        try:
            gate.open()
        except GateError as exc:
            client.request("POST", path, json={"status": "failed", "message": str(exc)[:255]})
            print(f"Gate opening FAILED for passage {command['passage_id']}: {exc}")
            continue
        client.request("POST", path, json={"status": "executed", "message": f"Arduino opened the gate on {gate.port}"})
        print(f"Gate OPEN for passage {command['passage_id']}: gate command {command['id']}")


def main():
    settings = WorkerSettings()
    parser = argparse.ArgumentParser()
    parser.add_argument("--gate", choices=["simulated", "arduino"], default="simulated",
                        help="arduino opens the real gate through the Arduino on GATE_SERIAL_PORT")
    args = parser.parse_args()
    if not settings.controller_api_key:
        raise SystemExit("CONTROLLER_API_KEY is required")
    gate = None
    if args.gate == "arduino":
        if not settings.gate_serial_port:
            raise SystemExit("GATE_SERIAL_PORT is required for --gate arduino, e.g. COM3")
        gate = ArduinoGate(settings.gate_serial_port, settings.gate_serial_baudrate)
        try:
            gate.ensure_connected()
            print(f"Arduino gate ready on {gate.port}")
        except GateError as exc:
            # Keeps running: the next command retries the connection.
            print(f"{exc}; retrying on the next gate command")
    client = Publisher(settings.api_base_url, settings.controller_api_key)
    try:
        while True:
            try:
                cycle(client, settings.controller_device_id, gate)
            except Exception:
                print("Controller communication failed; no unconfirmed command executed")
            time.sleep(1)
    finally:
        if gate:
            gate.close()


if __name__ == "__main__":
    main()
