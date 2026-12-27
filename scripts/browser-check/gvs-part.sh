#!/usr/bin/env bash
# gvs-part.sh OUT test_module index/count
name=$2_${3%/*}
timeout 280 "$(dirname "$0")/box.sh" "$1/$name" env SHARD="$3" PYTHONPATH="$KIT" \
  python -m pytest -p no:cacheprovider -p shardplug -v -rf --tb=short --basetemp="$1/$name/tmp" \
  "tests/$2.py" > "$1/$name.log" 2>&1
