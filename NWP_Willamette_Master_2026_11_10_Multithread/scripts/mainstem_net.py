"""Full-demand net depletion at Albany and before the Salem diversion, in cfs (Jython 2.7)."""

FLAG = "mainstemFlowAugIncludeWaterSupply"


def load(network, setup, external):
    if not setup.varExists(FLAG) or str(setup.varGet(FLAG)).lower() != "true":
        return None
    if external:
        network.printWarningMessage("Mainstem net adjustment skipped for external augmentation series")
        return None
    from externalRules import DiversionFromCSV as sites
    source = setup.varGet(sites.DIVERSION_KEY)
    if not source:
        raise ValueError("Mainstem net adjustment requires diversionConfigCSV")
    tables = sites.loadDailyConfig(network.makeAbsolutePathFromWatershed(source))
    # Positive diversion, negative return. Reach 5 returns at Salem, after
    # Albany. Santiam (2-4) joins below Albany. Credit returns 2 and 5 at
    # Salem before diversion 1 up. Both Reach 1 returns are at Wilsonville.
    balances = {}
    for location, first_diversion, first_return in (("Albany", 5, 6), ("Salem", 2, 2)):
        balance = [0.] * 366
        for kind, first, sign in (("Diversion", first_diversion, 1), ("Return", first_return, -1)):
            for site in range(first, 16):
                name = "%s %d" % (kind, site)
                values = tables[name]
                for day in range(1, 366):
                    q = values[day] or 0.
                    if not 0 <= sign*q < 1e30:
                        raise ValueError("Invalid signed cfs for %s on day %d" % (name, day))
                    balance[day] += q
        network.printMessage("%s scheduled net depletion: peak %.2f cfs from %s" %
                             (location, max(balance), source))
        # Cache month/day lookups to avoid constructing HecTime in the loop.
        from datetime import date, timedelta
        first_date = date(2001, 1, 1)
        daily = {}
        for i in range(365):
            stamp = first_date + timedelta(days=i)
            daily[stamp.month, stamp.day] = max(0., balance[i+1])
        daily[2, 29] = daily[2, 28]
        balances[location] = daily
    return balances


def targets(balance, today, ahead, base, future):
    # Pair each active target with its own date before the three-day lookahead.
    adjustment = balance[today.month(), today.day()] if base > 0 else 0.
    later = balance[ahead.month(), ahead.day()] if future > 0 else 0.
    return adjustment, max(base + adjustment, future + later)
