#!/bin/zsh
cd "${0:A:h}/../.."
export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"
if curl -fsS http://127.0.0.1:4173/ | grep -q '<title>7 Wonders'; then
    open http://127.0.0.1:4173/
else
    exec python3 -m seven_wonders --open
fi
