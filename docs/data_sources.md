# Data sources

## Main dataset: M5 Forecasting Accuracy (Walmart)

| Field | Value |
|---|---|
| Source | https://zenodo.org/records/12636070 |
| DOI | 10.5281/zenodo.12636070 |
| Original | https://www.kaggle.com/competitions/m5-forecasting-accuracy/data |
| Published on Zenodo | 3 July 2024 |
| License shown on Zenodo | CC BY 4.0 |
| File | `m5-forecasting-accuracy.zip`, 48,009,163 bytes |
| MD5 | `86f57416a314197f40a17cc6fc60cbb4` |
| Record details checked | 16 December 2026 |
| Downloaded on | 16 December 2026, checksum matches |

**License note:** the two sources disagree. The Zenodo copy says CC BY 4.0, but [Kaggle's competition rules](https://www.kaggle.com/competitions/m5-forecasting-accuracy/rules) limit the data to non-commercial use, including academic research and education. We follow the stricter one: use it for learning and a portfolio, do not sell anything built on it, and do not upload the raw files.

### Files in `data/raw/m5/`

| File | Contents | Rows | MD5 |
|---|---|---|---|
| `sales_train_evaluation.csv` | Daily units per product and store, 1,941 days | 30,490 | `b806dfc9f30a745102b708c09951f6aa` |
| `sales_train_validation.csv` | The same, 28 days shorter. Not used | 30,490 | `26a366a25beb57b0a8f4c7b148758f94` |
| `sell_prices.csv` | Weekly price per product and store | 6,841,121 | `08c591caa99e55daf3e0ccac913f7c85` |
| `calendar.csv` | Dates, Walmart weeks, events, SNAP days | 1,969 | `3ffeab2991b0c8e861d008b39ea4c95c` |
| `sample_submission.csv` | Competition template. Not used | 60,980 | `c281a69d7c011274899d92020a66e25b` |

The full dataset has 3,049 products in 10 stores (30,490 series). FOODS has 1,437 products and 14,370 series. Row counts exclude the header.

## Companion dataset: FreshRetailNet-50K

| Field | Value |
|---|---|
| Source | https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K |
| License | CC BY 4.0, stated as ready for commercial and non-commercial use |
| Size | 115 MB, 4,850,000 rows, 50,000 product-store series |
| Dates | 28 March to 25 June 2024 for training, then a 7-day evaluation set |
| Why we need it | Discount, promotion activity flag and hourly out-of-stock status |
| Limits | Only 90 days, fresh food in 18 Chinese cities, sales scaled by a hidden factor, no product names |
| Downloaded on | 16 December 2026, both checksums match |
| `train.parquet` SHA-256 | `6706832db892bbae4969c19d87e07975d2543d2ba7d7d4756360654785de5a3d` (4,500,000 rows) |
| `eval.parquet` SHA-256 | `1b118840664280c6b88bffc84c80ee1f54c05d911e354b7599e5da10995e960e` (350,000 rows) |

Never merge it with M5. It answers separate questions.

## Alternatives considered

| Dataset | Strength | Why it is not the main choice |
|---|---|---|
| [FreshRetailNet-LT](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-LT) | Same fields as the 50K version, about a year per series | Still too short for yearly seasonality, and its technical report was not published when checked |
| [Dominick's](https://www.chicagobooth.edu/research/kilts/research-data/dominicks) | Weekly prices, profit and promotions for 3,500+ products | Academic research only, 1990s data, and older files that need heavy cleaning |
| Kaggle "retail store inventory" datasets | Contain inventory columns | Synthetic, so findings would describe a generator and not real shoppers |
| [Favorita grocery sales](https://www.kaggle.com/competitions/store-sales-time-series-forecasting) | Real promotion field and holidays | Needs a Kaggle login. The current version is by product family, not by product |
| [dunnhumby Breakfast at the Frat](https://www.dunnhumby.com/source-files/) | 156 weeks of sales and promotion data | Only a small set of products. Backup source for promotions |
