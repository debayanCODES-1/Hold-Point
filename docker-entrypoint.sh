#!/bin/sh
set -eu

mkdir -p /var/lib/holdpoint
chown holdpoint:holdpoint /var/lib/holdpoint
exec su -s /bin/sh holdpoint -c 'exec python -m backend.app.serve'
