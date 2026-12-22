#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
javac -d "$out" app/src/main/java/com/uploadbench/mobile/{PublishState,QueuePolicy,Metric,MetricsCsv,PlatformRoute,PostText,PublicMetricRoute}.java tests/{PublishStateTest,ReleaseLogicTest,PlatformRouteTest,UpgradeLogicTest}.java
for test in PublishStateTest ReleaseLogicTest PlatformRouteTest UpgradeLogicTest; do java -cp "$out" "com.uploadbench.mobile.$test"; done
