"""The gate controller: polls the API's gate commands and latest passage outcome, and opens the gate and shows
the outcome on its LCD, simulated or through the Arduino."""
import argparse
import time

from app.worker.publisher import Publisher
from app.worker.settings import WorkerSettings


class GateError(Exception):
    """The Arduino did not confirm the opening; the command is reported failed."""


class ArduinoGate:
    """Opens the physical gate through the arduino-gate firmware over USB serial.

    The controller writes "OPEN"; the sketch answers "ACK OPEN" when it takes the command and "GATE OPEN"
    once the servo has moved. "SHOW top|bottom" puts a passage outcome on the LCD; the sketch answers "ACK SHOW".
    The sketch closes the gate itself after the vehicle has passed its distance
    sensor. Opening the port resets an Uno, so the port stays open and the sketch's "READY" is awaited once."""

    opened_message = "Gate OPEN"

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
            raise GateError(f"Arduino on {self.port} did not report READY; is the arduino-gate firmware uploaded?")

    def _exchange(self, command, *replies):
        """Send one command line, then wait for each (accepted lines, timeout) in turn.

        Returns the last line received; raises GateError if one does not come."""
        self.ensure_connected()
        try:
            self.serial.reset_input_buffer()
            self.serial.write(command.encode("ascii") + b"\n")
            self.serial.flush()
            for expected, timeout in replies:
                line = self._wait_for(expected, timeout)
                if line is None:
                    raise GateError(f"Arduino did not answer {' or '.join(sorted(expected))}")
            return line
        except GateError:
            raise
        except Exception as exc:
            # A dropped USB connection: reconnect on the next command.
            self.close()
            raise GateError(f"Arduino connection on {self.port} lost") from exc

    def is_open(self):
        """Whether the gate is open now; the sketch answers only after a closing it has begun."""
        return self._exchange("STATUS", ({"GATE OPEN", "GATE CLOSED"}, self.open_timeout)) == "GATE OPEN"

    def open(self):
        """Open the gate; returns once the Arduino reports it open, raises GateError otherwise."""
        self._exchange("OPEN", ({"ACK OPEN"}, 1), ({"GATE OPEN"}, self.open_timeout))

    def show(self, top, bottom):
        """Show a passage outcome on the LCD's two rows; the sketch holds it for a few seconds."""
        self._exchange(f"SHOW {top}|{bottom}", ({"ACK SHOW"}, 1))

    def close(self):
        if self.serial is not None:
            try:
                self.serial.close()
            finally:
                self.serial = None


class SimulatedGate:
    """Stands in for the Arduino without hardware: each opening lasts as long as one vehicle takes to pass."""

    opened_message = "SIMULATED opening"
    PASSING_SECONDS = 5

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.closes_at = 0

    def is_open(self):
        return self.clock() < self.closes_at

    def open(self):
        self.closes_at = self.clock() + self.PASSING_SECONDS

    def show(self, top, bottom):
        print(f"SIMULATED display: {top} / {bottom}")


LCD_COLUMNS = 16


def lcd_rows(outcome):
    """The LCD's two rows for a passage outcome: the plate read, and the access decision or that it failed."""
    def row(text):
        # Printable ASCII only, without the "|" that separates the rows in SHOW.
        return "".join(c for c in text if " " <= c <= "~" and c != "|")[:LCD_COLUMNS]
    return row(outcome["plate"] or "Pelat ?"), row((outcome["decision"] or "Gagal baca").upper())


def cycle(client, device_id, gate, shown=None):
    """One poll: show the gate's latest passage outcome if it is new, then carry out its gate commands.

    Each accepted passage gets its own opening: while the gate is open for one vehicle, the commands of the
    vehicles queued behind it wait until it has closed again. Sent at once, they would share that opening and
    the gate could close in front of them.

    Returns the passage id now on the display, to pass back as `shown` on the next poll."""
    client.request("POST", f"devices/{device_id}/heartbeat")
    # Shown before the gate commands, so the LCD says "DITERIMA" before the gate moves.
    outcome = client.request("GET", "gate-decisions/latest")
    if outcome and outcome["passage_id"] != shown:
        top, bottom = lcd_rows(outcome)
        try:
            gate.show(top, bottom)
        except GateError as exc:
            print(f"LCD display FAILED for passage {outcome['passage_id']}: {exc}")
        shown = outcome["passage_id"]
    gate_busy = False
    for command in client.request("GET", "gate-commands/pending"):
        path = f"gate-commands/{command['id']}/ack"
        try:
            gate_busy = gate_busy or gate.is_open()
        except GateError as exc:
            # No OPEN was sent, so the commands stay pending for the next poll until they expire.
            print(f"Gate status unknown, passage {command['passage_id']} is tried again: {exc}")
            break
        if gate_busy:
            client.request("POST", path, json={"status": "waiting", "message": "Gate still open for an earlier passage"})
            continue
        try:
            # Acknowledged before the gate moves: a command the API no longer accepts never opens the gate.
            client.request("POST", path, json={"status": "acknowledged", "message": "Gate controller accepted"})
            gate.open()
        except GateError as exc:
            client.request("POST", path, json={"status": "failed", "message": str(exc)[:255]})
            print(f"Gate opening FAILED for passage {command['passage_id']}: {exc}")
            continue
        gate_busy = True
        client.request("POST", path, json={"status": "executed", "message": gate.opened_message})
        print(f"{gate.opened_message} for passage {command['passage_id']}: gate command {command['id']}")
    return shown


def main():
    settings = WorkerSettings()
    parser = argparse.ArgumentParser()
    parser.add_argument("--gate", choices=["simulated", "arduino"], default="simulated",
                        help="arduino opens the real gate through the Arduino on GATE_SERIAL_PORT")
    args = parser.parse_args()
    if not settings.controller_api_key:
        raise SystemExit("CONTROLLER_API_KEY is required")
    gate = SimulatedGate()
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
    shown = None
    try:
        while True:
            try:
                shown = cycle(client, settings.controller_device_id, gate, shown)
            except Exception:
                print("Controller communication failed; no unconfirmed command executed")
            time.sleep(1)
    finally:
        if args.gate == "arduino":
            gate.close()


if __name__ == "__main__":
    main()
