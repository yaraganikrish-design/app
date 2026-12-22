#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
javac -d "$out" app/src/main/java/com/uploadbench/mobile/{PublishState,QueuePolicy,Metric,MetricsCsv,PlatformRoute}.java tests/{PublishStateTest,ReleaseLogicTest,PlatformRouteTest}.java
for test in PublishStateTest ReleaseLogicTest PlatformRouteTest; do java -cp "$out" "com.uploadbench.mobile.$test"; done
