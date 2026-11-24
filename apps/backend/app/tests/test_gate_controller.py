from app.worker.controller import ArduinoGate, cycle


class FakeArduino:
    """Speaks the uno_alpr sketch's serial protocol; a stuck servo never reports the gate open."""

    def __init__(self, servo_works=True):
        self.servo_works = servo_works
        self.lines = [b"READY\r\n"]
        self.written = []
        self.closed = False

    def readline(self):
        return self.lines.pop(0) if self.lines else b""

    def write(self, data):
        self.written.append(data)
        if data == b"OPEN\n":
            self.lines += [b"ACK OPEN\r\n"] + ([b"GATE OPEN\r\n"] if self.servo_works else [])

    def reset_input_buffer(self):
        self.lines = []

    def flush(self):
        pass

    def close(self):
        self.closed = True


class FakeApi:
    def __init__(self, commands):
        self.commands = commands
        self.requests = []

    def request(self, method, path, json=None):
        self.requests.append((method, path, json and json["status"]))
        return self.commands if path == "gate-commands/pending" else {}


def gate_for(arduino):
    return ArduinoGate("COM9", ready_timeout=.2, open_timeout=.2, connect=lambda: arduino)


def test_a_gate_command_opens_the_gate_through_the_arduino():
    arduino = FakeArduino()
    api = FakeApi([{"id": "cmd-1", "passage_id": "p-1"}])
    cycle(api, "controller-01", gate_for(arduino))
    assert arduino.written == [b"OPEN\n"]
    assert [r for r in api.requests if r[0] == "POST" and "ack" in r[1]] == [
        ("POST", "gate-commands/cmd-1/ack", "acknowledged"), ("POST", "gate-commands/cmd-1/ack", "executed")]


def test_a_gate_the_arduino_does_not_report_open_is_reported_failed():
    api = FakeApi([{"id": "cmd-1", "passage_id": "p-1"}])
    cycle(api, "controller-01", gate_for(FakeArduino(servo_works=False)))
    assert [r[2] for r in api.requests if "ack" in r[1]] == ["acknowledged", "failed"]


def test_an_unreachable_arduino_fails_the_command_without_opening():
    def unplugged():
        raise OSError("could not open port 'COM9'")

    api = FakeApi([{"id": "cmd-1", "passage_id": "p-1"}])
    cycle(api, "controller-01", ArduinoGate("COM9", connect=unplugged))
    assert [r[2] for r in api.requests if "ack" in r[1]] == ["acknowledged", "failed"]
