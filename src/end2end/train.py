"""Train three price models and print their scores on the same test file."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import TransformedTargetRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder
from xgboost import XGBRegressor


GROUP_COLUMNS = ["dong_may", "dung_luong", "tinh_trang"]
FEATURES = ["hang", *GROUP_COLUMNS]
TARGET = "gia_ban_dau"


def load_listings(path):
    """Read the phone details and the first asking price from a prepared CSV."""
    rows = pd.read_csv(
        path, encoding="utf-8-sig", usecols=["list_id", *FEATURES, TARGET],
        dtype={"list_id": "string"},
    ).set_index("list_id")
    if rows.empty or rows.index.hasnans or not rows.index.is_unique:
        raise ValueError(f"{path.name} needs at least one row and a unique ID for each listing.")
    prices = pd.to_numeric(rows[TARGET], errors="raise")
    if not (np.isfinite(prices) & prices.gt(0)).all():
        raise ValueError(f"Each {TARGET} in {path.name} must be a finite price above zero.")
    rows[TARGET] = prices
    return rows


def predict_baseline(train, test_details):
    groups = train.groupby(GROUP_COLUMNS)[TARGET]
    table = groups.agg(train_count="count", predicted_vnd="median")
    supported = table.loc[table["train_count"] >= 10, "predicted_vnd"]
    return test_details.join(supported, on=GROUP_COLUMNS)["predicted_vnd"]


def train_and_predict(train, test_details):
    """Use the same features, log prices, and tree settings as the notebooks."""
    predictions = pd.DataFrame(index=test_details.index)
    predictions["Median baseline"] = predict_baseline(train, test_details)
    models = {
        "Random Forest": RandomForestRegressor(
            n_estimators=100, min_samples_leaf=2, random_state=42, n_jobs=2,
        ),
        "XGBoost": XGBRegressor(
            objective="reg:squarederror", n_estimators=250, learning_rate=0.10,
            max_depth=5, tree_method="hist", random_state=42, n_jobs=2,
        ),
    }
    for name, tree_model in models.items():
        encoder = OneHotEncoder(handle_unknown="ignore")
        model = TransformedTargetRegressor(
            regressor=make_pipeline(encoder, tree_model),
            func=np.log, inverse_func=np.exp,
        )
        model.fit(train[FEATURES], train[TARGET])
        predictions[name] = model.predict(test_details)
    return predictions


def evaluate_prices(actual, predicted):
    """Score guesses in VND. A missing guess only counts towards coverage."""
    if not actual.index.equals(predicted.index):
        raise ValueError("Actual prices and guesses must have the same listing IDs in order.")
    covered = predicted.notna()
    prices = actual[covered]
    guesses = predicted[covered].astype(float)
    if not (np.isfinite(guesses) & guesses.gt(0)).all():
        raise ValueError("Each guess must be missing or a finite price above zero.")
    errors = (guesses - prices).abs()
    return {
        "Predictions": len(guesses),
        "Coverage (%)": 100 * covered.mean(),
        "MAE (VND)": errors.mean(),
        "RMSE (VND)": np.sqrt((errors ** 2).mean()),
        "R²": r2_score(prices, guesses) if prices.nunique() > 1 else np.nan,
        "Median abs error (%)": (100 * errors / prices).median(),
    }


def main(config_path, option=None):
    config = json.loads(config_path.read_text(encoding="utf-8"))
    training_files = config["training_files"]
    option = str(config["training_option"] if option is None else option)
    if option not in training_files:
        raise ValueError(f"Choose a training option from {', '.join(training_files)}.")

    train = load_listings(config_path.parent / training_files[option])
    test = load_listings(config_path.parent / config["test_file"])
    if not train.index.intersection(test.index).empty:
        raise ValueError("The training and test files contain the same listing ID.")

    predictions = train_and_predict(train, test[FEATURES])
    actual = test[TARGET]
    scores = {name: evaluate_prices(actual, predictions[name]) for name in predictions}
    results = pd.DataFrame.from_dict(scores, orient="index")
    # Compare all three models on the phones that they all priced.
    shared = predictions.dropna()
    results["Shared MAE (VND)"] = shared.sub(actual.loc[shared.index], axis=0).abs().mean()
    print(f"Training option {option} | {len(train):,} training listings | "
          f"{len(test):,} test listings | {len(shared):,} shared predictions per model")
    print(results.to_string(float_format="{:,.3f}".format, na_rep="N/A"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("config.json"))
    parser.add_argument("--option", help="Use this training option for one run.")
    args = parser.parse_args()
    main(args.config, args.option)
