#!/bin/sh
# Pull every user-installed app (base.apk plus splits) from a phone.
# Usage: tool/pull_phone.sh SERIAL DEST
# Files are written as .part first, so an interrupted run never leaves a
# half file behind; re-running skips what is already there.
S="$1"; DEST="$2"; ADB="${ADB:-adb}"
for p in $("$ADB" -s "$S" shell pm list packages -3 | cut -d: -f2 | tr -d '\r'); do
  mkdir -p "$DEST/$p"
  for a in $("$ADB" -s "$S" shell pm path "$p" | cut -d: -f2 | tr -d '\r'); do
    b=$(basename "$a")
    [ -f "$DEST/$p/$b" ] && continue
    if "$ADB" -s "$S" pull "$a" "$DEST/$p/$b.part" >/dev/null 2>&1; then
      mv "$DEST/$p/$b.part" "$DEST/$p/$b"
    else
      rm -f "$DEST/$p/$b.part"; echo "fail $p $b"
    fi
  done
done
