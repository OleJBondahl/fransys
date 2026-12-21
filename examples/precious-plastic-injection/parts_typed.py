"""Generated from example_parts. Do not edit: regenerate with python -m fransys parts-module."""

from typing import TYPE_CHECKING, ClassVar, Literal, Never, override

from fransys import Terminal, Throw, TypedDevice, TypedFn

SOURCES = ("example_parts",)
LIBRARY_DIGEST = "be7fd8573174affd9bbe4585f760db36d2f905daf858d0a82613e489f469d08e"


class P_1085039__port_1(TypedFn):
    P_1: Terminal
    P_2: Terminal
    P_3: Terminal
    P_4: Terminal
    P_5: Terminal
    P_6: Terminal
    P_7: Terminal
    P_8: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(
            self, m: Literal["1", 1, "2", 2, "3", 3, "4", 4, "5", 5, "6", 6, "7", 7, "8", 8]
        ) -> Terminal: ...


class P_1085039(TypedDevice[Literal["port_1"], "P_1085039"]):
    mpn: ClassVar[str] = "1085039"
    port_1: P_1085039__port_1
    P_1: Terminal
    P_2: Terminal
    P_3: Terminal
    P_4: Terminal
    P_5: Terminal
    P_6: Terminal
    P_7: Terminal
    P_8: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(
            self, m: Literal["1", 1, "2", 2, "3", 3, "4", 4, "5", 5, "6", 6, "7", 7, "8", 8]
        ) -> Terminal: ...


class P_1119304(TypedDevice[Never, "P_1119304"]):
    mpn: ClassVar[str] = "1119304"


class P_1119405(TypedDevice[Never, "P_1119405"]):
    mpn: ClassVar[str] = "1119405"


class P_1757022__x(TypedFn):
    P_1: Terminal
    P_2: Terminal
    P_3: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["1", 1, "2", 2, "3", 3]) -> Terminal: ...


class P_1757022(TypedDevice[Literal["x"], "P_1757022"]):
    mpn: ClassVar[str] = "1757022"
    x: P_1757022__x
    P_1: Terminal
    P_2: Terminal
    P_3: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["1", 1, "2", 2, "3", 3]) -> Terminal: ...


class P_1757255__x(TypedFn):
    P_1: Terminal
    P_2: Terminal
    P_3: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["1", 1, "2", 2, "3", 3]) -> Terminal: ...


class P_1757255(TypedDevice[Literal["x"], "P_1757255"]):
    mpn: ClassVar[str] = "1757255"
    x: P_1757255__x
    P_1: Terminal
    P_2: Terminal
    P_3: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["1", 1, "2", 2, "3", 3]) -> Terminal: ...


class P_1801_1102__sw(TypedFn):
    P_1: Terminal
    P_2: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["1", 1, "2", 2]) -> Terminal: ...


class P_1801_1102(TypedDevice[Literal["sw"], "P_1801_1102"]):
    mpn: ClassVar[str] = "1801.1102"
    sw: P_1801_1102__sw
    P_1: Terminal
    P_2: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["1", 1, "2", 2]) -> Terminal: ...


class P_1LE1003_0EB42_2AA4__motor(TypedFn):
    PE: Terminal
    U1: Terminal
    V1: Terminal
    W1: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["PE", "U1", "V1", "W1"]) -> Terminal: ...


class P_1LE1003_0EB42_2AA4(TypedDevice[Literal["motor"], "P_1LE1003_0EB42_2AA4"]):
    mpn: ClassVar[str] = "1LE1003-0EB42-2AA4"
    motor: P_1LE1003_0EB42_2AA4__motor
    PE: Terminal
    U1: Terminal
    V1: Terminal
    W1: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["PE", "U1", "V1", "W1"]) -> Terminal: ...


class P_2002_1201__terminal(TypedFn):
    external: Terminal
    internal: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["external", "internal"]) -> Terminal: ...


class P_2002_1201(TypedDevice[Literal["terminal"], "P_2002_1201"]):
    mpn: ClassVar[str] = "2002-1201"
    terminal: P_2002_1201__terminal
    external: Terminal
    internal: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["external", "internal"]) -> Terminal: ...


class P_2002_1204__terminal(TypedFn):
    external: Terminal
    internal: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["external", "internal"]) -> Terminal: ...


class P_2002_1204(TypedDevice[Literal["terminal"], "P_2002_1204"]):
    mpn: ClassVar[str] = "2002-1204"
    terminal: P_2002_1204__terminal
    external: Terminal
    internal: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["external", "internal"]) -> Terminal: ...


class P_2002_1207__terminal(TypedFn):
    external: Terminal
    internal: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["external", "internal"]) -> Terminal: ...


class P_2002_1207(TypedDevice[Literal["terminal"], "P_2002_1207"]):
    mpn: ClassVar[str] = "2002-1207"
    terminal: P_2002_1207__terminal
    external: Terminal
    internal: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["external", "internal"]) -> Terminal: ...


class P_21700601__x(TypedFn):
    P_1: Terminal
    P_2: Terminal
    P_3: Terminal
    P_4: Terminal
    P_5: Terminal
    P_6: Terminal
    P_7: Terminal
    P_8: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(
            self, m: Literal["1", 1, "2", 2, "3", 3, "4", 4, "5", 5, "6", 6, "7", 7, "8", 8]
        ) -> Terminal: ...


class P_21700601(TypedDevice[Literal["x"], "P_21700601"]):
    mpn: ClassVar[str] = "21700601"
    x: P_21700601__x
    P_1: Terminal
    P_2: Terminal
    P_3: Terminal
    P_4: Terminal
    P_5: Terminal
    P_6: Terminal
    P_7: Terminal
    P_8: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(
            self, m: Literal["1", 1, "2", 2, "3", 3, "4", 4, "5", 5, "6", 6, "7", 7, "8", 8]
        ) -> Terminal: ...


class P_2170465(TypedDevice[Never, "P_2170465"]):
    mpn: ClassVar[str] = "2170465"


class P_2x0_5_thermocouple_lead(TypedDevice[Never, "P_2x0_5_thermocouple_lead"]):
    mpn: ClassVar[str] = "2x0.5 thermocouple lead"


class P_2x1_5_heater_lead(TypedDevice[Never, "P_2x1_5_heater_lead"]):
    mpn: ClassVar[str] = "2x1.5 heater lead"


class P_3LD2054_0TK51__main(TypedFn):
    P_1L1: Terminal
    P_2T1: Terminal
    P_3L2: Terminal
    P_4T2: Terminal
    P_5L3: Terminal
    P_6T3: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["1L1", "2T1", "3L2", "4T2", "5L3", "6T3"]) -> Terminal: ...


class P_3LD2054_0TK51(TypedDevice[Literal["main"], "P_3LD2054_0TK51"]):
    mpn: ClassVar[str] = "3LD2054-0TK51"
    main: P_3LD2054_0TK51__main
    P_1L1: Terminal
    P_2T1: Terminal
    P_3L2: Terminal
    P_4T2: Terminal
    P_5L3: Terminal
    P_6T3: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["1L1", "2T1", "3L2", "4T2", "5L3", "6T3"]) -> Terminal: ...


class P_3NW7033__main(TypedFn):
    P_1: Terminal
    P_2: Terminal
    P_3: Terminal
    P_4: Terminal
    P_5: Terminal
    P_6: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(
            self, m: Literal["1", 1, "2", 2, "3", 3, "4", 4, "5", 5, "6", 6]
        ) -> Terminal: ...


class P_3NW7033(TypedDevice[Literal["main"], "P_3NW7033"]):
    mpn: ClassVar[str] = "3NW7033"
    main: P_3NW7033__main
    P_1: Terminal
    P_2: Terminal
    P_3: Terminal
    P_4: Terminal
    P_5: Terminal
    P_6: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(
            self, m: Literal["1", 1, "2", 2, "3", 3, "4", 4, "5", 5, "6", 6]
        ) -> Terminal: ...


class P_3NW8004_1(TypedDevice[Never, "P_3NW8004_1"]):
    mpn: ClassVar[str] = "3NW8004-1"


class P_3SU1102_6AA40_1AA0__lamp(TypedFn):
    X1: Terminal
    X2: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["X1", "X2"]) -> Terminal: ...


class P_3SU1102_6AA40_1AA0(TypedDevice[Literal["lamp"], "P_3SU1102_6AA40_1AA0"]):
    mpn: ClassVar[str] = "3SU1102-6AA40-1AA0"
    lamp: P_3SU1102_6AA40_1AA0__lamp
    X1: Terminal
    X2: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["X1", "X2"]) -> Terminal: ...


class P_40_61_9_024_1000__coil(TypedFn):
    A1: Terminal
    A2: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["A1", "A2"]) -> Terminal: ...


class P_40_61_9_024_1000__contact(TypedFn):
    make: Throw
    brk: Throw
    P_11: Terminal
    P_12: Terminal
    P_14: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["11", 11, "12", 12, "14", 14]) -> Terminal: ...


class P_40_61_9_024_1000(TypedDevice[Literal["coil", "contact"], "P_40_61_9_024_1000"]):
    mpn: ClassVar[str] = "40.61.9.024.1000"
    coil: P_40_61_9_024_1000__coil
    contact: P_40_61_9_024_1000__contact
    A1: Terminal
    A2: Terminal
    P_11: Terminal
    P_12: Terminal
    P_14: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["A1", "A2", "11", 11, "12", 12, "14", 14]) -> Terminal: ...


class P_5SY6506_7__pole(TypedFn):
    P_1: Terminal
    P_2: Terminal
    P_3_N: Terminal
    N_4: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["1", 1, "2", 2, "3 N", "N 4"]) -> Terminal: ...


class P_5SY6506_7(TypedDevice[Literal["pole"], "P_5SY6506_7"]):
    mpn: ClassVar[str] = "5SY6506-7"
    pole: P_5SY6506_7__pole
    P_1: Terminal
    P_2: Terminal
    P_3_N: Terminal
    N_4: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["1", 1, "2", 2, "3 N", "N 4"]) -> Terminal: ...


class P_750_402__di_1(TypedFn):
    DI1: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["DI1"]) -> Terminal: ...


class P_750_402__di_2(TypedFn):
    DI2: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["DI2"]) -> Terminal: ...


class P_750_402__di_3(TypedFn):
    DI3: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["DI3"]) -> Terminal: ...


class P_750_402__di_4(TypedFn):
    DI4: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["DI4"]) -> Terminal: ...


class P_750_402__power(TypedFn):
    P_0V: Terminal
    P_24V: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["0V", "24V"]) -> Terminal: ...


class P_750_402(TypedDevice[Literal["di_1", "di_2", "di_3", "di_4", "power"], "P_750_402"]):
    mpn: ClassVar[str] = "750-402"
    di_1: P_750_402__di_1
    di_2: P_750_402__di_2
    di_3: P_750_402__di_3
    di_4: P_750_402__di_4
    power: P_750_402__power
    DI1: Terminal
    DI2: Terminal
    DI3: Terminal
    DI4: Terminal
    P_0V: Terminal
    P_24V: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["DI1", "DI2", "DI3", "DI4", "0V", "24V"]) -> Terminal: ...


class P_750_504__do_1(TypedFn):
    DO1: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["DO1"]) -> Terminal: ...


class P_750_504__do_2(TypedFn):
    DO2: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["DO2"]) -> Terminal: ...


class P_750_504__do_3(TypedFn):
    DO3: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["DO3"]) -> Terminal: ...


class P_750_504__do_4(TypedFn):
    DO4: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["DO4"]) -> Terminal: ...


class P_750_504__power(TypedFn):
    P_0V: Terminal
    P_24V: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["0V", "24V"]) -> Terminal: ...


class P_750_504(TypedDevice[Literal["do_1", "do_2", "do_3", "do_4", "power"], "P_750_504"]):
    mpn: ClassVar[str] = "750-504"
    do_1: P_750_504__do_1
    do_2: P_750_504__do_2
    do_3: P_750_504__do_3
    do_4: P_750_504__do_4
    power: P_750_504__power
    DO1: Terminal
    DO2: Terminal
    DO3: Terminal
    DO4: Terminal
    P_0V: Terminal
    P_24V: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["DO1", "DO2", "DO3", "DO4", "0V", "24V"]) -> Terminal: ...


class P_750_600(TypedDevice[Never, "P_750_600"]):
    mpn: ClassVar[str] = "750-600"


class P_750_8212__field(TypedFn):
    _plus: Terminal
    _minus: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["+", "-"]) -> Terminal: ...


class P_750_8212__system(TypedFn):
    P_0V: Terminal
    P_24_V: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["0V", "24 V"]) -> Terminal: ...


class P_750_8212__x1(TypedFn):
    P_1: Terminal
    P_2: Terminal
    P_3: Terminal
    P_4: Terminal
    P_5: Terminal
    P_6: Terminal
    P_7: Terminal
    P_8: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(
            self, m: Literal["1", 1, "2", 2, "3", 3, "4", 4, "5", 5, "6", 6, "7", 7, "8", 8]
        ) -> Terminal: ...


class P_750_8212__x2(TypedFn):
    P_1: Terminal
    P_2: Terminal
    P_3: Terminal
    P_4: Terminal
    P_5: Terminal
    P_6: Terminal
    P_7: Terminal
    P_8: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(
            self, m: Literal["1", 1, "2", 2, "3", 3, "4", 4, "5", 5, "6", 6, "7", 7, "8", 8]
        ) -> Terminal: ...


class P_750_8212(TypedDevice[Literal["field", "system", "x1", "x2"], "P_750_8212"]):
    mpn: ClassVar[str] = "750-8212"
    field: P_750_8212__field
    system: P_750_8212__system
    x1: P_750_8212__x1
    x2: P_750_8212__x2
    _plus: Terminal
    _minus: Terminal
    P_0V: Terminal
    P_24_V: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["+", "-", "0V", "24 V"]) -> Terminal: ...


class LADN22__brk(TypedFn):
    P_61_NC: Terminal
    P_62: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["61/NC", "62", 62]) -> Terminal: ...


class LADN22__make(TypedFn):
    P_53_NO: Terminal
    P_54: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["53/NO", "54", 54]) -> Terminal: ...


class LADN22__nc_2(TypedFn):
    P_71_NC: Terminal
    P_72: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["71/NC", "72", 72]) -> Terminal: ...


class LADN22__no_2(TypedFn):
    P_83_NO: Terminal
    P_84: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["83/NO", "84", 84]) -> Terminal: ...


class LADN22(TypedDevice[Literal["brk", "make", "nc_2", "no_2"], "LADN22"]):
    mpn: ClassVar[str] = "LADN22"
    brk: LADN22__brk
    make: LADN22__make
    nc_2: LADN22__nc_2
    no_2: LADN22__no_2
    P_61_NC: Terminal
    P_62: Terminal
    P_53_NO: Terminal
    P_54: Terminal
    P_71_NC: Terminal
    P_72: Terminal
    P_83_NO: Terminal
    P_84: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(
            self,
            m: Literal["61/NC", "62", 62, "53/NO", "54", 54, "71/NC", "72", 72, "83/NO", "84", 84],
        ) -> Terminal: ...


class LC1D09BD__aux(TypedFn):
    P_13_NO: Terminal
    P_14: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["13/NO", "14", 14]) -> Terminal: ...


class LC1D09BD__aux_nc(TypedFn):
    P_21_NC: Terminal
    P_22: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["21/NC", "22", 22]) -> Terminal: ...


class LC1D09BD__coil(TypedFn):
    A1: Terminal
    A2: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["A1", "A2"]) -> Terminal: ...


class LC1D09BD__main(TypedFn):
    P_1_L1: Terminal
    P_2_T1: Terminal
    P_3_L2: Terminal
    P_4_T2: Terminal
    P_5_L3: Terminal
    P_6_T3: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(
            self, m: Literal["1/L1", "2/T1", "3/L2", "4/T2", "5/L3", "6/T3"]
        ) -> Terminal: ...


class LC1D09BD(TypedDevice[Literal["aux", "aux_nc", "coil", "main"], "LC1D09BD"]):
    mpn: ClassVar[str] = "LC1D09BD"
    aux: LC1D09BD__aux
    aux_nc: LC1D09BD__aux_nc
    coil: LC1D09BD__coil
    main: LC1D09BD__main
    P_13_NO: Terminal
    P_14: Terminal
    P_21_NC: Terminal
    P_22: Terminal
    A1: Terminal
    A2: Terminal
    P_1_L1: Terminal
    P_2_T1: Terminal
    P_3_L2: Terminal
    P_4_T2: Terminal
    P_5_L3: Terminal
    P_6_T3: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(
            self,
            m: Literal[
                "13/NO",
                "14",
                14,
                "21/NC",
                "22",
                22,
                "A1",
                "A2",
                "1/L1",
                "2/T1",
                "3/L2",
                "4/T2",
                "5/L3",
                "6/T3",
            ],
        ) -> Terminal: ...


class LRD08__brk(TypedFn):
    P_95: Terminal
    P_96: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["95", 95, "96", 96]) -> Terminal: ...


class LRD08__main(TypedFn):
    P_1_L1: Terminal
    P_2_T1: Terminal
    P_3_L2: Terminal
    P_4_T2: Terminal
    P_5_L3: Terminal
    P_6_T3: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(
            self, m: Literal["1/L1", "2/T1", "3/L2", "4/T2", "5/L3", "6/T3"]
        ) -> Terminal: ...


class LRD08__make(TypedFn):
    P_97: Terminal
    P_98: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["97", 97, "98", 98]) -> Terminal: ...


class LRD08(TypedDevice[Literal["brk", "main", "make"], "LRD08"]):
    mpn: ClassVar[str] = "LRD08"
    brk: LRD08__brk
    main: LRD08__main
    make: LRD08__make
    P_95: Terminal
    P_96: Terminal
    P_1_L1: Terminal
    P_2_T1: Terminal
    P_3_L2: Terminal
    P_4_T2: Terminal
    P_5_L3: Terminal
    P_6_T3: Terminal
    P_97: Terminal
    P_98: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(
            self,
            m: Literal[
                "95",
                95,
                "96",
                96,
                "1/L1",
                "2/T1",
                "3/L2",
                "4/T2",
                "5/L3",
                "6/T3",
                "97",
                97,
                "98",
                98,
            ],
        ) -> Terminal: ...


class QUINT4_PS_1AC_24DC_2_5_SC__input(TypedFn):
    L__plus: Terminal
    N__minus: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["L/+", "N/-"]) -> Terminal: ...


class QUINT4_PS_1AC_24DC_2_5_SC__output(TypedFn):
    _plus: Terminal
    _minus: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["+", "-"]) -> Terminal: ...


class QUINT4_PS_1AC_24DC_2_5_SC__signal(TypedFn):
    SIG: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["SIG"]) -> Terminal: ...


class QUINT4_PS_1AC_24DC_2_5_SC(
    TypedDevice[Literal["input", "output", "signal"], "QUINT4_PS_1AC_24DC_2_5_SC"]
):
    mpn: ClassVar[str] = "QUINT4-PS/1AC/24DC/2.5/SC"
    input: QUINT4_PS_1AC_24DC_2_5_SC__input
    output: QUINT4_PS_1AC_24DC_2_5_SC__output
    signal: QUINT4_PS_1AC_24DC_2_5_SC__signal
    L__plus: Terminal
    N__minus: Terminal
    _plus: Terminal
    _minus: Terminal
    SIG: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["L/+", "N/-", "+", "-", "SIG"]) -> Terminal: ...


class REX_C100FK02_V_AN__alarm(TypedFn):
    P_6: Terminal
    P_7: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["6", 6, "7", 7]) -> Terminal: ...


class REX_C100FK02_V_AN__out_3(TypedFn):
    P_3: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["3", 3]) -> Terminal: ...


class REX_C100FK02_V_AN__power(TypedFn):
    P_1: Terminal
    P_2: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["1", 1, "2", 2]) -> Terminal: ...


class REX_C100FK02_V_AN__rtd_8(TypedFn):
    P_8: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["8", 8]) -> Terminal: ...


class REX_C100FK02_V_AN__ssr_drive(TypedFn):
    P_4: Terminal
    P_5: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["4", 4, "5", 5]) -> Terminal: ...


class REX_C100FK02_V_AN__tc_in(TypedFn):
    P_9: Terminal
    P_10: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["9", 9, "10", 10]) -> Terminal: ...


class REX_C100FK02_V_AN(
    TypedDevice[
        Literal["alarm", "out_3", "power", "rtd_8", "ssr_drive", "tc_in"], "REX_C100FK02_V_AN"
    ]
):
    mpn: ClassVar[str] = "REX-C100FK02-V*AN"
    alarm: REX_C100FK02_V_AN__alarm
    out_3: REX_C100FK02_V_AN__out_3
    power: REX_C100FK02_V_AN__power
    rtd_8: REX_C100FK02_V_AN__rtd_8
    ssr_drive: REX_C100FK02_V_AN__ssr_drive
    tc_in: REX_C100FK02_V_AN__tc_in
    P_6: Terminal
    P_7: Terminal
    P_3: Terminal
    P_1: Terminal
    P_2: Terminal
    P_8: Terminal
    P_4: Terminal
    P_5: Terminal
    P_9: Terminal
    P_10: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(
            self,
            m: Literal[
                "6", 6, "7", 7, "3", 3, "1", 1, "2", 2, "8", 8, "4", 4, "5", 5, "9", 9, "10", 10
            ],
        ) -> Terminal: ...


class SKX_RIB_2(TypedDevice[Never, "SKX_RIB_2"]):
    mpn: ClassVar[str] = "SKX-RIB-2"


class SSR_40DA__input(TypedFn):
    P_3: Terminal
    P_4: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["3", 3, "4", 4]) -> Terminal: ...


class SSR_40DA__output(TypedFn):
    P_1: Terminal
    P_2: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["1", 1, "2", 2]) -> Terminal: ...


class SSR_40DA(TypedDevice[Literal["input", "output"], "SSR_40DA"]):
    mpn: ClassVar[str] = "SSR-40DA"
    input: SSR_40DA__input
    output: SSR_40DA__output
    P_3: Terminal
    P_4: Terminal
    P_1: Terminal
    P_2: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["3", 3, "4", 4, "1", 1, "2", 2]) -> Terminal: ...


class a12022000ux0095__heater(TypedFn):
    P_1: Terminal
    P_2: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["1", 1, "2", 2]) -> Terminal: ...


class a12022000ux0095(TypedDevice[Literal["heater"], "a12022000ux0095"]):
    mpn: ClassVar[str] = "a12022000ux0095"
    heater: a12022000ux0095__heater
    P_1: Terminal
    P_2: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["1", 1, "2", 2]) -> Terminal: ...


class a18111600ux0387__sig(TypedFn):
    P_1: Terminal
    P_2: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["1", 1, "2", 2]) -> Terminal: ...


class a18111600ux0387(TypedDevice[Literal["sig"], "a18111600ux0387"]):
    mpn: ClassVar[str] = "a18111600ux0387"
    sig: a18111600ux0387__sig
    P_1: Terminal
    P_2: Terminal
    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: Literal["1", 1, "2", 2]) -> Terminal: ...
