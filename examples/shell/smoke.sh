#!/usr/bin/env bash
# Language-agnostic example: boot a server, drive it over RCON with nothing but
# bash and netcat-style tools, then let mcjig tear it down.
#
#   mcjig run --accept-eula -- ./examples/shell/smoke.sh
#
# mcjig exports:
#   MCJIG_HOST, MCJIG_PORT, MCJIG_RCON_PORT, MCJIG_RCON_PASSWORD,
#   MCJIG_VERSION, MCJIG_PROVIDER
set -euo pipefail

echo "server is ${MCJIG_PROVIDER} ${MCJIG_VERSION} at ${MCJIG_HOST}:${MCJIG_PORT}"
echo "rcon is on port ${MCJIG_RCON_PORT}"

# The server is guaranteed ready here: mcjig does not run your command until it
# has seen "Done (Xs)!" in the server log. No sleeping required.

if [ -z "${MCJIG_RCON_PASSWORD:-}" ]; then
  echo "MCJIG_RCON_PASSWORD was not set — did you run this outside mcjig?" >&2
  exit 1
fi

# A real assertion: the game port must be accepting connections.
if ! (exec 3<>"/dev/tcp/${MCJIG_HOST}/${MCJIG_PORT}") 2>/dev/null; then
  echo "FAIL: nothing listening on the game port" >&2
  exit 1
fi
echo "OK: game port accepts connections"

# Your own test runner goes here. Exit non-zero to fail the job; mcjig always
# stops the server, even when you fail or the job is cancelled.
#
#   ./target/release/my-integration-tests
#   cargo test --test integration
#   npm run test:integration
exit 0
