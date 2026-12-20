import os
import tempfile
import unittest
from pathlib import Path

from vm_cfg_disassembler import (
    Instruction, OBJ, OBJ_INC, ROM, make_cfg_decoder, render,
)
from vm_opcode_formatters import (
    control_operand_length,
    decode_variable_operands,
    format_instruction,
    load_ram_symbols,
)


class OpcodeFormatterTests(unittest.TestCase):
    def test_load_immediate_uses_little_endian_word(self):
        self.assertEqual(
            format_instruction("obj", 0x51, "LoadAcc_Imm", [0x00, 0x00]),
            "LDA #$0000",
        )

    def test_load_field_resolves_object_scratch_field(self):
        self.assertEqual(
            format_instruction("obj", 0x52, "LoadAcc_Fld", [0x30]),
            "LDA objVar1,O",
        )
        self.assertEqual(
            format_instruction("obj", 0x54, "LoadAcc_TFld", [0x30]),
            "LDA objVar1,T",
        )
        self.assertEqual(
            format_instruction("obj", 0x55, "LoadAcc_Rnd", []),
            "LDA random",
        )

    def test_field_and_target_field_operands_are_distinguished(self):
        self.assertEqual(
            format_instruction("obj", 0x56, "StoreAcc_Fld", [0x30]),
            "STA objVar1,O",
        )
        self.assertEqual(
            format_instruction("obj", 0x58, "StoreAcc_TFld", [0x30]),
            "STA objVar1,T",
        )
        self.assertEqual(
            format_instruction(
                "obj", 0x7D, "JmpIfAccGEs_Fld", [0x30, 0x00, 0xD1],
                target=0xD100,
            ),
            "BGE objVar1,O, $D100",
        )

    def test_direct_control_flow_uses_assembly_mnemonics(self):
        self.assertEqual(
            format_instruction("obj", 0x03, "Goto", [0x00, 0xD1], target=0xD100),
            "JMP $D100",
        )
        self.assertEqual(format_instruction("obj", 0x06, "Return", []), "RTS")

    def test_object_nop_prints_as_nop(self):
        self.assertEqual(format_instruction("obj", 0x01, "Nop", []), "NOP")

    def test_store_acc_ram_formats_little_endian_address(self):
        self.assertEqual(
            format_instruction("obj", 0x57, "StoreAcc_Ram", [0x34, 0x12]),
            "STA $1234",
        )

    def test_ram_operands_use_symbols_from_main_assembly_equates(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            asm = Path(temp_dir) / "symbols.asm"
            asm.write_text(
                "ram_03D6 = $03D6\n"
                "inputAuxSel = $03D6\n"
                "wram_7E3820 = $7E3820\n",
                encoding="utf-8",
            )
            symbols = load_ram_symbols(asm)

        self.assertEqual(symbols[0x03D6], "inputAuxSel")
        self.assertNotIn(0x3820, symbols)
        self.assertEqual(
            format_instruction(
                "obj", 0x53, "LoadAcc_Ram", [0xD6, 0x03],
                ram_symbols=symbols,
            ),
            "LDA inputAuxSel",
        )
        self.assertEqual(
            format_instruction(
                "obj", 0x5A, "AddAcc_Ram", [0xD6, 0x03],
                ram_symbols=symbols,
            ),
            "ADD inputAuxSel, A",
        )
        self.assertEqual(
            format_instruction(
                "obj", 0x6A, "JmpIfAccGEu_Ram",
                [0xD6, 0x03, 0x00, 0xD1], target=0xD100,
                ram_symbols=symbols,
            ),
            "BCS inputAuxSel, $D100",
        )
        self.assertEqual(
            decode_variable_operands(
                "obj", 0x29, "SetMetatileXY",
                lambda index: [0x02, 0xD6, 0x03, 0x34, 0x12,
                               0x02, 0xD6, 0x03][index],
                ram_symbols=symbols,
            ).text,
            "EXE SetMetatileXY(x=inputAuxSel, y=#$1234, "
            "metatile=inputAuxSel)",
        )

    def test_arithmetic_and_bitwise_operations_format_typed_destinations(self):
        cases = (
            (0x59, "AddAcc_Fld", [0x30], "ADD objVar1,O, A"),
            (0x5D, "SubAcc_Ram", [0xD6, 0x03], "SUB inputAuxSel, A"),
            (0x61, "AndAcc_TFld", [0x30], "AND objVar1,T, A"),
            (0x63, "OrAcc_Ram", [0xD6, 0x03], "ORA inputAuxSel, A"),
            (0x65, "XorAcc_Fld", [0x30], "EOR objVar1,O, A"),
            (0x92, "AddAcc_TFld_Facing", [0x30], "ADD_FACING objVar1,T, A"),
            (0x94, "SubAcc_Ram_Facing", [0xD6, 0x03], "SUB_FACING inputAuxSel, A"),
        )
        for opcode, name, operands, expected in cases:
            with self.subTest(opcode=opcode):
                self.assertEqual(
                    format_instruction(
                        "obj", opcode, name, operands,
                        ram_symbols={0x03D6: "inputAuxSel"},
                    ),
                    expected,
                )

    def test_bit_operations_format_all_five_operand_kinds(self):
        cases = (
            (0x97, "LoadAccBit_Imm", [0x03, 0x34, 0x12], "LDA_BIT #$03, #$1234"),
            (0x98, "LoadAccBit_Fld", [0x03, 0x30], "LDA_BIT #$03, objVar1,O"),
            (0x99, "LoadAccBit_Ram", [0x03, 0xD6, 0x03], "LDA_BIT #$03, inputAuxSel"),
            (0x9A, "LoadAccBit_TFld", [0x03, 0x30], "LDA_BIT #$03, objVar1,T"),
            (0x9B, "LoadAccBit_Rnd", [], "LDA_BIT random"),
        )
        for opcode, name, operands, expected in cases:
            with self.subTest(opcode=opcode):
                self.assertEqual(
                    format_instruction(
                        "obj", opcode, name, operands,
                        ram_symbols={0x03D6: "inputAuxSel"},
                    ),
                    expected,
                )

    def test_bit_modification_operations_describe_destination_and_bit(self):
        cases = (
            (0x9C, "SetBitFromAcc_Fld", [0x04, 0x30], "SET_BIT objVar1,O, #$04, A"),
            (0xA0, "AndBitAcc_Ram", [0x04, 0xD6, 0x03], "AND_BIT inputAuxSel, #$04, A"),
            (0xA4, "OrBitAcc_TFld", [0x04, 0x30], "ORA_BIT objVar1,T, #$04, A"),
            (0xA6, "XorBitAcc_Ram", [0x04, 0xD6, 0x03], "EOR_BIT inputAuxSel, #$04, A"),
        )
        for opcode, name, operands, expected in cases:
            with self.subTest(opcode=opcode):
                self.assertEqual(
                    format_instruction(
                        "obj", opcode, name, operands,
                        ram_symbols={0x03D6: "inputAuxSel"},
                    ),
                    expected,
                )

    def test_bit_conditionals_use_typed_values_and_labels(self):
        cases = (
            (0xA8, "BEQ_BIT", [0x03, 0x34, 0x12, 0x00, 0xD1], "#$03, #$1234"),
            (0xA9, "BEQ_BIT", [0x03, 0x30, 0x00, 0xD1], "#$03, objVar1,O"),
            (0xAA, "BEQ_BIT", [0x03, 0xD6, 0x03, 0x00, 0xD1], "#$03, inputAuxSel"),
            (0xAB, "BEQ_BIT", [0x03, 0x30, 0x00, 0xD1], "#$03, objVar1,T"),
            (0xAC, "BEQ_BIT", [0x00, 0xD1], "random"),
            (0xB0, "BNE_BIT", [0x03, 0x30, 0x00, 0xD1], "#$03, objVar1,T"),
            (0xB4, "JSR_EQ_BIT", [0x03, 0xD6, 0x03, 0x00, 0xD1], "#$03, inputAuxSel"),
            (0xBB, "JSR_NE_BIT", [0x00, 0xD1], "random"),
        )
        for opcode, mnemonic, operands, condition in cases:
            with self.subTest(opcode=opcode):
                self.assertEqual(
                    format_instruction(
                        "obj", opcode, "bit_condition", operands,
                        target=0xD100, target_label="sub_80D100",
                        ram_symbols={0x03D6: "inputAuxSel"},
                    ),
                    f"{mnemonic} {condition}, sub_80D100",
                )

    def test_variable_get_and_set_kinds_have_different_payload_lengths(self):
        get_lengths = (2, 1, 2, 1, 0)
        set_lengths = (0, 1, 2, 1, 0)
        for kind in range(5):
            with self.subTest(kind=kind):
                get_command = 0xC0 | kind | (kind << 3)
                get_data = [0x11] * (2 * get_lengths[kind])
                set_command = kind | (kind << 3)
                set_data = [0x22] * (2 * set_lengths[kind])
                operands = [get_command, *get_data, set_command, *set_data]
                decoded = decode_variable_operands(
                    "obj", 0x26, "PixelsToTileXY", lambda index: operands[index]
                )
                self.assertEqual(
                    decoded.size,
                    2 + 2 * get_lengths[kind] + 2 * set_lengths[kind],
                )

    def test_spawn_object_decodes_two_packed_get_commands_and_generic_byte(self):
        operands = [
            0xC0, 0x11, 0x22, 0x33, 0x44,
            0xC0, 0x55, 0x66, 0x77, 0x88, 0x99,
        ]
        decoded = decode_variable_operands(
            "obj", 0x14, "SpawnObject", lambda index: operands[index]
        )
        self.assertEqual(decoded.size, 11)
        self.assertEqual(
            decoded.text,
            "EXE SpawnObject(x=#$2211, y=#$4433, pool=#$6655, "
            "flags=#$8877, type=$99)",
        )

    def test_delta_opcode_decodes_packed_set_destinations(self):
        operands = [0x1A, 0x34, 0x12, 0x30]
        decoded = decode_variable_operands(
            "obj", 0x15, "GetDeltaToSelPlayer", lambda index: operands[index]
        )
        self.assertEqual(decoded.size, 4)
        self.assertEqual(
            decoded.text,
            "EXE GetDeltaToSelPlayer(dx=$1234, dy=objVar1,T)",
        )

    def test_tile_opcodes_support_their_distinct_selector_sequences(self):
        get_collision = decode_variable_operands(
            "obj", 0x27, "GetTileCollisionAt",
            lambda index: [0x24, 0x02, 0x34, 0x12][index],
        )
        self.assertEqual(get_collision.size, 4)
        self.assertEqual(
            get_collision.text,
            "EXE GetTileCollisionAt(x=random, y=random, dst=$1234)",
        )

        set_tile = decode_variable_operands(
            "obj", 0x29, "SetMetatileXY",
            lambda index: [0x24, 0x00, 0x34, 0x12][index],
        )
        self.assertEqual(set_tile.size, 4)
        self.assertEqual(
            set_tile.text,
            "EXE SetMetatileXY(x=random, y=random, metatile=#$1234)",
        )

    def test_unknown_dynamic_operand_kind_is_reported(self):
        with self.assertRaisesRegex(ValueError, "invalid get operand kind 5"):
            decode_variable_operands(
                "obj", 0x29, "SetMetatileXY", lambda index: [0x05][index]
            )
        with self.assertRaisesRegex(ValueError, "invalid set operand kind 5"):
            decode_variable_operands(
                "obj", 0x15, "GetDeltaToSelPlayer", lambda index: [0x05][index]
            )

    def test_cfg_decoder_uses_variable_spawn_length_for_fallthrough(self):
        data = bytearray(0x8000)
        data[0x5000:0x500C] = bytes((
            0x14, 0xC0, 0x11, 0x22, 0x33, 0x44,
            0xC0, 0x55, 0x66, 0x77, 0x88, 0x99,
        ))
        decoded, _ = make_cfg_decoder(
            ROM(bytes(data)), OBJ, 0x80, 0xD000, None,
            max_instructions=1, experimental=True,
        )
        instruction = decoded[0xD000]
        self.assertEqual(len(instruction.raw), 12)
        self.assertEqual(instruction.successors, [(0xD00C, "fallthrough")])
        self.assertEqual(
            instruction.text,
            "EXE SpawnObject(x=#$2211, y=#$4433, pool=#$6655, "
            "flags=#$8877, type=$99)",
        )
        self.assertIn(
            instruction.text,
            render(decoded, 0x80, experimental=True),
        )

    def test_default_decoder_preserves_raw_operands_for_variable_opcode(self):
        data = bytearray(0x8000)
        payload = bytes((
            0x14, 0xC0, 0x11, 0x22, 0x33, 0x44,
            0xC0, 0x55, 0x66, 0x77, 0x88, 0x99,
        ))
        data[0x5000:0x5000 + len(payload)] = payload
        decoded, _ = make_cfg_decoder(
            ROM(bytes(data)), OBJ, 0x80, 0xD000, None,
            max_instructions=1,
        )
        instruction = decoded[0xD000]
        self.assertEqual(len(instruction.raw), 12)
        self.assertEqual(
            instruction.text,
            "SpawnObject C0 11 22 33 44 C0 55 66 77 88 99",
        )

    def test_compare_immediate_branch_uses_6502_condition_alias(self):
        self.assertEqual(
            format_instruction(
                "obj", 0x72, "JmpIfAccEq_Imm", [0x34, 0x12, 0x78, 0x56],
                target=0x5678,
            ),
            "BEQ #$1234, $5678",
        )

    def test_unconfigured_instruction_uses_exe_fallback(self):
        self.assertEqual(
            format_instruction("obj", 0x14, "SpawnObject", [0x12, 0x34, 0x56]),
            "EXE SpawnObject($12, $34, $56)",
        )

    def test_unconfigured_branch_includes_target_and_other_inputs(self):
        self.assertEqual(
            format_instruction(
                "obj", 0x1E, "JmpIfBlockedAbove", [0x02, 0x78, 0x56],
                target=0x5678,
            ),
            "EXE JmpIfBlockedAbove($02, target=$5678)",
        )

    def test_compare_branches_use_expected_condition_aliases(self):
        cases = (
            (0x68, "BCS"),
            (0x6D, "BCC"),
            (0x77, "BNE"),
        )
        for opcode, mnemonic in cases:
            with self.subTest(opcode=opcode):
                self.assertEqual(
                    format_instruction(
                        "obj", opcode, "conditional", [0x34, 0x12, 0x00, 0x80],
                        target=0x8000,
                    ),
                    f"{mnemonic} #$1234, $8000",
                )

    def test_comparison_operand_sizes_follow_operand_kind_in_experimental_mode(self):
        sizes = (2, 1, 2, 1, 0)
        for offset, size in enumerate(sizes):
            with self.subTest(opcode=0x7C + offset):
                self.assertEqual(control_operand_length("obj", 0x7C + offset), size)

    def test_signed_field_branch_uses_correct_target_and_field(self):
        data = bytearray(0x8000)
        data[0x5000:0x5004] = bytes((0x7D, 0x30, 0x00, 0xD1))
        decoded, _ = make_cfg_decoder(
            ROM(bytes(data)), OBJ, 0x80, 0xD000, None,
            max_instructions=1, experimental=True,
        )
        instruction = decoded[0xD000]
        self.assertEqual(instruction.raw, bytes((0x7D, 0x30, 0x00, 0xD1)))
        self.assertEqual(instruction.text, "BGE objVar1,O, $D100")
        self.assertIn((0xD100, "conditional target"), instruction.successors)

    def test_experimental_renderer_puts_address_in_assembly_comment(self):
        instruction = Instruction(
            pc=0xD000, opcode=0x51, name="LoadAcc_Imm",
            raw=bytes((0x51, 0x00, 0x00)), text="LDA #$0000", successors=[],
        )
        line = render({0xD000: instruction}, 0x80, experimental=True)
        self.assertEqual(line.index(";"), 63)
        self.assertTrue(line.endswith("; 80:D000"))

    def test_experimental_renderer_uses_labels_for_jump_targets(self):
        jump = Instruction(
            pc=0xD000, opcode=0x03, name="Goto",
            raw=bytes((0x03, 0x10, 0xD0)), text="JMP $D010", successors=[],
            target=0xD010,
        )
        destination = Instruction(
            pc=0xD010, opcode=0x06, name="Return",
            raw=bytes((0x06,)), text="RTS", successors=[],
        )
        lines = render(
            {0xD000: jump, 0xD010: destination}, 0x80, experimental=True
        ).splitlines()
        self.assertTrue(lines[0].startswith("    JMP sub_80D010"))
        self.assertEqual(lines[0].index(";"), 63)
        self.assertEqual(lines[1], "sub_80D010:")
        self.assertTrue(lines[2].startswith("    RTS"))
        self.assertEqual(lines[2].index(";"), 63)

    def test_autogenerated_label_includes_bank_and_location(self):
        jump = Instruction(
            pc=0x8B9B, opcode=0x03, name="Goto",
            raw=bytes((0x03, 0x4B, 0x81)), text="JMP $814B", successors=[],
            target=0x814B,
        )
        destination = Instruction(
            pc=0x814B, opcode=0x06, name="Return",
            raw=bytes((0x06,)), text="RTS", successors=[],
        )
        lines = render(
            {0x8B9B: jump, 0x814B: destination}, 0x03, experimental=True
        ).splitlines()
        self.assertEqual(lines[0], "sub_03814B:")
        self.assertTrue(any(line.startswith("    JMP sub_03814B") for line in lines))

    def test_experimental_renderer_uses_labels_for_conditional_branches(self):
        branch = Instruction(
            pc=0xD000, opcode=0x68, name="JmpIfAccGEu_Imm",
            raw=bytes((0x68, 0x34, 0x12, 0x10, 0xD0)),
            text="old text", successors=[], target=0xD010,
        )
        destination = Instruction(
            pc=0xD010, opcode=0x06, name="Return",
            raw=bytes((0x06,)), text="RTS", successors=[],
        )
        lines = render(
            {0xD000: branch, 0xD010: destination}, 0x80, experimental=True
        ).splitlines()
        self.assertTrue(lines[0].startswith("    BCS #$1234, sub_80D010"))
        self.assertEqual(lines[0].index(";"), 63)
        self.assertEqual(lines[1], "sub_80D010:")

    def test_default_renderer_keeps_address_at_line_start(self):
        instruction = Instruction(
            pc=0xD000, opcode=0x51, name="LoadAcc_Imm",
            raw=bytes((0x51, 0x00, 0x00)), text="old formatting", successors=[],
        )
        self.assertEqual(
            render({0xD000: instruction}, 0x80),
            "80:D000  51 00 00                              old formatting",
        )


def _decode(opcode, payload, experimental=True):
    """Decode one object-VM instruction placed at $80:D000."""
    data = bytearray(0x8000)
    body = bytes((opcode, *payload))
    data[0x5000:0x5000 + len(body)] = body
    decoded, diagnostics = make_cfg_decoder(
        ROM(bytes(data)), OBJ, 0x80, 0xD000, None,
        max_instructions=1, experimental=experimental,
    )
    return decoded.get(0xD000), diagnostics


class OperandLayoutTests(unittest.TestCase):
    """Layouts below were verified against the handlers in bank_80.asm."""

    def test_show_dialog_at_obj_reads_two_selector_pairs(self):
        # (text imm | style fld) text=$1234 style=objVar1 / (offX imm | offY imm)
        instruction, _ = _decode(0x41, [
            0x08, 0x34, 0x12, 0x30,
            0x00, 0x05, 0x00, 0xFE, 0xFF,
        ])
        self.assertEqual(len(instruction.raw), 10)
        self.assertEqual(
            instruction.text,
            "EXE ShowDialogAtObj(text=#$1234, style=objVar1,O, "
            "offX=#$0005, offY=#$FFFE)",
        )

    def test_print_text_ignores_second_selector_of_first_byte(self):
        instruction, _ = _decode(0x45, [0x00, 0x07, 0x00, 0x00, 0x02, 0x00, 0x03, 0x00])
        self.assertEqual(len(instruction.raw), 9)
        self.assertEqual(
            instruction.text,
            "EXE PrintText(text=#$0007, x=#$0002, y=#$0003)",
        )

    def test_text_put_char_uses_a_second_command_byte_for_y(self):
        # (char imm | x fld) then a separate command byte for y (random)
        instruction, _ = _decode(0x50, [0x08, 0x41, 0x00, 0x20, 0x04])
        self.assertEqual(len(instruction.raw), 6)
        self.assertEqual(
            instruction.text,
            "EXE TextPutChar(char=#$0041, x=objY,O, y=random)",
        )

    def test_move_to_xy_and_velocity_toward(self):
        move, _ = _decode(0x48, [0x00, 0x01, 0x00, 0x02, 0x00])
        self.assertEqual(len(move.raw), 6)
        self.assertEqual(move.text, "EXE MoveToXY(x=#$0001, y=#$0002)")
        # (x tfld | y tfld) then a plain speed byte
        toward, _ = _decode(0xD4, [0x1B, 0x1E, 0x20, 0x03])
        self.assertEqual(len(toward.raw), 5)
        self.assertEqual(
            toward.text,
            "EXE SetVelocityToward(x=objX,T, y=objY,T, speed=$03)",
        )

    def test_tile_class_branch_has_variable_length_and_a_real_target(self):
        for mode in (True, False):
            with self.subTest(experimental=mode):
                instruction, _ = _decode(
                    0x49, [0x09, 0x20, 0x22, 0x0F, 0x00, 0xD1], experimental=mode
                )
                self.assertEqual(len(instruction.raw), 7)
                self.assertEqual(instruction.target, 0xD100)
                self.assertIn((0xD100, "conditional target"), instruction.successors)
                self.assertIn(
                    (0xD007, "branch-not-taken fallthrough"), instruction.successors
                )
        instruction, _ = _decode(0x4A, [0x09, 0x20, 0x22, 0x0F, 0x00, 0xD1])
        self.assertEqual(
            instruction.text,
            "EXE JmpIfNotTileClassAtXY(x=objY,O, y=objMaxVelX,O, "
            "classSet=$0F, target=$D100)",
        )

    def test_tile_class_branch_label_survives_rendering(self):
        branch, _ = _decode(0x49, [0x09, 0x20, 0x22, 0x0F, 0x00, 0xD1])
        destination = Instruction(
            pc=0xD100, opcode=0x06, name="Return",
            raw=bytes((0x06,)), text="RTS", successors=[],
        )
        rendered = render({0xD000: branch, 0xD100: destination}, 0x80, experimental=True)
        self.assertIn("target=sub_80D100)", rendered)
        self.assertIn("sub_80D100:", rendered)


class BranchLengthTests(unittest.TestCase):
    PAYLOAD = [0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77]

    def test_compare_branch_length_follows_operand_kind(self):
        # (opcode, total instruction length) for the Imm/Fld/Ram/TFld/Rnd rows
        for first in (0x68, 0x6D, 0x72, 0x77, 0x7C, 0x81, 0x86, 0x8B):
            for kind, length in enumerate((5, 4, 5, 4, 3)):
                for experimental in (False, True):
                    with self.subTest(opcode=first + kind, experimental=experimental):
                        instruction, _ = _decode(
                            first + kind, self.PAYLOAD, experimental=experimental
                        )
                        self.assertEqual(len(instruction.raw), length)

    def test_bit_test_branch_length_follows_operand_kind(self):
        for first in (0xA8, 0xAD, 0xB2, 0xB7):
            for kind, length in enumerate((6, 5, 6, 5, 3)):
                with self.subTest(opcode=first + kind):
                    instruction, _ = _decode(first + kind, self.PAYLOAD)
                    self.assertEqual(len(instruction.raw), length)

    def test_branches_that_were_previously_misclassified(self):
        cases = {
            0x1D: 5,   # CallIfPlayerHitMask: u16 mask + target
            0x37: 4,   # CallIfTouchType: u8 type + target
            0x38: 5,   # CallIfTouchMask: u16 mask + target
            0x3C: 4,   # CallIfCollideY_Slope: u8 + target
            0xBF: 4,   # JmpIfPlayerAbove: u8 classSet + target
            0xCC: 3,   # JmpIfOnScreen: target only
            0xCF: 3,
        }
        for opcode, length in cases.items():
            with self.subTest(opcode=opcode):
                instruction, _ = _decode(opcode, self.PAYLOAD)
                self.assertEqual(len(instruction.raw), length)

    def test_fixed_length_opcodes_that_were_misclassified(self):
        cases = {
            0x17: 3, 0x18: 3, 0x1B: 3,    # Attach*: two signed bytes
            0x40: 1,                      # ShowSprites: no operands
            0x90: 2, 0x91: 3, 0x92: 2,    # *_Facing: same operand as the base op
            0x98: 3, 0x9A: 3,             # LoadAccBit_Fld/TFld: bit + field
            0xBC: 2, 0xBD: 3, 0xBE: 2,    # StoreAccHi_*
        }
        for opcode, length in cases.items():
            with self.subTest(opcode=opcode):
                instruction, _ = _decode(opcode, self.PAYLOAD)
                self.assertEqual(len(instruction.raw), length)

    def test_call_conditions_are_not_collapsed(self):
        eq, _ = _decode(0x86, [0x01, 0x00, 0x00, 0xD1])
        ne, _ = _decode(0x8B, [0x01, 0x00, 0x00, 0xD1])
        self.assertTrue(eq.text.startswith("JSR_EQ "))
        self.assertTrue(ne.text.startswith("JSR_NE "))

    def test_control_operand_length_agrees_with_the_length_table(self):
        for opcode in range(0x68, 0x90):
            with self.subTest(opcode=opcode):
                self.assertEqual(control_operand_length("obj", opcode), OBJ_INC[opcode])


class ScanLoopTests(unittest.TestCase):
    def test_scan_set_target_edges(self):
        for opcode in (0x2C, 0x35, 0xD0, 0xD1):
            with self.subTest(opcode=opcode):
                instruction, _ = _decode(opcode, [0x03, 0x00, 0xD2])
                self.assertEqual(len(instruction.raw), 4)
                self.assertEqual(instruction.target, 0xD200)
                self.assertEqual(
                    [address for address, _ in instruction.successors],
                    [0xD200, 0xD004, 0xD005],
                )


@unittest.skipUnless(
    os.path.exists(os.environ.get("LOSTVIKINGS_ASM", "bank_80.asm")),
    "bank_80.asm not found (set LOSTVIKINGS_ASM to enable)",
)
class AssemblyCrossCheck(unittest.TestCase):
    def test_tables_match_the_handlers_in_the_assembly(self):
        from vm_layout_tracer import check_tables

        self.assertEqual(check_tables(os.environ.get("LOSTVIKINGS_ASM", "bank_80.asm")), [])


if __name__ == "__main__":
    unittest.main()
