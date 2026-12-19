"""BlindSpot bootstrap endpoint. No external resources required."""
import json


def health(event, context):
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps({"service": "blindspot", "status": "ok", "phase": 0}),
    }
