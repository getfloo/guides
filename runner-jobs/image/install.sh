#!/bin/sh
# Compare synthetic packages against the source, even on a cache hit.
set -eu
reused=0
while read -r key; do
    case "$key" in
        a|b) ;;
        *) exit 1 ;;
    esac
    if cmp -s "/source/$key" "/cache/$key"; then
        reused=$((reused + 1))
    else
        cp "/source/$key" "/cache/$key"
    fi
    cat "/cache/$key" >> /output
done < /lock
printf '%s %s\n' "$(mktemp -d)" "$reused" > /receipt
