"""The model validators' codes about wiring, supplies, PLC and ratings (BUILD-MESSAGES M1)."""

from fransys_model.kernel import CodeInfo, Severity

FINDING_CODES: tuple[CodeInfo, ...] = (
    CodeInfo(
        code="CABLE_CORES_FEWER",
        severity=Severity.WARNING,
        stage="validators",
        who="consumer",
        cause="A cable item carries fewer cores than its product has core colours.",
        fix=("Use as many cores as the product has colours, each wired or marked spare. Write: W1.spare()"),
        page="findings-validators",
    ),
    CodeInfo(
        code="CABLE_CORES_MORE",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause="A cable item carries more cores than its product has core colours.",
        fix=("Use as many cores as the product has colours, each wired or marked spare. Write: W1.spare()"),
        page="findings-validators",
    ),
    CodeInfo(
        code="GAUGE_UNKNOWN",
        severity=Severity.INFO,
        stage="validators",
        who="consumer",
        cause="A cable part states its cross-section as unknown, so its lists print the word unknown.",
        fix="Add gauge_mm2 from the datasheet when known.",
        page="findings-validators",
    ),
    CodeInfo(
        code="CONDUCTOR_ON_UNINSTALLED",
        severity=Severity.WARNING,
        stage="validators",
        who="consumer",
        cause="A conductor lands on an item that is not marked installed.",
        fix=('Mark the item installed, or remove the conductor that lands on it. Write: d.device("Q9", "DEMO-MCB-3P")'),
        page="findings-validators",
    ),
    CodeInfo(
        code="CORE_ON_PE_NOT_GNYE",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause=("A cable core that is not green-yellow (GNYE) lands on a port with role PE; a screen core (`SH`) is exempt."),
        fix=("The PE core is GNYE (IEC 60204-1): land the GNYE core on the PE port, and another core elsewhere. Write: W1.core(GNYE, a, b)"),
        page="findings-validators",
    ),
    CodeInfo(
        code="PE_CORE_WITHOUT_SERIES",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause="A protective (green-yellow) core of a cable lands on no PE pin (no series, or parked off the PE net), so it would print spare.",
        fix=(
            "Give the cabinet a PE terminal, join the device's PE pin to protective earth with d.earth, "
            "and run the cable's series to the device so the core lands on its PE pin. "
            'Write: pe = x1.run("PE", 2, bridged=True); w1.core(GNYE, m1.motor["PE"], pe[1]); '
            'd.earth(m1.motor["PE"], pe[1]); d.series(x1[1:4], w1, m1.motor)'
        ),
        page="findings-validators",
    ),
    CodeInfo(
        code="GNYE_NOT_PE_DECLARED",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause=("A green-yellow conductor is on a net that a declared net lists and that is not PE (IEC 60445 keeps green-yellow for PE)."),
        fix=("Use green-yellow only on the PE net, which `d.earth` declares. Write: d.earth(*pins)"),
        page="findings-validators",
    ),
    CodeInfo(
        code="GNYE_NOT_PE_UNDECLARED",
        severity=Severity.WARNING,
        stage="validators",
        who="consumer",
        cause=("A green-yellow conductor is on a net that is not PE and that no declared net lists (IEC 60445 keeps green-yellow for PE)."),
        fix=("Use green-yellow only on the PE net, which `d.earth` declares. Write: d.earth(*pins)"),
        page="findings-validators",
    ),
    CodeInfo(
        code="LOADS_ABOVE_LIMIT",
        severity=Severity.WARNING,
        stage="validators",
        who="consumer",
        cause="The loads one limit bounds sum above it; none is above it alone.",
        fix=('Lower the loads\' summed draw below the limit, or split them across more limits. Write: nominal_current = "0.5 A"'),
        page="findings-validators",
    ),
    CodeInfo(
        code="LOAD_ABOVE_LIMIT",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause="A load's stated draw is above the limit that bounds it.",
        fix=("Lower the load's stated draw below its limit, or raise the source's limit. Write: nominal_current_a = \"0.5\""),
        page="findings-validators",
    ),
    CodeInfo(
        code="NET_POTENTIAL_CONFLICT",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause=("One physical net joins two declared nets that are rails of different supply potentials."),
        fix="No call clears this: remove the series that joins the two nets, or correct its ends.",
        page="findings-validators",
    ),
    CodeInfo(
        code="NET_ACROSS_UNIT_BOUNDARY_OPEN",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause=(
            "A declared net joins pins in different units, no wire joins it, and a "
            "boundary pin has no other way across; a net does not cross a unit boundary."
        ),
        fix=("Join across the boundary with a wire, and keep nets inside one unit. Write: d.series(a, b, wire=...)"),
        page="findings-validators",
    ),
    CodeInfo(
        code="NET_ACROSS_UNIT_BOUNDARY_JOINED",
        severity=Severity.WARNING,
        stage="validators",
        who="consumer",
        cause=(
            "A declared net joins pins in different units and no wire joins it, but "
            "every boundary pin has another way across; a net does not cross a unit "
            "boundary."
        ),
        fix=("Join across the boundary with a wire, and keep nets inside one unit. Write: d.series(a, b, wire=...)"),
        page="findings-validators",
    ),
    CodeInfo(
        code="NET_SHORTED",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause="One physical net joins declared nets of different names.",
        fix="No call clears this: remove the series that joins the two nets, or correct its ends.",
        page="findings-validators",
    ),
    CodeInfo(
        code="NET_UNREALISED",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause=("A declared net's ports fall into more than one physical net, and no single board holds them all. Not for the PE net."),
        fix=("Put every port of the declared net on one board, or wire them into one net. Write: d.series(a, b)"),
        page="findings-validators",
    ),
    CodeInfo(
        code="PE_NOT_GNYE",
        severity=Severity.WARNING,
        stage="validators",
        who="consumer",
        cause=("A single wire on a PE net is not green-yellow (an empty colour is not a finding)."),
        fix=("Colour a PE wire green-yellow. Write: d.series(a, b, wire=(fr.colours.GNYE, 0.75))"),
        page="findings-validators",
    ),
    CodeInfo(
        code="PE_PORT_OFF_PE",
        severity=Severity.WARNING,
        stage="validators",
        who="consumer",
        cause="A port with role PE is on a net that is not PE.",
        fix="Put a port with role PE on the PE net. Write: d.earth(*pins)",
        page="findings-validators",
    ),
    CodeInfo(
        code="PLC_BINDING_SIGNAL_MISMATCH",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause=(
            "A PLC binding's channel does not have the signal type the request asked for (or "
            "is not a declared channel at all). The message names the asked kind, the channel, "
            "its kind and both fixes."
        ),
        fix=('Bind the request to a channel of the signal type it asked for. Write: K1.coil.plc(fr.DO, "pump-run")'),
        page="findings-validators",
    ),
    CodeInfo(
        code="PLC_BINDING_WIRING_MISMATCH",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause=(
            "A PLC binding disagrees with the wiring: the request or channel function is wired to a different channel or request than its binding."
        ),
        fix=('Wire the request to the channel its binding names, or change the binding. Write: K1.coil.plc(fr.DO, "pump-run")'),
        page="findings-validators",
    ),
    CodeInfo(
        code="PLC_SIGNAL_NAME_TWICE",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause=(
            "Two channels of one WAGO module are written under one CDP name (a repeated spare label, a label equal to a signal name), "
            "or two devices of one controller carry signal names that are one CDP name; CDP keeps letters, digits and underscores."
        ),
        fix='Rename one so the names differ in letters or digits. Write: K1.coil.plc(fr.DO, "pump-run")',
        page="findings-validators",
    ),
    CodeInfo(
        code="SIGNAL_MISMATCH",
        severity=Severity.WARNING,
        stage="validators",
        who="consumer",
        cause=(
            "A digital output (a PLC DO or relay channel, or a signal function that is a DO) is wired to another PLC channel or signal function "
            "that is not a digital input. The message names both functions and their signals."
        ),
        fix='Wire the output to a function whose signal is DI, or correct the signal the part states for the wrong end. Write: signal = "di"',
        page="findings-validators",
    ),
    CodeInfo(
        code="FUNCTION_HALF_CONNECTED",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause=("A two-port coil, load, contact, switch, protection or actuator is connected at one port and open at the other."),
        fix="Wire both ports of the function. Write: d.series(a, b)",
        page="findings-validators",
    ),
    CodeInfo(
        code="POTENTIAL_IN_TWO_SUPPLIES",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause="One potential name is a rail of two differently named supplies.",
        fix=('Declare each rail name in one supply only. Write: d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))'),
        page="findings-validators",
    ),
    CodeInfo(
        code="POTENTIAL_WITHOUT_SUPPLY",
        severity=Severity.WARNING,
        stage="validators",
        who="consumer",
        cause="A net potential no supply declares: its pins get no rank and no power symbol.",
        fix=('Declare every net potential with a supply. Write: d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))'),
        page="findings-validators",
    ),
    CodeInfo(
        code="RAIL_DUPLICATE_POTENTIAL",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause="Two rail groups of one potential in one unit are joined by no wiring inside the unit.",
        fix='Bond them inside the unit, or flag one group per potential across a unit boundary. Write: x.run("24V", 4, bridged=True, rail=True)',
        page="findings-validators",
    ),
    CodeInfo(
        code="RAIL_ON_FUSED",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause="A rail group holds a terminal whose part has a protective link (a fuse in the path).",
        fix='Flag the supply side of the fuse, not a fused terminal. Write: x.run("24V", 4, bridged=True, rail=True)',
        page="findings-validators",
    ),
    CodeInfo(
        code="RAIL_WITHOUT_POTENTIAL",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause="A rail group carries no power potential.",
        fix='Declare the potential first, then flag the group. Write: d.dc_supply("S", plus=x[1], minus=y[1], voltage=24)',
        page="findings-validators",
    ),
    CodeInfo(
        code="RATING_BREAKING_BELOW_FAULT",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause=("A protective device breaks less current than the prospective fault at its position."),
        fix=(
            "Use a protective device that breaks more than the prospective fault current. "
            'Write: breaking_capacity = [{{ nom = "15000 A", at = ["DC", "24 V"] }}]'
        ),
        page="findings-validators",
    ),
)
