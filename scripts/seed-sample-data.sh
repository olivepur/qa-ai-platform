#!/bin/bash
# Seed sample data into the platform via API
API_URL="${API_URL:-http://localhost:8000}"

echo "Ingesting Jira sample data..."
curl -s -X POST "$API_URL/api/v1/ingest/jira" \
  -H "Content-Type: application/json" \
  -d '{"max_results": 10}' | jq .

echo "Ingesting Codebeamer sample data..."
curl -s -X POST "$API_URL/api/v1/ingest/codebeamer" \
  -H "Content-Type: application/json" \
  -d '{"max_results": 10}' | jq .

echo "Ingesting GitHub sample data..."
curl -s -X POST "$API_URL/api/v1/ingest/github" \
  -H "Content-Type: application/json" \
  -d '{}' | jq .

echo "Done."
