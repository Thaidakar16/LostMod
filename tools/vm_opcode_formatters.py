"""Editable assembly-style formatting rules for the Lost Vikings VMs.

Unconfigured instructions use ``EXE Name(inputs)``. Add special cases here
without changing the CFG decoder or its instruction-length logic.

``BGE`` and ``BLT`` are readable signed-comparison pseudo-branches, not
native 65816 opcodes.  ``JSR_EQ`` / ``JSR_NE`` are the conditional calls
(CallIfAccEq / CallIfAccNe).

``ADD`` / ``SUB`` and the bit-operation mnemonics are VM pseudo-instructions:
they name the handler's destination and its interaction with ``vmAcc``.
The ``*_FACING`` forms reverse their arithmetic direction when facing left.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Optional, Sequence


OBJ_FIELDS = {
    0x00: "objBoxTop",
    0x01: "objBoxBottom",
    0x02: "objBoxLeft",
    0x03: "objBoxRight",
    0x04: "objFlags",
    0x05: "objArgHp",
    0x06: "objDamage",
    0x07: "objTouchType",
    0x08: "objHitMask",
    0x09: "objVelX",
    0x0A: "objVelY",
    0x0B: "objHudDataIdx",
    0x0C: "objPlacementIdx",
    0x0D: "objTypeId",
    0x0E: "objTimer",
    0x0F: "objX",
    0x10: "objY",
    0x11: "objMaxVelX",
    0x12: "objMaxVelY",
    0x13: "objSolidClass",
    0x14: "objSpawnerIdx",
    0x15: "objChildIdx",
    0x16: "objGfxBase",
    0x17: "objVar0",
    0x18: "objVar1",
    0x19: "objVar2",
    0x1A: "objVar3",
    0x1B: "objGfxFrame",
    0x1C: "objMoveX",
    0x1D: "objMoveY",
    0x1E: "objTarget",
    0x1F: "objFracX",
    0x20: "objFracY",
    0x21: "objAnimPtr",
    0x22: "objAnimWait",
    0x23: "objAnimRet",
    0x24: "objOamFirst",
    0x25: "objOamEnd",
    0x26: "objOamCount",
    0x27: "objGfxSetIdx",
}

_COMPARE_BRANCHES = (
    (range(0x68, 0x6D), "BCS"),
    (range(0x6D, 0x72), "BCC"),
    (range(0x72, 0x77), "BEQ"),
    (range(0x77, 0x7C), "BNE"),
    (range(0x7C, 0x81), "BGE"),
    (range(0x81, 0x86), "BLT"),
    (range(0x86, 0x8B), "JSR_EQ"),
    (range(0x8B, 0x90), "JSR_NE"),
)
_BIT_BRANCHES = (
    (range(0xA8, 0xAD), "BEQ_BIT"),
    (range(0xAD, 0xB2), "BNE_BIT"),
    (range(0xB2, 0xB7), "JSR_EQ_BIT"),
    (range(0xB7, 0xBC), "JSR_NE_BIT"),
)
_OPERAND_KINDS = ("imm", "fld", "ram", "tfld", "rnd")
_BIT_MASK_TABLE = b"".join(
    (1 << bit).to_bytes(2, "little") for bit in range(16)
)
_RAM_SYMBOL_PATTERN = re.compile(
    r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*\$([0-9A-Fa-f]{4,6})(?:\s|;|$)"
)
_RAM_WORD_OFFSETS = {
    0x53: 0, 0x57: 0, 0x5A: 0, 0x5D: 0, 0x60: 0, 0x63: 0, 0x66: 0,
    0x6A: 0, 0x6F: 0, 0x74: 0, 0x79: 0, 0x7E: 0, 0x83: 0, 0x88: 0,
    0x8D: 0, 0x91: 0, 0x94: 0, 0x99: 1, 0x9D: 1, 0xA0: 1, 0xA3: 1,
    0xA6: 1, 0xAA: 1, 0xAF: 1, 0xB4: 1, 0xB9: 1, 0xBD: 0,
}
_FIELD_BYTE_OFFSETS = {
    0x56: (0, False), 0x58: (0, True),
    0x59: (0, False), 0x5B: (0, True),
    0x5C: (0, False), 0x5E: (0, True),
    0x5F: (0, False), 0x61: (0, True),
    0x62: (0, False), 0x64: (0, True),
    0x65: (0, False), 0x67: (0, True),
    0x90: (0, False), 0x92: (0, True),
    0x93: (0, False), 0x95: (0, True),
    0x98: (1, False), 0x9A: (1, True),
    0x9C: (1, False), 0x9E: (1, True),
    0x9F: (1, False), 0xA1: (1, True),
    0xA2: (1, False), 0xA4: (1, True),
    0xA5: (1, False), 0xA7: (1, True),
    0xA9: (1, False), 0xAB: (1, True),
    0xAE: (1, False), 0xB0: (1, True),
    0xB3: (1, False), 0xB5: (1, True),
    0xB8: (1, False), 0xBA: (1, True),
    0xBC: (0, False), 0xBE: (0, True),
}

_GET_OPERAND_LENGTHS = (2, 1, 2, 1, 0)
_SET_OPERAND_LENGTHS = (0, 1, 2, 1, 0)

# Add opcodes here when their handler matches a known sequence. "pair" means
# regular + Shr3 selectors in one command byte; add a parser case below when a
# handler needs a different sequence.
_VARIABLE_LAYOUTS = {
    0x14: "spawn",
    0x15: "set_pair",
    0x16: "set_pair",
    0x26: "get_pair_set_pair",
    0x27: "get_pair_get_set",
    0x28: "get_pair_set_pair",
    0x29: "get_pair_get_get",
    0x2A: "get_pair_get_get",
    0x2B: "get_pair_get_get",
    0x34: "set_pair",
    # Found by tracing the handlers (see vm_layout_tracer.py):
    0x41: "dialog_at_obj",     # (text|style) (offX|offY)
    0x44: "dialog_at_pos",     # (text|style) (x|y)
    0x45: "print_text",        # (text) (x|y)
    0x48: "get_pair",          # (x|y)
    0x49: "class_branch",      # (x|y) u8 classSet, u16 target
    0x4A: "class_branch",
    0x50: "put_char",          # (char|x) (y)
    0xD4: "velocity_toward",   # (x|y) u8 speed
}

# Layouts whose final two bytes are a branch target (a conditional jump).
_BRANCH_LAYOUTS = {"class_branch"}


@dataclass(frozen=True)
class VariableOperandDecode:
    size: int
    text: str
    branch: Optional[str] = None  # "jump" when the last two bytes are a target


def load_ram_symbols(path: Path) -> dict[int, str]:
    """Load 16-bit address equates from the assembly source.

    Full 24-bit WRAM labels are intentionally excluded: the VM's RAM operands
    encode a 16-bit address, not a bank:address pair.
    """
    symbols: dict[int, str] = {}
    priorities: dict[int, int] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = _RAM_SYMBOL_PATTERN.match(line)
        if not match:
            continue
        name, value_text = match.groups()
        address = int(value_text, 16)
        if address > 0xFFFF:
            continue
        priority = 0 if name.lower().startswith(("zp_", "ram_")) else 1
        if priority > priorities.get(address, -1):
            symbols[address] = name
            priorities[address] = priority
    return symbols


def _ram_address(address: int, symbols: Optional[Mapping[int, str]]) -> str:
    if symbols is not None and address in symbols:
        return symbols[address]
    return f"${address:04X}"


def has_variable_operands(vm: str, opcode: int) -> bool:
    return vm == "obj" and opcode in _VARIABLE_LAYOUTS


def control_operand_length(vm: str, opcode: int) -> Optional[int]:
    """Return encoded comparison-operand size when the opcode defines it."""
    if vm == "obj" and 0x68 <= opcode <= 0x8F:
        return (2, 1, 2, 1, 0)[(opcode - 0x68) % 5]
    return None


def decode_variable_operands(
    vm: str,
    opcode: int,
    name: str,
    read_byte: Callable[[int], int],
    target_label: Optional[str] = None,
    ram_symbols: Optional[Mapping[int, str]] = None,
) -> Optional[VariableOperandDecode]:
    """Decode known command-byte layouts; read_byte indexes opcode operands.

    ``target_label`` replaces the numeric target in branch layouts.
    """
    if not has_variable_operands(vm, opcode):
        return None

    cursor = 0

    def take_byte() -> int:
        nonlocal cursor
        value = read_byte(cursor)
        cursor += 1
        return value

    def read_kind(kind: int, setting: bool = False) -> str:
        lengths = _SET_OPERAND_LENGTHS if setting else _GET_OPERAND_LENGTHS
        if kind >= len(lengths):
            operation = "set" if setting else "get"
            raise ValueError(f"invalid {operation} operand kind {kind} (expected 0..4)")
        size = lengths[kind]
        payload = [take_byte() for _ in range(size)]

        if setting:
            if kind in (0, 4):
                return "discard"
            if kind == 2:
                return _ram_address(_word(payload), ram_symbols)
            return _field_name(payload[0], target=kind == 3)

        if kind == 0:
            return f"#${_word(payload):04X}"
        if kind == 1:
            return _field_name(payload[0])
        if kind == 2:
            return _ram_address(_word(payload), ram_symbols)
        if kind == 3:
            return _field_name(payload[0], target=True)
        return "random"

    def read_pair(setting: bool = False) -> tuple[str, str]:
        command = take_byte()
        regular = read_kind(command & 0x07, setting)
        shr3 = read_kind((command >> 3) & 0x07, setting)
        return regular, shr3

    def read_single(setting: bool = False) -> str:
        command = take_byte()
        return read_kind(command & 0x07, setting)

    layout = _VARIABLE_LAYOUTS[opcode]
    if layout == "spawn":
        x, y = read_pair()
        pool, flags = read_pair()
        object_type = take_byte()
        arguments = (
            f"x={x}, y={y}, pool={pool}, flags={flags}, "
            f"type=#${object_type:02X}"
        )
    elif layout == "set_pair":
        first, second = read_pair(setting=True)
        arguments = f"dx={first}, dy={second}"
    elif layout == "get_pair_set_pair":
        x, y = read_pair()
        dx, dy = read_pair(setting=True)
        arguments = f"x={x}, y={y}, dstX={dx}, dstY={dy}"
    elif layout == "get_pair_get_set":
        x, y = read_pair()
        destination = read_single(setting=True)
        arguments = f"x={x}, y={y}, dst={destination}"
    elif layout == "get_pair_get_get":
        x, y = read_pair()
        value = read_single()
        value_name = {
            0x29: "metatile",
            0x2A: "tile",
            0x2B: "collision",
        }[opcode]
        arguments = f"x={x}, y={y}, {value_name}={value}"
    elif layout == "dialog_at_obj":
        text, style = read_pair()
        off_x, off_y = read_pair()
        arguments = f"text={text}, style={style}, offX={off_x}, offY={off_y}"
    elif layout == "dialog_at_pos":
        text, style = read_pair()
        x, y = read_pair()
        arguments = f"text={text}, style={style}, x={x}, y={y}"
    elif layout == "print_text":
        # Only the first selector is used; its Shr3 half is ignored.
        text = read_single()
        x, y = read_pair()
        arguments = f"text={text}, x={x}, y={y}"
    elif layout == "get_pair":
        x, y = read_pair()
        arguments = f"x={x}, y={y}"
    elif layout == "put_char":
        # The handler reads (char|x) from one command byte and y from a second.
        char, x = read_pair()
        y = read_single()
        arguments = f"char={char}, x={x}, y={y}"
    elif layout == "velocity_toward":
        x, y = read_pair()
        speed = take_byte()
        arguments = f"x={x}, y={y}, speed=#${speed:02X}"
    elif layout == "class_branch":
        x, y = read_pair()
        class_set = take_byte()
        target = take_byte() | (take_byte() << 8)
        arguments = (
            f"x={x}, y={y}, classSet=#${class_set:02X}, "
            f"target={target_label or f'${target:04X}'}"
        )
    else:
        raise AssertionError(f"unhandled variable layout: {layout}")

    branch = "jump" if layout in _BRANCH_LAYOUTS else None
    return VariableOperandDecode(cursor, f"EXE {name}({arguments})", branch)


def _word(data: Sequence[int]) -> int:
    return data[0] | (data[1] << 8)


def _field_name(field_offset: int, target: bool = False) -> str:
    if field_offset % 2:
        field = f"objField[${field_offset:02X}]"
    else:
        index = field_offset // 2
        field = OBJ_FIELDS.get(index, f"objField[${index:02X}]")
    return f"{field},{'T' if target else 'O'}"


def _bit_mask_operand(table_offset: int) -> str:
    """Resolve the handler's byte offset into data_X_to_Mask_16."""
    if table_offset + 1 >= len(_BIT_MASK_TABLE):
        return f"bitOffset=${table_offset:02X}"
    mask = _BIT_MASK_TABLE[table_offset] | (
        _BIT_MASK_TABLE[table_offset + 1] << 8
    )
    return f"#${mask:04X}"


def _compare_operand(
    kind: str, data: Sequence[int], ram_symbols: Optional[Mapping[int, str]]
) -> str:
    if kind == "imm":
        return f"#${_word(data):04X}"
    if kind == "fld":
        return _field_name(data[0])
    if kind == "ram":
        return _ram_address(_word(data), ram_symbols)
    if kind == "tfld":
        return _field_name(data[0], target=True)
    return ""


def _compare_branch(
    opcode: int, operands: Sequence[int], target: int,
    target_label: Optional[str] = None,
    ram_symbols: Optional[Mapping[int, str]] = None,
) -> Optional[str]:
    for opcodes, mnemonic in _COMPARE_BRANCHES:
        if opcode not in opcodes:
            continue

        kind = _OPERAND_KINDS[(opcode - opcodes.start) % len(_OPERAND_KINDS)]
        # The encoded target is the final word in a conditional instruction.
        compare_data = operands[:-2]
        operand = (
            _compare_operand(kind, compare_data, ram_symbols)
            if kind != "rnd" else "random"
        )
        destination = target_label or f"${target:04X}"
        return f"{mnemonic} {operand}, {destination}"
    return None


def _arithmetic_instruction(
    opcode: int,
    operands: Sequence[int],
    ram_symbols: Optional[Mapping[int, str]],
) -> Optional[str]:
    if 0x59 <= opcode <= 0x67:
        family = (opcode - 0x59) // 3
        kind = ("fld", "ram", "tfld")[(opcode - 0x59) % 3]
        mnemonic = ("ADD", "SUB", "AND", "ORA", "EOR")[family]
    elif 0x90 <= opcode <= 0x95:
        kind = ("fld", "ram", "tfld")[(opcode - 0x90) % 3]
        mnemonic = "ADD_FACING" if opcode < 0x93 else "SUB_FACING"
    else:
        return None

    required = 2 if kind == "ram" else 1
    if len(operands) < required:
        return None
    destination = _compare_operand(kind, operands, ram_symbols)
    return f"{mnemonic} {destination}, A"


def _bit_instruction(
    opcode: int,
    operands: Sequence[int],
    ram_symbols: Optional[Mapping[int, str]],
) -> Optional[str]:
    if 0x97 <= opcode <= 0x9A:
        kind = _OPERAND_KINDS[opcode - 0x97]
        required = 1 + (2 if kind in ("imm", "ram") else 1)
        if len(operands) < required:
            return None
        bit = _bit_mask_operand(operands[0])
        value = _compare_operand(kind, operands[1:required], ram_symbols)
        return f"LDA_BIT {bit}, {value}"

    if opcode == 0x9B:
        return "LDA_BIT random"

    if 0x9C <= opcode <= 0xA7:
        group = (opcode - 0x9C) // 3
        kind = ("fld", "ram", "tfld")[(opcode - 0x9C) % 3]
        required = 1 + (2 if kind == "ram" else 1)
        if len(operands) < required:
            return None
        mnemonic = ("SET_BIT", "AND_BIT", "ORA_BIT", "EOR_BIT")[group]
        bit = _bit_mask_operand(operands[0])
        destination = _compare_operand(kind, operands[1:required], ram_symbols)
        return f"{mnemonic} {destination}, {bit}, A"

    return None


def _bit_branch(
    opcode: int,
    operands: Sequence[int],
    target: int,
    target_label: Optional[str],
    ram_symbols: Optional[Mapping[int, str]],
) -> Optional[str]:
    for opcodes, mnemonic in _BIT_BRANCHES:
        if opcode not in opcodes:
            continue

        kind = _OPERAND_KINDS[(opcode - opcodes.start) % len(_OPERAND_KINDS)]
        condition_operands = operands[:-2]
        if kind == "rnd":
            condition = "random"
        else:
            required = 1 + (2 if kind in ("imm", "ram") else 1)
            if len(condition_operands) < required:
                return None
            bit = _bit_mask_operand(condition_operands[0])
            value = _compare_operand(
                kind, condition_operands[1:required], ram_symbols
            )
            condition = f"{bit}, {value}"
        destination = target_label or f"${target:04X}"
        return f"{mnemonic} {condition}, {destination}"
    return None


def format_instruction(
    vm: str,
    opcode: int,
    name: str,
    operands: Sequence[int],
    target: Optional[int] = None,
    target_label: Optional[str] = None,
    ram_symbols: Optional[Mapping[int, str]] = None,
    address_labels: Optional[Mapping[int, str]] = None,
) -> str:
    """Render a decoded VM instruction, independently of CFG traversal."""
    if opcode == 0x03 and target is not None:
        return f"JMP {target_label or f'${target:04X}'}"

    if opcode == 0x05 and target is not None:
        return f"JSR {target_label or f'${target:04X}'}"

    if opcode == 0x06:
        return "RTS"

    if vm == "obj" and opcode == 0x01:
        return "NOP"

    if vm == "obj" and opcode == 0x19 and len(operands) >= 2:
        anim_address = _word(operands)
        label = (address_labels or {}).get(anim_address, f"${anim_address:04X}")
        return f"EXE SetAnimScript(animPtr={label})"

    if vm == "obj" and opcode == 0x51 and len(operands) >= 2:
        return f"LDA #${_word(operands):04X}"

    if vm == "obj" and opcode == 0x52 and operands:
        return f"LDA {_field_name(operands[0])}"

    if vm == "obj" and opcode == 0x54 and operands:
        return f"LDA {_field_name(operands[0], target=True)}"

    if vm == "obj" and opcode == 0x55:
        return "LDA random"

    if vm == "obj" and opcode == 0x53 and len(operands) >= 2:
        return f"LDA {_ram_address(_word(operands), ram_symbols)}"

    if vm == "obj" and opcode == 0x56 and operands:
        return f"STA {_field_name(operands[0])}"

    if vm == "obj" and opcode == 0x57 and len(operands) >= 2:
        return f"STA {_ram_address(_word(operands), ram_symbols)}"

    if vm == "obj" and opcode == 0x58 and operands:
        return f"STA {_field_name(operands[0], target=True)}"

    if vm == "obj":
        arithmetic = _arithmetic_instruction(opcode, operands, ram_symbols)
        if arithmetic is not None:
            return arithmetic

        bit_operation = _bit_instruction(opcode, operands, ram_symbols)
        if bit_operation is not None:
            return bit_operation

    if vm == "obj" and target is not None:
        bit_branch = _bit_branch(
            opcode, operands, target, target_label, ram_symbols
        )
        if bit_branch is not None:
            return bit_branch

        branch = _compare_branch(
            opcode, operands, target, target_label, ram_symbols
        )
        if branch is not None:
            return branch

    inputs = list(operands)
    if target is not None and len(inputs) >= 2:
        inputs = inputs[:-2]
        target_arg = f"target={target_label or f'${target:04X}'}"
    else:
        target_arg = None

    address_offset = _RAM_WORD_OFFSETS.get(opcode) if vm == "obj" else None
    field_operand = _FIELD_BYTE_OFFSETS.get(opcode) if vm == "obj" else None
    args = []
    index = 0
    while index < len(inputs):
        if field_operand is not None and field_operand[0] == index:
            args.append(_field_name(inputs[index], target=field_operand[1]))
            index += 1
        elif address_offset == index and index + 1 < len(inputs):
            address = inputs[index] | (inputs[index + 1] << 8)
            args.append(_ram_address(address, ram_symbols))
            index += 2
        else:
            # A scalar byte is an immediate unless its opcode metadata says
            # it encodes a field offset or RAM address.
            args.append(f"#${inputs[index]:02X}")
            index += 1
    if target_arg:
        args.append(target_arg)
    return f"EXE {name}({', '.join(args)})"
