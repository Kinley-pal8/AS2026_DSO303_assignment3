"""Run failure tests 2, 3 and 4 end to end and save the evidence (Assignment 3).

Each test causes the fault, measures recovery against the RPO (5 min) and RTO (1 h), and writes:
  evidence/failure-<n>-result.md      timeline, measured values, raw AWS responses
  evidence/failure-<n>-*.png          CloudWatch graphs rendered by AWS (GetMetricWidgetImage)
Copies of every file also go to ~/a3-evidence, which survives a CloudShell restart.

Prerequisites (CloudShell, repo root): terraform init done, and
  python3 scripts/load_test.py setup --students 300

Usage:
  python3 scripts/failure_tests.py test2     # Lambda throttling          (~13 min)
  python3 scripts/failure_tests.py test3     # marking worker down + DLQ  (~25 min)
  python3 scripts/failure_tests.py test4     # delete + PITR restore      (~20-40 min)
"""
import base64
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time

import boto3

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import failure_timeline  # noqa: E402
import load_test  # noqa: E402

ROOT = os.path.dirname(HERE)
EVIDENCE = os.path.join(ROOT, "evidence")
KEEP = os.path.expanduser("~/a3-evidence")
P = "uniexam-prod"
lam, sqs, ddb, cw = (boto3.client(s) for s in ("lambda", "sqs", "dynamodb", "cloudwatch"))
log_lines = []
if os.path.isfile(KEEP):  # an older version of this script could leave a file here
    os.replace(KEEP, KEEP + ".old")
os.makedirs(KEEP, exist_ok=True)
os.makedirs(EVIDENCE, exist_ok=True)


def now():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def note(msg):
    line = f"{now().strftime('%H:%M:%S')} UTC  {msg}"
    print(line, flush=True)
    log_lines.append(line)


def save(name, text, mode="w"):
    os.makedirs(EVIDENCE, exist_ok=True)
    os.makedirs(KEEP, exist_ok=True)
    path = os.path.join(EVIDENCE, name)
    open(path, mode).write(text)
    shutil.copy(path, KEEP)
    return path


def graph(name, title, metrics, start, end, events, stat="Sum", period=60):
    """Render a CloudWatch graph to PNG, with a vertical line for each event."""
    widget = {
        "title": title, "metrics": metrics, "view": "timeSeries", "stacked": False,
        "start": (start - dt.timedelta(minutes=2)).isoformat(), "end": (end + dt.timedelta(minutes=2)).isoformat(),
        "period": period, "stat": stat, "width": 1100, "height": 450, "timezone": "+0000",
        "annotations": {"vertical": [{"label": k, "value": v.isoformat()} for k, v in events.items()]},
    }
    try:
        png = cw.get_metric_widget_image(MetricWidget=json.dumps(widget))["MetricWidgetImage"]
    except Exception as e:  # a missing graph must not stop the test
        note(f"could not render {name}: {e}")
        return
    path = os.path.join(EVIDENCE, name)
    open(path, "wb").write(png)
    shutil.copy(path, KEEP)
    note(f"saved graph {name}")


def report(n, title, measured, raw):
    lines = [f"# Failure test {n}: {title}", "", "Run on the Learner Lab deployment (us-east-1) by `scripts/failure_tests.py`.", "",
             "## Measured", ""] + [f"- **{k}:** {v}" for k, v in measured.items()]
    lines += ["", "## Timeline (UTC)", "", "```"] + log_lines + ["```", "", "## Raw AWS responses", ""]
    for k, v in raw.items():
        lines += [f"### {k}", "", "```json", json.dumps(v, indent=2, default=str), "```", ""]
    path = save(f"failure-{n}-result.md", "\n".join(lines) + "\n")
    print("\n" + "\n".join(lines[:len(measured) + 6]))
    print(f"saved {path} (copy in {KEEP})")


def students_ready(k):
    """Sign in k load-test students and the tutor, and create a fresh exam."""
    st = json.load(open(load_test.STATE))
    idp = boto3.client("cognito-idp")
    tutor = load_test.sign_in(idp, st["pool"], st["client"], st["tutor"], st["password"])
    exam = load_test.create_exam(st["base"], tutor)
    toks = [load_test.sign_in(idp, st["pool"], st["client"], e, st["password"]) for e in st["students"][:k]]
    return st["base"], tutor, exam, toks


def results_count(base, tutor, exam):
    status, _, body = load_test.call(base, "GET", f"/api/exams/{exam}/results", tutor)
    return len(json.loads(body)["results"]) if status == 200 else -1


def queue(name):
    url = sqs.get_queue_url(QueueName=name)["QueueUrl"]
    a = sqs.get_queue_attributes(QueueUrl=url, AttributeNames=[
        "ApproximateNumberOfMessages", "ApproximateNumberOfMessagesNotVisible"])["Attributes"]
    return url, int(a["ApproximateNumberOfMessages"]), int(a["ApproximateNumberOfMessagesNotVisible"])


def alarm_history(name, start):
    h = cw.describe_alarm_history(AlarmName=name, HistoryItemType="StateUpdate",
                                  StartDate=start - dt.timedelta(minutes=5), EndDate=now() + dt.timedelta(minutes=1))
    return [f"{a['Timestamp'].strftime('%H:%M:%S')} {a['HistorySummary']}" for a in
            sorted(h["AlarmHistoryItems"], key=lambda a: a["Timestamp"])]


# --------------------------------------------------------------------------- test 2
def test2():
    fn = f"{P}-api"
    t0 = now()
    note("start: 8 minutes of background autosave traffic from 300 students")
    bg_log = open(os.path.join(EVIDENCE, "failure-2-background.log"), "w")
    bg = subprocess.Popen([sys.executable, os.path.join(HERE, "load_test.py"), "run", "--label", "failure2-bg",
                           "--duration", "480"], stdout=bg_log, stderr=subprocess.STDOUT)
    time.sleep(90)
    on = now()
    lam.put_function_concurrency(FunctionName=fn, ReservedConcurrentExecutions=2)
    limit = lam.get_function_concurrency(FunctionName=fn)
    note(f"FAULT: reserved concurrency of {fn} set to 2 -> {limit.get('ReservedConcurrentExecutions')}")
    time.sleep(180)
    off = now()
    lam.delete_function_concurrency(FunctionName=fn)
    left = lam.get_function_concurrency(FunctionName=fn).get("ReservedConcurrentExecutions")
    note(f"RECOVER: limit removed -> reserved concurrency now {left or 'none'}")
    bg.wait()
    bg_log.close()
    shutil.copy(os.path.join(EVIDENCE, "failure-2-background.log"), KEEP)
    note("background traffic finished; waiting 2 minutes for logs and metrics")
    time.sleep(120)
    end = now()
    events = {"limit 2 set": on, "limit removed": off}
    failure_timeline.main("test2-throttle", t0, end, events)
    shutil.copy(os.path.join(EVIDENCE, "failure-test2-throttle-timeline.md"), KEEP)
    graphs2(t0, end, on, off)
    report(2, "Lambda throttling", {
        "Fault window": f"{on:%H:%M:%S} to {off:%H:%M:%S} UTC ({(off - on).seconds} s)",
        "Errors, recovery, alarm": "see evidence/failure-test2-throttle-timeline.md (10-second bins)",
        "Background run": "evidence/failure-2-background.log",
    }, {"get-function-concurrency during the fault": limit,
        "alarm uniexam-prod-api-throttles": alarm_history(f"{P}-api-throttles", t0)})


def graphs2(t0, end, on, off):
    """Test 2 graphs; also callable later for a past window (CloudWatch keeps the metrics)."""
    fn = f"{P}-api"
    events = {"limit 2 set": on, "limit removed": off}
    api = {"ApiId": load_test.tf_outputs()["api_endpoint_direct"].split("//")[1].split(".")[0]}
    graph("failure-2-api.png", "Test 2: API requests and errors (per minute)",
          [["AWS/ApiGateway", "Count", "ApiId", api["ApiId"], "Stage", "$default", {"label": "requests"}],
           [".", "5xx", ".", ".", ".", ".", {"label": "5xx"}], [".", "4xx", ".", ".", ".", ".", {"label": "4xx"}]],
          t0, end, events)
    graph("failure-2-lambda.png", "Test 2: API Lambda throttles and concurrency",
          [["AWS/Lambda", "Throttles", "FunctionName", fn, {"stat": "Sum", "label": "throttles"}],
           [".", "ConcurrentExecutions", ".", ".", {"stat": "Maximum", "label": "concurrent executions", "yAxis": "right"}]],
          t0, end, events)


# --------------------------------------------------------------------------- test 3
def test3(k=50):
    fn = f"{P}-marker"
    t0 = now()
    base, tutor, exam, toks = students_ready(k)
    note(f"exam {exam} created; {k} students signed in")
    esm = [m for m in lam.list_event_source_mappings(FunctionName=fn)["EventSourceMappings"]
           if m["EventSourceArn"].endswith(f"{P}-marking")][0]
    for t in toks:
        load_test.call(base, "POST", f"/api/exams/{exam}/start", t)
        load_test.call(base, "PUT", f"/api/exams/{exam}/answers", t, {"answers": {"q1": 0, "q2": 1, "s1": "RPO is data loss"}})
    note(f"{k} students started and saved answers")

    down = now()
    lam.update_event_source_mapping(UUID=esm["UUID"], Enabled=False)
    while lam.get_event_source_mapping(UUID=esm["UUID"])["State"] != "Disabled":
        time.sleep(3)
    time.sleep(60)  # pollers already running finish their batches after the state says Disabled
    note("FAULT (a): marking worker stopped (queue trigger disabled, 60 s for running pollers to stop)")
    ok = sum(load_test.call(base, "POST", f"/api/exams/{exam}/submit", t)[0] == 200 for t in toks)
    note(f"{ok}/{k} submits returned 200 while the worker was down")
    url, _, _ = queue(f"{P}-marking")
    bad = sqs.send_message(QueueUrl=url, MessageBody='{"bad": true}')
    note(f"FAULT (b): malformed message sent, id {bad['MessageId']}")
    time.sleep(150)
    _, vis, inflight = queue(f"{P}-marking")
    marked_while_down = results_count(base, tutor, exam)
    note(f"backlog after 2.5 min: {vis} visible, {inflight} in flight; results marked: {marked_while_down}")

    up = now()
    lam.update_event_source_mapping(UUID=esm["UUID"], Enabled=True)
    note("RECOVER: marking worker started again")
    drained = None
    while time.time() - up.timestamp() < 900:
        n = results_count(base, tutor, exam)
        if n >= ok:
            drained = now()
            break
        time.sleep(5)
    note(f"all {ok} submissions marked at {drained:%H:%M:%S} ({(drained - up).seconds} s after recovery)"
         if drained else "NOT all submissions marked within 15 minutes")

    note("waiting for the malformed message to reach the dead-letter queue (5 receives x 180 s)")
    dlq_at, peek = None, []
    dlq_url = queue(f"{P}-marking-dlq")[0]
    while time.time() - up.timestamp() < 1500 and not dlq_at:
        for m in sqs.receive_message(QueueUrl=dlq_url, MaxNumberOfMessages=10, VisibilityTimeout=2,
                                     AttributeNames=["ApproximateReceiveCount"]).get("Messages", []):
            if m["MessageId"] == bad["MessageId"]:  # a redriven message keeps its MessageId
                dlq_at, peek = now(), [m]
        time.sleep(15)
    note(f"malformed message in the DLQ at {dlq_at:%H:%M:%S}" if dlq_at else "no message in the DLQ after 25 minutes")
    time.sleep(90)  # let the DLQ alarm evaluate
    final = results_count(base, tutor, exam)
    end = now()
    events = {"worker stopped": down, "worker started": up}
    if dlq_at:
        events["message in DLQ"] = dlq_at
    graph("failure-3-queues.png", "Test 3: marking queue and dead-letter queue",
          [["AWS/SQS", "ApproximateNumberOfMessagesVisible", "QueueName", f"{P}-marking", {"label": "marking queue", "stat": "Maximum"}],
           [".", ".", ".", f"{P}-marking-dlq", {"label": "dead-letter queue", "stat": "Maximum"}]], t0, end, events, stat="Maximum")
    graph("failure-3-marker.png", "Test 3: marker Lambda invocations and errors",
          [["AWS/Lambda", "Invocations", "FunctionName", fn, {"label": "invocations"}],
           [".", "Errors", ".", ".", {"label": "errors"}]], t0, end, events)
    sqs.purge_queue(QueueUrl=dlq_url)
    note("dead-letter queue purged after the evidence was saved")
    report(3, "Marking pipeline failure", {
        "Submissions accepted while the worker was down": f"{ok}/{k} (students unaffected)",
        "Backlog peak": f"{vis} visible + {inflight} in flight after 2.5 minutes; {marked_while_down} marked while down",
        "Drain time (RTO for marking)": f"{(drained - up).seconds} s after the worker restarted" if drained else "not drained in 15 min",
        "Lost submissions (RPO)": f"{ok - final} (results rows {final} vs submissions {ok})",
        "Malformed message": f"in the DLQ after {(dlq_at - up).seconds} s; receive count "
                             f"{peek[0]['Attributes']['ApproximateReceiveCount'] if peek else '?'}" if dlq_at else "did not reach the DLQ",
    }, {"event source mapping": {k2: esm[k2] for k2 in ("UUID", "EventSourceArn", "BatchSize")},
        "alarm uniexam-prod-marking-dlq-not-empty": alarm_history(f"{P}-marking-dlq-not-empty", t0),
        "alarm uniexam-prod-marking-backlog": alarm_history(f"{P}-marking-backlog", t0)})


# --------------------------------------------------------------------------- test 4
def test4():
    table = f"{P}-attempts"
    pitr = ddb.describe_continuous_backups(TableName=table)["ContinuousBackupsDescription"]
    note(f"PITR on {table}: {pitr['PointInTimeRecoveryDescription']['PointInTimeRecoveryStatus']}")
    base, tutor, exam, toks = students_ready(1)
    load_test.call(base, "POST", f"/api/exams/{exam}/start", toks[0])
    answers = {"q1": 2, "q2": 3, "s1": "PITR keeps 35 days of history"}
    load_test.call(base, "PUT", f"/api/exams/{exam}/answers", toks[0], {"answers": answers})
    claims = json.loads(base64.urlsafe_b64decode(toks[0].split(".")[1] + "=="))
    key = {"attempt_id": {"S": f"{exam}#{claims['sub']}"}}  # same key as attempt_id() in backend/api.py
    item = ddb.get_item(TableName=table, Key=key, ConsistentRead=True)["Item"]
    note(f"attempt {key['attempt_id']['S']} saved with answers {sorted(answers)}")
    time.sleep(5)
    restore_point = now()
    time.sleep(5)
    ddb.delete_item(TableName=table, Key=key)
    deleted = now()
    note(f"FAULT: attempt deleted (restore point {restore_point:%H:%M:%S}, deleted {deleted:%H:%M:%S})")
    gone = "Item" not in ddb.get_item(TableName=table, Key=key, ConsistentRead=True)
    note(f"item gone from the live table: {gone}")

    while True:  # PITR can only restore to a time older than LatestRestorableDateTime (about 5 min behind)
        latest = ddb.describe_continuous_backups(TableName=table)["ContinuousBackupsDescription"][
            "PointInTimeRecoveryDescription"]["LatestRestorableDateTime"]
        if latest >= restore_point:
            break
        time.sleep(15)
    target = f"{table}-restored-{now():%H%M%S}"
    started = now()
    try:
        ddb.restore_table_to_point_in_time(SourceTableName=table, TargetTableName=target, RestoreDateTime=restore_point,
                                           BillingModeOverride="PAY_PER_REQUEST")
    except Exception as e:  # e.g. denied in the lab: never leave the student's attempt deleted
        ddb.put_item(TableName=table, Item=item)
        note(f"RESTORE FAILED ({e}); the attempt was put back from the copy taken before the test")
        raise
    note(f"RECOVER: restore to {target} started")
    while ddb.describe_table(TableName=target)["Table"]["TableStatus"] != "ACTIVE":
        time.sleep(20)
    active = now()
    note(f"restored table ACTIVE after {(active - started).seconds} s")
    restored = ddb.get_item(TableName=target, Key=key, ConsistentRead=True).get("Item")
    ddb.put_item(TableName=table, Item=restored)
    done = now()
    back = ddb.get_item(TableName=table, Key=key, ConsistentRead=True).get("Item")
    same = back == item
    note(f"item copied back to {table}; identical to the item before deletion: {same}")
    status, _, body = load_test.call(base, "PUT", f"/api/exams/{exam}/answers", toks[0], {"answers": answers})
    note(f"student can autosave again: HTTP {status}")
    ddb.delete_table(TableName=target)
    note(f"temporary table {target} deleted")
    report(4, "Accidental data deletion (point-in-time restore)", {
        "Restore point / deletion": f"{restore_point:%H:%M:%S} / {deleted:%H:%M:%S} UTC",
        "Waiting for PITR to reach the restore point": f"{(started - deleted).seconds} s",
        "Restore time (table ACTIVE)": f"{(active - started).seconds} s ({(active - started).seconds / 60:.1f} min)",
        "RTO (deletion to item back in the live table)": f"{(done - deleted).seconds} s ({(done - deleted).seconds / 60:.1f} min)",
        "Data recovered": f"{'yes' if same else 'NO'}: restored item identical to the item before deletion",
        "RPO achieved": f"0 s for this item (saved before the restore point); in general, writes made between the restore point and the deletion ({(deleted - restore_point).seconds} s here)",
        "Student after recovery": f"autosave returns HTTP {status}",
    }, {"PITR status": pitr["PointInTimeRecoveryDescription"], "item before deletion": item,
        "item after copy-back": back})


def graphs3(start, end, events):
    """Test 3 graphs and alarm history for any past window (e.g. covering several runs)."""
    fn = f"{P}-marker"
    graph("failure-3-queues.png", "Test 3: marking queue and dead-letter queue (messages visible)",
          [["AWS/SQS", "ApproximateNumberOfMessagesVisible", "QueueName", f"{P}-marking", {"label": "marking queue"}],
           [".", ".", ".", f"{P}-marking-dlq", {"label": "dead-letter queue", "yAxis": "right"}]],
          start, end, events, stat="Maximum")
    graph("failure-3-marker.png", "Test 3: marker Lambda invocations and errors",
          [["AWS/Lambda", "Invocations", "FunctionName", fn, {"label": "invocations"}],
           [".", "Errors", ".", ".", {"label": "errors"}]], start, end, events)
    lines = [f"# Failure test 3: CloudWatch history {start:%Y-%m-%d %H:%M} to {end:%H:%M} UTC", ""]
    for alarm in (f"{P}-marking-dlq-not-empty", f"{P}-marking-backlog"):
        lines += [f"## Alarm `{alarm}`", ""] + [f"- {h}" for h in alarm_history(alarm, start)] + [""]
    sent = cw.get_metric_statistics(Namespace="AWS/SQS", MetricName="NumberOfMessagesSent",
                                    Dimensions=[{"Name": "QueueName", "Value": f"{P}-marking"}],
                                    StartTime=end - dt.timedelta(days=16), EndTime=end, Period=86400, Statistics=["Sum"])
    lines += [f"## Messages sent to `{P}-marking` per day (last 16 days)", "", "| Day (UTC) | Messages |", "| --- | ---: |"]
    lines += [f"| {d['Timestamp']:%Y-%m-%d} | {d['Sum']:.0f} |" for d in sorted(sent["Datapoints"], key=lambda d: d["Timestamp"])]
    _, vis, inflight = queue(f"{P}-marking")
    _, dlq, _ = queue(f"{P}-marking-dlq")
    lines += ["", f"Now ({now():%H:%M:%S} UTC): marking queue {vis} visible + {inflight} in flight; dead-letter queue {dlq}."]
    text = "\n".join(lines) + "\n"
    save("failure-3-history.md", text)
    print(text)


if __name__ == "__main__":
    tests = {"test2": test2, "test3": test3, "test4": test4}
    if len(sys.argv) == 6 and sys.argv[1] == "graphs2":  # graphs2 START END LIMIT_ON LIMIT_OFF (UTC)
        graphs2(*(failure_timeline.utc(a) for a in sys.argv[2:]))
    elif len(sys.argv) >= 4 and sys.argv[1] == "graphs3":  # graphs3 START END [label=TIME ...] (UTC)
        graphs3(failure_timeline.utc(sys.argv[2]), failure_timeline.utc(sys.argv[3]),
                {k: failure_timeline.utc(v) for k, v in (a.split("=", 1) for a in sys.argv[4:])})
    elif len(sys.argv) == 2 and sys.argv[1] in tests:
        tests[sys.argv[1]]()
    else:
        raise SystemExit(__doc__)
