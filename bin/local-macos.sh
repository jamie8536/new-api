#!/bin/sh
# Run the pinned upstream New API release on Apple Silicon, independently of Go builds.
set -eu
umask 077
export LC_ALL=C

if [ "$(uname -sm)" != "Darwin arm64" ]; then
    echo "This launcher requires macOS on Apple Silicon." >&2
    exit 1
fi

unset CDPATH
cd -P "$(dirname "$0")/.."
if [ -L .new-api-local ]; then
    echo "The local runtime directory must not be a symlink." >&2
    exit 1
fi
mkdir -p .new-api-local
cd .new-api-local
mkdir -p home tmp logs cache
export HOME="$PWD/home" TMPDIR="$PWD/tmp/" XDG_CACHE_HOME="$PWD/cache"

version=v1.0.0-rc.53
binary="new-api-macos-$version"
sha256=83f21bdccebf2574ea69b3896eeec199433ff5930e4e49b6c6b2e454fad5f3dd
asset=https://api.github.com/repos/QuantumNous/new-api/releases/assets/896645628
url=http://127.0.0.1:3000
action=${1:-run}

# Match the listening process to this checkout's binary before sending a signal.
pid=$(lsof -nP -t -a -iTCP:3000 -sTCP:LISTEN || true)
if [ -n "$pid" ]; then
    case "$pid" in
        *[!0-9]*) echo "Multiple listeners on port 3000." >&2; exit 1 ;;
    esac
    if [ ! -f "$binary" ] || [ "$(lsof -nP -t -a -p "$pid" -d txt "$PWD/$binary")" != "$pid" ]; then
        echo "Port 3000 belongs to another process." >&2
        exit 1
    fi
fi

case "$action" in
    stop)
        if [ -n "$pid" ]; then
            kill -TERM "$pid"
            echo "Requested graceful shutdown of New API (PID $pid)."
        fi
        exit 0 ;;
    start|run|status)
        if [ -n "$pid" ]; then
            echo "New API is running at $url (PID $pid)."
            exit 0
        fi
        if [ "$action" = status ]; then echo "New API is stopped."; exit 1; fi ;;
    *) echo "Usage: sh bin/local-macos.sh [run|start|status|stop]" >&2; exit 2 ;;
esac

if [ ! -f "$binary" ]; then
    echo "Downloading New API $version..."
    curl -q -fsSL --proto '=https' --retry 2 --connect-timeout 15 \
        -H 'Accept: application/octet-stream' "$asset" -o "$binary.part"
    printf '%s  %s\n' "$sha256" "$binary.part" | shasum -a 256 -c -
    mv "$binary.part" "$binary"
else
    printf '%s  %s\n' "$sha256" "$binary" | shasum -a 256 -c -
fi
chmod 700 "$binary"

if [ ! -f .env ]; then
    if [ -e new-api.db ]; then
        echo "Existing database found. Restore .env from your local backup." >&2
        exit 1
    fi
    session_secret=$(OPENSSL_CONF='' openssl rand -hex 32)
    crypto_secret=$(OPENSSL_CONF='' openssl rand -hex 32)
    (set -C; printf 'SESSION_SECRET=%s\nCRYPTO_SECRET=%s\n' "$session_secret" "$crypto_secret" > .env)
fi
chmod 600 .env
for key in SESSION_SECRET CRYPTO_SECRET; do
    if ! grep -Eq "^${key}=[0-9a-f]{64}$" .env; then
        echo "Missing or invalid $key. Restore .env from your local backup." >&2
        exit 1
    fi
done

# Isolate the local instance from exported database, Redis and proxy settings.
set -- env -i HOME="$HOME" TMPDIR="$TMPDIR" XDG_CACHE_HOME="$XDG_CACHE_HOME" \
    HOST=127.0.0.1 PORT=3000 TRUSTED_PROXIES=none SQLITE_PATH=new-api.db \
    TIKTOKEN_CACHE_DIR="$PWD/cache" GIN_MODE=release \
    "./$binary" --log-dir ./logs
if [ "$action" = run ]; then
    echo "New API $version at $url (Ctrl+C to stop)"
    exec "$@"
fi

nohup "$@" >> logs/console.log 2>&1 &
pid=$!
for attempt in 1 2 3 4 5 6 7 8 9 10; do
    sleep 1
    if ! kill -0 "$pid" 2>&1; then break; fi
    if response=$(curl -q -fs --noproxy '*' --max-time 2 "$url/api/status"); then
        echo "New API $version at $url (PID $pid)"
        exit 0
    fi
done
echo "Could not confirm startup. See .new-api-local/logs/console.log." >&2
exit 1
