# Function names

> Offline copy. Read the official docs for your version at https://olejbondahl.github.io/fransys/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://olejbondahl.github.io/fransys/X.Y.Z/llms.txt. Use this copy only offline.

This page says how to name the functions of a part file. The demo parts move to these names in a coming release.

Fransys checks no function name. The name is the word a design reads: `K1.coil`, `Q1.main`, `S1.make`. A part's `kind` stays in its TOML and says what the function is. The name says what it is for.

## The rules

1. A function with a role is named by that role: `main`, `aux`, `coil`, `dc_ok`. The role is the IEC word, or the maker's if IEC has none.
2. If one role holds several contact kinds, add the kind word: `aux_make`, `aux_brk`.
3. A function with no role is named by its kind word: `make`, `brk`, `co`.
4. A repeated name takes a number: `<name>_N` (`co_1`, `co_2`, `di_1`).
5. A terminal number is a pin, never a name. Write `13` in `ports`, not in `name`.

The kind words are `make` (`contact_make`), `brk` (`contact_break`) and `co` (`contact_changeover`). A switch takes the same words. It takes a role instead only where the maker names one.

## Names by family

| Family (kind) | Name | Use |
| --- | --- | --- |
| Contact | `main` | The power contact of a contactor, switch or starter. |
| Contact | `aux` | An auxiliary contact, when the part has one form only. |
| Contact | `aux_make`, `aux_brk` | Auxiliary contacts of both forms on one part. |
| Contact | `dc_ok`, `fault`, `safe`, `safe_N` | A signal, fault or safety contact, by its maker's role. |
| Contact, switch | `make`, `brk`, `co` | A contact or switch with no role. |
| Coil | `coil`, `coil_N` | The operating coil; `coil_N` for set and reset coils. |
| Protection | `main`, `main_N`, `fuse` | The protective element. A multi-pole element is one `main` with its poles. Use `main_N` only for separately operated groups. |
| Converter | `input`, `output` | The two sides of a power supply. |
| Device supply | `power` | A device's own supply, such as a PLC card's. |
| Load | the maker's role (`lamp`, `drive`) | `load` only if the maker names no role. |
| PLC channel | `di_N`, `do_N`, `ai_N` | The signal type and the channel number. |
| Sensor, actuator | the maker's role (`level`, `motor`) | What is measured or driven. |

A converter has `input` and `output`; a device that only takes a supply has `power`. A multi-pole `main` is one function with a port pair per pole, as in the contactor below.

PLC channels keep the maker's channel word when it differs, such as `relay_N`. `di`, `do` and `ai` are the common signal-type words for digital input, digital output and analog input.

## The IEC basis

A name follows the IEC word where one exists. The families below are named by the words their standards use; no standard number is cited until verified (R5012 Q7).

- Contactors, motor starters and control circuit devices: low-voltage switchgear and controlgear.
- Circuit-breakers and overload relays: low-voltage switchgear and controlgear.
- Power supply units, `input` and `output`: power supply units.
- Relays and their coils: relays.

## One part file per shape

Each block is a part file cut down to what the names show. Its ports hold the terminal numbers.

### Contactor

```toml title="part.toml"
[[function]]
name = "coil"
kind = "coil"
ports = [{ name = "A1", role = "generic" }, { name = "A2", role = "generic" }]

[[function]]
name = "main"
kind = "contact_make"
ports = [{ name = "1", role = "generic" }, { name = "2", role = "generic" }, { name = "3", role = "generic" }, { name = "4", role = "generic" }, { name = "5", role = "generic" }, { name = "6", role = "generic" }]

[[function]]
name = "aux_make"
kind = "contact_make"
ports = [{ name = "13", role = "generic" }, { name = "14", role = "generic" }]

[[function]]
name = "aux_brk"
kind = "contact_break"
ports = [{ name = "21", role = "generic" }, { name = "22", role = "generic" }]
```

The part has an auxiliary contact of each form, so rule 2 adds the kind word. `main` holds three poles as one function.

### Overload relay

```toml title="part.toml"
[[function]]
name = "main"
kind = "protection"
ports = [{ name = "1", role = "generic", side = "line" }, { name = "2", role = "generic", side = "load" }]

[[function]]
name = "aux"
kind = "contact_break"
ports = [{ name = "95", role = "generic" }, { name = "96", role = "generic" }]
```

The relay has one auxiliary form, so it is `aux` and not `aux_brk`.

### Relay

```toml title="part.toml"
[[function]]
name = "coil"
kind = "coil"
ports = [{ name = "A1", role = "generic" }, { name = "A2", role = "generic" }]

[[function]]
name = "co_1"
kind = "contact_changeover"
ports = [{ name = "11", role = "common" }, { name = "12", role = "break" }, { name = "14", role = "make" }]

[[function]]
name = "co_2"
kind = "contact_changeover"
ports = [{ name = "21", role = "common" }, { name = "22", role = "break" }, { name = "24", role = "make" }]
```

The contacts have no role, so each is named by its kind word and numbered (rules 3 and 4).

### Push button and emergency stop

```toml title="part.toml"
# push button: one make contact, no role
[[function]]
name = "make"
kind = "switch"
ports = [{ name = "A", role = "generic" }, { name = "B", role = "generic" }]

# emergency stop: two break contacts and one make contact
[[function]]
name = "brk_1"
kind = "switch"
ports = [{ name = "11", role = "generic" }, { name = "12", role = "generic" }]

[[function]]
name = "brk_2"
kind = "switch"
ports = [{ name = "21", role = "generic" }, { name = "22", role = "generic" }]

[[function]]
name = "aux"
kind = "switch"
ports = [{ name = "33", role = "generic" }, { name = "34", role = "generic" }]
```

The two break contacts repeat, so they are numbered. The make contact is the station's auxiliary and has one form.

### Miniature circuit-breaker

```toml title="part.toml"
[[function]]
name = "main"
kind = "protection"
ports = [{ name = "1", role = "generic" }, { name = "2", role = "generic" }, { name = "3", role = "generic" }, { name = "4", role = "generic" }]
```

Both poles are one `main`.

### Power supply

```toml title="part.toml"
[[function]]
name = "input"
kind = "load"
ports = [{ name = "L", role = "generic" }, { name = "N", role = "generic" }]

[[function]]
name = "output"
kind = "supply"
ports = [{ name = "+", role = "generic" }, { name = "-", role = "generic" }]

[[function]]
name = "dc_ok"
kind = "contact_make"
ports = [{ name = "13", role = "generic" }, { name = "14", role = "generic" }]
```

### PLC card

```toml title="part.toml"
[[function]]
name = "power"
kind = "load"
ports = [{ name = "24V", role = "generic" }, { name = "0V", role = "generic" }]

[[function]]
name = "di_1"
kind = "plc_channel"
ports = [{ name = "1", role = "generic" }]
```

The card's own supply is `power`. Each channel is its signal type and number.
