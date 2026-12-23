"""End-of-run withdrawal accounting for native WithdrawalAccountingSV (Jython 2.7)."""
import csv
import os
import re
from withdrawal_allocations import STORAGE, PERMIT, PROJECTS, GROUPS
from itertools import izip
from java.nio.file import Files, Paths, StandardOpenOption
from java.nio.charset import StandardCharsets


def selection(setup):
    key = "withdrawalShortfallMethod"
    mode = str(setup.varGet(key)).strip().lower() if setup.varExists(key) else "priority"
    if mode not in ("priority", "shared", "both"):
        raise ValueError("Unknown withdrawalShortfallMethod: " + mode)
    return mode


def postprocess(network):
    setup = network.getStateVariable("Alternative_Setup")
    if (setup.varExists("withdrawalAccounting") and
            str(setup.varGet("withdrawalAccounting")).lower() == "true"):
        network.printMessage("Withdrawal accounting: starting junction adjustments")
        method = selection(setup)
        primary = None
        if method in ("priority", "both"):
            primary = write_report(network, setup)
        if method in ("shared", "both"):
            shared = write_report(network, setup, True)
            return primary or shared
        return primary
    network.printMessage("Withdrawal accounting: disabled by alternative configuration")


# Original attachment junctions from the exported network, in diversion/return order.
# Keep exact ResSim spelling. The removed elements themselves are never queried.
LOCATIONS = {
    '1 down': ('Willamette_at Wilsonville', 'Willamette_at Wilsonville'),
    '1 up': ('Willamette_at Salem', 'Willamette_at Wilsonville'),
    '10': ('MF Willamette_at Jasper', 'Willamette_at Eugene'),
    '11': ('MF Willamette_at Jasper', 'MF Willamette_at Jasper'),
    '12': ('Fall Creek_OUT', 'MF Willamette_at Jasper'),
    '13': ('CF WIllamette_nr Goshen', 'Willamette_at Eugene'),
    '14': ('Dorena_OUT', 'CF WIllamette_nr Goshen'),
    '15': ('Cottage Grove_OUT', 'CF WIllamette_nr Goshen'),
    '2': ('Santiam_at Jefferson', 'Willamette_at Salem'),
    '3': ('Detroit_OUT', 'No Santiam_at Mehama'),
    '4': ('So Santiam_at Waterloo', 'So Santiam+Thomas Cr'),
    '5': ('Willamette+Marys', 'Willamette_at Salem'),
    '6': ('Fern Ridge_OUT', 'Long Tom_at Monroe'),
    '7': ('Willamette_at Harrisburg', 'Willamette_at Harrisburg'),
    '8': ('Mkenzie_nr Walterville', 'McKenzie_nr Coburg'),
    '9': ('Willamette_at Eugene', 'Willamette_at Eugene'),
}
POINT_FIELDS = ("raw", "withdrawn", "returned", "original")


def point_flows(original, withdrawn, returned):
    if not (-1e30 < original < 1e30 and 0 <= withdrawn < 1e30 and 0 <= returned < 1e30):
        raise ValueError("Missing or invalid junction flow, withdrawal or return")
    return original, withdrawn, returned, original - withdrawn + returned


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
    total = sum(STORAGE[p] for p in suppliers)
    return sum(STORAGE[p]*accounts[p]["fraction"] for p in suppliers) / total


def scale(name, month, magnitude, factor):
    protected = PERMIT[name][month-1]
    return magnitude * (factor + (1.-factor)*protected)


RULE_FIELDS = ("combined", "augmentation", "limit", "target")


def shared_account(actual, observed):
    limit = observed.get("limit")
    combined = observed.get("combined")
    augmentation = observed.get("augmentation")
    for q in (combined, augmentation, limit):
        if q is not None and not 0 <= q < 1e30:
            raise ValueError("Invalid rule flow %r" % q)
    if limit is not None and (combined is None or augmentation is None):
        raise ValueError("Active cut without both minimum rule observations")
    target = max(combined or 0., augmentation or 0.)
    ratio = min(1., limit/float(target)) if target and limit is not None else 1.
    delivered = actual["demand"] * ratio
    return dict(actual, fraction=ratio, delivered=delivered,
                shortage=actual["demand"]-delivered, target=target,
                combined=combined, augmentation=augmentation, limit=limit)


def aligned_series(network, kind, name, element, parameter, times):
    record = network.getTimeSeries(kind, name, element, parameter)
    return checked_series(record, name, parameter, times)


def checked_series(record, name, parameter, times):
    if record is None:
        raise ValueError("Missing %s at %s" % (parameter, name))
    axis = record.getTimeSeriesContainer().getTimes().timeArray()
    values = record.getTSArray()
    if times is None:
        times = axis
    if (len(axis) != len(times) or len(axis) != len(values) or
            any(a.compareTimes(b) != 0 for a, b in izip(times, axis))):
        raise ValueError("Misaligned %s at %s" % (parameter, name))
    return times, values


def rule_series(network, setup, times):
    # Native scripted rules use <reservoir>-<rule>/FLOW-SPEC regardless of
    # OpValue type. Resolve records from this run only, once at CleanUp.
    run = network.getRssRun()
    # Mirror MainstemFlowAugSV.runRuleScript, including alternative overrides.
    aug = network.getStateVariable("MainstemFlowAugSV").varGet("thisSV")
    suppliers = set(aug.resvNamesSupporting) if aug.computeSV else set()
    network.printMessage("Withdrawal accounting: mainstem suppliers %s" % sorted(suppliers))
    active = setup.varGet("cutMinFlowsActive") if setup.varExists("cutMinFlowsActive") else True
    streams = {}
    missing = []
    for p in PROJECTS:
        enabled = active.get(p, True) if isinstance(active, dict) else active
        streams[p] = {}
        for field, suffix in (("combined", "Combined Min Trib"),
                              ("augmentation", "MainstemFlowAug"),
                              ("limit", "Min Flow Cuts")):
            if field == "augmentation" and p not in suppliers:
                continue
            if field == "limit" and str(enabled).lower() == "false":
                continue
            name = p + "-" + suffix
            record = run.getTSRecordByPathParts(name, "FLOW-SPEC")
            if record is None:
                if p == "Hills Creek" and field == "limit":
                    continue  # No cut rule in the reference network.
                missing.append(name)
                continue
            _, values = checked_series(record, name, "FLOW-SPEC", times)
            streams[p][field] = values
    if missing:
        raise ValueError("Missing current-run FLOW-SPEC records: " + ", ".join(missing))
    return streams


def rule_values(series, i):
    # An inactive rule may have an undefined HEC value. Zero is a real cap.
    # Only a deliberately omitted series means zero. Preserve gaps in required data.
    values = {} if "augmentation" in series else {"augmentation": 0.}
    for field, data in series.items():
        q = data[i]
        if q is None or q <= -1e30 or q in (-901, -902):
            continue
        values[field] = q
    return values


def publish_shared(records, indices, processed, report, simulation):
    """Save all raw series before changing any native output. Never reroute."""
    plans = []
    for point in sorted(records):
        rec = records[point]
        path = str(rec.getDSSPathname())
        parts = path.split("/")
        if (len(parts) != 8 or parts[0] or parts[-1] or
                parts[2].upper() != point.upper() or parts[3].upper() != "FLOW" or
                parts[5].upper() != "1DAY" or not parts[6] or
                parts[6].upper() != str(report["output_fpart"]).upper()):
            raise ValueError("Unexpected junction output for %s: %s" % (point, path))
        filename = str(rec.getDSSFilename())
        if os.path.normcase(os.path.abspath(filename)) != os.path.normcase(os.path.abspath(simulation)):
            raise ValueError("Unexpected DSS file for %s: %s (expected %s)" % (point, filename, simulation))
        parts[6] += "-BeforeDiversions"
        plans.append((point, rec, path, "/".join(parts), rec.getTSArray()[:]))
    for point, rec, path, backup, raw in plans:
        if not rec.writeTSDataAs(backup, rec.getInterpUnitsType()):
            raise IOError("Cannot save " + backup)
        if str(rec.getDSSPathname()) != path:
            rec.setDSSPathname(path)
            raise IOError("Backup changed native output path " + path)
    changed = []
    try:
        for point, rec, path, backup, raw in plans:
            changed.append((rec, path, raw))
            for i, value in izip(indices, processed[point]):
                rec.setCurrentValue(i, value)
            if not rec.writeTSData():
                raise IOError("Cannot write shared flows to " + path)
    except Exception:
        failed = []
        for rec, path, raw in changed:
            try:
                for i in indices:
                    rec.setCurrentValue(i, raw[i])
                if not rec.writeTSData():
                    failed.append(path)
            except Exception:
                failed.append(path)
        if failed:
            raise IOError("Restore failed, check BeforeDiversions for " + str(failed))
        raise


def write_report(network, setup, shared=False):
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

    times = None
    flows = {}
    for project in PROJECTS:
        pool = "Foster" if project == "Green Peter" else project
        times, flows[project] = aligned_series(network, "Reservoir", pool, "Pool", "Flow-OUT", times)

    # Group once. A return uses its diversion's factor but its own location.
    points = sorted(set(point for pair in LOCATIONS.values() for point in pair))
    junctions = {}
    publish = (shared and setup.varExists("withdrawalWriteSharedDSS") and
               str(setup.varGet("withdrawalWriteSharedDSS")).lower() == "true")
    records, processed, indices = {}, {}, []
    for point in points:
        records[point] = network.getTimeSeries("Junction", point, "", "Flow")
        times, junctions[point] = checked_series(records[point], point, "Flow", times)
        if publish:
            from array import array
            processed[point] = array("d")
    assignments = []
    for name in names:
        kind, key = name.split(" ", 1)
        index = 0 if kind == "Diversion" else 1
        assignments.append((name, key, LOCATIONS[key][index], index))
    window = network.getRssRun().getRunTimeWindow()
    start, end = window.getStartTime(), window.getEndTime()
    report = setup.varGet("_computeReport")
    tag = re.sub(r"[^A-Za-z0-9_.-]", "_", report["output_fpart"])
    dest = os.path.join(os.path.dirname(setup.varGet("fileNameSimulation")),
                        "withdrawals_%s_%s.csv" % (tag, report["compute_id"]))
    fields = FIELDS
    if shared:
        dest = os.path.join(os.path.dirname(dest), "shared_" + os.path.basename(dest))
        fields += RULE_FIELDS
        streams = rule_series(network, setup, times)
        counts = dict((p, 0) for p in PROJECTS)
    count = 0
    negative = 0
    # Match the watershed's parallel-safe Java I/O. Publish only complete reports.
    partial = Paths.get(dest + ".partial")
    stream = Files.newBufferedWriter(partial, StandardCharsets.UTF_8,
                                     StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE)
    try:
        writer = csv.writer(stream)
        writer.writerow(["Timestamp"] + [p + "__" + k for p in PROJECTS for k in fields]
                        + [key + "__fraction" for key in sorted(GROUPS)] + names
                        + [point + "__" + field for point in points for field in POINT_FIELDS])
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
                    if shared:
                        observed = rule_values(streams[p], i)
                        if "limit" in observed:
                            counts[p] += 1
                        accounts[p] = shared_account(accounts[p], observed)
                except ValueError as error:
                    raise ValueError("%s at %s: %s" % (p, row[0], error))
                row.extend(accounts[p][k] for k in fields)
            factors = dict((k, fraction(accounts, group)) for k, group in GROUPS.items())
            row.extend(factors[k] for k in sorted(GROUPS))
            totals = dict((point, [0., 0.]) for point in points)
            for name, key, point, index in assignments:
                scheduled = schedule[name][day] or 0.
                magnitude = -scheduled if index else scheduled
                if not 0 <= magnitude < 1e30:
                    raise ValueError("Invalid schedule for %s at %s" % (name, row[0]))
                amount = scale(name, t.month(), magnitude, factors[key])
                totals[point][index] += amount
                row.append(-amount if index else amount)
            for point in points:
                try:
                    values = point_flows(junctions[point][i], *totals[point])
                except ValueError as error:
                    raise ValueError("%s at %s: %s" % (point, row[0], error))
                if values[-1] < 0:
                    negative += 1
                row.extend(values)
                if publish:
                    processed[point].append(values[-1])
            if publish:
                indices.append(i)
            writer.writerow(row)
            count += 1
        if not count:
            raise ValueError("No Flow-OUT timestamps in compute window")
    finally:
        stream.close()
    Files.move(partial, Paths.get(dest))
    network.printMessage("Withdrawal accounting: %d rows in %s" % (count, dest))
    if negative:
        network.printWarningMessage("Withdrawal accounting: %d negative adjusted point flows" % negative)
    if shared:
        network.printMessage("Withdrawal accounting: days with recorded cut limits %s" % counts)
    if publish:
        publish_shared(records, indices, processed, report, setup.varGet("fileNameSimulation"))
        network.printMessage("Withdrawal accounting: wrote shared FLOW and -BeforeDiversions for %d junctions" % len(points))
    return dest
