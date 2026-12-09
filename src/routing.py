from data_utils import load_csv    # reuse our function for loading CSV files
from datetime import datetime, timedelta    # built-in tools for working with dates and times

def find_carrier(channel_name: str) -> dict | None:
    """Return the carrier that uses this channel, or None if no carrier matches."""
    carriers = load_csv("carriers.csv")               # load all carriers
    for carrier in carriers:                          # go through carriers one by one
        if carrier["channel_name"] == channel_name:   # does this carrier use this channel?
            return carrier                            # yes -> return it and stop the function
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

if __name__ == "__main__":                            # test only when this file is run directly
    print(add_minutes("09:40", 50))    # 40 min delay + 10 min buffer -> should print 10:30
    print(add_minutes("10:20", 43))    # dropbox: 40 min delay + 3 min buffer -> should print 11:03
    print(add_minutes("23:50", 20))    # over midnight -> should print 00:10
    print(find_route("C01", "2026-12-08", "2ac-1111"))   # plate written differently -> should return R002
    print(find_route("C01", "2026-12-08", "9ZZ 9999"))   # unknown plate -> should return None
    print(find_carrier("WA: FastTrans dispatch"))     # known channel -> should return C01
    print(find_carrier("unknown@example.com"))        # unknown channel -> should return None
for stop in get_remaining_stops("R002", "09:30"):    # which stops of R002 are still ahead at 09:30?
    print(stop)                                       # print each one on its own line
print(get_remaining_stops("R002", "12:00"))           # at 12:00 all stops are done -> []