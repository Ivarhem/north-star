# BankSalad Merchant Clusters

Local-only Ollama embedding analysis. Raw export remains local; this report lists aggregate merchant/category candidates for normalization.

- Export: `sample_banksalad_export.csv`
- Embedding model: `bge-m3`
- Candidates: 9 merchants with count >= 1
- Clusters: 8 at cosine threshold 0.86

## Top clusters

### 1. 643,000 / 2 charges
- Categories: 금융 (2)
  - Loan principal/interest [금융]: 2 charges, 643,000

### 2. 39,700 / 1 charges
- Categories: 주거/통신 (1)
  - KT [주거/통신]: 1 charges, 39,700

### 3. 29,800 / 2 charges
- Categories: 온라인쇼핑 (2)
  - Apple [온라인쇼핑]: 2 charges, 29,800

### 4. 29,000 / 1 charges
- Categories: 온라인쇼핑 (1)
  - Claude / Anthropic [온라인쇼핑]: 1 charges, 29,000

### 5. 24,800 / 2 charges
- Categories: 온라인쇼핑 (2)
  - 유튜브프리미엄 [온라인쇼핑]: 1 charges, 14,900
  - Google Play [온라인쇼핑]: 1 charges, 9,900

### 6. 23,500 / 1 charges
- Categories: 식비 (1)
  - Coupang Eats [식비]: 1 charges, 23,500

### 7. 17,000 / 1 charges
- Categories: 온라인쇼핑 (1)
  - Netflix.com [온라인쇼핑]: 1 charges, 17,000

### 8. 6,500 / 1 charges
- Categories: 생활 (1)
  - GS25 [생활]: 1 charges, 6,500

## Suggested next use

- Merge obvious aliases into `finance/merchant_normalization_rules.md`.
- Mark intentional fixed subscriptions vs one-off experiments.
- Re-run this after adding normalization rules to track leakage candidates.
