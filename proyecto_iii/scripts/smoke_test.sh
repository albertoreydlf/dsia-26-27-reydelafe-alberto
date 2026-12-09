#!/usr/bin/env bash
# Smoke test: comprueba en segundos que la API desplegada responde bien.
# Uso: bash scripts/smoke_test.sh                                       (local)
#      bash scripts/smoke_test.sh https://dsia-sueno-api-reydelafe.onrender.com   (Render)
set -euo pipefail
BASE=${1:-http://127.0.0.1:8000}

echo "1/4 /health"
curl -sf --max-time 90 "$BASE/health" | grep -q '"status":"ok"'

echo "2/4 /predict con clima"
curl -sf --max-time 90 -X POST "$BASE/predict" -H 'Content-Type: application/json' -d '{
  "age": 29, "gender": "Female", "occupation_type": "Student", "chronotype": "Night Owl",
  "bedtime_phone_minutes": 120, "primary_bedtime_app": "TikTok / Reels",
  "screen_brightness_pct": 60, "blue_light_filter_active": 0,
  "caffeine_post_5pm_mg": 80, "physical_activity_min": 20,
  "ciudad": "Sevilla", "fecha": "2025-07-15"}' | grep -q '"prediccion"'

echo "3/4 /predict sin clima"
curl -sf --max-time 90 -X POST "$BASE/predict" -H 'Content-Type: application/json' -d '{
  "age": 29, "gender": "Female", "occupation_type": "Student", "chronotype": "Night Owl",
  "bedtime_phone_minutes": 120, "primary_bedtime_app": "TikTok / Reels",
  "screen_brightness_pct": 60, "blue_light_filter_active": 0,
  "caffeine_post_5pm_mg": 80, "physical_activity_min": 20}' | grep -q '"sin clima"'

echo "4/4 /predict con datos mal (tiene que dar 400)"
codigo=$(curl -s -o /dev/null -w "%{http_code}" --max-time 90 -X POST "$BASE/predict" \
  -H 'Content-Type: application/json' -d '{"age": "mal"}')
test "$codigo" = "400"

echo "OK: $BASE funciona"
