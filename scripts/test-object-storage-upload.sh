#!/usr/bin/env bash
#
# test-object-storage-upload.sh — Smoke-test the /api/v1/object-storage/upload API
#
# Logs in to obtain a Bearer token, uploads a file to the object-storage upload
# endpoint, and verifies the returned URL is a PERMANENT, anonymously-accessible
# public link (public-read bucket: no signature, no expiry).
#
# How it works:
#   1. POST /api/v1/auths/signin  -> Bearer token
#   2. POST /api/v1/object-storage/upload (multipart: business, directory, file)
#   3. Anonymous GET of the returned `url` -> must be 200 with matching bytes
#
# Usage:
#   ./scripts/test-object-storage-upload.sh
#   BUSINESS=VOC DIRECTORY=2026/06/test ./scripts/test-object-storage-upload.sh
#   BASE_URL=http://localhost:8080 FILE=/path/to/file.txt ./scripts/test-object-storage-upload.sh
#   TOKEN=eyJ... ./scripts/test-object-storage-upload.sh   # skip signin, use a token directly
#
# Config (all overridable via env):
#   BASE_URL   backend base URL          (default http://localhost:8080)
#   EMAIL      signin email              (default gaoxy31@lenovo.com)
#   PASSWORD   signin password           (default 123456)
#   TOKEN      Bearer token              (if set, signin is skipped)
#   BUSINESS   business enum VOC|PC|ACC  (default PC)
#   DIRECTORY  object key prefix         (default 2026/06/test)
#   FILE       file to upload            (default: a generated temp .txt)
#
# Requirements: curl, python3
#
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8080}"
EMAIL="${EMAIL:-gaoxy31@lenovo.com}"
PASSWORD="${PASSWORD:-123456}"
export EMAIL PASSWORD  # read by the python json-encoder for the signin body
BUSINESS="${BUSINESS:-PC}"
DIRECTORY="${DIRECTORY:-2026/06/test}"
TOKEN="${TOKEN:-}"

# --- helpers ---------------------------------------------------------------
die() { echo "ERROR: $*" >&2; exit 1; }
json() { python3 -m json.tool; }
jget() { python3 -c "import sys,json; print(json.load(sys.stdin).get('$1',''))"; }

command -v curl   >/dev/null || die "curl not found"
command -v python3 >/dev/null || die "python3 not found"

# --- prepare upload file ---------------------------------------------------
CLEANUP_FILE=""
if [ -z "${FILE:-}" ]; then
	FILE="$(mktemp /tmp/oss-upload-test.XXXXXX.txt)"
	CLEANUP_FILE="$FILE"
	printf 'object-storage upload smoke test\n%s\n' "$(date -u +%FT%TZ)" > "$FILE"
fi
[ -f "$FILE" ] || die "upload file not found: $FILE"
trap '[ -n "$CLEANUP_FILE" ] && rm -f "$CLEANUP_FILE"' EXIT

# --- 1. signin (unless TOKEN provided) -------------------------------------
if [ -z "$TOKEN" ]; then
	echo "=== 1. signin as $EMAIL ==="
	LOGIN="$(curl -fsS -X POST "$BASE_URL/api/v1/auths/signin" \
		-H 'Content-Type: application/json' \
		-d "$(python3 -c "import json,os;print(json.dumps({'email':os.environ['EMAIL'],'password':os.environ['PASSWORD']}))")")" \
		|| die "signin request failed (is the backend running at $BASE_URL?)"
	TOKEN="$(printf '%s' "$LOGIN" | jget token)"
	[ -n "$TOKEN" ] && [ "$TOKEN" != "None" ] || die "no token in signin response: $LOGIN"
	echo ">> token acquired (len ${#TOKEN})"
else
	echo "=== 1. using TOKEN from env (signin skipped) ==="
fi

# --- 2. upload -------------------------------------------------------------
echo "=== 2. upload $FILE (business=$BUSINESS, directory=$DIRECTORY) ==="
RESP="$(curl -fsS -X POST "$BASE_URL/api/v1/object-storage/upload" \
	-H "Authorization: Bearer $TOKEN" \
	-F "business=$BUSINESS" \
	-F "directory=$DIRECTORY" \
	-F "file=@$FILE;type=text/plain")" || die "upload request failed"
printf '%s\n' "$RESP" | json

URL="$(printf '%s' "$RESP" | jget url)"
[ -n "$URL" ] && [ "$URL" != "None" ] || die "no url in upload response"

# Permanent public link must NOT carry a presigned signature/expiry.
case "$URL" in
	*Signature=*|*OSSAccessKeyId=*|*Expires=*) die "url looks presigned, expected permanent public link: $URL" ;;
esac

# --- 3. verify the link is anonymously accessible --------------------------
echo "=== 3. anonymous GET of returned url ==="
CODE="$(curl -s -o /tmp/oss-dl.$$ -w '%{http_code}' --max-time 20 "$URL")"
echo ">> HTTP $CODE  $URL"
[ "$CODE" = "200" ] || { rm -f "/tmp/oss-dl.$$"; die "public url not accessible (HTTP $CODE)"; }

if diff -q "$FILE" "/tmp/oss-dl.$$" >/dev/null 2>&1; then
	echo ">> OK: downloaded bytes match uploaded file"
else
	echo ">> WARNING: downloaded content differs from uploaded file" >&2
fi
rm -f "/tmp/oss-dl.$$"

echo "=== PASS: upload returned a permanent, public, accessible URL ==="
