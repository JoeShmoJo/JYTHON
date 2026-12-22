"""End-of-run withdrawal accounting for native WithdrawalAccountingSV (Jython 2.7)."""
import csv
import os
import re
from itertools import izip
from java.nio.file import Files, Paths, StandardOpenOption
from java.nio.charset import StandardCharsets

def postprocess(network):
    setup = network.getStateVariable("Alternative_Setup")
    if (setup.varExists("withdrawalAccounting") and
            str(setup.varGet("withdrawalAccounting")).lower() == "true"):
        return write_report(network, setup)


# Provisional upstream groups keyed by the suffix of Diversion and Return.
MIDDLE = ("Lookout Point", "Hills Creek", "Fall Creek")
COAST = ("Dorena", "Cottage Grove")
UPPER = MIDDLE + COAST
MCKENZIE = ("Cougar", "Blue River")
VALLEY = UPPER + MCKENZIE + ("Fern Ridge",)
SANTIAM = ("Detroit", "Green Peter")
PROJECTS = VALLEY + SANTIAM
GROUPS = {
    "1 up": PROJECTS, "1 down": PROJECTS, "2": SANTIAM,
    "3": ("Detroit",), "4": ("Green Peter",), "5": VALLEY,
    "6": ("Fern Ridge",), "7": UPPER + MCKENZIE, "8": MCKENZIE,
    "9": UPPER, "10": MIDDLE, "11": MIDDLE, "12": ("Fall Creek",),
    "13": COAST, "14": ("Dorena",), "15": ("Cottage Grove",)
}
FIELDS = ("release", "minimum", "demand", "minimum_deficit", "delivered",
          "shortage", "fraction", "above_combined")


def account(release, minimum, demand):
    for value in (release, minimum, demand):
        if value is None or not 0 <= value < 1e30:
            raise ValueError("Invalid flow in cfs: %r" % value)
    available = max(0., release - minimum)
    delivered = min(available, demand)
    return dict(release=release, minimum=minimum, demand=demand,
                minimum_deficit=max(0., minimum-release), delivered=delivered,
                shortage=demand-delivered,
                fraction=delivered/float(demand) if demand else 1.,
                above_combined=max(0., available-demand))


def fraction(accounts, suppliers):
    demand = sum(accounts[p]["demand"] for p in suppliers)
    if not demand:
        return 1.
    return sum(accounts[p]["delivered"] for p in suppliers) / float(demand)


def release_series(network):
    # The Green Peter minimum and demand are targets at Foster.
    times = None
    flows = {}
    for project in PROJECTS:
        pool = "Foster" if project == "Green Peter" else project
        record = network.getTimeSeries("Reservoir", pool, "Pool", "Flow-OUT")
        axis = record.getTimeSeriesContainer().getTimes().timeArray()
        flows[project] = record.getTSArray()
        if times is None:
            times = axis
        if (len(axis) != len(times) or len(axis) != len(flows[project]) or
                any(a.compareTimes(b) != 0 for a, b in izip(times, axis))):
            raise ValueError("Misaligned Flow-OUT at " + pool)
    return times, flows


def write_report(network, setup):
    from externalRules import DiversionFromCSV as sites
    from externalRules import MinFlowPlusWithdrawal as rule

    minima = network.getStateVariable("MinFlowTribsSV").varGet("thisSV")
    minimum = dict((p, minima.get365List(p)) for p in PROJECTS)
    path = rule._resolveConfigPath(network, rule.WITHDRAWAL_KEY, rule.DEFAULT_WITHDRAWAL_CSV)
    tables = rule.loadDailyConfig(path, "withdrawal")
    demand = dict((p, tables[rule._findColumnForReservoir(p, tables.keys())])
                  for p in PROJECTS)
    schedule = sites.loadDailyConfig(sites._resolveConfigPath(
        network, sites.DIVERSION_KEY, sites.DEFAULT_DIVERSION_CSV))
    names = sorted(schedule)
    expected = set(prefix + key for key in GROUPS for prefix in ("Diversion ", "Return "))
    if set(names) != expected:
        raise ValueError("Unmatched diversion/return columns: %s" % sorted(expected ^ set(names)))

    times, flows = release_series(network)
    window = network.getRssRun().getRunTimeWindow()
    start, end = window.getStartTime(), window.getEndTime()
    report = setup.varGet("_computeReport")
    tag = re.sub(r"[^A-Za-z0-9_.-]", "_", report["output_fpart"])
    dest = os.path.join(os.path.dirname(setup.varGet("fileNameSimulation")),
                        "withdrawals_%s_%s.csv" % (tag, report["compute_id"]))
    count = 0
    # Match the watershed's parallel-safe Java I/O. Publish only complete reports.
    partial = Paths.get(dest + ".partial")
    stream = Files.newBufferedWriter(partial, StandardCharsets.UTF_8,
                                     StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE)
    try:
        writer = csv.writer(stream)
        writer.writerow(["Timestamp"] + [p + "__" + k for p in PROJECTS for k in FIELDS]
                        + [key + "__fraction" for key in sorted(GROUPS)] + names)
        for i, stamp in enumerate(times):
            if stamp.compareTimes(start) < 0 or stamp.compareTimes(end) > 0:
                continue
            t = stamp.clone()
            t.showTimeAsBeginningOfDay(False)
            day = rule._genericDayOfYear(t)
            row = [str(t.dateAndTime(-13)).replace(",", "")]
            accounts = {}
            for p in PROJECTS:
                try:
                    accounts[p] = account(flows[p][i], minimum[p][day] or 0.,
                                          demand[p][day] or 0.)
                except ValueError as error:
                    raise ValueError("%s at %s: %s" % (p, row[0], error))
                row.extend(accounts[p][k] for k in FIELDS)
            factors = dict((k, fraction(accounts, group)) for k, group in GROUPS.items())
            row.extend(factors[k] for k in sorted(GROUPS))
            row.extend((schedule[n][day] or 0.) * factors[n.split(" ", 1)[1]] for n in names)
            writer.writerow(row)
            count += 1
        if not count:
            raise ValueError("No Flow-OUT timestamps in compute window")
    finally:
        stream.close()
    Files.move(partial, Paths.get(dest))
    network.printMessage("Withdrawal accounting: %d rows in %s" % (count, dest))
    return dest
