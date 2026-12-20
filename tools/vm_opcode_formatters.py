"""Editable assembly-style formatting rules for the Lost Vikings VMs.

Unconfigured instructions use ``EXE Name(inputs)``. Add special cases here
without changing the CFG decoder or its instruction-length logic.

``BGE`` and ``BLT`` are readable signed-comparison pseudo-branches, not
native 65816 opcodes.
"""

from __future__ import annotations

from typing import Optional, Sequence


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
    0x0B: "objOamPool",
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
    (range(0x86, 0x8B), "JSR"),
    (range(0x8B, 0x90), "JSR"),
)
_OPERAND_KINDS = ("imm", "fld", "ram", "tfld", "rnd")


def control_operand_length(vm: str, opcode: int) -> Optional[int]:
    """Return encoded comparison-operand size when the opcode defines it."""
    if vm == "obj" and 0x68 <= opcode <= 0x8F:
        return (2, 1, 2, 1, 0)[(opcode - 0x68) % 5]
    return None


def _hex_bytes(data: Sequence[int]) -> str:
    return ", ".join(f"${byte:02X}" for byte in data)


def _word(data: Sequence[int]) -> int:
    return data[0] | (data[1] << 8)


def _field_name(field_offset: int, target: bool = False) -> str:
    if field_offset % 2:
        field = f"objField[${field_offset:02X}]"
    else:
        index = field_offset // 2
        field = OBJ_FIELDS.get(index, f"objField[${index:02X}]")
    return f"target.{field}" if target else field


def _compare_operand(kind: str, data: Sequence[int]) -> str:
    if kind == "imm":
        return f"#${_word(data):04X}"
    if kind == "fld":
        return _field_name(data[0])
    if kind == "ram":
        return f"${_word(data):04X}"
    if kind == "tfld":
        return _field_name(data[0], target=True)
    return ""


def _compare_branch(
    opcode: int, operands: Sequence[int], target: int,
    target_label: Optional[str] = None,
) -> Optional[str]:
    for opcodes, mnemonic in _COMPARE_BRANCHES:
        if opcode not in opcodes:
            continue

        kind = _OPERAND_KINDS[(opcode - opcodes.start) % len(_OPERAND_KINDS)]
        # The encoded target is the final word in a conditional instruction.
        compare_data = operands[:-2]
        operand = _compare_operand(kind, compare_data) if kind != "rnd" else "random"
        destination = target_label or f"${target:04X}"
        if mnemonic == "JSR":
            return f"JSR_IF {operand}, {destination}"
        return f"{mnemonic} {operand}, {destination}"
    return None


def format_instruction(
    vm: str,
    opcode: int,
    name: str,
    operands: Sequence[int],
    target: Optional[int] = None,
    target_label: Optional[str] = None,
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

    if vm == "obj" and opcode == 0x51 and len(operands) >= 2:
        return f"LDA #${_word(operands):04X}"

    if vm == "obj" and opcode == 0x52 and operands:
        return f"LDA {_field_name(operands[0])}"

    if vm == "obj" and opcode == 0x57 and len(operands) >= 2:
        return f"STA ${_word(operands):04X}"

    if vm == "obj" and target is not None:
        branch = _compare_branch(opcode, operands, target, target_label)
        if branch is not None:
            return branch

    inputs = list(operands)
    if target is not None and len(inputs) >= 2:
        inputs = inputs[:-2]
        args = _hex_bytes(inputs)
        if args:
            args += ", "
        args += f"target={target_label or f'${target:04X}'}"
    else:
        args = _hex_bytes(inputs)
    return f"EXE {name}({args})"
