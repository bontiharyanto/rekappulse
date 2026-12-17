#!/bin/sh
set -e
cd /app
if [ ! -f node_modules/.package.json.stamp ] || ! cmp -s package.json node_modules/.package.json.stamp; then
  echo "Installing frontend dependencies..."
  npm install
  cp package.json node_modules/.package.json.stamp
fi
exec npm run dev
