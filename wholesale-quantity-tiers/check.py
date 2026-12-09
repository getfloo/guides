"""Quote full cases using a synthetic wholesale minimum and tier schedule."""
tiers = [(2,2100),(5,1900),(10,1750)]


def quote(cases):
    if type(cases) is not int or cases < tiers[0][0]:
        return None
    unit = next(cents for count,cents in reversed(tiers) if cases >= count)
    return cases,unit,cases*unit


assert quote(1) is None and quote(2.5) is None
assert quote(2) == (2,2100,4200)
assert quote(5) == (5,1900,9500)
assert quote(11) == (11,1750,19250)
print("Rejected below-minimum and fractional cases; selected the tier at each threshold.")
