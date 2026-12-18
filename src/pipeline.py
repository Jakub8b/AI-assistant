import time                                # built-in module, used to wait between calls (free tier limit)

from data_utils import load_csv            # our function for loading CSV files
from extraction import extract_incident    # AI: message text -> checked Incident form
from routing import (                      # deterministic logistics logic from Phase 1
    build_driver_question,                 # question for the driver about questionable stops
    build_notifications,                   # notifications for customers and depots
    find_carrier,                          # channel -> carrier
    find_route,                            # carrier + date + plate -> route
)


def process_message(message: dict) -> dict:
    """Run one carrier message through the whole flow and return what should happen."""
    result = {                                             # result of the flow, filled step by step
        "message_id": message["message_id"],               # which message
        "status": "",                                      # final state of the flow
        "route_id": None,                                  # found route (if any)
        "driver_reply": None,                              # text we send back to the driver (if any)
        "notifications": [],                               # notifications for customers / depots
    }

    carrier = find_carrier(message["channel_name"])        # cheap check first: do we know this channel?
    if carrier is None:                                    # unknown channel
        result["status"] = "UNKNOWN_CARRIER"               # dispatcher must check it by hand
        return result                                      # stop here, no AI call needed

    incident = extract_incident(message["text"])           # AI reads the message and fills in the form
    if incident is None:                                   # AI failed or returned an invalid answer
        result["status"] = "EXTRACTION_FAILED"             # dispatcher must read it by hand
        return result

    if incident.delay_minutes == 0:                        # driver says everything is on time
        result["status"] = "NO_DELAY"                      # nothing to do
        return result

    if incident.plate is None:                             # we do not know which vehicle
        result["status"] = "MISSING_PLATE"                 # ask the driver
        result["driver_reply"] = "Prosím, napíš ŠPZ vozidla."
        return result

    route_date, message_time = message["received_at"].split(" ")   # "2026-12-08 09:30" -> "2026-12-08", "09:30"
    route = find_route(carrier["carrier_id"], route_date, incident.plate)   # find today's route of this vehicle
    if route is None:                                      # plate is wrong or not planned today
        result["status"] = "ROUTE_NOT_FOUND"               # ask the driver to check the plate
        result["driver_reply"] = f"ŠPZ {incident.plate} dnes nemáme na žiadnej trase. Skontroluj ju prosím."
        return result
    result["route_id"] = route["route_id"]                 # remember the found route

    if incident.delay_minutes is None:                     # delay mentioned without a number
        result["status"] = "MISSING_DELAY"                 # ask the driver for the number
        result["driver_reply"] = "Prosím, napíš, o koľko minút približne meškáš."
        return result

    delivered = incident.delivered_stops                   # stops the driver confirmed in the message, e.g. [2]
    result["status"] = "OK"                                # everything needed is known
    result["driver_reply"] = build_driver_question(route["route_id"], message_time, delivered)   # None if nothing to ask
    result["notifications"] = build_notifications(route["route_id"], message_time, incident.delay_minutes, delivered)
    return result                                          # complete result of the flow


if __name__ == "__main__":                                 # run only when this file is started directly
    for message in load_csv("carrier_messages.csv"):       # go through all 12 sample messages
        result = process_message(message)                  # whole flow for one message
        print(f"{result['message_id']}  {result['status']}  route={result['route_id']}")   # summary line
        if result["driver_reply"]:                         # there is something to send back to the driver
            print("   to driver:", result["driver_reply"].replace("\n", " | "))   # one line, new lines shown as |
        for n in result["notifications"]:                  # every prepared notification
            print(f"   {n['action']:<10} {n['channel']:<5} {n['to']:<28} {n['text']}")   # aligned columns
        time.sleep(4)                                      # short pause - free tier allows only a few calls per minute