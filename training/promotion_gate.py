"""Conservative promotion gate for the existing research detector.
Passing internal metrics is not sufficient for road-safety or commercial approval.
"""
import json,math
from pathlib import Path

def gate(report,license_reviewed=False,independent_evaluation=False):
    reasons=[]
    test=report.get("test",{})
    for key,minimum in (("ap50",.5),("max_recall",.7),("ground_truth_boxes",100)):
        value=test.get(key)
        if not isinstance(value,(int,float)) or isinstance(value,bool) or not math.isfinite(value) or value<minimum:
            reasons.append(f"{key}_below_internal_gate")
    if license_reviewed is not True:reasons.append("source_license_review_pending")
    if independent_evaluation is not True:reasons.append("independent_evaluation_pending")
    return {"status":"blocked" if reasons else "internal_gate_passed_review_required","reasons":reasons,"roadSafetyValidated":False,"commercial_release_approved":False}

def main():
    root=Path("data/rdd_india_pilot/artifacts")
    report=json.loads((root/"metrics.json").read_text(encoding="utf-8"))
    result=gate(report)
    print(json.dumps(result,indent=2))
    (root/"promotion-gate.json").write_text(json.dumps(result,indent=2),encoding="utf-8")

if __name__=="__main__":main()
