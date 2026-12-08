import csv                     # built-in module for reading CSV files
from pathlib import Path       # helper for working with file and folder paths

DATA_DIR = Path(__file__).parent.parent / "data"   # path to the "data" folder (one level above "src")


def load_csv(file_name: str) -> list[dict]:
    """Load a CSV file from the data folder as a list of dictionaries."""
    file_path = DATA_DIR / file_name                            # full path to the file
    with open(file_path, encoding="utf-8", newline="") as f:    # open the file for reading, close it automatically at the end
        reader = csv.DictReader(f)                              # each row becomes a dict {column_name: value}
        return list(reader)                                     # read all rows and return them as a list


if __name__ == "__main__":                 # run only when this file is started directly, not when imported
    carriers = load_csv("carriers.csv")    # load the carriers file
    print("Carriers:", len(carriers))      # print the number of rows (without the header)
    print(carriers[0])                     # print the first row as a dictionary

    if __name__ == "__main__":                 # run only when this file is started directly, not when imported
        depots = load_csv("depots.csv")    # load the depots file
    print("depots:", len(depots))      # print the number of rows (without the header)
    

    if __name__ == "__main__":                 # run only when this file is started directly, not when imported
        customers = load_csv("customers.csv")    # load the customers file
    print("customers:", len(customers))      # print the number of rows (without the header)


    if __name__ == "__main__":                 # run only when this file is started directly, not when imported
        orders = load_csv("orders.csv")    # load the orders file
    print("Orders:", len(orders))      # print the number of rows (without the header)


    if __name__ == "__main__":                 # run only when this file is started directly, not when imported
        routes = load_csv("routes.csv")    # load the routes file
    print("Routes:", len(routes))      # print the number of rows (without the header)

    if __name__ == "__main__":                 # run only when this file is started directly, not when imported
        route_stops = load_csv("route_stops.csv")    # load the route stops file
    print("Route Stops:", len(route_stops))      # print the number of rows (without the header)
