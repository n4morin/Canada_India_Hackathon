"""How sure the model is about each contribution.

The explainable boosting half of the model is an average of 8 sub-models trained on
different samples of the data. We re-read each one for this patient: how many agree on the
direction of a factor, and how far apart they are. Nothing here changes the prediction.
Contributions come from the boosting model only; the risk figure is its average with the
logistic model.
"""
import copy
import math

import numpy as np
import risk  # the team's backend, already on the path

EBM = risk.model.ebm_
BAGS = len(EBM.bagged_intercept_)


def _view(scores):
    """The same model with different term scores, so eval_terms() reads those for this patient."""
    other = copy.copy(EBM)
    other.term_scores_ = scores
    return other


_BAG_VIEWS = [_view([term[b] for term in EBM.bagged_scores_]) for b in range(BAGS)]


def _confidence(points, agree, sd):
    if agree == BAGS and sd <= abs(points) / 2:
        return "High"
    return "Moderate" if agree >= BAGS - 1 else "Low"


def explain(record, top_n=10):
    X = risk.model.frame([record])
    row = X.iloc[0]
    names = list(EBM.term_names_)
    mean = EBM.eval_terms(X[risk.model.features])[0]
    per_bag = np.array([v.eval_terms(X[risk.model.features])[0] for v in _BAG_VIEWS])

    rows = []
    for i in np.argsort(-np.abs(mean))[:top_n]:
        parts = names[i].split(" & ")
        values = [row.get(p) for p in parts]
        recorded = not any(v is None or (isinstance(v, float) and math.isnan(v)) for v in values)
        if "has_ecg" in parts and row.get("has_ecg") == 0:
            recorded = False
        points = float(mean[i])
        agree = int(np.sum(np.sign(per_bag[:, i]) == np.sign(points)))
        sd = float(per_bag[:, i].std())
        rows.append({"factor": names[i], "label": risk.label(names[i]), "points": round(points, 3),
                     "low": round(float(per_bag[:, i].min()), 3), "high": round(float(per_bag[:, i].max()), 3),
                     "agree": agree, "bags": BAGS, "confidence": _confidence(points, agree, sd),
                     "recorded": recorded,
                     "value": round(float(values[0]), 2) if recorded and len(values) == 1 else None})

    logistic, ebm = (float(a[0]) for a in risk.model.predict_components(X))
    totals = per_bag.sum(axis=1) + np.asarray(EBM.bagged_intercept_)
    blends = (logistic + 1 / (1 + np.exp(-totals))) / 2
    return {"contributions": rows,
            "range": {"low": round(float(blends.min()), 4), "high": round(float(blends.max()), 4)},
            "components": {"logistic": round(logistic, 4), "ebm": round(ebm, 4)},
            "thresholds": risk.THRESHOLDS}
