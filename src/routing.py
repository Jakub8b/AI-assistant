from data_utils import load_csv    # reuse our function for loading CSV files


def find_carrier(channel_name: str) -> dict | None:
    """Return the carrier that uses this channel, or None if no carrier matches."""
    carriers = load_csv("carriers.csv")               # load all carriers
    for carrier in carriers:                          # go through carriers one by one
        if carrier["channel_name"] == channel_name:   # does this carrier use this channel?
            return carrier                            # yes -> return it and stop the function
    return None                                       # the loop ended without a match


if __name__ == "__main__":                            # test only when this file is run directly
    print(find_carrier("WA: FastTrans dispatch"))     # known channel -> should return C01
    print(find_carrier("unknown@example.com"))        # unknown channel -> should return None