# Pegility | Stage 2 starter files

Add these files to the existing Pegility project, keeping your existing README.md.

1. From the Pegility directory, run `python src/baseline.py` to reconcile the dated public reserve disclosure.
2. Run `python -m unittest discover -s tests -v` to test the baseline.
3. Review `docs/data_dictionary.md`. The next milestone is a hand-checked daily cash-flow ledger using the synthetic issuer and redemption path.

The current stage is a data ingestion and baseline validation milestone, not a completed stress engine. No third-party Python packages are required. The historical USDC data are public, not live and not ready to simulate without additional assumptions.

Expected reserve total: USD 77,123,668,726. Reported circulation: USD 77,047,590,794. The disclosed reserve difference is USD 76,077,932.

For the synthetic case, manually check Day 1: with no security sale assumed in this particular test, USD 15m can be paid against USD 30m of demand. USD 15m remains overdue under a same-day deadline. Day 2: USD 20m matures, the outstanding USD 15m is paid, and cash closes at USD 5m. The model must preserve the historical deadline breach. This is a proposed acceptance case, not an already implemented simulation.
