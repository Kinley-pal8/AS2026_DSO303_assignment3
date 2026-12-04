> **Note:** this file is from **run 3**, which did not stop the worker in time: Lambda still marked the 50 submissions during the "fault", so the drain time below is not a valid measurement. The valid worker-down result is from run 1, and the dead-letter evidence is the message from run 2 plus the alarm below. See [`failure-3-runs.md`](failure-3-runs.md) and the test 3 result in [`../infra/failure-tests.md`](../infra/failure-tests.md).

# Failure test 3: Marking pipeline failure

Run on the Learner Lab deployment (us-east-1) by `scripts/failure_tests.py`.

## Measured

- **Submissions accepted while the worker was down:** 50/50 (students unaffected)
- **Backlog peak:** 0 visible + 1 in flight after 2.5 minutes; 50 marked while down
- **Drain time (RTO for marking):** 0 s after the worker restarted
- **Lost submissions (RPO):** 0 (results rows 50 vs submissions 50)
- **Malformed message:** in the DLQ after 0 s; receive count 6

## Timeline (UTC)

```
18:01:18 UTC  exam 17902e76-cf7e-436d-be38-fb71fbf15e9f created; 50 students signed in
18:01:22 UTC  50 students started and saved answers
18:01:30 UTC  FAULT (a): marking worker stopped (queue trigger disabled)
18:01:33 UTC  50/50 submits returned 200 while the worker was down
18:01:33 UTC  FAULT (b): malformed message sent, id 520170be-4361-4343-86bd-1a3deaff2b06
18:04:03 UTC  backlog after 2.5 min: 0 visible, 1 in flight; results marked: 50
18:04:03 UTC  RECOVER: marking worker started again
18:04:03 UTC  all 50 submissions marked at 18:04:03 (0 s after recovery)
18:04:03 UTC  waiting for the malformed message to reach the dead-letter queue (5 receives x 180 s)
18:04:03 UTC  malformed message in the DLQ at 18:04:03
18:05:34 UTC  saved graph failure-3-queues.png
18:05:34 UTC  saved graph failure-3-marker.png
18:05:34 UTC  dead-letter queue purged after the evidence was saved
```

## Raw AWS responses

### event source mapping

```json
{
  "UUID": "c530249e-bb58-4e6d-a8f5-757d9a40968f",
  "EventSourceArn": "arn:aws:sqs:us-east-1:761929121297:uniexam-prod-marking",
  "BatchSize": 10
}
```

### alarm uniexam-prod-marking-dlq-not-empty

```json
[
  "18:00:01 Alarm updated from OK to ALARM"
]
```

### alarm uniexam-prod-marking-backlog

```json
[]
```

