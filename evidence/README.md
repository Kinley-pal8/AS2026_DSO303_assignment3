# Evidence

| File | What it shows | Status |
| --- | --- | --- |
| `calculator-normal.csv` / `.pdf` | AWS Pricing Calculator: normal month, Singapore | **To add**: follow [`../docs/pricing-calculator-guide.md`](../docs/pricing-calculator-guide.md) |
| `calculator-exam.csv` / `.pdf` | AWS Pricing Calculator: exam month, Singapore | **To add** |
| `calculator-baseline.csv` | Assignment 2 design (before optimisation), for the savings | **To add** |
| [`cost-model-output.md`](cost-model-output.md) | Output of `scripts/cost_model.py`: every service, both profiles, both Regions | Done |
| [`price-sources.md`](price-sources.md) | Where each price came from and when it was checked | Done |
| [`latency-from-bhutan.txt`](latency-from-bhutan.txt) | Measured TCP connect time from Bhutan to Singapore, Mumbai and N. Virginia | Done |
| [`load-test-run1-t4g-micro.json`](load-test-run1-t4g-micro.json) | Load test run 1 (512 MB), measured by the client: 10 starts/s, 99 saves/s, 0 errors | Done |
| [`load-test-run2-after-fix.json`](load-test-run2-after-fix.json) | Load test run 2 (fix E, 1,769 MB) | Done |
| [`load-test-run1a-before-logging.json`](load-test-run1a-before-logging.json) | An earlier valid run 1, made before the Lambda REPORT lines were switched on. Renamed afterwards, so its internal label still says `run1-t4g-micro` | Done |
| [`cloudwatch-run1-t4g-micro.md`](cloudwatch-run1-t4g-micro.md), [`cloudwatch-run2-after-fix.md`](cloudwatch-run2-after-fix.md) | CloudWatch metrics, Logs Insights (cold starts, database connect time) and slow requests from the access log, for each run's window (written by `scripts/cloudwatch_summary.py`) | Done |
| [`cw-run1-dashboard.png`](cw-run1-dashboard.png), [`cw-run2-dashboard.png`](cw-run2-dashboard.png) | Dashboard screenshots for the same windows: run 1 21:45-21:53 UTC, run 2 22:21-22:29 UTC, 19 Nov 2026 | Done |
| [`az-failover.log`](az-failover.log) | Failure test 1: three forced RDS failovers, API outage ≤ 17 s (measured on the deployed platform, 19 Nov 2026) | Done |
| [`failure-test2-throttle-timeline.md`](failure-test2-throttle-timeline.md), [`failure-2-api.png`](failure-2-api.png), [`failure-2-lambda.png`](failure-2-lambda.png) | Failure test 2 (Lambda throttling): errors per 10 s, throttles, alarm history, and graphs rendered by CloudWatch with the fault marked | Done |
| [`failure-3-runs.md`](failure-3-runs.md) | Failure test 3 (marking pipeline): printed output of all three runs, with how to read them | Done |
| [`failure-3-run3-result.md`](failure-3-run3-result.md), [`failure-3-run3-queues.png`](failure-3-run3-queues.png), [`failure-3-run3-marker.png`](failure-3-run3-marker.png) | Failure test 3, run 3: the dead-letter queue holding run 2's message, and the DLQ alarm at 18:00:01 (its worker-down part is not valid; see the note in the file) | Done |
| [`failure-4-result.md`](failure-4-result.md) | Failure test 4 (deletion and PITR restore): timeline, measured RTO and RPO, and the item before deletion and after copy-back | Done |
