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
    files = [                              # all data files of the project
        "carriers.csv",
        "depots.csv",
        "customers.csv",
        "orders.csv",
        "routes.csv",
        "route_stops.csv",
        "carrier_messages.csv",
    ]
    for file_name in files:                                  # go through the files one by one
        print(f"{file_name}: {len(load_csv(file_name))}")    # file name and number of rows (without the header)