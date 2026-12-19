"""Store a rotated OpenAQ key in Mumbai without command-line or file exposure."""
import getpass
import sys

import boto3

NAME = "blindspot/openaq"


def main():
    if not sys.stdin.isatty():
        raise SystemExit("Use an interactive terminal.")
    client = boto3.Session(profile_name="blindspot", region_name="ap-south-1").client("secretsmanager")
    key = getpass.getpass("OpenAQ API key (hidden): ").strip()
    if not key or not key.isascii() or not key.isprintable() or " " in key:
        raise SystemExit("Expected a nonempty API key.")
    try:
        client.create_secret(Name=NAME, SecretString=key)
    except client.exceptions.ResourceExistsException:
        client.put_secret_value(SecretId=NAME, SecretString=key)
    print("Saved blindspot/openaq in Mumbai.")


if __name__ == "__main__":
    main()
