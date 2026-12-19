"""Read the private incident register or explicitly process a saved feed poll."""
import argparse
import gzip
import json
import re

from scripts.cases import publish_cases


def main():
    import boto3
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", help="Apply a previous delhi/YYYY/MM/DD/HHMM.json.gz poll")
    parser.add_argument("--active", action="store_true", help="Show active signals only")
    parser.add_argument("--json", action="store_true", help="Output complete incident records as JSON lines")
    args = parser.parse_args()
    session = boto3.Session(profile_name="blindspot", region_name="ap-south-1")
    stack = session.client("cloudformation").describe_stacks(StackName="blindspot-feed")["Stacks"][0]
    outputs = {o["OutputKey"]: o["OutputValue"] for o in stack["Outputs"]}
    table = outputs["Cases"]
    client = session.client("dynamodb")
    if args.archive:
        if not re.fullmatch(r"delhi/\d{4}/\d{2}/\d{2}/\d{4}\.json\.gz", args.archive):
            parser.error("Unexpected archive path")
        obj = session.client("s3").get_object(Bucket=outputs["Archive"], Key=args.archive)
        report = json.loads(gzip.decompress(obj["Body"].read()))["report"]
        print(publish_cases(client, table, report, args.archive))
    from boto3.dynamodb.types import TypeDeserializer
    decode = TypeDeserializer()
    pages = client.get_paginator("scan").paginate(TableName=table, ConsistentRead=True,
                                                  FilterExpression="sk <> :state",
                                                  ExpressionAttributeValues={":state": {"S": "state"}})
    records = [decode.deserialize({"M": row}) for page in pages for row in page["Items"]]
    selected = [r for r in records if not args.active or r["status"] == "active"]
    if not selected and not args.json:
        print("No matching incidents.")
    for row in sorted(selected, key=lambda r: r["first_seen"], reverse=True):
        if args.json:
            print(json.dumps(row, default=str, ensure_ascii=False))
            continue
        if row["kind"] == "repeat":
            detail = f"{row['count']} readings at {row['pm25']} µg/m³ through {row['last_end']}"
        else:
            age = row["age_minutes"]
            detail = "No usable measurement" if age is None else f"Age {age} min"
            detail += f", peer median {row['peer_age_minutes']} min"
        print(f"{row['station']} | {row['pk']} | {row['id']} | {row['status']}")
        print(f"  {detail} | first seen {row['first_seen']} | last seen {row['last_seen']}")


if __name__ == "__main__":
    main()
