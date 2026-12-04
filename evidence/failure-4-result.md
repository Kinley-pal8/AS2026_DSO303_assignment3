# Failure test 4: Accidental data deletion (point-in-time restore)

Run on the Learner Lab deployment (us-east-1) by `scripts/failure_tests.py`.

## Measured

- **Restore point / deletion:** 17:52:32 / 17:52:37 UTC
- **Waiting for PITR to reach the restore point:** 301 s
- **Restore time (table ACTIVE):** 200 s (3.3 min)
- **RTO (deletion to item back in the live table):** 501 s (8.3 min)
- **Data recovered:** yes: restored item identical to the item before deletion
- **RPO achieved:** 0 s for this item (saved before the restore point); in general, writes made between the restore point and the deletion (5 s here)
- **Student after recovery:** autosave returns HTTP 200

## Timeline (UTC)

```
17:52:25 UTC  PITR on uniexam-prod-attempts: ENABLED
17:52:27 UTC  attempt 6813472e-d406-4ee6-aa3a-c2c8a2497a50#0488b498-2011-7092-35a0-7927f760c0a0 saved with answers ['q1', 'q2', 's1']
17:52:37 UTC  FAULT: attempt deleted (restore point 17:52:32, deleted 17:52:37)
17:52:37 UTC  item gone from the live table: True
17:57:38 UTC  RECOVER: restore to uniexam-prod-attempts-restored-175738 started
18:00:58 UTC  restored table ACTIVE after 200 s
18:00:58 UTC  item copied back to uniexam-prod-attempts; identical to the item before deletion: True
18:01:00 UTC  student can autosave again: HTTP 200
18:01:00 UTC  temporary table uniexam-prod-attempts-restored-175738 deleted
```

## Raw AWS responses

### PITR status

```json
{
  "PointInTimeRecoveryStatus": "ENABLED",
  "RecoveryPeriodInDays": 35,
  "EarliestRestorableDateTime": "2026-11-19 10:08:08+00:00",
  "LatestRestorableDateTime": "2026-12-04 17:47:25.605000+00:00"
}
```

### item before deletion

```json
{
  "answers": {
    "M": {
      "q1": {
        "N": "2"
      },
      "q2": {
        "N": "3"
      },
      "s1": {
        "S": "PITR keeps 35 days of history"
      }
    }
  },
  "attempt_id": {
    "S": "6813472e-d406-4ee6-aa3a-c2c8a2497a50#0488b498-2011-7092-35a0-7927f760c0a0"
  },
  "attempt_status": {
    "S": "IN_PROGRESS"
  },
  "deadline_epoch": {
    "N": "1796413947"
  },
  "exam_id": {
    "S": "6813472e-d406-4ee6-aa3a-c2c8a2497a50"
  },
  "open_status": {
    "S": "OPEN"
  },
  "save_count": {
    "N": "1"
  },
  "saved_at": {
    "N": "1796406747"
  },
  "started_at": {
    "N": "1796406747"
  },
  "student_email": {
    "S": "student0000@loadtest.invalid"
  },
  "student_id": {
    "S": "0488b498-2011-7092-35a0-7927f760c0a0"
  }
}
```

### item after copy-back

```json
{
  "student_email": {
    "S": "student0000@loadtest.invalid"
  },
  "attempt_id": {
    "S": "6813472e-d406-4ee6-aa3a-c2c8a2497a50#0488b498-2011-7092-35a0-7927f760c0a0"
  },
  "save_count": {
    "N": "1"
  },
  "answers": {
    "M": {
      "q1": {
        "N": "2"
      },
      "q2": {
        "N": "3"
      },
      "s1": {
        "S": "PITR keeps 35 days of history"
      }
    }
  },
  "deadline_epoch": {
    "N": "1796413947"
  },
  "student_id": {
    "S": "0488b498-2011-7092-35a0-7927f760c0a0"
  },
  "attempt_status": {
    "S": "IN_PROGRESS"
  },
  "open_status": {
    "S": "OPEN"
  },
  "saved_at": {
    "N": "1796406747"
  },
  "exam_id": {
    "S": "6813472e-d406-4ee6-aa3a-c2c8a2497a50"
  },
  "started_at": {
    "N": "1796406747"
  }
}
```

