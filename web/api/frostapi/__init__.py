"""frost-api: the public HTTP API of Frost Alert.

One Lambda function behind an API Gateway HTTP API (a function URL sends the same event). It routes,
checks requests and starts pipeline runs; every business rule lives in the farmers, forecast and
advisory packages, reached through `frostkit.deps`. `python -m frostapi.local` serves it on a laptop.
"""
