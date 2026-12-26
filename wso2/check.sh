#!/bin/sh
set -eu
for item in scope cable; do
    echo "POST /lab/normalize  item=$item"
    curl -sS --max-time 10 -w '\nHTTP %{http_code}\n' -H 'Content-Type: application/json' \
        --data "{\"item\":\"$item\"}" http://127.0.0.1:8290/lab/normalize
done
