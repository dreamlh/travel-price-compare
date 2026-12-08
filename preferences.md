# Traveller defaults

Edit freely (or ask your AI agent to update this file for you).
The skill reads this first; anything said in a request overrides it.

| Setting | Value |
|---|---|
| Home city | [Not set yet — ask on first use, e.g. London, New York, Shanghai, Tokyo] |
| Home airports (in order) | [Not set yet — e.g. LON, or JFK / EWR / LGA, or SHA / PVG] |
| Home rail station | [Not set yet — optional, e.g. London St Pancras, Shanghai Hongqiao] |
| Currency | [Not set yet — default USD until set, e.g. USD, GBP, EUR, CNY, JPY] |
| Default party | 1 adult (ask if it might be more) |
| Bags | ask; if not stated, price with 1 cabin bag and show checked-bag cost separately |
| Cabin | economy |
| Max stops per flight | 1 (`constraints.max_stops: 1`) |
| Self-transfer itineraries | show, but flag; never recommend one with a connection under 3h (`constraints.min_self_transfer_minutes: 180`) |
| Stay type | any (hotel, apartment, Airbnb) |
| Stay must-haves | private bathroom; rating >= 8.0 (Booking) / 4.7 (Airbnb) (`constraints.min_rating: {"5": 4.7, "10": 8.0}`) |
| Free cancellation | prefer, show the price difference |
| Time value for "best value" | 20 (in your currency) per hour of travel (`time_value_basis: per_person`) |
| Penalties | self-transfer 50, each extra stop 15 (in your currency) |
| Price-check freshness | flag prices older than 6 hours |

## Airport / station transfers from home (for all-in cost)

Fill these in if you want the agent to include your trip to the airport/station when
comparing flights against trains:

| From home to | Typical cost per person | Typical time |
|---|---|---|
| Primary airport | [optional] | [optional] |
| Secondary airport | [optional] | [optional] |
| Main rail station | [optional] | [optional] |
