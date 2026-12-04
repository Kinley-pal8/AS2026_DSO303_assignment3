# Failure tests

There are four scenarios. Each one has the expected impact, how to cause it in the Learner Lab, what to measure against the targets (**RPO 5 minutes**, **RTO 1 hour**) and the fix.

Run them with the stack deployed in the Learner Lab (see [`load-test.md`](load-test.md)). Keep the load test's autosave phase running during tests 1 and 2, so there is real traffic to lose:

```bash
python3 scripts/load_test.py run --label failure-bg --duration 900 &   # 15 min of autosave traffic
```

Record the measured values in each "Result" row and save the output and screenshots in `evidence/`.

**Tests 2-4 are automated** by [`../scripts/failure_tests.py`](../scripts/failure_tests.py) (`test2`, `test3`, `test4`). Each run causes the fault, records a timestamped timeline, measures recovery, and saves `evidence/failure-<n>-result.md`. It also saves CloudWatch graphs rendered by AWS (`evidence/failure-<n>-*.png`), each with a vertical line marking when the fault started and ended.

---

## Test 1: Loss of an Availability Zone (database failover)

| | |
| --- | --- |
| **Scenario** | AZ A fails while students are autosaving. In the lab this is simulated by forcing the RDS primary to fail over to the standby in AZ B (an AZ cannot be switched off in AWS). |
| **Expected impact** | DynamoDB, S3, SQS and Lambda are unaffected because they are multi-AZ. RDS is unavailable for about 60-120 s while the standby is promoted: exam starts and result pages return 503 and retry. **Autosave keeps working** because it uses DynamoDB. |
| **How to run** | `scripts/simulate-az-failover.sh` (runs `aws rds reboot-db-instance --force-failover` and polls `/api/health?deep=1` every 2 s) |
| **Measure** | **RTO:** seconds from the first 503 to the first 200 on the deep health check (the script logs both). **RPO:** autosave errors in the background run (`evidence/load-test-failure-bg.json`) and the RDS `Multi-AZ` event log showing a synchronous standby, which means no committed transactions are lost. |
| **Pass if** | Database back in under 5 minutes, which is far under the 1-hour RTO; autosave error rate under 1%. |
| **Fix if it fails** | Use RDS Proxy (production profile): it holds client connections during failover and cuts reconnect time. Make the browser retry exam starts with backoff. |
| **Result (measured 19 Nov 2026, 3 runs)** | API outage **≤ 16 s, ≤ 14 s, ≤ 17 s** (last successful to first successful health check): one request timed out and 1-2 returned 503, then recovery was automatic. The primary moved us-east-1b → 1a → 1b → 1a. **RTO met** (17 s against 1 hour). **RPO met**: synchronous standby, so no committed data lost; autosave uses DynamoDB and was not affected. Full timeline: [`../evidence/az-failover.log`](../evidence/az-failover.log) |

## Test 2: Lambda throttling (compute limit reached)

| | |
| --- | --- |
| **Scenario** | The API function hits its concurrency limit. This happens if the account limit is too low, or if another function uses up the shared pool. It is simulated by limiting the function to 2 concurrent executions. |
| **Expected impact** | API Gateway returns 503 for requests over the limit. The browser marks saves "Offline - retrying", keeps answers in `localStorage` and resends them on the next 30-second autosave, so answers are delayed, not lost. The new `api-throttles` alarm fires. |
| **How to run** | `aws lambda put-function-concurrency --function-name uniexam-prod-api --reserved-concurrent-executions 2`, wait 3 minutes, then `aws lambda delete-function-concurrency --function-name uniexam-prod-api` |
| **Measure** | Error rate and p95 latency in the background run during the throttle window; the `Throttles` metric; time from removing the limit until errors stop (**RTO**), read from the 10-second timeline written by `scripts/failure_timeline.py`. **RPO:** the oldest unsaved answer is at most the throttle duration plus 30 s, and the copy in `localStorage` covers it. |
| **Pass if** | Recovery under 1 minute after the limit is removed; the alarm fired; no data lost once retries succeed. |
| **Fix** | A `Throttles` alarm (added in A3); request a higher account concurrency quota before exam week; reserve concurrency for `api` so background workers cannot starve it. |
| **Result (measured 4 Dec 2026)** | The limit of 2 was set at 16:58:41 and removed at 17:01:42 UTC, while 300 students autosaved at about 100 requests per second. **During the fault, 36-40% of requests got HTTP 503**, and the other 60% were still served by the 2 allowed environments. Lambda recorded 655, 2,249, 2,305 and 1,647 throttles per minute. **The `api-throttles` alarm fired at 16:59:36**, 55 s after the fault started, and returned to OK at 17:03:36. **RTO: under 10 s.** The last errors are in the 17:01:40 bin, and every bin after the limit was removed is 0%. **RPO: no answers lost.** Each autosave sends the student's full answer set, so the first successful save after the fault stores everything the failed ones carried. The longest window in which the server lacked a student's latest answers was the 3-minute fault, within the 5-minute RPO, and the browser keeps them in `localStorage` meanwhile. Overall, 6,856 of 47,499 requests failed (14.4%). Evidence: [`../evidence/failure-test2-throttle-timeline.md`](../evidence/failure-test2-throttle-timeline.md), [`../evidence/failure-2-api.png`](../evidence/failure-2-api.png), [`../evidence/failure-2-lambda.png`](../evidence/failure-2-lambda.png) |

## Test 3: Marking pipeline failure (bad message and worker down)

| | |
| --- | --- |
| **Scenario** | The marker cannot process submissions, because of a bug or because the database is unavailable to it. It is simulated in two steps: (a) stop the worker by setting its concurrency to 0 while students submit; (b) send a malformed message. |
| **Expected impact** | (a) Submissions wait in the `marking` queue; students are unaffected because submit returns immediately; results are delayed. (b) The bad message fails 5 times, moves to the dead-letter queue and raises the DLQ alarm; other messages carry on. This takes about 15 minutes, because each of the 5 receives waits for the 180-second visibility timeout. |
| **How to run** | `python3 scripts/failure_tests.py test3`. (a) It disables the marker's SQS trigger, so the worker stops and the queued messages are left untouched. Then 50 students submit, it waits 2.5 minutes, and re-enables the trigger. (b) It sends `{"bad": true}` to the `marking` queue and waits for the message to reach the DLQ. |
| **Measure** | `ApproximateNumberOfMessagesVisible` and `ApproximateAgeOfOldestMessage` on the queue; time from re-enabling the worker to the queue reaching 0 (**RTO for marking**); messages in the DLQ. **RPO:** count the results rows against the submissions, which should be equal (no submission lost). |
| **Pass if** | Every queued submission is marked after recovery; the bad message is in the DLQ and its alarm fired; marking resumes within minutes. |
| **Fix** | DLQ redrive after fixing the bug (`aws sqs start-message-move-task`); marking is idempotent, so redrive is safe. |
| **Result (measured 4 Dec 2026, 3 runs)** | **(a) Worker down (run 1).** The worker was stopped at 17:24:25 UTC. **50/50 submissions were still accepted** (HTTP 200), so students were unaffected, and **0 were marked during the fault**. The queue held **3,041 messages**, most of them submissions that had accumulated while the marker Lambda was inactive (below). The worker was restarted at 17:26:58, and **all 50 submissions were marked 40 s later**, despite the backlog ahead of them. **(b) Malformed message (runs 2 and 3).** Each run found the previous run's malformed message in the dead-letter queue with a receive count of 6 (5 failed deliveries plus the check), and the other messages were processed normally. **The `marking-dlq-not-empty` alarm fired at 18:00:01**, when run 2's message arrived. **RTO for marking: 40 s** after recovery. **RPO: 0.** Results matched submissions (50/50) in every run; nothing was lost, only delayed. Runs 2 and 3 did not stop the worker in time (Lambda reports the trigger as `Disabled` while running pollers finish), so their part (a) is not counted; the script now waits 60 s. **Extra finding:** a VPC Lambda with no invocations for about 14 days becomes *Inactive*, and API requests failed with HTTP 500 until it was reactivated (16:56 UTC). In production, normal-month traffic keeps the API active, but a quiet worker could go inactive. A weekly scheduled invocation of each VPC Lambda prevents it, and the existing `marking-backlog` alarm (oldest message over 10 minutes) detects it. Evidence: [`../evidence/failure-3-runs.md`](../evidence/failure-3-runs.md), and for run 3 (dead-letter message and alarm) [`../evidence/failure-3-run3-result.md`](../evidence/failure-3-run3-result.md), [`../evidence/failure-3-run3-queues.png`](../evidence/failure-3-run3-queues.png) and [`../evidence/failure-3-run3-marker.png`](../evidence/failure-3-run3-marker.png) |

## Test 4: Accidental data deletion (point-in-time restore)

| | |
| --- | --- |
| **Scenario** | An operator or a bug deletes live attempts in DynamoDB (for example `delete-item` on the wrong key, or a bad script). |
| **Expected impact** | The affected students' saved answers vanish from the server. The browser still has its `localStorage` copy, but other devices do not. Nothing fails over automatically, so this tests the backup and restore path. |
| **How to run** | 1. Note the time T. 2. Delete one attempt: `aws dynamodb delete-item --table-name uniexam-prod-attempts --key '{"attempt_id":{"S":"<exam_id>#<student_sub>"}}'`. 3. Restore: `aws dynamodb restore-table-to-point-in-time --source-table-name uniexam-prod-attempts --target-table-name uniexam-prod-attempts-restored --restore-date-time <T>`. 4. Wait: `aws dynamodb wait table-exists --table-name uniexam-prod-attempts-restored`. 5. Copy the item back with `get-item` and `put-item`. |
| **Measure** | **RTO:** time from starting the restore to the table being ACTIVE, plus copying the item back. **RPO:** PITR restores to any second in the last 35 days, so data loss is only what was written between T and the deletion. |
| **Pass if** | Restore plus copy-back takes under 1 hour; the restored item has the answers saved before T. |
| **Fix** | Already designed: PITR on DynamoDB and RDS, plus AWS Backup. Also: deny `dynamodb:DeleteItem` and `DeleteTable` to humans in production through IAM, and turn on table deletion protection. |
| **Result (measured 4 Dec 2026)** | Point-in-time recovery was confirmed ENABLED on `uniexam-prod-attempts`. A student saved answers, and **the attempt was deleted at 17:52:37 UTC** (restore point 17:52:32). The item was confirmed gone from the live table. PITR can only restore to a time older than its latest restorable time, which runs about 5 minutes behind, so **the restore could start 301 s later** (17:57:38). **The restored table was ACTIVE after 200 s** (3.3 min). The item was copied back, and was **identical to the item before deletion**. The student's next autosave returned HTTP 200, and the temporary table was deleted. **RTO: 8.3 min** from deletion to the data back in the live table (5 min waiting for PITR, 3.3 min restoring, then a 1-second copy), far inside 1 hour. **RPO: 0 s for this attempt.** In general, only writes made between the chosen restore point and the deletion would need replaying (5 s here). Evidence: [`../evidence/failure-4-result.md`](../evidence/failure-4-result.md) |

Delete the restored table afterwards: `aws dynamodb delete-table --table-name uniexam-prod-attempts-restored`.

---

## Summary against the targets

| Test | Expected RTO | Expected RPO | Measured RTO | Measured RPO | Meets target? |
| --- | --- | --- | --- | --- | --- |
| 1 AZ / DB failover | 1-2 min | 0 (synchronous standby) | **≤ 17 s** | **0** | **Yes** |
| 2 Lambda throttling | < 1 min after the limit is removed | 0 (browser retries) | **< 10 s** | **0 lost** (server behind by at most the 3-min fault) | **Yes** |
| 3 Marking failure | Minutes (queue drain) | 0 (durable queue + DLQ) | **40 s** after the worker restarted | **0 lost** (50/50 marked) | **Yes** |
| 4 Accidental deletion | 10-30 min (PITR restore) | Seconds | **8.3 min** | **0 s** (restore point 5 s before the deletion) | **Yes** |
