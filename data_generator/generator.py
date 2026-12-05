"""Synthetic E-Commerce Event Generator.

Simulates realistic user browsing, cart additions, purchase, and return events
and streams them over HTTP to the ingestion API.
"""

import argparse
import asyncio
from collections import deque
import random
import sys
import uuid
from datetime import datetime, timezone

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

import httpx
from faker import Faker

try:
    from data_generator.config import (
        BURST_LENGTH_RANGE,
        BURST_PROBABILITY,
        BURST_SPEEDUP_RANGE,
        CATEGORIES_CATALOGUE,
        CATEGORY_WEIGHTS,
        CITIES,
        DEFAULT_API_ENDPOINT,
        DEVICES,
        EVENT_WEIGHTS,
        JITTER_RANGE,
    )
except ImportError:
    from config import (  # type: ignore
        BURST_LENGTH_RANGE,
        BURST_PROBABILITY,
        BURST_SPEEDUP_RANGE,
        CATEGORIES_CATALOGUE,
        CATEGORY_WEIGHTS,
        CITIES,
        DEFAULT_API_ENDPOINT,
        DEVICES,
        EVENT_WEIGHTS,
        JITTER_RANGE,
    )

fake = Faker()

# Pre-generate a pool of 500 consistent users and stable product IDs per item
USER_POOL = [f"usr_{fake.unique.random_number(digits=5)}" for _ in range(500)]
PRODUCTS_BY_CATEGORY: dict[str, list[dict]] = {}

prod_idx = 100
for cat, items in CATEGORIES_CATALOGUE.items():
    PRODUCTS_BY_CATEGORY[cat] = []
    for item in items:
        prod_idx += 1
        PRODUCTS_BY_CATEGORY[cat].append({
            "product_id": f"prod_{prod_idx}",
            "product_name": item["name"],
            "category": cat,
            "min_price": item["price_range"][0],
            "max_price": item["price_range"][1],
        })

CATEGORY_NAMES = list(PRODUCTS_BY_CATEGORY.keys())
CATEGORY_PROBS = [CATEGORY_WEIGHTS.get(c, 1.0) for c in CATEGORY_NAMES]

CITY_LOCATIONS = [{"city": c["city"], "country": c["country"]} for c in CITIES]
CITY_PROBS = [c.get("weight", 1.0) for c in CITIES]

EVENT_TYPES = list(EVENT_WEIGHTS.keys())
EVENT_PROBS = list(EVENT_WEIGHTS.values())

DEVICE_NAMES = [d[0] for d in DEVICES]
DEVICE_PROBS = [d[1] for d in DEVICES]
RECENT_PURCHASES: deque[dict] = deque(maxlen=100)


def generate_event() -> dict:
    event_type = random.choices(EVENT_TYPES, weights=EVENT_PROBS, k=1)[0]

    if event_type == "return" and RECENT_PURCHASES:
        purchased = random.choice(RECENT_PURCHASES)
        user_id = purchased["user_id"]
        product_id = purchased["product_id"]
        product_name = purchased["product_name"]
        category = purchased["category"]
        price = purchased["price"]
        quantity = random.randint(1, purchased["quantity"])
        device = purchased["device"]
        location = dict(purchased["location"])
    else:
        category = random.choices(CATEGORY_NAMES, weights=CATEGORY_PROBS, k=1)[0]
        product = random.choice(PRODUCTS_BY_CATEGORY[category])
        device = random.choices(DEVICE_NAMES, weights=DEVICE_PROBS, k=1)[0]
        location = random.choices(CITY_LOCATIONS, weights=CITY_PROBS, k=1)[0]
        user_id = random.choice(USER_POOL)

        price = round(random.uniform(product["min_price"], product["max_price"]), 2)
        if event_type == "purchase":
            quantity = random.choices([1, 2, 3, 4], weights=[0.74, 0.16, 0.07, 0.03], k=1)[0]
        elif event_type == "add_to_cart":
            quantity = random.choices([1, 2], weights=[0.85, 0.15], k=1)[0]
        else:
            quantity = 1

        product_id = product["product_id"]
        product_name = product["product_name"]

    event = {
        "event_id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event_type": event_type,
        "user_id": user_id,
        "product_id": product_id,
        "product_name": product_name,
        "category": category,
        "price": price,
        "quantity": quantity,
        "device": device,
        "location": location,
    }
    if event_type == "purchase":
        RECENT_PURCHASES.append(event)
    return event


async def run_generator(endpoint: str, rate: float, duration: float | None = None, steady: bool = False):
    print("=" * 60)
    print("🚀 E-Commerce Real-Time Event Generator")
    print(f"📡 Target Endpoint: {endpoint}")
    print(f"⚡ Target Rate:     {rate} events/sec ({'steady' if steady else 'organic jitter + bursts'})")
    if duration:
        print(f"⏱️  Duration:        {duration} seconds")
    else:
        print("⏱️  Duration:        Continuous (Press Ctrl+C to stop)")
    print("=" * 60)

    base_delay = 1.0 / rate
    burst_remaining = 0
    burst_speedup = 1.0
    events_sent = 0
    errors_count = 0
    start_time = asyncio.get_event_loop().time()

    async with httpx.AsyncClient(timeout=5.0) as client:
        try:
            while True:
                now = asyncio.get_event_loop().time()
                if duration and (now - start_time) >= duration:
                    break

                event = generate_event()
                try:
                    resp = await client.post(endpoint, json=event)
                    if resp.status_code in (200, 201, 202):
                        events_sent += 1
                        if event["event_type"] == "purchase":
                            total = round(event["price"] * event["quantity"], 2)
                            print(f"[PURCHASE] {event['product_name'][:28]:<28} | ₹{total:>9.2f} | {event['location']['city']}")
                        elif event["event_type"] == "return":
                            total = round(event["price"] * event["quantity"], 2)
                            print(f"[RETURN]   {event['product_name'][:28]:<28} | -₹{total:>8.2f} | {event['location']['city']}")
                        elif events_sent % 25 == 0:
                            print(f"[STREAMING] {events_sent} events emitted ({event['event_type']} - {event['category']})")
                    else:
                        errors_count += 1
                        if errors_count <= 5:
                            print(f"[WARN] HTTP {resp.status_code}: {resp.text[:80]}")
                except httpx.RequestError as exc:
                    errors_count += 1
                    if errors_count == 1:
                        print(f"[WAITING] Cannot connect to {endpoint}. Is FastAPI backend running? ({exc.__class__.__name__})")
                    elif errors_count % 30 == 0:
                        print(f"[RETRYING] Waiting for backend at {endpoint}...")

                if steady:
                    await asyncio.sleep(base_delay)
                else:
                    if burst_remaining <= 0 and random.random() < BURST_PROBABILITY:
                        burst_remaining = random.randint(*BURST_LENGTH_RANGE)
                        burst_speedup = random.uniform(*BURST_SPEEDUP_RANGE)

                    if burst_remaining > 0:
                        burst_remaining -= 1
                        sleep_time = base_delay / burst_speedup
                    else:
                        sleep_time = base_delay * random.uniform(*JITTER_RANGE)

                    await asyncio.sleep(sleep_time)

        except (asyncio.CancelledError, KeyboardInterrupt):
            pass
        finally:
            elapsed = max(asyncio.get_event_loop().time() - start_time, 0.001)
            print("\n" + "=" * 60)
            print(f"⏹️  Generator stopped.")
            print(f"📊 Total Events Emitted: {events_sent}")
            print(f"⚡ Average Speed:       {round(events_sent / elapsed, 1)} events/sec")
            print("=" * 60)


def positive_rate(value: str) -> float:
    rate = float(value)
    if rate <= 0:
        raise argparse.ArgumentTypeError("Rate must be greater than zero.")
    return rate


def main():
    parser = argparse.ArgumentParser(description="Generate live e-commerce simulated events.")
    parser.add_argument("--rate", type=positive_rate, default=10.0, help="Target events per second (default: 10)")
    parser.add_argument("--endpoint", type=str, default=DEFAULT_API_ENDPOINT, help=f"Target endpoint (default: {DEFAULT_API_ENDPOINT})")
    parser.add_argument("--duration", type=float, default=None, help="Duration in seconds (default: infinite)")
    parser.add_argument("--steady", action="store_true", help="Disable jitter/bursts and emit at a constant rate")

    args = parser.parse_args()
    try:
        asyncio.run(run_generator(args.endpoint, args.rate, args.duration, steady=args.steady))
    except KeyboardInterrupt:
        print("\nExiting gracefully...")


if __name__ == "__main__":
    main()
