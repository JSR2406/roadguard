from training.promotion_gate import gate

def test_pilot_blocked():
    r=gate({"test":{"ap50":.006129,"max_recall":.125,"ground_truth_boxes":8}})
    assert r["status"]=="blocked"
    assert len(r["reasons"])==5
    assert not r["roadSafetyValidated"] and not r["commercial_release_approved"]

def test_missing_and_nonfinite():
    assert gate({"test":{"ap50":float("nan"),"max_recall":1,"ground_truth_boxes":100}},True,True)["status"]=="blocked"
    assert gate({})["status"]=="blocked"

def test_good_metrics_require_review():
    report={"test":{"ap50":.8,"max_recall":.9,"ground_truth_boxes":200}}
    assert gate(report)["status"]=="blocked"
    r=gate(report,True,True)
    assert r["status"]=="internal_gate_passed_review_required"
    assert not r["commercial_release_approved"]
