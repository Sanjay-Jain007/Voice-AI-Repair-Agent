#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
echo "This publishes two mock runs to LangSmith. Anyone with the links can see the inputs, outputs and error stack, which can include local paths."
read -r -p "Type SHARE to continue: " consent
[[ "$consent" == SHARE ]] || exit 1
if [[ -z "${LANGSMITH_API_KEY:-}" ]]; then
  read -r -s -p "LangSmith key (hidden): " LANGSMITH_API_KEY
  echo
fi
export LANGSMITH_API_KEY
python traces.py --share
