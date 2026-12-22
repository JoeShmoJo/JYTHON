"""Daily rule observations, scoped to the active ResSim compute."""

def selection(setup):
    key = "withdrawalShortfallMethod"
    mode = str(setup.varGet(key)).strip().lower() if setup.varExists(key) else "priority"
    if mode not in ("priority", "shared", "both"):
        raise ValueError("Unknown withdrawalShortfallMethod: " + mode)
    return mode


def daily_key(t):
    return t.year()*10000 + t.month()*100 + t.day()


def observation_key(setup):
    return "_withdrawalRules_" + str(setup.varGet("_computeReport")["compute_id"])


def observe_rule(network, rule, step, kind, value):
    # Record the final evaluation for each daily rule. No globals across WAT trials.
    try:
        setup = network.getStateVariable("Alternative_Setup")
    except RuntimeError:
        return  # Standalone rule harness without Alternative_Setup
    if setup is None:
        return
    if (not setup.varExists("withdrawalAccounting") or
            str(setup.varGet("withdrawalAccounting")).lower() != "true" or
            selection(setup) == "priority"):
        return
    from NWDJyLib.cTimes import getHecTimeFromRuntimestep
    key = observation_key(setup)
    if not setup.varExists(key):
        setup.varPut(key, {})
    project = str(rule.getReservoirElement()._name)
    day = daily_key(getHecTimeFromRuntimestep(step))
    setup.varGet(key).setdefault(project, {}).setdefault(day, {})[kind] = value
