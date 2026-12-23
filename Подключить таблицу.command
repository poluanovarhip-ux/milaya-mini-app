#!/bin/bash
cd "$(dirname "$0")" || exit 1
export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"
python3 -B bot.py --sheet
read -p "Enter для выхода" done
