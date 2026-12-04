# Failure test 3: printed output of the three runs (4 Dec 2026, UTC)

Output of `scripts/failure_tests.py test3`, copied unchanged from the CloudShell terminal.

## Run 1: worker down (valid fault; interrupted by mistake while waiting for the DLQ)

```
17:24:20 UTC  exam ad22532a-17cf-4040-ae16-b931181d588b created; 50 students signed in
17:24:24 UTC  50 students started and saved answers
17:24:25 UTC  FAULT (a): marking worker stopped (queue trigger disabled)
17:24:27 UTC  50/50 submits returned 200 while the worker was down
17:24:28 UTC  FAULT (b): malformed message sent, id ab0beb94-4e86-42b0-9149-e6570760bf47
17:26:58 UTC  backlog after 2.5 min: 3041 visible, 0 in flight; results marked: 0
17:26:58 UTC  RECOVER: marking worker started again
17:27:38 UTC  all 50 submissions marked at 17:27:38 (40 s after recovery)
17:27:38 UTC  waiting for the malformed message to reach the dead-letter queue (5 receives x 180 s)
^C (KeyboardInterrupt)
```

## Run 2

```
17:42:09 UTC  exam 1efb234b-30a8-43a1-bec0-692360d8d72d created; 50 students signed in
17:42:13 UTC  50 students started and saved answers
17:42:17 UTC  FAULT (a): marking worker stopped (queue trigger disabled)
17:42:19 UTC  50/50 submits returned 200 while the worker was down
17:42:19 UTC  FAULT (b): malformed message sent, id f82495d3-4e48-4983-92c7-06451e33e2ed
17:44:49 UTC  backlog after 2.5 min: 0 visible, 1 in flight; results marked: 50
17:44:50 UTC  RECOVER: marking worker started again
17:44:50 UTC  all 50 submissions marked at 17:44:50 (1 s after recovery)
17:44:50 UTC  waiting for the malformed message to reach the dead-letter queue (5 receives x 180 s)
17:44:50 UTC  malformed message in the DLQ at 17:44:50
17:46:20 UTC  saved graph failure-3-queues.png
17:46:20 UTC  saved graph failure-3-marker.png
17:46:21 UTC  dead-letter queue purged after the evidence was saved
Lost submissions (RPO): 0 (results rows 50 vs submissions 50); malformed message receive count 6
```

## Run 3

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
Lost submissions (RPO): 0 (results rows 50 vs submissions 50); malformed message receive count 6
```

## How to read the runs

- **Run 1 is the valid worker-down measurement.** The queue trigger was disabled with a backlog already waiting, and nothing was received during the fault (0 in flight, 0 marked).
- **Runs 2 and 3 did not stop the worker in time.** Lambda reports the trigger as `Disabled` while pollers that are already running finish. These runs started submitting 2 s after that report, so their 50 submissions were marked during the "fault". Their part (a) is not counted. The script now waits 60 s after disabling.
- **The dead-letter queue worked.** The message each of runs 2 and 3 found in the DLQ had a receive count of 6 (5 failed deliveries plus the script's own read), so it came from the *previous* run: run 1's message by 17:44:50, run 2's message by 18:04:03. Each run then purged the DLQ. The script now matches its own message by ID.
- **Where the 3,041-message backlog came from.** Submissions had accumulated in the queue before run 1. The marker Lambda runs in a VPC and had gone *Inactive* after more than 14 days without invocations, so nothing drained the queue. Once it was reactivated (16:56 UTC that day), the backlog drained.
