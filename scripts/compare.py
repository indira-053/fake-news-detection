"""Benchmark four lightweight classifiers on the trained model's exact ISOT split."""

import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC

from train import NAMES, ROOT, SEED, load_corpus, make_split


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--artifact-dir", type=Path, default=ROOT / "artifacts")
    args = parser.parse_args()
    saved_metrics = json.loads((args.artifact_dir / "metrics.json").read_text())
    bundle = joblib.load(args.artifact_dir / "pipeline.joblib")
    bodies, groups, labels, _, checksums = load_corpus(args.data_dir)
    if checksums != saved_metrics["input_sha256"] or SEED != saved_metrics["seed"]:
        parser.error("The CSVs or split seed differ from the saved training run. Train first.")
    train, _, test = make_split(labels, groups)
    vectorizer = bundle["pipeline"].named_steps["tfidf"]
    print("Transforming the training and held-out articles with the saved vocabulary.", flush=True)
    x_train = vectorizer.transform(bodies[train])
    x_test = vectorizer.transform(bodies[test])
    predictions = {}
    deployed = "Logistic Regression"
    predictions[deployed] = bundle["pipeline"].named_steps["classifier"].predict(x_test)
    estimators = {
        "Multinomial Naive Bayes": MultinomialNB(alpha=0.1),
        "Linear SVM": LinearSVC(C=1.0, class_weight="balanced", random_state=SEED, max_iter=2000),
        "Random Forest": RandomForestClassifier(
            n_estimators=48, max_depth=20, max_samples=0.65, class_weight="balanced",
            n_jobs=2, random_state=SEED,
        ),
    }
    for name, estimator in estimators.items():
        print(f"Training {name}.", flush=True)
        estimator.fit(x_train, labels[train])
        predictions[name] = estimator.predict(x_test)
    votes_real = np.sum(list(predictions.values()), axis=0)
    predictions["Four-model majority vote"] = (votes_real > 2).astype(int)
    results = []
    for name, predicted in predictions.items():
        scores = classification_report(labels[test], predicted, labels=[0, 1], target_names=NAMES,
                                       output_dict=True, zero_division=0)
        results.append({
            "name": name,
            "accuracy": float(accuracy_score(labels[test], predicted)),
            "macro_f1": float(f1_score(labels[test], predicted, average="macro")),
            "confusion_matrix": confusion_matrix(labels[test], predicted, labels=[0, 1]).tolist(),
            "class_metrics": {cls: scores[cls] for cls in NAMES},
        })
    comparison = {
        "dataset": saved_metrics["dataset"],
        "test_count": len(test),
        "class_order": NAMES,
        "deployed_model": deployed,
        "scope": "Same-corpus predictions with abstention disabled for every model; the dashboard uses the saved logistic regression with abstention.",
        "tie_break": "Two real and two fake votes resolve to fake (class zero) in this offline benchmark.",
        "ensemble_ties": int((votes_real == 2).sum()),
        "models": results,
    }
    with NamedTemporaryFile("w", dir=args.artifact_dir, encoding="utf-8", delete=False) as f:
        json.dump(comparison, f, indent=2)
        f.write("\n")
    Path(f.name).replace(args.artifact_dir / "comparison.json")
    for result in results:
        print(f"{result['name']}: accuracy {result['accuracy']:.4f}, macro-F1 {result['macro_f1']:.4f}")


if __name__ == "__main__":
    main()
