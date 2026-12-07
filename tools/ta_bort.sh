#!/bin/sh
# Ta bort kandidatfoton (bild + källfil). Användning: ta_bort.sh <kategorimapp> "<sv = fi>" nr [nr ...]
dir=$1; name=$2; shift 2
for n in "$@"; do
    rm -f "$dir/$name $n.jpg" "$dir/.kallor/$name $n.json"
done
