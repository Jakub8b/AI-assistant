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


def get_remaining_stops(route_id: str, message_time: str) -> list[dict]:
    """Return stops of the route planned at or after the message time, in stop order."""
    stops = load_csv("route_stops.csv")                       # load all stops of all routes
    remaining = []                                            # empty list for the result
    for stop in stops:                                        # go through stops one by one
        if stop["route_id"] == route_id and stop["planned_arrival"] >= message_time:   # this route and not reached yet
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


if __name__ == "__main__":                                # test only when this file is run directly
    for stop in get_remaining_stops("R002", "09:30"):     # last mile route
        print(stop["order_id"], get_stop_buffer(stop))    # should print: O1002 10, O1003 3, O1004 30
    for stop in get_remaining_stops("R001", "06:00"):     # linehaul route
        print(stop["depot_id"], get_stop_buffer(stop))    # should print: D02 30, D03 30
    print(add_minutes("09:40", 50))                       # should print 10:30
    print(add_minutes("10:20", 43))                       # should print 11:03
    print(add_minutes("23:50", 20))                       # should print 00:10
    print(find_route("C01", "2026-12-08", "2ac-1111"))    # should return R002
    print(find_route("C01", "2026-12-08", "9ZZ 9999"))    # should return None
    print(find_carrier("wa: fasttrans dispatch "))        # different case + space -> should still return C01
    print(find_carrier("unknown@example.com"))            # should return None
    for stop in get_remaining_stops("R002", "09:30"):     # stops of R002 still ahead at 09:30
        print(stop)                                       # print each one on its own line
    print(get_remaining_stops("R002", "12:00"))           # all stops done -> []