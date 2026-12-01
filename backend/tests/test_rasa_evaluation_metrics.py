import copy
import pytest
from rasa.evaluation.evaluate import metrics, regression_gate


def test_metrics_include_absent_labels_without_dividing_by_zero():
    result = metrics([{'intent': 'unknown'}], ['unknown'])
    assert result['accuracy'] == 1
    assert result['classes']['share_sensitive'] == {'support': 0, 'correct': 0, 'f1': 0}
    assert result['confusion']['unknown']['unknown'] == 1


@pytest.mark.parametrize('rows,predictions', [([], []), ([{'intent': 'unknown'}], []),
    ([{'intent': 'unknown'}], ['made-up'])])
def test_metrics_refuse_empty_mismatched_or_invalid_predictions(rows, predictions):
    with pytest.raises(ValueError):
        metrics(rows, predictions)


def test_improved_total_does_not_compensate_for_more_false_risk():
    rows = [{'intent': 'unknown'}, {'intent': 'verify'}, {'intent': 'refuse'}]
    baseline = metrics(rows, ['unknown', 'doubt', 'doubt'])
    candidate = metrics(rows, ['transfer_money', 'verify', 'refuse'])
    assert candidate['accuracy'] > baseline['accuracy']
    assert not regression_gate(baseline, candidate)


def test_regression_gate_cannot_trade_away_risk_recall():
    baseline = metrics([{'intent': 'share_sensitive'}], ['share_sensitive'])
    candidate = copy.deepcopy(baseline)
    candidate['classes']['share_sensitive']['correct'] = 0
    assert not regression_gate(baseline, candidate)
    assert regression_gate(baseline, baseline)
