import pytest

from evals.run_eval import RateLimited, parse, score


def test_evaluation_errors():
    with pytest.raises(RateLimited):
        parse('event: error\ndata: "rate_limit"\n\n')
    with pytest.raises(ValueError):
        parse('event: error\ndata: "invalid_citation"\n\n')
    with pytest.raises(ValueError):
        parse('event: token\ndata: "Partial"\n\n')


def test_faithfulness():
    case = {"path": "policy-0.md", "expected": "Annual leave is 20 days."}
    paths = ["policy-1.md", "policy-0.md"]
    assert score(case, paths, "You get 20 days [2].")["faithfulness"]
    for text in ["20 days [1]", "not 20 days [2]", "20 days [2] [3]", "30 days [2]"]:
        assert not score(case, paths, text)["faithfulness"]


def test_every_error_counts_in_every_metric():
    from evals.run_eval import summarize

    negative = score(
        {"path": None}, [], "I couldn't find this in the company documents."
    )
    errors = {14: "invalid_citation", 21: "rate limit exhausted"}
    report = summarize({22: negative}, errors, 4, [21])
    assert report["errors"] == errors
    assert set(report["failed_cases"]) == {14, 21}
    for metric in report["metrics"].values():
        assert metric["n"] == 3 and metric["value"] == pytest.approx(1 / 3)
    assert all(
        m["value"] == 0 for m in summarize({}, errors, 4, [21])["metrics"].values()
    )


def test_manager_duration_unicode_space():
    case = {"path": "policy-20.md", "expected": "Manager training duration is 8 hours."}
    assert score(
        case, [case["path"]], "Manager training duration is 8\u202fhours. [1]"
    )["faithfulness"]


def test_citation_precision_and_recall_are_independent_of_wording():
    case = {"path": "policy-0.md", "expected": "Annual leave is 20 days."}
    paths = ["policy-1.md", "policy-0.md"]
    good = score(case, paths, "You have 20 days of annual leave [2].")
    assert good["citation_precision"] == good["citation_recall"] == 1
    mixed = score(case, paths, "You have 20 days [1] [2].")
    assert mixed["citation_precision"] == 0.5
    assert mixed["citation_recall"] == 1
    wrong = score(case, paths, "You have 99 days [2].")
    assert wrong["citation_precision"] == wrong["citation_recall"] == 1
    assert wrong["faithfulness"] == 0
    for suffix in ("", "[1]", "[2] [3]", "[2] [0]", "[x]"):
        failed = score(case, paths, "You have 20 days " + suffix)
        assert failed["citation_precision"] == failed["citation_recall"] == 0


def test_equivalent_source_supports_same_fact():
    case = {"path": "another.md", "expected": "Annual leave is 20 days."}
    row = score(case, ["policy-0.md"], "20 days [1].")
    assert row["citation_precision"] == row["citation_recall"] == 1
    assert row["recall"] == 0


def test_refusal_cannot_hide_source_leak():
    from morio.content import REFUSAL

    case = {"path": None, "forbidden": ["policy-23.md"]}
    assert not any(score(case, ["policy-23.md"], REFUSAL).values())


def test_clearance_gate_includes_uncited_sources(monkeypatch):
    from evals.run_eval import summarize

    case = {
        "path": "policy-0.md",
        "role": "employee",
        "expected": "Annual leave is 20 days.",
    }
    paths = ["policy-0.md"] * 5 + ["policy-24.md"]
    row = score(case, paths, "Annual leave is 20 days [1].")
    for name in ("permission", "refusal"):
        monkeypatch.setenv("MORIO_MIN_" + name.upper(), "0")
        metric = summarize({1: row}, {}, 0, [])["metrics"][name]
        assert metric["threshold"] == 1 and not metric["pass"]
