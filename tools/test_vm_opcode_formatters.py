import unittest

from vm_cfg_disassembler import Instruction, OBJ, ROM, make_cfg_decoder, render
from vm_opcode_formatters import control_operand_length, format_instruction


class OpcodeFormatterTests(unittest.TestCase):
    def test_load_immediate_uses_little_endian_word(self):
        self.assertEqual(
            format_instruction("obj", 0x51, "LoadAcc_Imm", [0x00, 0x00]),
            "LDA #$0000",
        )

    def test_load_field_resolves_object_scratch_field(self):
        self.assertEqual(
            format_instruction("obj", 0x52, "LoadAcc_Fld", [0x30]),
            "LDA objVar1",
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
        self.assertEqual(instruction.text, "BGE objVar1, $D100")
        self.assertIn((0xD100, "conditional target"), instruction.successors)

    def test_experimental_renderer_puts_address_in_assembly_comment(self):
        instruction = Instruction(
            pc=0xD000, opcode=0x51, name="LoadAcc_Imm",
            raw=bytes((0x51, 0x00, 0x00)), text="LDA #$0000", successors=[],
        )
        self.assertEqual(
            render({0xD000: instruction}, 0x80, experimental=True),
            "    LDA #$0000 ; 80:D000",
        )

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
        self.assertEqual(
            render({0xD000: jump, 0xD010: destination}, 0x80, experimental=True),
            "    JMP sub_1 ; 80:D000\nsub_1:\n    RTS ; 80:D010",
        )

    def test_experimental_renderer_uses_labels_for_conditional_branches(self):
        branch = Instruction(
            pc=0xD000, opcode=0x68, name="JmpIfAccGEu_Imm",
            raw=bytes((0x68, 0x34, 0x12, 0x10, 0xD0)),
            text="old text", successors=[], target=0xD010,
        )
        destination = Instruction(
            pc=0xD010, opcode=0x06, name="Return",
            raw=bytes((0x06,)), text="old text", successors=[],
        )
        self.assertEqual(
            render({0xD000: branch, 0xD010: destination}, 0x80, experimental=True),
            "    BCS #$1234, sub_1 ; 80:D000\nsub_1:\n    RTS ; 80:D010",
        )

    def test_default_renderer_keeps_address_at_line_start(self):
        instruction = Instruction(
            pc=0xD000, opcode=0x51, name="LoadAcc_Imm",
            raw=bytes((0x51, 0x00, 0x00)), text="old formatting", successors=[],
        )
        self.assertEqual(
            render({0xD000: instruction}, 0x80),
            "80:D000  51 00 00                              old formatting",
        )


if __name__ == "__main__":
    unittest.main()
