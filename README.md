# Used phone price prediction

How much does a seller ask for a phone on Chợ Tốt? We use listings from the 5 November 2026 dataset to predict the first asking price (`gia_ban_dau`) in Vietnamese đồng (VND). We compare a median baseline, Random Forest, and XGBoost.

## Run the project

We tested the project with Python 3.13. Run these commands from the project folder on macOS or Linux.

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python src/end2end/train.py
```

On macOS, if XGBoost reports that `libomp.dylib` is missing, install the OpenMP library with `brew install libomp`.

The last command trains all three models on **9,827 listings** and prints one table of test scores. To train on **11,968 listings** and score the same test phones, run:

```bash
python src/end2end/train.py --option 11968
```

To change the default, set `training_option` to `"9827"` or `"11968"` in [the script config](src/end2end/config.json). This file also holds the paths to the prepared training and test CSVs. The notebooks read the original CSV through [the notebook config](src/train_config.json).

## Which listings do we use?

The original file has 14,038 rows. Four asking prices were blank and four were zero. We kept 14,030 listings with a positive asking price and split them by posting date (`thoi_gian_dang`). Each day belongs to one set.

| Set | File | Posting dates in 2026 | Rows |
| --- | --- | --- | ---: |
| Training | [9827prods.csv](data/9827prods.csv) | 5 Aug to 27 Oct | 9,827 |
| Validation | [2141valid.csv](data/2141valid.csv) | 28 Oct to 1 Nov | 2,141 |
| Test | [2062test.csv](data/2062test.csv) | 2 to 4 Nov | 2,062 |

The larger training option reads [11968prods.csv](data/11968prods.csv). It contains the training and validation rows together. Both options keep the model settings fixed and score the same 2,062 test listings.

## How do we compare the models?

- **Median baseline.** Find training listings with the same model, storage, and condition. If at least 10 match, use their median asking price. Otherwise, leave the guess empty.
- **Random Forest and XGBoost.** Use brand, model, storage, and condition. Both learn from `log(gia_ban_dau)` and convert each guess back to VND before scoring.

For each test phone, we compare the guess with the seller’s recorded asking price. **MAE** is the average size of the error in VND. **Coverage** is the share of test phones that get a guess. The script also prints RMSE, R², and median absolute percentage error.

### Example test results

With option `11968`, all three models gave a price for **1,077 of the same phones**. The **Shared MAE** column compares their errors on exactly those phones. The other MAE column uses every phone each model could price.

| Model | Phones priced out of 2,062 | MAE on phones priced (VND) | Shared MAE (VND) |
| --- | ---: | ---: | ---: |
| Median baseline | 1,077 | 1,366,211 | 1,366,211 |
| Random Forest | 2,062 | 1,594,293 | 1,324,937 |
| XGBoost | 2,062 | 2,283,823 | 1,948,479 |

## Follow the notebooks

In VS Code, choose `.venv` as the notebook kernel. Read the notebooks in this order to follow one listing from the CSV to a test prediction.

1. [Load data](src/load_data.ipynb) — read the CSV and check the columns.
2. [Split data](src/split_data.ipynb) — check the prices and make the three date groups.
3. [Median baseline](src/baseline.ipynb) — check one group’s median by hand.
4. [Metrics](src/metrics.ipynb) — calculate the five scores with a small example.
5. [Random Forest](src/random_forest.ipynb) — train the forest and read one prediction.
6. [XGBoost](src/xgboost.ipynb) — train the second tree model and compare all three on validation.
7. [Compare on the test set](src/compare_in_test_set.ipynb) — check how the extra 2,141 training rows change the errors and coverage.
