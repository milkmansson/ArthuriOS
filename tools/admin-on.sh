#!/bin/sh
# Switch the grown-ups' page on from elsewhere (e.g. over SSH), and print its address and code.
# The app must be running (the child logged in). Run as a member of the child's group.
D=${ARTHURIOS_ADMIN_DIR:-/var/cache/arthurios/admin}
touch "$D/on" || exit 1
for i in 1 2 3 4 5 6 7 8 9 10; do
    sleep 1
    if [ -s "$D/address" ] && [ ! -e "$D/on" ]; then
        cat "$D/address"
        exit 0
    fi
done
echo "No answer: is ArthuriOS running (is the child logged in)?" >&2
rm -f "$D/on"
exit 1
