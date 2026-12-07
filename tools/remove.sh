#!/bin/sh
# Delete photos (picture + source file). Usage: remove.sh <category-folder> "<sv = fi = en>" number [number ...]
dir=$1; name=$2; shift 2
for n in "$@"; do
    rm -f "$dir/$name $n.jpg" "$dir/.sources/$name $n.json"
done
