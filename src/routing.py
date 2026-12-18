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


def normalize_phone(phone: str) -> str:
    """Make phone numbers comparable: without spaces, dashes and brackets."""
    return "".join(ch for ch in phone if ch.isdigit() or ch == "+")   # "+420 600-100 002" -> "+420600100002"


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


def find_route_by_phone(carrier_id: str, route_date: str, phone: str) -> dict | None:
    """Return the route of this carrier on this date driven by the driver with this phone.
    None if the phone is empty, unknown, or the driver has more than one route that day (ambiguous)."""
    if not phone:                                              # e-mail messages have no sender phone
        return None                                            # nothing to look up
    wanted_phone = normalize_phone(phone)                      # phone of the sender, normalized
    matches = [route for route in load_csv("routes.csv")       # all routes ...
               if route["carrier_id"] == carrier_id            # ... of this carrier
               and route["route_date"] == route_date           # ... on this day
               and normalize_phone(route["driver_phone"]) == wanted_phone]   # ... driven by this driver
    return matches[0] if len(matches) == 1 else None           # exactly one route -> it; none or several -> None


def get_remaining_stops(route_id: str, delivered_by_message=()) -> list[dict]:
    """Return stops of the route that are not delivered yet, in stop order.
    Stops the driver confirmed in the message (delivered_by_message, e.g. [2]) count as delivered."""
    stops = load_csv("route_stops.csv")                       # load all stops of all routes
    remaining = []                                            # empty list for the result
    for stop in stops:                                        # go through stops one by one
        if (stop["route_id"] == route_id                      # this route
                and stop["status"] == "PENDING"               # scanner says: not delivered yet
                and int(stop["stop_order"]) not in delivered_by_message):   # and driver did not confirm it in the message
            remaining.append(stop)                            # add the stop to the result list
    remaining.sort(key=lambda s: int(s["stop_order"]))       # sort by stop order as a number
    return remaining                                          # list of remaining stops (can be empty)


def get_unconfirmed_stops(route_id: str, message_time: str, delivered_by_message=()) -> list[dict]:
    """Return stops whose planned time has passed but are still not delivered."""
    unconfirmed = []                                          # empty list for the result
    for stop in get_remaining_stops(route_id, delivered_by_message):   # only stops not delivered yet
        if stop["planned_arrival"] < message_time:            # planned time already passed
            unconfirmed.append(stop)                          # driver must confirm this stop
    return unconfirmed                                        # list of questionable stops (can be empty)


def get_customer(order_id: str) -> dict | None:
    """Return the customer of this order, or None if not found."""
    for order in load_csv("orders.csv"):                      # find the order first
        if order["order_id"] == order_id:                     # the wanted order
            for customer in load_csv("customers.csv"):        # then find its customer
                if customer["customer_id"] == order["customer_id"]:   # the customer of this order
                    return customer                           # whole customer row
    return None                                               # order or customer not found


def get_stop_name(stop: dict) -> str:
    """Return a human readable name of the stop: depot name or customer name."""
    if stop["stop_type"] == "DEPOT":                          # linehaul stop -> name of the depot
        for depot in load_csv("depots.csv"):                  # go through depots
            if depot["depot_id"] == stop["depot_id"]:         # the depot of this stop
                return depot["depot_name"]                    # e.g. "Praha Hostivar"
    customer = get_customer(stop["order_id"])                 # customer or dropbox stop -> reuse get_customer
    if customer is not None:                                  # customer found
        return customer["customer_name"]                      # name used in the question
    return stop["order_id"] or stop["depot_id"]               # nothing found -> fall back to the ID


def get_stop_contact(stop: dict) -> dict | None:
    """Return who to notify about this stop and how (channel, address, name)."""
    if stop["stop_type"] == "DEPOT":                          # linehaul stop -> notify the depot
        for depot in load_csv("depots.csv"):                  # go through depots
            if depot["depot_id"] == stop["depot_id"]:         # the depot of this stop
                return {"channel": "EMAIL",                   # depots get an e-mail
                        "to": depot["contact_email"],         # depot e-mail address
                        "name": depot["contact_name"]}        # person at the depot
        return None                                           # depot not found
    customer = get_customer(stop["order_id"])                 # customer or dropbox stop -> the customer
    if customer is None:                                      # no customer found
        return None                                           # nobody to notify
    return {"channel": "SMS",                                 # customers get an SMS
            "to": customer["phone"],                          # customer phone number
            "name": customer["customer_name"]}                # customer name


def build_driver_question(route_id: str, message_time: str, delivered_by_message=()) -> str | None:
    """Return one question for the driver about all questionable stops, or None."""
    unconfirmed = get_unconfirmed_stops(route_id, message_time, delivered_by_message)   # stops to be confirmed
    if not unconfirmed:                                       # empty list -> nothing to ask
        return None                                           # no question needed
    lines = []                                                # one line per questionable stop
    for stop in unconfirmed:                                  # go through all questionable stops
        stop_id = stop["order_id"] or stop["depot_id"]        # order ID, or depot ID for linehaul
        lines.append(f"- {stop_id} ({get_stop_name(stop)}): ÁNO / NIE")   # e.g. "- O1002 (Martin Svoboda): ÁNO / NIE"
    return "Sú tieto zastávky doručené?\n" + "\n".join(lines)   # header + all lines joined by new line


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


def build_notifications(route_id: str, message_time: str, delay_minutes: int, delivered_by_message=()) -> list[dict]:
    """Return one ready notification per not delivered stop: who, how, when, what and SEND / HOLD."""
    unconfirmed = [s["stop_order"] for s in get_unconfirmed_stops(route_id, message_time, delivered_by_message)]   # questionable stop numbers
    notifications = []                                                 # empty list for the result
    for stop in get_remaining_stops(route_id, delivered_by_message):   # only stops not delivered yet
        new_eta = add_minutes(stop["planned_arrival"], delay_minutes + get_stop_buffer(stop))   # planned + delay + reserve
        contact = get_stop_contact(stop)                               # who to notify and how
        stop_id = stop["order_id"] or stop["depot_id"]                 # order ID, or depot ID for linehaul
        if contact is None:                                            # nobody found
            action = "NO_CONTACT"                                      # dispatcher must solve it by hand
        elif stop["stop_order"] in unconfirmed:                        # questionable stop
            action = "HOLD"                                            # wait for the driver's answer
        else:                                                          # normal stop
            action = "SEND"                                            # notify right away
        if stop["stop_type"] == "DEPOT":                               # text for a depot
            text = f"Linehaul {route_id} príde do depa {get_stop_name(stop)} približne o {new_eta}."
        else:                                                          # text for a customer (also dropbox)
            text = f"Vaša zásielka {stop_id} bude doručená približne o {new_eta}."
        notifications.append({                                         # one notification record
            "stop_id": stop_id,                                        # which stop
            "action": action,                                          # SEND / HOLD / NO_CONTACT
            "channel": contact["channel"] if contact else "",          # EMAIL / SMS (empty if no contact)
            "to": contact["to"] if contact else "",                    # e-mail or phone (empty if no contact)
            "new_eta": new_eta,                                        # recalculated time
            "text": text,                                              # message text
        })
    return notifications                                               # list of ready notifications


def get_stop_region(stop: dict) -> str | None:
    """Return the region of a stop: depot region or region of the delivered order."""
    if stop["stop_type"] == "DEPOT":                          # linehaul stop -> region of the depot
        for depot in load_csv("depots.csv"):                  # go through depots
            if depot["depot_id"] == stop["depot_id"]:         # the depot of this stop
                return depot["region"]                        # e.g. "CZ_VYCHOD"
        return None                                           # depot not found
    for order in load_csv("orders.csv"):                      # customer or dropbox stop -> region of the order
        if order["order_id"] == stop["order_id"]:             # the order delivered at this stop
            return order["region"]                            # e.g. "CZ_PRAHA"
    return None                                               # order not found


def find_region_errors() -> list[str]:
    """Check that every route and every stop stays in the region of its carrier. Return a list of errors."""
    carrier_regions = {c["carrier_id"]: c["region"] for c in load_csv("carriers.csv")}   # lookup table: carrier -> region
    routes = {r["route_id"]: r for r in load_csv("routes.csv")}                         # lookup table: route_id -> whole route
    errors = []                                                       # empty list for found problems
    for route in routes.values():                                     # rule 1: route region = carrier region
        carrier_region = carrier_regions.get(route["carrier_id"])     # .get() returns None if the carrier is unknown
        if carrier_region != route["region"]:                         # regions do not match
            errors.append(f"{route['route_id']}: carrier {route['carrier_id']} serves {carrier_region}, route is in {route['region']}")
    for stop in load_csv("route_stops.csv"):                          # rule 2: stop region = route region
        route = routes.get(stop["route_id"])                          # the route of this stop
        if route is None:                                             # stop points to a route that does not exist
            errors.append(f"{stop['route_id']}: stop {stop['stop_order']} belongs to an unknown route")
            continue                                                  # skip to the next stop
        stop_region = get_stop_region(stop)                           # region of the depot or order
        if stop_region != route["region"]:                            # stop is outside the route region
            stop_id = stop["order_id"] or stop["depot_id"]            # order ID, or depot ID
            errors.append(f"{route['route_id']}: stop {stop_id} is in {stop_region}, route is in {route['region']}")
    return errors                                                     # empty list = data are OK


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
    check("route found by driver phone (M005: no plate in the message)",
          find_route_by_phone("C01", "2026-12-08", "+420600100007")["route_id"], "R007")   # Martin Cerny -> Praha XL
    check("route found by phone written with spaces",
          find_route_by_phone("C01", "2026-12-08", "+420 600 100 002")["route_id"], "R002")   # phone normalization works
    check("unknown phone -> None",
          find_route_by_phone("C01", "2026-12-08", "+420777000999"), None)  # nobody with this phone drives today
    check("empty phone (e-mail message) -> None",
          find_route_by_phone("C02", "2026-12-08", ""), None)               # e-mails have no sender phone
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
    check("questionable stop on R002 at 10:00",
          [s["order_id"] for s in get_unconfirmed_stops("R002", "10:00")], ["O1002"])   # 09:40 passed, still PENDING
    check("no questionable stop on R002 at 09:30",
          get_unconfirmed_stops("R002", "09:30"), [])                       # 09:40 not reached yet
    check("driver question mentions the order",
          "O1002" in build_driver_question("R002", "10:00"), True)           # question is about O1002
    check("no driver question when nothing is questionable",
          build_driver_question("R002", "09:30"), None)                     # nothing to ask
    check("driver question lists all questionable stops (R001 at 10:00)",
          [x in build_driver_question("R001", "10:00") for x in ("D02", "D03")], [True, True])   # both depots asked
    check("depot stop is notified by e-mail (R001)",
          get_stop_contact(get_remaining_stops("R001")[0])["channel"], "EMAIL")   # depot -> e-mail
    check("customer stop is notified by SMS (R002)",
          get_stop_contact(get_remaining_stops("R002")[0])["channel"], "SMS")     # customer -> SMS
    check("dropbox stop is notified by SMS to the customer (R006)",
          get_stop_contact(get_remaining_stops("R006")[0])["channel"], "SMS")     # dropbox -> customer SMS
    check("unknown order has no contact",
          get_customer("O9999"), None)                                            # order does not exist
    check("notification sent right away (R002 at 09:30, delay 40)",
          [(n["action"], n["new_eta"]) for n in build_notifications("R002", "09:30", 40)],
          [("SEND", "10:30")])                                               # normal stop -> SEND
    check("questionable stop is held (R002 at 10:00, delay 20)",
          [n["action"] for n in build_notifications("R002", "10:00", 20)], ["HOLD"])   # wait for the driver
    check("linehaul: first depot held, second sent (R001 at 09:00, delay 30)",
          [n["action"] for n in build_notifications("R001", "09:00", 30)], ["HOLD", "SEND"])   # 08:00 passed, 09:30 not yet
    check("depots are notified by e-mail (R001)",
          [n["channel"] for n in build_notifications("R001", "09:00", 30)], ["EMAIL", "EMAIL"])   # both depots
    check("region of a Bratislava customer stop (O1005)",
          get_stop_region({"stop_type": "CUSTOMER", "depot_id": "", "order_id": "O1005"}), "SK_BA")   # lookup works
    check("all routes and stops respect carrier regions",
          find_region_errors(), [])                                          # empty list = no errors in data
    check("stop confirmed in the message counts as delivered (R002, stop 2)",
          get_remaining_stops("R002", [2]), [])                             # driver wrote "dvojku mám hotovou"
    check("no driver question about a stop confirmed in the message",
          build_driver_question("R002", "10:15", [2]), None)                # M012 case: nothing to ask
    check("no notification for a stop confirmed in the message",
          build_notifications("R002", "10:15", 15, [2]), [])                # customer of O1002 gets no SMS
    print(build_driver_question("R002", "10:00"))                           # one questionable stop
    print(build_driver_question("R001", "10:00"))                           # two questionable stops
    print(get_stop_contact(get_remaining_stops("R002")[0]))                 # full contact of O1002
    for n in build_notifications("R001", "09:00", 30):                     # show notifications of R001
        print(n["action"], n["channel"], n["to"], n["text"])               # one line per notification