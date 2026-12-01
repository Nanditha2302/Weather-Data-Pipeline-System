# API integration guide

## OpenWeatherMap – Current Weather endpoint
`GET https://api.openweathermap.org/data/2.5/weather`

| Param | Value |
|---|---|
| `q` | `City,CC` e.g. `Mumbai,IN` (always include country code to avoid ambiguity) |
| `appid` | your API key |
| `units` | `metric` (°C, m/s) – fixed by the client |

Free tier: 60 calls/min, 1,000,000 calls/month. The client waits `request_delay_s` (1 s) between cities.

### Example response (trimmed)
```json
{ "coord": {"lon": 72.88, "lat": 19.08},
  "weather": [{"id": 800, "main": "Clear", "description": "clear sky"}],
  "main": {"temp": 28.5, "humidity": 65, "pressure": 1012},
  "wind": {"speed": 3.6},
  "rain": {"1h": 0.4},            // only present when raining
  "dt": 1705309200,               // observation time, unix UTC
  "sys": {"country": "IN"},
  "timezone": 19800,              // seconds from UTC
  "name": "Mumbai" }
```

### Field mapping (transform step)
| API field | Column | Notes |
|---|---|---|
| `name`, `sys.country`, `coord`, `timezone` | `cities.*` | upserted |
| `weather[0].description` | `weather_conditions.condition_name` | lower-cased |
| `dt` | `weather_data.observed_at` | UTC string. **The API's observation time is used, not `now()`**, so repeated polls of an unchanged observation deduplicate |
| `main.temp` / `humidity` / `pressure` | `temperature_c` / `humidity` / `pressure_hpa` | |
| `wind.speed` | `wind_speed_mps` | default 0 |
| `rain.1h` | `rainfall_mm` | default 0 |

### Error handling (`src/api_client.py`)
| Situation | Behaviour |
|---|---|
| Timeout / connection error | retry up to `max_retries` (3) with exponential backoff 1 s, 2 s, 4 s … |
| HTTP 429 / 5xx | retry; honours `Retry-After` header |
| HTTP 401 | fail immediately – "Invalid API key" (new keys may take ~2 h to activate) |
| HTTP 404 | fail immediately – "City not found" |
| Any error | converted to `APIError`; the run continues with the other cities; recorded in `data_quality_issues` |
| Logging | API key is redacted from all error text |

### Testing an endpoint by hand
```bash
curl "https://api.openweathermap.org/data/2.5/weather?q=Mumbai,IN&units=metric&appid=$OWM_API_KEY"
```
(or import that URL into Postman).

## Internal "API": CLI reference
See the Commands table in `README.md`; every command returns exit code 0 on success.
`health` returns 0/1/2 for healthy/degraded/unhealthy so monitoring tools can use it directly.
