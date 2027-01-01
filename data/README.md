# Synthetic data

**Everything here is invented.** The retailer is fictional and no row describes a real sale.

| File | Content |
|---|---|
| `saudi_retail_SYNTHETIC.csv` | 10,000 rows, January 2025 to December 2026, amounts in SAR |
| `planted_anomalies.csv` | The anomalies hidden in it: one revenue drop, one expense spike, 25 abnormal transactions. Used to test Phase 3 |

It also contains missing values and 15 duplicate rows on purpose. Regenerate (same seed, same output):

```bash
cd backend && python -m app.services.demo_data ../data
```
