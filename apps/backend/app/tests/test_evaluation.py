import pytest
from app.evaluation import system_metrics


def crossing(expected="Ditolak", actual="Ditolak", displayed="2026-11-09T00:00:01Z"):
    return {"expected_decision": expected, "actual_decision": actual,
            "captured_at": "2026-11-09T00:00:00Z", "displayed_at": displayed}


def test_failure_and_missing_latency_stay_in_denominator():
    metrics = system_metrics([crossing(), crossing(actual="Diterima"),
                              crossing(actual="unreadable", displayed="")])
    assert metrics["decision_accuracy"] == 1/3
    assert metrics["decision_coverage"] == 2/3
    assert metrics["false_authorizations"] == 1
    assert metrics["false_authorization_rate"] == 1/3
    assert metrics["latency_coverage"] == 2/3
    assert metrics["under_2000_ms"] == 2/3
    assert metrics["p95_latency_ms"] == 1000


def test_latency_distribution_and_empty_data():
    metrics = system_metrics([crossing(displayed=f"2026-11-09T00:00:0{i}Z") for i in range(1, 6)])
    assert metrics["p50_latency_ms"] == 3000
    assert metrics["p95_latency_ms"] == 5000
    assert metrics["mean_latency_ms"] == 3000
    assert system_metrics([])["p95_latency_ms"] is None
    assert system_metrics([crossing(expected="Diterima", actual="Diterima")])["false_authorization_rate"] is None


@pytest.mark.parametrize("displayed", ["2026-11-08T23:59:59Z", "2026-11-09T00:00:01"])
def test_invalid_latency_is_not_reported_as_success(displayed):
    with pytest.raises(ValueError):
        system_metrics([crossing(displayed=displayed)])
