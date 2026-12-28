#!/bin/sh
set -eu
# Only the server sees the API key. Never interpolate arbitrary Nginx directives.
umask 077
case "${ENERSIGHT_API_KEY:-}" in
    ''|*[!A-Za-z0-9._~-]*) echo 'return 503;' ;;
    *) printf 'proxy_set_header X-API-Key "%s";\n' "$ENERSIGHT_API_KEY" ;;
esac > /run/enersight/key.inc
unset ENERSIGHT_API_KEY
exec nginx -g 'daemon off;'
