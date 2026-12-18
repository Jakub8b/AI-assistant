import sys                                  # command-line arguments (holdout, --no-ai)
import time                                 # built-in module, used to wait between calls (free tier limit)

from baseline_regex import find_plate       # backup: find the plate without AI when AI is unavailable
from data_utils import load_csv             # our function for loading CSV files
from extraction import extract_incident     # AI: message text -> checked Incident form
from routing import (                       # deterministic logistics logic from Phase 1
    build_driver_question,                  # question for the driver about questionable stops
    build_notifications,                    # notifications for customers and depots
    find_carrier,                           # channel -> carrier
    find_route,                             # carrier + date + plate -> route
    find_route_by_phone,                    # carrier + date + sender phone -> route
)

SERIOUS_PROBLEMS = {"ACCIDENT"}             # events the dispatcher must always know about


def build_dispatcher_alert(message: dict, reason: str, carrier=None, route=None,
                           route_date: str = "", message_time: str = "") -> str:
    """Text for the dispatcher: where, which message, why, and whom it affects."""
    lines = [f"DISPEČER | {message['channel_name']} | {message['message_id']} | {reason}"]   # header line
    lines.append(f'   "{message["text"]}"')                                                # original message
    if route:                                                                           # route is known
        notifications = build_notifications(route["route_id"], message_time, 0, ())     # all undelivered stops (delay 0 = just the list)
        contacts = [f"{n['channel']} {n['to']}" for n in notifications if n["to"]]     # "SMS +420...", "EMAIL depo@..."
        lines.append(f"   Trasa {route['route_id']} ({route['plate']}): "             # which route
                     + (", ".join(contacts) or "žiadne nedoručené zastávky"))           # whom to inform
    elif carrier:                                                                       # only the carrier is known
        routes = [r for r in load_csv("routes.csv")                                     # all routes
                  if r["carrier_id"] == carrier["carrier_id"] and r["route_date"] == route_date]   # of this carrier today
        lines.append("   Trasy dopravcu dnes: "                                         # list them for the dispatcher
                     + (", ".join(f"{r['route_id']} ({r['plate']})" for r in routes) or "žiadne"))
    return "\n".join(lines)                                                            # one text, several lines


def process_message(message: dict, use_ai: bool = True) -> dict:
    """Run one carrier message through the whole flow and return what should happen."""
    result = {                                             # result of the flow, filled step by step
        "message_id": message["message_id"],               # which message
        "status": "",                                      # final state of the flow
        "route_id": None,                                  # found route (if any)
        "route_source": None,                              # how the route was found: "phone" or "plate"
        "driver_reply": None,                              # text we send back to the driver (if any)
        "notifications": [],                               # notifications for customers / depots
        "dispatcher_alert": None,                          # text for the dispatcher (human in the loop)
    }
    route_date, message_time = message["received_at"].split(" ")   # "2026-12-08 09:30" -> "2026-12-08", "09:30"

    carrier = find_carrier(message["channel_name"])        # cheap check first: do we know this channel?
    if carrier is None:                                    # unknown channel
        result["status"] = "UNKNOWN_CARRIER"               # dispatcher must check it by hand
        result["dispatcher_alert"] = build_dispatcher_alert(message, "neznámy kanál / dopravca")
        return result                                      # stop here, no AI call needed

    phone_route = find_route_by_phone(                     # who wrote it? sender phone + today's plan -> route
        carrier["carrier_id"], route_date, message.get("sender_phone", ""))   # None for e-mails / unknown phones

    incident = extract_incident(message["text"]) if use_ai else None   # AI reads the message (or simulated outage)
    if incident is None:                                   # AI failed / unavailable / invalid answer
        result["status"] = "EXTRACTION_FAILED"             # dispatcher must read it by hand
        route = phone_route                                # backup 1: route by sender phone
        if route is None:                                  # no route by phone
            plate = find_plate(message["text"])            # backup 2: plate found by regex
            route = find_route(carrier["carrier_id"], route_date, plate) if plate else None   # and its route
        result["route_id"] = route["route_id"] if route else None   # remember it if found
        result["dispatcher_alert"] = build_dispatcher_alert(
            message, "AI nedostupná – spracuj ručne", carrier, route, route_date, message_time)
        return result                                      # nothing is sent automatically

    if incident.delay_minutes == 0:                        # driver says everything is on time
        result["status"] = "NO_DELAY"                      # nothing to do
        return result

    plate_route = (find_route(carrier["carrier_id"], route_date, incident.plate)   # route by the plate in the message
                   if incident.plate else None)            # no plate written -> nothing to look up

    if phone_route and incident.plate and (plate_route is None
                                           or plate_route["route_id"] != phone_route["route_id"]):   # plate does not fit the sender's route
        result["status"] = "PLATE_MISMATCH"                # do not guess, nothing is sent automatically
        result["route_id"] = phone_route["route_id"]       # route of the sender (for the dispatcher)
        result["route_source"] = "phone"                   # found by phone
        result["driver_reply"] = (f"Píšeš za ŠPZ {incident.plate}? Podľa plánu máš dnes "
                                  f"{phone_route['plate']}. Odpovedz ÁNO / NIE.")   # let the driver confirm
        result["dispatcher_alert"] = build_dispatcher_alert(
            message, f"ŠPZ {incident.plate} nesedí s trasou šoféra ({phone_route['plate']})",
            carrier, phone_route, route_date, message_time)
        return result

    route = phone_route or plate_route                     # phone first, plate as the second way
    if route is None:                                      # no route found at all
        if incident.plate is None:                         # and no plate in the message
            result["status"] = "MISSING_PLATE"             # ask the driver
            result["driver_reply"] = "Prosím, napíš ŠPZ vozidla."
            result["dispatcher_alert"] = build_dispatcher_alert(
                message, "chýba ŠPZ – čaká sa na šoféra", carrier, None, route_date, message_time)
        else:                                              # plate written, but not planned today
            result["status"] = "ROUTE_NOT_FOUND"           # ask the driver to check the plate
            result["driver_reply"] = f"ŠPZ {incident.plate} dnes nemáme na žiadnej trase. Skontroluj ju prosím."
            result["dispatcher_alert"] = build_dispatcher_alert(
                message, f"ŠPZ {incident.plate} nie je na žiadnej trase", carrier, None, route_date, message_time)
        return result
    result["route_id"] = route["route_id"]                 # remember the found route
    result["route_source"] = "phone" if phone_route else "plate"   # how we found it

    problem = str(getattr(incident.problem_type, "value", incident.problem_type))   # enum -> text, e.g. "ACCIDENT"

    if incident.delay_minutes is None:                     # delay mentioned without a number
        result["status"] = "MISSING_DELAY"                 # ask the driver for the number
        result["driver_reply"] = "Prosím, napíš, o koľko minút približne meškáš."
        result["dispatcher_alert"] = build_dispatcher_alert(
            message, f"meškanie neznáme ({problem})", carrier, route, route_date, message_time)
        return result

    delivered = incident.delivered_stops                   # stops the driver confirmed in the message, e.g. [2]
    result["status"] = "OK"                                # everything needed is known
    result["driver_reply"] = build_driver_question(route["route_id"], message_time, delivered)   # None if nothing to ask
    result["notifications"] = build_notifications(route["route_id"], message_time, incident.delay_minutes, delivered)
    if problem in SERIOUS_PROBLEMS:                        # e.g. accident: dispatcher must know even if all is automatic
        result["dispatcher_alert"] = build_dispatcher_alert(
            message, f"vážna udalosť: {problem}", carrier, route, route_date, message_time)
    return result                                          # complete result of the flow


if __name__ == "__main__":                                 # run only when this file is started directly
    args = sys.argv[1:]                                    # words typed after the file name
    messages_file = "carrier_messages_holdout.csv" if "holdout" in args else "carrier_messages.csv"   # which set
    use_ai = "--no-ai" not in args                         # "--no-ai" simulates an AI outage
    for message in load_csv(messages_file):                # go through all messages of the set
        result = process_message(message, use_ai)          # whole flow for one message
        print(f"{result['message_id']}  {result['status']}  route={result['route_id']}"   # summary line
              f"  ({result['route_source'] or '-'})")      # how the route was found
        if result["driver_reply"]:                         # there is something to send back to the driver
            print("   to driver:", result["driver_reply"].replace("\n", " | "))   # one line, new lines shown as |
        for n in result["notifications"]:                  # every prepared notification
            print(f"   {n['action']:<10} {n['channel']:<5} {n['to']:<28} {n['text']}")   # aligned columns
        if result["dispatcher_alert"]:                     # human in the loop needed
            print("   ⚠", result["dispatcher_alert"])      # show the dispatcher alert
        if use_ai:                                         # pause only when AI is really called
            time.sleep(4)                                  # short pause - free tier allows only a few calls per minute