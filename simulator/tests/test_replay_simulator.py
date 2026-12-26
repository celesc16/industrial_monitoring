import argparse

import pytest

import replay_simulator as sim


# ---------------------------------------------------------------------------
# puerta_abierta
# ---------------------------------------------------------------------------
class TestPuertaAbierta:
    def test_returns_base_outside_window(self):
        assert sim.puerta_abierta(5.0, 0.0) == 5.0
        assert sim.puerta_abierta(5.0, -1.0) == 5.0
        assert sim.puerta_abierta(5.0, 999.0) == 5.0

    def test_peaks_at_half_duration(self):
        base = 5.0
        duration = 30.0
        magnitude = 6.0

        peak = sim.puerta_abierta(
            base,
            duration / 2,
            duration_s=duration,
            magnitude_c=magnitude,
        )

        assert peak == pytest.approx(base + magnitude)

    def test_rises_then_recovers(self):
        base = 5.0
        duration = 30.0

        quarter = sim.puerta_abierta(base, duration * 0.25)
        half = sim.puerta_abierta(base, duration * 0.50)
        three_quarters = sim.puerta_abierta(base, duration * 0.75)

        assert base < quarter < half
        assert half > three_quarters > base


# ---------------------------------------------------------------------------
# corte_energia
# ---------------------------------------------------------------------------
class TestCorteEnergia:
    def test_suppresses_publication_during_window(self):
        assert sim.corte_energia(5.0, 0.0) is None
        assert sim.corte_energia(5.0, 5.0) is None
        assert (
            sim.corte_energia(5.0, sim.CORTE_ENERGIA_DURATION_S - 0.1)
            is None
        )

    def test_resumes_after_window(self):
        assert sim.corte_energia(5.0, sim.CORTE_ENERGIA_DURATION_S) == 5.0
        assert (
            sim.corte_energia(5.0, sim.CORTE_ENERGIA_DURATION_S + 10)
            == 5.0
        )

    def test_custom_duration(self):
        assert sim.corte_energia(5.0, 3.0, duration_s=10.0) is None
        assert sim.corte_energia(5.0, 9.9, duration_s=10.0) is None
        assert sim.corte_energia(5.0, 10.0, duration_s=10.0) == 5.0


# ---------------------------------------------------------------------------
# deriva_calibracion
# ---------------------------------------------------------------------------
class TestDerivaCalibracion:
    def test_returns_base_at_start(self):
        assert sim.deriva_calibracion(5.0, 0.0) == 5.0
        assert sim.deriva_calibracion(5.0, -3.0) == 5.0

    def test_grows_linearly_with_time(self):
        base = 5.0
        rate = 0.5

        first = sim.deriva_calibracion(base, 10.0, rate_c_per_s=rate)
        second = sim.deriva_calibracion(base, 20.0, rate_c_per_s=rate)

        assert first == pytest.approx(base + rate * 10.0)
        assert second == pytest.approx(base + rate * 20.0)
        assert second > first > base

    def test_grows_slowly_by_default(self):
        drift_after_100s = (
            sim.deriva_calibracion(5.0, 100.0) - 5.0
        )

        assert 0.0 < drift_after_100s < 10.0


# ---------------------------------------------------------------------------
# deshielo_anomalo
# ---------------------------------------------------------------------------
class TestDeshieloAnomalo:
    def test_returns_base_at_start(self):
        assert sim.deshielo_anomalo(5.0, 0.0) == 5.0

    def test_spike_inside_window(self):
        base = 5.0
        spike = sim.deshielo_anomalo(
            base,
            1.0,
            period_s=10.0,
            spike_duration_s=4.0,
            magnitude_c=5.0,
        )

        assert spike > base

    def test_base_outside_spike_window(self):
        base = 5.0
        value = sim.deshielo_anomalo(
            base,
            6.0,
            period_s=10.0,
            spike_duration_s=4.0,
            magnitude_c=5.0,
        )

        assert value == base

    def test_spikes_are_periodic(self):
        args = dict(period_s=10.0, spike_duration_s=4.0, magnitude_c=5.0)

        first_spike = sim.deshielo_anomalo(5.0, 1.0, **args)
        second_spike = sim.deshielo_anomalo(5.0, 11.0, **args)
        third_spike = sim.deshielo_anomalo(5.0, 21.0, **args)

        assert first_spike == pytest.approx(second_spike)
        assert second_spike == pytest.approx(third_spike)
        assert first_spike > 5.0

    def test_spike_decays_within_window(self):
        args = dict(period_s=10.0, spike_duration_s=4.0, magnitude_c=5.0)

        start = sim.deshielo_anomalo(5.0, 0.1, **args)
        end = sim.deshielo_anomalo(5.0, 3.9, **args)

        assert start > end > 5.0


# ---------------------------------------------------------------------------
# apply_scenario
# ---------------------------------------------------------------------------
class TestApplyScenario:
    def test_dispatches_each_scenario(self):
        base = 5.0

        assert sim.apply_scenario("puerta_abierta", base, 0.0) == base
        assert (
            sim.apply_scenario(
                "corte_energia", base, sim.CORTE_ENERGIA_DURATION_S
            )
            == base
        )
        assert sim.apply_scenario("deriva_calibracion", base, 0.0) == base
        assert sim.apply_scenario("deshielo_anomalo", base, 0.0) == base

    def test_corte_energia_returns_none_while_active(self):
        assert sim.apply_scenario("corte_energia", 5.0, 1.0) is None

    def test_unknown_scenario_raises(self):
        with pytest.raises(ValueError):
            sim.apply_scenario("no_existe", 5.0, 1.0)


# ---------------------------------------------------------------------------
# build_payload
# ---------------------------------------------------------------------------
class TestBuildPayload:
    def test_matches_sensor_reading_schema_keys(self):
        payload = sim.build_payload("SENSOR-001", 4.5)

        assert set(payload.keys()) == {
            "sensor_id",
            "temperature",
            "humidity",
            "door_open",
        }

    def test_uses_expected_types(self):
        payload = sim.build_payload("SENSOR-001", 4.567)

        assert payload["sensor_id"] == "SENSOR-001"
        assert isinstance(payload["temperature"], float)
        assert payload["temperature"] == 4.57
        assert payload["humidity"] is None

    def test_includes_humidity(self):
        payload = sim.build_payload("SENSOR-002", 4.0, 47.05)

        assert payload["humidity"] == 47.05

    def test_has_no_industrial_variables(self):
        payload = sim.build_payload("SENSOR-001", 4.5, 40.0)

        assert "vibration" not in payload
        assert "pressure" not in payload


# ---------------------------------------------------------------------------
# Detección de layout de CSV
# ---------------------------------------------------------------------------
class TestDetectCsvLayout:
    def test_header_with_names(self):
        rows = [
            ["timestamp", "temperature", "humidity"],
            ["0", "21.6", "40.7"],
        ]

        has_header, time_i, temp_i, hum_i = sim.detect_csv_layout(rows)

        assert has_header is True
        assert (time_i, temp_i, hum_i) == (0, 1, 2)

    def test_no_header_uses_positions(self):
        rows = [
            ["1", "7.50", "47.00"],
            ["4", "7.50", "47.00"],
        ]

        has_header, time_i, temp_i, hum_i = sim.detect_csv_layout(rows)

        assert has_header is False
        assert (time_i, temp_i, hum_i) == (0, 1, 2)

    def test_header_with_unusual_names(self):
        rows = [
            ["t", "temp_c", "rh"],
            ["0", "5.0", "40"],
        ]

        has_header, time_i, temp_i, hum_i = sim.detect_csv_layout(rows)

        assert has_header is True
        assert temp_i == 1
        assert time_i == 0
        assert hum_i is None

    def test_empty_rows_raise(self):
        with pytest.raises(ValueError):
            sim.detect_csv_layout([])


# ---------------------------------------------------------------------------
# read_csv_series
# ---------------------------------------------------------------------------
class TestReadCsvSeries:
    def test_header_csv_in_milliseconds(self, tmp_path):
        path = tmp_path / "normal.csv"
        path.write_text(
            "timestamp,temperature,humidity\n"
            "0,21.6,40.7\n"
            "3000,21.7,40.8\n"
            "6000,21.8,40.9\n",
            encoding="utf-8",
        )

        points = sim.read_csv_series(path)

        assert [p.timestamp_s for p in points] == [0.0, 3.0, 6.0]
        assert points[0].temperature == 21.6
        assert points[0].humidity == 40.7

    def test_headerless_csv_in_seconds(self, tmp_path):
        path = tmp_path / "2nd_experiment.csv"
        path.write_text(
            "1,7.50,47.00\n"
            "4,7.50,47.00\n"
            "7,7.60,47.10\n",
            encoding="utf-8",
        )

        points = sim.read_csv_series(path)

        assert [p.timestamp_s for p in points] == [0.0, 3.0, 6.0]
        assert points[-1].temperature == 7.6
        assert points[-1].humidity == 47.1

    def test_empty_csv_raises(self, tmp_path):
        path = tmp_path / "empty.csv"
        path.write_text("timestamp,temperature,humidity\n", encoding="utf-8")

        with pytest.raises(ValueError):
            sim.read_csv_series(path)


# ---------------------------------------------------------------------------
# parse_speed
# ---------------------------------------------------------------------------
class TestParseSpeed:
    @pytest.mark.parametrize(
        "value, expected",
        [
            ("x1", 1.0),
            ("x10", 10.0),
            ("x60", 60.0),
            ("X60", 60.0),
            ("10", 10.0),
            ("1.5", 1.5),
        ],
    )
    def test_valid_values(self, value, expected):
        assert sim.parse_speed(value) == expected

    @pytest.mark.parametrize("value", ["0", "-3", "rapido", ""])
    def test_invalid_values(self, value):
        with pytest.raises(argparse.ArgumentTypeError):
            sim.parse_speed(value)


# ---------------------------------------------------------------------------
# handle_command
# ---------------------------------------------------------------------------
class TestHandleCommand:
    def _clock(self):
        clock = sim.ReplayClock()
        clock.set(42.0)
        return clock

    def test_activates_scenario_for_sensor(self):
        scenarios = {}
        should_exit = sim.handle_command(
            "puerta_abierta SENSOR-001",
            ["SENSOR-001"],
            scenarios,
            self._clock(),
        )

        assert should_exit is False
        assert scenarios["SENSOR-001"].name == "puerta_abierta"
        assert scenarios["SENSOR-001"].start_elapsed_s == 42.0

    def test_defaults_to_first_sensor(self):
        scenarios = {}

        sim.handle_command(
            "corte_energia",
            ["SENSOR-001", "SENSOR-002"],
            scenarios,
            self._clock(),
        )

        assert "SENSOR-001" in scenarios

    def test_unknown_scenario_is_ignored(self):
        scenarios = {}

        sim.handle_command(
            "inventado SENSOR-001",
            ["SENSOR-001"],
            scenarios,
            self._clock(),
        )

        assert scenarios == {}

    def test_unknown_sensor_is_ignored(self):
        scenarios = {}

        sim.handle_command(
            "puerta_abierta SENSOR-999",
            ["SENSOR-001"],
            scenarios,
            self._clock(),
        )

        assert scenarios == {}

    def test_quit_returns_true(self):
        assert sim.handle_command(
            "q", ["SENSOR-001"], {}, self._clock()
        ) is True
        assert sim.handle_command(
            "salir", ["SENSOR-001"], {}, self._clock()
        ) is True

    def test_empty_line_does_nothing(self):
        assert sim.handle_command(
            "   ", ["SENSOR-001"], {}, self._clock()
        ) is False


# ---------------------------------------------------------------------------
# resolve_sensor_temperature
# ---------------------------------------------------------------------------
class TestResolveSensorTemperature:
    def test_without_scenario_returns_base_temperature(self):
        point = sim.SeriesPoint(0.0, 6.0, 50.0)

        assert sim.resolve_sensor_temperature(point, None) == 6.0

    def test_with_scenario_applies_transformation(self):
        point = sim.SeriesPoint(10.0, 6.0, 50.0)
        state = sim.ScenarioState(name="deriva_calibracion", start_elapsed_s=0.0)

        result = sim.resolve_sensor_temperature(point, state)

        assert result == pytest.approx(
            6.0 + sim.DERIVA_CALIBRACION_RATE_C_PER_S * 10.0
        )

    def test_corte_energia_suppresses(self):
        point = sim.SeriesPoint(5.0, 6.0, 50.0)
        state = sim.ScenarioState(name="corte_energia", start_elapsed_s=0.0)

        assert sim.resolve_sensor_temperature(point, state) is None


# ---------------------------------------------------------------------------
# estado de la puerta
# ---------------------------------------------------------------------------
class TestDoorState:
    def _door_at(self, scenario, elapsed_s):
        point = sim.SeriesPoint(100.0 + elapsed_s, 6.0, 50.0)
        state = sim.ScenarioState(name=scenario, start_elapsed_s=100.0)

        return sim.resolve_door_open(point, state)

    def test_closed_without_scenario(self):
        point = sim.SeriesPoint(0.0, 6.0, 50.0)

        assert sim.resolve_door_open(point, None) is False
        assert sim.build_payload("SENSOR-001", 4.5)["door_open"] is False

    def test_open_while_temperature_rises_then_closed(self):
        half = sim.PUERTA_ABIERTA_DURATION_S / 2

        assert self._door_at("puerta_abierta", 0.0) is True
        assert self._door_at("puerta_abierta", half - 1) is True
        assert self._door_at("puerta_abierta", half) is False
        assert self._door_at("puerta_abierta", half * 2) is False

    @pytest.mark.parametrize(
        "scenario",
        ["corte_energia", "deriva_calibracion", "deshielo_anomalo"],
    )
    def test_other_scenarios_keep_door_closed(self, scenario):
        assert self._door_at(scenario, 1.0) is False

    def test_replay_publishes_door_state(self, monkeypatch):
        published = []
        monkeypatch.setattr(
            sim,
            "publish",
            lambda client, sensor_id, payload: published.append(payload),
        )
        monkeypatch.setattr(sim, "console_loop", lambda *args: None)
        monkeypatch.setattr(
            sim,
            "resolve_door_open",
            lambda point, state: point.timestamp_s == 1.0,
        )

        sim.replay(
            [sim.SeriesPoint(float(t), 5.0, 45.0) for t in range(3)],
            ["SENSOR-001"],
            speed=1000.0,
        )

        assert [p["door_open"] for p in published] == [False, True, False]


# ---------------------------------------------------------------------------
# build_topic
# ---------------------------------------------------------------------------
def test_build_topic_matches_backend_subscription():
    assert sim.build_topic("SENSOR-001") == "sensores/SENSOR-001/datos"


class FakeMqttClient:
    """Cliente MQTT que responde como lo haría el broker."""

    def __init__(self, reason):
        self.reason = reason
        self.credentials = None
        self.stopped = False

    def username_pw_set(self, username, password):
        self.credentials = (username, password)

    def connect(self, broker, port, keepalive):
        pass

    def loop_start(self):
        if self.reason is not None:
            self.on_connect(self, None, None, self.reason)

    def loop_stop(self):
        self.stopped = True

    def disconnect(self):
        pass


class TestConnectMqtt:
    @pytest.fixture()
    def connect(self, monkeypatch):
        import paho.mqtt.client as mqtt

        def _connect(reason):
            client = FakeMqttClient(reason)
            monkeypatch.setattr(mqtt, "Client", lambda version: client)
            monkeypatch.setattr(sim, "CONNECT_TIMEOUT_S", 0.01)

            return client, lambda: sim.connect_mqtt("localhost", 1883)

        return _connect

    @staticmethod
    def _reason(name):
        from paho.mqtt.packettypes import PacketTypes
        from paho.mqtt.reasoncodes import ReasonCode

        return ReasonCode(PacketTypes.CONNACK, name)

    def test_sends_credentials(self, connect):
        client, run = connect(self._reason("Success"))

        assert run() is client
        assert client.credentials == (sim.MQTT_USERNAME, sim.MQTT_PASSWORD)

    def test_rejected_credentials_raise(self, connect):
        client, run = connect(self._reason("Not authorized"))

        with pytest.raises(ConnectionError, match="MQTT_PASSWORD"):
            run()

        assert client.stopped

    def test_no_answer_raises(self, connect):
        client, run = connect(None)

        with pytest.raises(ConnectionError, match="no respondió"):
            run()

        assert client.stopped
