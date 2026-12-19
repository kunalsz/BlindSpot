"""Publish per-sensor changes atomically, with a separate row for each incident."""
import json
from decimal import Decimal

from blindspot.incidents import advance, context
from scripts.companions import summarize


def publish_cases(client, table, report, archive):
    from boto3.dynamodb.types import TypeSerializer

    encode = TypeSerializer()
    network = context(report["sensors"])
    counts = dict(processed=0, opened=0, active=0, skipped=0)
    for sensor in report["sensors"]:
        pk = f"sensor#{sensor['sensor_id']}"
        key = {"pk": {"S": pk}, "sk": {"S": "state"}}
        for attempt in range(3):
            item = client.get_item(TableName=table, Key=key, ConsistentRead=True).get("Item")
            previous = json.loads(item["body"]["S"]) if item else {}
            result = advance(previous, sensor, network, archive)
            if result is None:
                counts["skipped"] += 1
                break
            state, changes = result
            channels = report.get("companions", {}).get(str(sensor["location_id"]))
            for case in changes:
                prior = previous.get("cases", {}).get(case["id"], {}).get("companions")
                evidence = summarize(case, channels, state["checked"], archive)
                if evidence or prior:
                    case["companions"] = evidence or prior
            put = dict(TableName=table, Item={**key, "checked": {"S": state["checked"]},
                       "body": {"S": json.dumps(state, allow_nan=False, separators=(",", ":"))}},
                       ConditionExpression="attribute_not_exists(pk)")
            if item:
                put.update(ConditionExpression="checked = :old",
                           ExpressionAttributeValues={":old": item["checked"]})
            writes = [{"Put": put}]
            for case in changes:
                row = json.loads(json.dumps(case, allow_nan=False), parse_float=Decimal)
                row.update(pk=pk, sk=case["id"])
                writes.append({"Put": dict(TableName=table, Item=encode.serialize(row)["M"])})
            try:
                client.transact_write_items(TransactItems=writes)
            except client.exceptions.TransactionCanceledException as exc:
                reasons = exc.response.get("CancellationReasons", [])
                if attempt == 2 or not any(r["Code"] in ("ConditionalCheckFailed", "TransactionConflict")
                                           for r in reasons):
                    raise
                continue
            counts["processed"] += 1
            counts["opened"] += sum(c["polls"] == 1 for c in changes)
            counts["active"] += sum(c["status"] == "active" for c in state["cases"].values())
            break
    return counts
