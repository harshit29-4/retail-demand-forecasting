# Data quality report

Created by `run_pipeline.py`. Stores: CA_1, CA_2, CA_3, CA_4, TX_1, TX_2, TX_3, WI_1, WI_2, WI_3.

## Checks

| Check (should be 0) | Found | Result |
| --- | --- | --- |
| Units in database minus units in raw file | 0 | pass |
| Missing calendar dates | 0 | pass |
| Missing days in a product-store series | 0 | pass |
| Duplicate product, store and day rows | 0 | pass |
| Duplicate product, store and week prices | 0 | pass |
| Duplicate product keys | 0 | pass |
| Stores listed with more than one state | 0 | pass |
| Negative or blank quantities | 0 | pass |
| Zero, negative or blank prices | 0 | pass |
| Sales rows with an unknown product or store | 0 | pass |
| Units sold in weeks with no price | 0 | pass |

## Reviewed and decided

| Finding | Count | Decision |
| --- | --- | --- |
| Product-store series with a price below $0.50 at some point | 172 | Accept. Price does not feed the simple forecasts. Review before building price features |
| Series with a price below 20% of their usual price | 42 | Flag. Review before building price features |
| Largest units for one product in one day | 763 | Accept. No evidence that it is an error |
| Units sold on the five Christmas Days | 77 | Accept. Stores are effectively closed, so that week is lower |
