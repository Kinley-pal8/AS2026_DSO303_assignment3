# Failure timeline: test2-throttle

Window (UTC): 2026-12-04T16:57:11+00:00 to 2026-12-04T17:07:55+00:00. Source: API Gateway access log `/aws/apigateway/uniexam-prod`, 10-second bins.

Events:

- 2026-12-04T16:58:41+00:00: **limit 2 set**
- 2026-12-04T17:01:42+00:00: **limit removed**

| 10 s from (UTC) | Requests | HTTP 503 | Error % | Event |
| --- | ---: | ---: | ---: | --- |
| 16:57:10 | 2 | 0 | 0.0 |  |
| 16:57:20 | 83 | 0 | 0.0 |  |
| 16:57:30 | 119 | 0 | 0.0 |  |
| 16:57:40 | 80 | 0 | 0.0 |  |
| 16:57:50 | 823 | 0 | 0.0 |  |
| 16:58:00 | 1003 | 0 | 0.0 |  |
| 16:58:10 | 1005 | 0 | 0.0 |  |
| 16:58:20 | 991 | 0 | 0.0 |  |
| 16:58:30 | 1004 | 0 | 0.0 |  |
| 16:58:40 | 1004 | 284 | 28.3 | limit 2 set |
| 16:58:50 | 992 | 371 | 37.4 |  |
| 16:59:00 | 1004 | 377 | 37.5 |  |
| 16:59:10 | 1004 | 386 | 38.4 |  |
| 16:59:20 | 992 | 372 | 37.5 |  |
| 16:59:30 | 1004 | 362 | 36.1 |  |
| 16:59:40 | 1004 | 376 | 37.5 |  |
| 16:59:50 | 992 | 376 | 37.9 |  |
| 17:00:00 | 1004 | 387 | 38.5 |  |
| 17:00:10 | 1004 | 381 | 37.9 |  |
| 17:00:20 | 992 | 371 | 37.4 |  |
| 17:00:30 | 1004 | 394 | 39.2 |  |
| 17:00:40 | 1003 | 387 | 38.6 |  |
| 17:00:50 | 992 | 385 | 38.8 |  |
| 17:01:00 | 1004 | 391 | 38.9 |  |
| 17:01:10 | 1004 | 391 | 38.9 |  |
| 17:01:20 | 992 | 376 | 37.9 |  |
| 17:01:30 | 1004 | 398 | 39.6 |  |
| 17:01:40 | 1004 | 91 | 9.1 | limit removed |
| 17:01:50 | 992 | 0 | 0.0 |  |
| 17:02:00 | 1002 | 0 | 0.0 |  |
| 17:02:10 | 1006 | 0 | 0.0 |  |
| 17:02:20 | 991 | 0 | 0.0 |  |
| 17:02:30 | 1002 | 0 | 0.0 |  |
| 17:02:40 | 1007 | 0 | 0.0 |  |
| 17:02:50 | 991 | 0 | 0.0 |  |
| 17:03:00 | 1002 | 0 | 0.0 |  |
| 17:03:10 | 1007 | 0 | 0.0 |  |
| 17:03:20 | 991 | 0 | 0.0 |  |
| 17:03:30 | 1002 | 0 | 0.0 |  |
| 17:03:40 | 1007 | 0 | 0.0 |  |
| 17:03:50 | 988 | 0 | 0.0 |  |
| 17:04:00 | 1004 | 0 | 0.0 |  |
| 17:04:10 | 1008 | 0 | 0.0 |  |
| 17:04:20 | 989 | 0 | 0.0 |  |
| 17:04:30 | 996 | 0 | 0.0 |  |
| 17:04:40 | 895 | 0 | 0.0 |  |
| 17:04:50 | 814 | 0 | 0.0 |  |
| 17:05:00 | 773 | 0 | 0.0 |  |
| 17:05:10 | 855 | 0 | 0.0 |  |
| 17:05:20 | 885 | 0 | 0.0 |  |
| 17:05:30 | 990 | 0 | 0.0 |  |
| 17:05:40 | 1008 | 0 | 0.0 |  |
| 17:05:50 | 181 | 0 | 0.0 |  |

Total: 47499 requests, 6856 errors (14.43%). First error bin: 2026-12-04 16:58:40.000. Last error bin: 2026-12-04 17:01:40.000.

## Lambda Throttles (uniexam-prod-api, per minute)

| Minute (UTC) | Throttles |
| --- | ---: |
| 16:57 | 0 |
| 16:58 | 655 |
| 16:59 | 2249 |
| 17:00 | 2305 |
| 17:01 | 1647 |
| 17:02 | 0 |
| 17:03 | 0 |
| 17:04 | 0 |
| 17:05 | 0 |

## Alarm `uniexam-prod-api-throttles` state changes

- 16:53:36 UTC: Alarm updated from INSUFFICIENT_DATA to OK
- 16:59:36 UTC: Alarm updated from OK to ALARM
- 17:03:36 UTC: Alarm updated from ALARM to OK

## Run log (from `scripts/failure_tests.py test2`)

```
16:57:11 UTC  start: 8 minutes of background autosave traffic from 300 students
16:58:42 UTC  FAULT: reserved concurrency of uniexam-prod-api set to 2 -> 2
17:01:42 UTC  RECOVER: limit removed (get-function-concurrency returned no reserved concurrency)
17:05:55 UTC  background traffic finished; waiting 2 minutes for logs and metrics
```

The CloudShell session restarted before the files were downloaded. This page is the script's printed output, saved unchanged; the graphs were rendered again from CloudWatch for the same window (`scripts/failure_tests.py graphs2`).
