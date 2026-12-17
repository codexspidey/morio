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
