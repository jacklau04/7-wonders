#!/bin/zsh
cd "${0:A:h}/../.."
export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"
exec python3 -m seven_wonders --lan --open
