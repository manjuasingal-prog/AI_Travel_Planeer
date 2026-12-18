from datetime import datetime, timedelta
from urllib.parse import quote


def _compute_checkout(start_date_str: str, days: int):
    try:
        start_dt = datetime.strptime(start_date_str, "%Y-%m-%d")
        end_dt = start_dt + timedelta(days=max(1, int(days)))
        return start_dt.strftime("%Y-%m-%d"), end_dt.strftime("%Y-%m-%d")
    except Exception:
        return "", ""


def build_hotel_links(destination: str, start_date: str = "", days: int = 3, travelers: int = 2):
    destination = str(destination or "").strip()
    if not destination:
        return []
    checkin, checkout = _compute_checkout(start_date, days)
    guests = max(1, int(travelers or 1))

    booking_url = f"https://www.booking.com/searchresults.html?ss={quote(destination)}&group_adults={guests}"
    if checkin and checkout:
        booking_url += f"&checkin={checkin}&checkout={checkout}"

    airbnb_url = f"https://www.airbnb.com/s/{quote(destination)}/homes?adults={guests}"
    if checkin and checkout:
        airbnb_url += f"&checkin={checkin}&checkout={checkout}"

    google_hotels_url = (
        f"https://www.google.com/travel/hotels/{quote(destination)}"
        + (f"?dates={checkin}%20to%20{checkout}" if checkin and checkout else "")
    )
    maps_url = f"https://www.google.com/maps/search/{quote(f'hotels in {destination}')}"

    return [
        {
            "provider": "Booking.com",
            "tag": "Best for hotels & resorts",
            "description": f"Live hotel prices and free cancellation stays in {destination} for {guests} guest(s).",
            "url": booking_url,
        },
        {
            "provider": "Google Hotels",
            "tag": "Price comparison",
            "description": f"Compare rates across major booking platforms with map & review filters in {destination}.",
            "url": google_hotels_url,
        },
        {
            "provider": "Airbnb",
            "tag": "Villas & apartments",
            "description": f"Entire homes, boutique stays, and local apartments in {destination}.",
            "url": airbnb_url,
        },
        {
            "provider": "Google Maps",
            "tag": "Neighborhood view",
            "description": f"Explore hotel locations near key attractions in {destination}.",
            "url": maps_url,
        },
    ]


def build_transport_links(origin: str, destination: str, start_date: str = "", travelers: int = 2):
    origin = str(origin or "").strip()
    destination = str(destination or "").strip()
    if not destination:
        return []

    links = []
    if origin:
        links.append(
            {
                "mode": "All Routes (Rome2Rio)",
                "badge": "Multi-modal",
                "description": f"Compare flights, trains, buses, and driving routes from {origin} to {destination}.",
                "url": f"https://www.rome2rio.com/map/{quote(origin)}/{quote(destination)}",
            }
        )
        links.append(
            {
                "mode": "Google Flights",
                "badge": "Air Travel",
                "description": f"Search flight schedules and fares from {origin} to {destination}.",
                "url": f"https://www.google.com/travel/flights?q={quote(f'Flights to {destination} from {origin}')}",
            }
        )
        links.append(
            {
                "mode": "Google Maps Directions",
                "badge": "Road & Transit",
                "description": f"Turn-by-turn driving and public transit directions from {origin} to {destination}.",
                "url": f"https://www.google.com/maps/dir/?api=1&origin={quote(origin)}&destination={quote(destination)}",
            }
        )
        links.append(
            {
                "mode": "Trains & Buses",
                "badge": "Rail & Coach",
                "description": f"Check train and intercity bus options between {origin} and {destination}.",
                "url": f"https://www.google.com/search?q={quote(f'trains and buses from {origin} to {destination}')}",
            }
        )
    else:
        links.append(
            {
                "mode": "Local Transit & Maps",
                "badge": "Getting Around",
                "description": f"Explore transit routes, stations, and local cabs in {destination}.",
                "url": f"https://www.google.com/maps/search/{quote(f'public transit in {destination}')}",
            }
        )
        links.append(
            {
                "mode": "Google Flights",
                "badge": "Air Travel",
                "description": f"Search flights to {destination}.",
                "url": f"https://www.google.com/travel/flights?q={quote(f'Flights to {destination}')}",
            }
        )

    return links
