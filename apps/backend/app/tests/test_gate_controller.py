from app.worker.controller import ArduinoGate, cycle, lcd_rows


class FakeArduino:
    """Speaks the arduino-gate sketch's serial protocol; a stuck servo never reports the gate open."""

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
        elif data.startswith(b"SHOW "):
            self.lines += [b"ACK SHOW\r\n"]

    def reset_input_buffer(self):
        self.lines = []

    def flush(self):
        pass

    def close(self):
        self.closed = True


class FakeApi:
    def __init__(self, commands, outcome=None):
        self.commands = commands
        self.outcome = outcome
        self.requests = []

    def request(self, method, path, json=None):
        self.requests.append((method, path, json and json["status"]))
        return {"gate-commands/pending": self.commands, "gate-decisions/latest": self.outcome}.get(path, {})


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


ACCEPTED = {"passage_id": 7, "plate": "KT 1234 US", "decision": "Diterima", "failure_type": None}


def test_the_lcd_shows_each_outcome_once_before_the_gate_opens():
    arduino = FakeArduino()
    gate = gate_for(arduino)
    api = FakeApi([{"id": "cmd-1", "passage_id": 7}], ACCEPTED)
    assert cycle(api, "controller-01", gate) == 7
    assert arduino.written == [b"SHOW KT 1234 US|DITERIMA\n", b"OPEN\n"]
    api.commands = []
    assert cycle(api, "controller-01", gate, shown=7) == 7
    assert len(arduino.written) == 2


def test_lcd_rows_name_the_outcome_and_fit_the_display():
    assert lcd_rows({**ACCEPTED, "decision": "Ditolak"}) == ("KT 1234 US", "DITOLAK")
    assert lcd_rows({"plate": None, "decision": None, "failure_type": "NO_PLATE_FOUND"}) == ("Pelat ?", "GAGAL BACA")
    assert lcd_rows({"plate": "A|B\nC" + "X" * 20, "decision": "Diterima"})[0] == "ABC" + "X" * 13


def test_an_lcd_that_does_not_answer_still_lets_the_gate_open():
    arduino = FakeArduino()
    arduino_write = arduino.write
    arduino.write = lambda data: None if data.startswith(b"SHOW ") else arduino_write(data)
    api = FakeApi([{"id": "cmd-1", "passage_id": 7}], ACCEPTED)
    cycle(api, "controller-01", gate_for(arduino))
    assert [r[2] for r in api.requests if "ack" in r[1]] == ["acknowledged", "executed"]
