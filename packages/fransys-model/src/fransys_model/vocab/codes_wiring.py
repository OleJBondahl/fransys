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
        code="CONDUCTOR_ON_UNINSTALLED",
        severity=Severity.WARNING,
        stage="validators",
        who="consumer",
        cause="A conductor lands on an item that is not marked installed.",
        fix=('Mark the item installed, or remove the conductor that lands on it. Write: d.device("Q9", "DEMO-MCB-3P")'),
        page="findings-validators",
    ),
    CodeInfo(
        code="PE_CORE_WITHOUT_SERIES",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause="A protective (green-yellow) core of a cable lands on no PE pin (no series, or parked off the PE net), so it would print spare.",
        fix=(
            "Give the cabinet a PE terminal, join the device's PE pin to protective earth with fr.earth, "
            "and run the cable's series to the device so the core lands on its PE pin. "
            'Write: pe = x1.run("PE", 2, bridged=True); w1.core(GNYE, m1.motor["PE"], pe[1]); '
            'fr.earth(m1.motor["PE"], pe[1]); fr.series(x1[1:4], w1, m1.motor)'
        ),
        page="findings-validators",
    ),
    CodeInfo(
        code="NODE_POTENTIAL_CONFLICT",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause=("One physical net joins two declared nets that are rails of different supply potentials."),
        fix="No call clears this: remove the series that joins the two nets, or correct its ends.",
        page="findings-validators",
    ),
    CodeInfo(
        code="NODE_ACROSS_UNIT_BOUNDARY_OPEN",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause=(
            "A declared net joins pins in different units, no wire joins it, and a "
            "boundary pin has no other way across; a net does not cross a unit boundary."
        ),
        fix=("Join across the boundary with a wire, and keep nets inside one unit. Write: fr.series(a, b, wire=...)"),
        page="findings-validators",
    ),
    CodeInfo(
        code="NODE_ACROSS_UNIT_BOUNDARY_JOINED",
        severity=Severity.WARNING,
        stage="validators",
        who="consumer",
        cause=(
            "A declared net joins pins in different units and no wire joins it, but "
            "every boundary pin has another way across; a net does not cross a unit "
            "boundary."
        ),
        fix=("Join across the boundary with a wire, and keep nets inside one unit. Write: fr.series(a, b, wire=...)"),
        page="findings-validators",
    ),
    CodeInfo(
        code="NODE_SHORTED",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause="One physical net joins declared nets of different names. A bond to PE is no short; a rail wired to PE by mistake waits for the ERC.",
        fix="No call clears this: remove the series that joins the two nets, or correct its ends.",
        page="findings-validators",
    ),
    CodeInfo(
        code="NODE_UNREALISED",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause=("A declared net's ports fall into more than one physical net, and no single board holds them all. Not for the PE net."),
        fix=("Put every port of the declared net on one board, or wire them into one net. Write: fr.series(a, b)"),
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
        code="FUNCTION_HALF_CONNECTED",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause=("A two-port coil, load, contact, switch, protection or actuator is connected at one port and open at the other."),
        fix="Wire both ports of the function. Write: fr.series(a, b)",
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
)
