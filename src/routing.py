from datetime import datetime, timedelta    # built-in tools for working with dates and times

from data_utils import load_csv             # reuse our function for loading CSV files


BUFFER_MINUTES = {      # reserve time per stop type / parcel size, in minutes (project rule)
    "STANDARD": 10,     # normal parcel delivered to a customer
    "XL": 30,           # oversized parcel delivered to a customer
    "DROPBOX": 3,       # parcel put into a dropbox
    "DEPOT": 30,        # linehaul stop at a depot
}


def find_carrier(channel_name: str) -> dict | None:
    """Return the carrier that uses this channel, or None if no carrier matches."""
    carriers = load_csv("carriers.csv")               # load all carriers
    for carrier in carriers:                          # go through carriers one by one
        if carrier["channel_name"].strip().lower() == channel_name.strip().lower():   # compare without case and extra spaces
            return carrier                            # match found -> return it and stop the function
    return None                                       # the loop ended without a match


def normalize_plate(plate: str) -> str:
    """Make plates comparable: uppercase, without spaces and dashes."""
    return plate.upper().replace(" ", "").replace("-", "")    # "2ac-1111" -> "2AC1111"


def find_route(carrier_id: str, route_date: str, plate: str) -> dict | None:
    """Return the route of this carrier on this date driven by this plate, or None."""
    routes = load_csv("routes.csv")                            # load all routes
    wanted_plate = normalize_plate(plate)                      # plate from the message, normalized
    for route in routes:                                       # go through routes one by one
        if (route["carrier_id"] == carrier_id                  # same carrier
                and route["route_date"] == route_date          # same day
                and normalize_plate(route["plate"]) == wanted_plate):   # same vehicle
            return route                                       # match found -> return it
    return None                                                # no matching route


def get_remaining_stops(route_id: str) -> list[dict]:
    """Return stops of the route that are not delivered yet, in stop order."""
    stops = load_csv("route_stops.csv")                       # load all stops of all routes
    remaining = []                                            # empty list for the result
    for stop in stops:                                        # go through stops one by one
        if stop["route_id"] == route_id and stop["status"] == "PENDING":   # this route and not delivered yet
            remaining.append(stop)                            # add the stop to the result list
    remaining.sort(key=lambda s: int(s["stop_order"]))       # sort by stop order as a number
    return remaining                                          # list of remaining stops (can be empty)


def add_minutes(time_text: str, minutes: int) -> str:
    """Add minutes to a time like "09:40" and return the new time as text."""
    time_value = datetime.strptime(time_text, "%H:%M")    # text "09:40" -> real time value
    new_time = time_value + timedelta(minutes=minutes)    # add the minutes
    return new_time.strftime("%H:%M")                     # real time value -> text "10:30"


def get_stop_buffer(stop: dict) -> int:
    """Return the reserve time in minutes for one stop."""
    if stop["stop_type"] in ("DEPOT", "DROPBOX"):         # depot and dropbox have a fixed reserve
        return BUFFER_MINUTES[stop["stop_type"]]          # look up the value by stop type
    orders = load_csv("orders.csv")                       # customer stop -> we need the parcel size
    for order in orders:                                  # find the order delivered at this stop
        if order["order_id"] == stop["order_id"]:         # the order delivered at this stop
            return BUFFER_MINUTES[order["parcel_size"]]   # STANDARD -> 10, XL -> 30
    return BUFFER_MINUTES["STANDARD"]                     # order not found -> use the normal reserve

def calculate_new_etas(route_id: str, delay_minutes: int) -> list[dict]:
    """Return not delivered stops of the route with planned and new arrival time."""
    result = []                                                    # empty list for the result
    for stop in get_remaining_stops(route_id):                     # only stops not delivered yet
        buffer = get_stop_buffer(stop)                             # reserve for this stop (10 / 30 / 3)
        new_eta = add_minutes(stop["planned_arrival"], delay_minutes + buffer)   # planned + delay + reserve
        result.append({                                            # one small record per stop
            "stop_order": stop["stop_order"],                      # position on the route
            "order_id": stop["order_id"],                          # customer stop (empty for depot)
            "depot_id": stop["depot_id"],                          # depot stop (empty for customer)
            "planned_arrival": stop["planned_arrival"],            # original time
            "new_eta": new_eta,                                    # recalculated time
        })
    return result                                                  # list of stops with new ETA

def check(name: str, actual, expected) -> None:
    """Compare a real result with the expected one and print OK or CHYBA."""
    if actual == expected:                                  # result matches what we expect
        print(f"OK     {name}")                            # short line: test passed
    else:                                                   # result is different
        print(f"CHYBA  {name}: got {actual!r}, expected {expected!r}")   # show both values


if __name__ == "__main__":                                  # tests run only when this file is run directly
    check("carrier found by WhatsApp group (any case, extra space)",
          find_carrier("wa: fasttrans dispatch ")["carrier_id"], "C01")      # we compare only the ID
    check("unknown channel -> None",
          find_carrier("unknown@example.com"), None)                        # no carrier uses this channel
    check("route found by plate written differently",
          find_route("C01", "2026-12-08", "2ac-1111")["route_id"], "R002")  # plate normalization works
    check("unknown plate -> None",
          find_route("C01", "2026-12-08", "9ZZ 9999"), None)                # no route with this plate
    check("remaining stops of R002 (stop 1 delivered)",
          [s["stop_order"] for s in get_remaining_stops("R002")], ["2"])    # only O1002 is left
    check("late stop not delivered yet is kept (R008, plan 09:15)",
          [s["order_id"] for s in get_remaining_stops("R008")], ["O1006"])  # status wins over planned time
    check("finished route has no stops left (R004)",
          get_remaining_stops("R004"), [])                                  # everything delivered
    check("buffers by service type (standard, dropbox, XL)",
          [get_stop_buffer(get_remaining_stops(r)[0]) for r in ("R002", "R006", "R007")],
          [10, 3, 30])                                                       # first stop of each route
    check("buffers on linehaul R001 (depots)",
          [get_stop_buffer(s) for s in get_remaining_stops("R001")], [30, 30])   # depots = 30
    check("add 50 minutes",
          add_minutes("09:40", 50), "10:30")                                # normal addition
    check("add minutes over midnight",
          add_minutes("23:50", 20), "00:10")                                # time wraps after midnight
    check("new ETAs on R002, delay 40 min",
          [s["new_eta"] for s in calculate_new_etas("R002", 40)],
          ["10:30"])                                                         # 09:40 + 40 + 10