#!/bin/bash
# Codespaces 启动入口（postStartCommand 调用）。
#
# 这里只做转发，真正的调度逻辑在 news_fetch/daily_scheduler.sh：
#   - 避免两份脚本副本产生漂移；
#   - 保证 JOB/日志/PID/锁 都落在 news_fetch/ 目录（任务脚本在那里）。
#
# 注意：新增或修改 devcontainer.json 后，必须 Rebuild Container
#       （gh codespace rebuild）才会被 Codespaces 读取，单纯 Restart 不够。

set -eu

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
exec bash "$HERE/../news_fetch/daily_scheduler.sh" "$@"
