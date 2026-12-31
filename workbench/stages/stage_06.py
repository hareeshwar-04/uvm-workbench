"""Stage 06 lessons — Register Abstraction Layer (RAL) on frozen Sync FIFO CSR.

Strict writing rules:
- Direct engineering English only; zero analogies.
- Zero inline SystemVerilog/UVM syntax inside narrative prose fields.
- Every Split diff line <= 51 chars (zero horizontal clipping at 1440px).
- Zero legacy sequence/field macros; zero Stage 07 leakage.
- sync_fifo.sv strictly frozen; CSR ports active here for the first time.
"""

from pathlib import Path

BASE = Path('/home/hareeshwar/.gemini/antigravity/scratch/verificationguide-dark/workbench')
FIFO_IF = (BASE / 'stages_rtl/stage_06/fifo_if.sv').read_text(encoding='utf-8')
STAGE06_PKG = (BASE / 'stages_rtl/stage_06/stage06_pkg.sv').read_text(encoding='utf-8')
TB_TOP = (BASE / 'stages_rtl/stage_06/tb_top.sv').read_text(encoding='utf-8')

STAGE_06_LESSONS = {
    '06.01': {
        'problem': [
            'Across Stages 01 through 05, the synchronous FIFO control and status register ports stayed tied idle. Driving those registers with raw hex address writes inside sequences ties every test directly to hardcoded offsets, manual bit masks, and duplicated expected values.',
            'The register abstraction layer models fields, registers, blocks, and address maps once with exact access policies and reset values so every sequence addresses named fields instead of fragile raw byte offsets.',
        ],
        'sv_limit_prose': [
            'Hardcoding magic addresses and shifting bit masks inside procedural tests scatters register specifications across dozens of files. Changing one offset or sticky bit behavior silently invalidates tests without compiler errors.',
        ],
        'diff': {
            'title': 'Raw Hex Bus Writes vs. Typed Register Model',
            'sv_file': 'raw_csr_writes.sv',
            'uvm_file': 'ral_model_use.sv',
            'sv_code': '''// Hardcoded offset & bit positions per test
csr_wr(4'h8, 32'h0000_0003); // what is 0x8?
csr_rd(4'h4, r);
if (r[2] !== 1'b1) $error("flag low");''',
            'uvm_code': '''// Named registers, checked policies & maps
regmodel.watermark.set(32'd3);
regmodel.watermark.update(st);
regmodel.status.read(st, r);
if (r[2] !== 1'b1) `uvm_error("WM", "low");''',
            'notes': [
                {'label': '1. Named register handles replace raw hex offsets', 'sv': [2], 'uvm': [2, 3]},
                {'label': '2. Model tracks reset values and access policies once', 'sv': [3, 4], 'uvm': [4, 5]},
            ],
        },
        'rules': [
            ('lib', 'Register models nest fields inside registers, registers inside blocks, and blocks inside address maps, terminating with a model lock call before simulation uses offsets or lookups.'),
            ('lib', 'Each field configures bit width, LSB offset, access policy string, volatility flag, reset value, reset presence, randomizability, and individual accessibility.'),
            ('ind', 'Match every register access policy exactly to the hardware contract: read-write for control and watermark, write-one-to-clear for sticky flags, write-only for self-clearing pulses, and read-only for live status and version.'),
            ('ind', 'Keep the register map single-source and reusable across block, subsystem, and chip environments by locking offsets inside build and assigning parent sequencer handles from the environment.'),
        ],
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Compact map of the exact frozen synchronous FIFO control and status register block.',
                'files': [
                    ('fifo_csr_map.sv', '''// Frozen sync_fifo.sv CSR Register Map (4-byte aligned, little-endian):
//   0x0 CTRL      : [0] en (RW, rst 1), [1] sw_clr (WO/W1P), [31:2] rsvd (RO)
//                   Reset = 32'h0000_0001
//   0x4 STATUS    : [0] full (RO), [1] empty (RO, rst 1), [2] almost_full (RO),
//                   [3] overflow_sticky (W1C), [4] underflow_sticky (W1C),
//                   [15:8] count (RO), Reset = 32'h0000_0002
//   0x8 WATERMARK : [4:0] watermark (RW, rst 5'd8 = DEPTH/2), Reset = 32'h0000_0008
//   0xC VERSION   : [31:16] major (RO, 1), [15:0] minor (RO, 0), Reset = 32'h0001_0000''', {2, 4, 7, 8}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Exact Stage 06 register classes, field policies, HDL slice definitions, address map, and lock call.',
                'files': [
                    ('stage06_pkg.sv', STAGE06_PKG, {279, 296, 300, 332, 333, 337, 351, 355, 372, 401, 408, 409}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Locking the model freezes register offsets, builds forward and reverse address lookup tables inside the map, and prevents dynamic offset mutation after elaboration. Volatile flags mark fields that hardware can change independently of bus writes so mirror checks never assume static values.',
                'files': [
                    ('volatile_note.sv', '''// Set has_reset=1 and volatile=1 on HW-driven STATUS fields:
//   full.configure(this, 1, 0, "RO", 1, 1'b0, 1, 0, 0);
//   empty.configure(this, 1, 1, "RO", 1, 1'b1, 1, 0, 0);
//   overflow_sticky.configure(this, 1, 3, "W1C", 1, 1'b0, 1, 1, 0);''', {2, 3, 4}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'What happens at simulation time if a register block omits calling lock model after adding registers to its map?',
                'code_file': 'unlocked_map.sv',
                'code': '''csr_map = create_map("csr_map", 'h0, 4, UVM_LITTLE_ENDIAN);
csr_map.add_reg(ctrl, 4'h0, "RW");
// Missing: lock_model();''',
                'focus': {3},
                'symptom': 'Frontdoor register calls or sequence lookups fail with fatal errors reporting that the address map has not been built or locked.',
                'root': 'Address lookup tables and register full names are finalized only when the top register block executes lock.',
                'fix': 'Always call lock at the end of the top-level register block build method before handing the model to the environment.',
            },
            {
                'prompt': 'What goes wrong if sticky write-one-to-clear status flags are modeled mistakenly as plain read-write fields?',
                'code_file': 'wrong_w1c_policy.sv',
                'code': '''// Bug: modeled overflow_sticky as RW instead of W1C!
overflow_sticky.configure(this, 1, 3, "RW", 1, 1'b0, 1, 1, 0);''',
                'focus': {2},
                'symptom': 'Writing one to clear the flag updates the predicted mirror to one instead of zero, causing immediate mirror mismatch errors on the very next read.',
                'root': 'Register prediction rules derive solely from the configured field access policy string.',
                'fix': 'Model hardware sticky clear-on-one flags strictly with write-one-to-clear policy and volatile flag enabled.',
            },
        ],
    },

    '06.02': {
        'problem': [
            'The register model itself knows nothing about specific bus pins, clock edges, or synchronous read latency. Connecting it directly to the bus agent requires two narrow bridges: a bus adapter translating generic read and write operations into concrete bus items, and a predictor updating register mirrors strictly from committed bus observations.',
        ],
        'sv_limit_prose': [
            'Coupling register definitions directly inside a bus driver locks the register model to one protocol. Using implicit automatic prediction instead of an explicit monitor-fed predictor misses register traffic initiated by passive or secondary bus masters.',
        ],
        'diff': {
            'title': 'Implicit Auto-Predict vs. Explicit Monitor Predictor',
            'sv_file': 'implicit_pred.sv',
            'uvm_file': 'explicit_pred.sv',
            'sv_code': '''// Blindly assumes every seq write hit the pins
regmodel.csr_map.set_auto_predict(1'b1);
// Misses passive/DMA/other-master CSR ops!
// Masks dropped or errored bus writes!''',
            'uvm_code': '''// Mirror updates ONLY from passive CSR monitor
regmodel.csr_map.set_auto_predict(1'b0);
predictor.map     = regmodel.csr_map;
predictor.adapter = adapter;
csr_agt.ap.connect(predictor.bus_in);''',
            'notes': [
                {'label': '1. Disable blind assumption on the register map', 'sv': [2], 'uvm': [2]},
                {'label': '2. Feed predictor solely from committed monitor', 'sv': [3, 4], 'uvm': [3, 4, 5]},
            ],
        },
        'rules': [
            ('lib', 'A register adapter implements two translation hooks: converting a generic bus operation into a concrete bus sequence item before driving, and converting a completed bus item back into the generic operation struct with status.'),
            ('ind', 'Prefer explicit prediction fed by the passive bus monitor analysis port with automatic prediction disabled so the mirror reflects actual pin-level bus commits rather than wishful sequence calls.'),
            ('lib', 'Always populate operation direction, address, data, and status inside the reverse translation method; leaving status unset silently reports unknown or failed transactions.'),
            ('arch', 'Give the register bus its own reusable agent with driver, sequencer, and passive monitor owning the register interface clocking blocks exclusively.'),
        ],
        'stepper': {
            'title': 'Explicit RAL Read / Write Prediction Loop',
            'nodes': [
                ('reg', 'regmodel', 10, 20, 82, 36),
                ('adp', 'adapter', 118, 20, 78, 36),
                ('drv', 'csr_driver', 222, 20, 88, 36),
                ('dut', 'sync_fifo CSR', 332, 20, 80, 36),
                ('mon', 'csr_monitor', 222, 112, 92, 36),
                ('prd', 'predictor', 84, 112, 88, 36),
            ],
            'wires': [
                ('w_ra', 'M 92 38 L 118 38'),
                ('w_ad', 'M 196 38 L 222 38'),
                ('w_dd', 'M 310 38 L 332 38'),
                ('w_dm', 'M 372 56 L 268 112'),
                ('w_mp', 'M 222 130 L 172 130'),
                ('w_pr', 'M 84 112 L 51 56'),
            ],
            'steps': [
                {'label': '1 · Sequence Calls Update', 'desc': 'A register sequence calls update or read on the named watermark register handle.', 'nodes': ['reg'], 'wires': [], 'log': 'watermark.update() -> generic bus op WR 0x8 = 0x3'},
                {'label': '2 · Adapter Translates Forward', 'desc': 'The register adapter maps the generic struct into a concrete CSR bus transaction item.', 'nodes': ['reg', 'adp'], 'wires': ['w_ra'], 'log': 'reg2bus(): csr_txn WR addr=0x8 data=0x00000003'},
                {'label': '3 · CSR Driver Drives Pins', 'desc': 'The dedicated CSR driver issues the transaction on the register clocking block against the frozen FIFO.', 'nodes': ['adp', 'drv', 'dut'], 'wires': ['w_ad', 'w_dd'], 'log': 'csr_wr=1, csr_addr=0x8, csr_wdata=0x3 (1-cycle write)'},
                {'label': '4 · Passive Monitor Captures Commit', 'desc': 'The passive CSR monitor observes the committed pin edge (and waits one cycle for synchronous reads) before broadcasting.', 'nodes': ['dut', 'mon'], 'wires': ['w_dm'], 'log': 'csr_mon.ap.write(obs) -> 9 committed ops total'},
                {'label': '5 · Explicit Predictor Updates Mirror', 'desc': 'The predictor runs reverse translation via the adapter and updates the register model mirrored value accurately.', 'nodes': ['mon', 'prd', 'reg'], 'wires': ['w_mp', 'w_pr'], 'log': 'predictor.bus_in -> bus2reg() -> mirror = 0x3'},
            ],
        },
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Two-method adapter bridging generic register operations and concrete CSR transactions.',
                'files': [
                    ('adapter_slice.sv', '''class fifo_csr_adapter extends uvm_reg_adapter;
  `uvm_object_utils(fifo_csr_adapter)
  function new(string name = "fifo_csr_adapter");
    super.new(name);
    supports_byte_enable = 1'b0;
    provides_responses   = 1'b0;
  endfunction
  virtual function uvm_sequence_item reg2bus(const ref uvm_reg_bus_op rw);
    csr_txn tx = csr_txn::type_id::create("csr_tx");
    tx.is_write = (rw.kind == UVM_WRITE);
    tx.addr = rw.addr[3:0]; tx.data = rw.data[31:0];
    return tx;
  endfunction
  virtual function void bus2reg(uvm_sequence_item bus_item, ref uvm_reg_bus_op rw);
    csr_txn tx;
    if (!$cast(tx, bus_item)) `uvm_fatal("CAST", "bad item")
    rw.kind = tx.is_write ? UVM_WRITE : UVM_READ;
    rw.addr = tx.addr; rw.data = tx.data;
    rw.status = tx.ok ? UVM_IS_OK : UVM_NOT_OK;
  endfunction
endclass''', {8, 9, 10, 11, 14, 17, 18, 19}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Exact Stage 06 dedicated CSR agent, synchronous one-cycle read monitor, adapter, and explicit predictor wiring inside the environment.',
                'files': [
                    ('stage06_pkg.sv', STAGE06_PKG, {132, 184, 235, 416, 425, 433, 760, 785, 795, 798}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'With synchronous one-cycle reads on the frozen FIFO, the register read data updates after the clock edge where read enable was high. Both the CSR driver and passive monitor intentionally sample read data on the following pre-edge step so zero stale values enter the predictor.',
                'files': [
                    ('sync_rd_timing.sv', '''// Frozen sync_fifo.sv synchronous 1-cycle CSR read:
//   Edge T   : driver drives csr_rd=1, csr_addr=offset
//   Edge T+1 : DUT latches csr_rdata <= reg[offset]; driver drops csr_rd=0
//   Edge T+2 : driver & passive csr_monitor sample valid csr_rdata (#1step)''', {2, 3, 4}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'Why does the register mirror stay stuck at its reset value after a valid frontdoor write when automatic prediction is off?',
                'code_file': 'missing_predictor.sv',
                'code': '''regmodel.csr_map.set_sequencer(csr_agt.sqr, adapter);
regmodel.csr_map.set_auto_predict(1'b0);
// Forgot: csr_agt.ap.connect(predictor.bus_in);''',
                'focus': {2, 3},
                'symptom': 'Hardware accepts the write and reads back the new value, yet the mirrored value remains frozen at reset and subsequent mirror checks fail.',
                'root': 'With automatic prediction disabled, only the explicit predictor updates mirrored state from observed bus transactions.',
                'fix': 'Connect the passive bus monitor analysis port directly to the predictor input export and assign both map and adapter handles on the predictor.',
            },
            {
                'prompt': 'What bug occurs if reverse adapter translation swaps read and write direction or forgets to assign bus status?',
                'code_file': 'bad_bus2reg.sv',
                'code': '''virtual function void bus2reg(uvm_sequence_item bus_item, ref uvm_reg_bus_op rw);
  csr_txn tx;
  void'($cast(tx, bus_item));
  rw.addr = tx.addr; rw.data = tx.data;
  // Forgot: rw.kind and rw.status!
endfunction''',
                'focus': {5},
                'symptom': 'Reads may be predicted as writes (corrupting mirrors), or callers receive failed status even though the hardware transfer succeeded.',
                'root': 'Both explicit prediction and frontdoor completion read direction and status straight out of the output struct populated by reverse translation.',
                'fix': 'Always assign kind, address, data, and status explicitly inside reverse translation after checking the downcast.',
            },
        ],
    },

    '06.03': {
        'problem': [
            'Every register in the model keeps two distinct values alongside the actual hardware flip-flop: a desired value staged in software and a mirrored value tracking last known hardware state. Confusing frontdoor bus cycles with zero-time backdoor peeks—or ignoring simulator library compilation flags—produces subtle mismatches and runtime crashes.',
        ],
        'sv_limit_prose': [
            'Raw test variables track only a single copy of what software tried to write. They offer no clean separation between staged software edits, confirmed bus state, and simulator-specific HDL inspection paths.',
        ],
        'diff': {
            'title': 'Single Variable vs. Desired, Mirrored & Access Modes',
            'sv_file': 'single_shadow.sv',
            'uvm_file': 'mirror_desired.sv',
            'sv_code': '''// One shadow integer blurs staged vs. actual
shadow_wm = 3; // DUT still holds 8!
// No built-in check comparing DUT vs. shadow
// No frontdoor vs. backdoor switch''',
            'uvm_code': '''// Stage desired=3 while mirrored stays 8
regmodel.watermark.set(32'd3);
regmodel.watermark.update(st); // drives bus
// Frontdoor read + compare against mirror:
regmodel.version.mirror(st, UVM_CHECK);''',
            'notes': [
                {'label': '1. Set stages desired without touching hardware', 'sv': [2], 'uvm': [2, 3]},
                {'label': '2. Mirror reads hardware and checks expected value', 'sv': [3, 4], 'uvm': [5]},
            ],
        },
        'rules': [
            ('lib', 'Set modifies only the desired value in memory; update pushes desired to hardware only when desired differs from mirrored; mirror reads hardware and optionally asserts equality against the mirror.'),
            ('lib', 'Frontdoor access consumes real bus cycles through the adapter and sequencer, exercising address decode and read/write timing; backdoor peek and poke access HDL flip-flops directly in zero time.'),
            ('ind', 'Never rely on fragile hardcoded HDL paths in isolation—treat frontdoor verification as mandatory for protocol proof and verify whether your target simulator library enables DPI-based HDL access.'),
            ('ind', 'On Vivado Simulator v2025.2, precompiled UVM disables DPI-based HDL routines, so calling native backdoor peek or poke triggers a fatal library error; document that boundary cleanly instead of stubbing fake backdoor passes.'),
        ],
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Key register access verbs and exact state effects.',
                'files': [
                    ('ral_verbs.sv', '''// Verb      | Bus Cycle? | Updates Desired | Updates Mirror | Checks DUT
// set(v)    | NO         | YES (v)         | NO             | NO
// get()     | NO         | returns desired | NO             | NO
// update()  | IF dirty   | keeps v         | via predictor  | NO
// write(v)  | YES (FD)   | YES (v)         | via predictor  | NO
// read(v)   | YES (FD)   | YES (dut)       | via predictor  | NO
// mirror(C) | YES (FD)   | YES (dut)       | YES (dut)      | YES if UVM_CHECK
// peek/poke | NO (BD)    | bypasses bus    | direct HDL     | requires DPI''', {2, 4, 7, 8}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Exact Stage 06 desired-versus-mirrored proof, frontdoor read, and separate backdoor diagnostic probe reproducing live XSIM behavior honestly.',
                'files': [
                    ('stage06_pkg.sv', STAGE06_PKG, {974, 1021, 1044, 1059, 1060}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Verbatim Vivado Simulator v2025.2 output captured from running the diagnostic backdoor probe test. On DPI-enabled simulators, native HDL paths run directly; on DPI-disabled builds, custom user-defined backdoor subclasses referencing SystemVerilog hierarchical paths provide an alternative.',
                'files': [
                    ('xsim_backdoor_truth.sv', '''// Verbatim Vivado XSIM 2025.2 output from +UVM_TESTNAME=fifo_ral_bd_probe_test:
//   [RAL_BD_PROBE] Calling native watermark.peek()
//                  (HDL path: tb_top.dut.csr_watermark)
//   UVM_FATAL @ 55000: reporter [UVM_HDL_READ]
//     uvm_hdl DPI routines are compiled off.
//     Recompile without +define+UVM_HDL_NO_DPI''', {4, 5, 6}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'What happens when a test passes a misspelled HDL path string to the register block on a DPI-enabled simulator?',
                'code_file': 'bad_hdl_path.sv',
                'code': '''// Typo: dut_inst instead of dut
add_hdl_path("tb_top.dut_inst", "RTL");
// Later:
regmodel.watermark.peek(st, val);''',
                'focus': {2, 4},
                'symptom': 'Backdoor peek or poke fails immediately with an HDL lookup error stating the hierarchical signal could not be resolved.',
                'root': 'HDL path strings are resolved dynamically at runtime without compile-time checking, so RTL renames break backdoor strings silently until executed.',
                'fix': 'Keep HDL root paths parameterized or centralized inside one file and run backdoor smoke checks in continuous regressions on DPI-enabled simulators.',
            },
            {
                'prompt': 'Why does calling update right after writing a register directly over the frontdoor send zero bus transactions?',
                'code_file': 'clean_update.sv',
                'code': '''regmodel.watermark.write(st, 32'd3); // mirror AND desired both == 3
regmodel.watermark.update(st);       // desired == mirror -> NO-OP!''',
                'focus': {2},
                'symptom': 'The bus remains completely idle during update even though the test expected a second write cycle.',
                'root': 'Update compares desired against mirrored and transmits only when the two differ; frontdoor write already updated both via prediction.',
                'fix': 'Use set followed by update for dirty-only batch writes, or call write directly whenever you want an unconditional bus transaction.',
            },
        ],
    },

    '06.04': {
        'problem': [
            'Hand-writing custom tests to check reset values and walking ones and zeros across every single bit of every register on a chip does not scale. Built-in register sequences automate both checks straight out of the locked register model—while resource attributes let you skip only registers whose side effects intentionally disrupt bit bashing.',
        ],
        'sv_limit_prose': [
            'Manual per-register directed tests quickly miss reserved read-only bit enforcement or inverted reset constants when new registers are added to the hardware specification.',
        ],
        'diff': {
            'title': 'Hand-Rolled Reset Tests vs. Built-In RAL Sequences',
            'sv_file': 'manual_reg_test.sv',
            'uvm_file': 'builtin_ral_seq.sv',
            'sv_code': '''// Hand-coded per register (misses new regs!)
csr_rd(4'h0, r); check(r == 1);
csr_rd(4'h4, r); check(r == 2);
csr_rd(4'h8, r); check(r == 8);
csr_rd(4'hC, r); check(r == 32'h1_0000);''',
            'uvm_code': '''// Automatically walks ALL regs in regmodel
hw_rst_seq.model = regmodel;
hw_rst_seq.start(null);
// Skip ONLY CTRL (enable gate & W1P pulse):
uvm_resource_db#(bit)::set(
  {"REG::", regmodel.ctrl.get_full_name()},
  "NO_REG_BIT_BASH_TEST", 1'b1, this);''',
            'notes': [
                {'label': '1. Built-in sequences adapt automatically to new regs', 'sv': [2, 3, 4, 5], 'uvm': [2, 3]},
                {'label': '2. Targeted opt-out isolates side-effect registers', 'sv': [1], 'uvm': [5, 6, 7]},
            ],
        },
        'rules': [
            ('ind', 'Run the built-in hardware reset sequence immediately after reset release to verify every register matches its modeled reset value with zero manual address lists.'),
            ('ind', 'Run the built-in bit-bash sequence across normal read-write, read-only, and write-one-to-clear registers; apply the standard no-bit-bash attribute solely to registers with live side effects such as enables or write-one-pulses.'),
            ('ind', 'Pair automated register sequences with at least one end-to-end functional test proving programmed register fields actually change hardware behavior on data pins.'),
            ('conv', 'Keep control and status ports free of sideband testbench hacks: trigger sticky error flags through real protocol pulses so register and datapath verification share one clean environment.'),
        ],
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Running hardware reset and bit-bash sequences from the locked register model.',
                'files': [
                    ('ral_seqs_slice.sv', '''hw_rst_seq = uvm_reg_hw_reset_seq::type_id::create("hw_rst_seq");
hw_rst_seq.model = env.regmodel;
hw_rst_seq.start(null);

// Opt out ONLY CTRL (en gates push_ready; sw_clr is W1P)
uvm_resource_db#(bit)::set({"REG::", env.regmodel.ctrl.get_full_name()},
                           "NO_REG_BIT_BASH_TEST", 1'b1, this);
bash_seq = uvm_reg_bit_bash_seq::type_id::create("bash_seq");
bash_seq.model = env.regmodel;
bash_seq.start(null);''', {1, 2, 3, 6, 7, 8, 9, 10}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean (Full Stage 06 Live Bundle)',
                'note': 'Complete Stage 06 bundle activating every CSR port of the frozen synchronous FIFO RTL: three agents (data, reset, CSR), locked register block, adapter, explicit predictor, built-in sequences, and functional CSR-to-hardware proofs.',
                'files': [
                    ('fifo_if.sv', FIFO_IF, {52, 58, 87}),
                    ('stage06_pkg.sv', STAGE06_PKG, {828, 858, 871, 875, 879, 894, 985, 1002, 1016, 1028}),
                    ('tb_top.sv', TB_TOP, {32, 33}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Exact Vivado Simulator v2025.2 results compiled once into one snapshot and run across all three Stage 06 test names.',
                'files': [
                    ('xsim_stage06_results.sv', '''// Observed Vivado XSIM 2025.2 results (single stage06_sim snapshot):
//   fifo_ral_seq_test      : hw_reset PASS (4 regs), bit_bash PASS (STATUS/WM/VER)
//                            SVA 1018 evals 0 fail | 0 warn/err/fatal
//   fifo_ral_test          : MIR/WM/W1C/CTRL/FD PASS, 9 CSR obs -> predictor
//                            SB_OK 32/32 (8 simul), COV 100.00%, SVA 214 0 fail
//   fifo_ral_bd_probe_test : Expected UVM_FATAL [UVM_HDL_READ] (UVM_HDL_NO_DPI)''', {2, 3, 4, 5, 6}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'Why does running bit bash on a control register containing enable and clear-pulse bits corrupt unrelated FIFO checks?',
                'code_file': 'bash_ctrl_trap.sv',
                'code': '''// Forgot NO_REG_BIT_BASH_TEST on CTRL!
bash_seq = uvm_reg_bit_bash_seq::type_id::create("bash_seq");
bash_seq.model = env.regmodel;
bash_seq.start(null);''',
                'focus': {1},
                'symptom': 'Toggling bit zero drops ready enable repeatedly while toggling bit one pulses software clear and resets internal pointers mid-sequence.',
                'root': 'Bit bash writes alternating ones and zeros indiscriminately across every writable field without knowing hardware side effects.',
                'fix': 'Exclude side-effect control registers using the standard opt-out resource attribute and verify them explicitly in functional tests.',
            },
            {
                'prompt': 'Why do the built-in register sequences fail silently to run if you assign the resource opt-out key without the register prefix?',
                'code_file': 'bad_optout_key.sv',
                'code': '''// Wrong scope string: missing "REG::" prefix!
uvm_resource_db#(bit)::set(env.regmodel.ctrl.get_full_name(),
                           "NO_REG_BIT_BASH_TEST", 1'b1, this);''',
                'focus': {2},
                'symptom': 'The control register is still bashed anyway, ignoring the opt-out setting.',
                'root': 'Built-in register sequences query the resource database specifically under the register prefix concatenated with the full register name.',
                'fix': 'Always prepend the register prefix tag when setting opt-out attributes for built-in register sequences.',
            },
        ],
    },
}
