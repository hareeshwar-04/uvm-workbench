"""Stage 01 lessons — Minimal Live Loop (Sync FIFO instantiated, CSR idle).

Strict writing rules:
- Direct engineering English only; zero analogies.
- Zero inline SystemVerilog/UVM syntax inside narrative prose fields.
- Every Split diff line <= 56 chars for clean 1440px dual-rail rendering.
- Test-owned objections only; CSR inputs tied idle; zero magic lines.
"""

from pathlib import Path

BASE = Path('/home/hareeshwar/.gemini/antigravity/scratch/verificationguide-dark/workbench')
SYNC_FIFO = (BASE / 'rtl/sync_fifo.sv').read_text(encoding='utf-8')
FIFO_IF = (BASE / 'stages_rtl/stage_01/fifo_if.sv').read_text(encoding='utf-8')
STAGE01_PKG = (BASE / 'stages_rtl/stage_01/stage01_pkg.sv').read_text(encoding='utf-8')
TB_TOP = (BASE / 'stages_rtl/stage_01/tb_top.sv').read_text(encoding='utf-8')

STAGE_01_LESSONS = {
    '01.01': {
        'problem': [
            'If every parent class directly invokes the standard constructor on concrete child types, swapping in a subclass later requires editing the parent source file. In a multi-person testbench, that couples every test to every environment file.',
            'Stage 01 introduces only the minimum two lines required to register a class with the UVM factory and construct it through the factory handle. Overrides wait until Stage 04 once full agent packaging exists.',
        ],
        'sv_limit_prose': [
            'Direct construction permanently locks the allocated type at compile time. Factory creation adds one thin indirection without changing how the returned handle is used.',
        ],
        'diff': {
            'title': 'Direct Constructor vs. Minimal Factory Creation',
            'sv_file': 'direct_new.sv',
            'uvm_file': 'factory_create.sv',
            'sv_code': '''class fifo_test;
  fifo_env env;
  function void build();
    // Locked forever to fifo_env
    env = new("env");
  endfunction
endclass''',
            'uvm_code': '''class fifo_test extends uvm_test;
  `uvm_component_utils(fifo_test)
  fifo_env env;
  function void build_phase(uvm_phase phase);
    super.build_phase(phase);
    env = fifo_env::type_id::create("env", this);
  endfunction
endclass''',
            'notes': [
                {'label': '1. Utility macro registers type with factory', 'sv': [1], 'uvm': [2]},
                {'label': '2. Create call enables future overrides cleanly', 'sv': [5], 'uvm': [6]},
            ],
        },
        'rules': [
            ('lib', 'The component utility macro defines a static type proxy and registers the class name inside the global factory lookup table.'),
            ('ind', 'Construct every component and data object through the factory creation call instead of calling the direct constructor.'),
            ('lib', 'Calling the direct constructor remains correct only for non-factory helpers such as TLM ports, analysis FIFOs, events, and covergroups.'),
            ('conv', 'Pass the exact variable identifier as the string instance name so hierarchy paths match source code during debugging.'),
        ],
        'mod_note': 'Some legacy examples mix direct constructors for components with legacy sequence utility macros. Always use plain component and object utility macros plus typed factory creation calls.',
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Two component classes where the test creates the environment through the factory during the build phase.',
                'files': [
                    ('min_factory.sv', '''`include "uvm_macros.svh"
package min_fac_pkg;
  import uvm_pkg::*;

  class fifo_env extends uvm_env;
    `uvm_component_utils(fifo_env)
    function new(string name, uvm_component parent);
      super.new(name, parent);
    endfunction
  endclass

  class fifo_test extends uvm_test;
    `uvm_component_utils(fifo_test)
    fifo_env env;
    function new(string name, uvm_component parent);
      super.new(name, parent);
    endfunction
    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      env = fifo_env::type_id::create("env", this);
    endfunction
  endclass
endpackage

module tb_top;
  import uvm_pkg::*;
  import min_fac_pkg::*;
  initial run_test("fifo_test");
endmodule''', {6, 13, 20}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Full Stage 01 package header showing both environment and test registered cleanly with explicit super build-phase chaining.',
                'files': [
                    ('stage01_pkg.sv', STAGE01_PKG, {6, 24, 37}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'The utility macro declares a typedef pointing to a parameterized component registry class. Calling the creation method delegates to the global factory singleton, which checks active overrides before invoking the constructor.',
                'files': [
                    ('macro_expansion.sv', '''// Simplified expansion of `uvm_component_utils(fifo_env):
typedef uvm_component_registry#(fifo_env, "fifo_env") type_id;

static function type_id get_type();
  return type_id::get();
endfunction''', {2, 4, 5}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'What happens if you declare the environment handle and call creation without registering the utility macro on the environment class?',
                'code_file': 'no_utils_macro.sv',
                'code': '''class fifo_env extends uvm_env;
  // Missing `uvm_component_utils(fifo_env)
  function new(string name, uvm_component parent);
    super.new(name, parent);
  endfunction
endclass''',
                'focus': {2},
                'symptom': 'Compilation fails because the type proxy identifier cannot be resolved on the environment class.',
                'root': 'The factory utility macro generates that static proxy typedef; without it, no factory creation method exists.',
                'fix': 'Add the component utility macro inside the class body immediately after the class header.',
            },
            {
                'prompt': 'What breaks silently if you build a child component using the direct constructor instead of factory creation?',
                'code_file': 'direct_bypass.sv',
                'code': '''function void build_phase(uvm_phase phase);
  super.build_phase(phase);
  env = new("env", this);
endfunction''',
                'focus': {3},
                'symptom': 'The test compiles and runs today, but later type or instance overrides registered by tests silently have no effect.',
                'root': 'Calling the direct constructor bypasses the factory lookup table entirely, forcing allocation of the hardcoded class.',
                'fix': 'Construct the component through its static factory create method.',
            },
        ],
    },

    '01.02': {
        'problem': [
            'Class-based UVM components live in dynamic memory and cannot contain static module port lists or hardware instantiations. The testbench therefore needs one clean, explicit bridge from static RTL pins in the top module to the class-based test.',
            'Stage 01 uses the configuration database for this single purpose only: storing the virtual interface handle from the top module and retrieving it inside the test build phase.',
        ],
        'sv_limit_prose': [
            'Reaching straight into hierarchical module paths inside a class breaks compilation reuse across different top-level wrappers. A typed virtual interface retrieved from the configuration database decouples the class completely.',
        ],
        'diff': {
            'title': 'Hardcoded Hierarchical Path vs. Virtual Interface',
            'sv_file': 'hard_hier.sv',
            'uvm_file': 'vif_bridge.sv',
            'sv_code': '''class bad_drv;
  task pulse();
    // Breaks if tb_top is renamed
    tb_top.dut.push_valid = 1'b1;
  endtask
endclass''',
            'uvm_code': '''// In tb_top initial block:
uvm_config_db#(virtual fifo_if)::set(
  null, "uvm_test_top", "vif", vif);

// In fifo_live_test build_phase:
if (!uvm_config_db#(virtual fifo_if)::get(
  this, "", "vif", vif))
  `uvm_fatal("NO_VIF", "Missing vif")''',
            'notes': [
                {'label': '1. Hardcoded module path vs. scoped string key', 'sv': [4], 'uvm': [2, 3]},
                {'label': '2. Checked lookup fails fast with fatal error', 'sv': [3], 'uvm': [6, 7, 8]},
            ],
        },
        'rules': [
            ('lib', 'A virtual interface is a class-safe handle pointing to a concrete interface instance instantiated in a static module.'),
            ('lib', 'The set and get calls must use identical type parameters and identical field key strings or the lookup silently returns zero.'),
            ('ind', 'Always check the boolean return value of every configuration lookup and trigger a fatal error when a required virtual interface is absent.'),
            ('arch', 'Tie unused CSR inputs on the interface idle inside Stages 01 through 05 so waveforms stay focused on the push and pop handshake.'),
        ],
        'stepper': {
            'title': 'Virtual Interface Set → Get Resolution',
            'nodes': [
                ('top', 'tb_top', 14, 24, 92, 40),
                ('if', 'fifo_if (inst)', 14, 98, 92, 40),
                ('db', 'uvm_config_db', 154, 24, 114, 40),
                ('test', 'uvm_test_top', 310, 24, 96, 40),
                ('dut', 'sync_fifo', 154, 98, 114, 40),
            ],
            'wires': [
                ('w_top_db', 'M 106 44 L 154 44'),
                ('w_db_test', 'M 268 44 L 310 44'),
                ('w_if_dut', 'M 106 118 L 154 118'),
                ('w_test_if', 'M 358 64 L 358 148 L 60 148 L 60 138'),
            ],
            'steps': [
                {'label': 'Step 1 · Static Instantiation', 'desc': 'The top module elaborates both the concrete interface and the frozen synchronous FIFO DUT and connects their wires.', 'nodes': ['top', 'if', 'dut'], 'wires': ['w_if_dut'], 'log': 'elaborate: tb_top.vif <-> tb_top.dut'},
                {'label': 'Step 2 · Store Handle Before Launch', 'desc': 'Before starting the phase engine, the top module writes the virtual handle into the database keyed to the root test path.', 'nodes': ['top', 'db'], 'wires': ['w_top_db'], 'log': '@0 config_db::set(null, "uvm_test_top", "vif", vif)'},
                {'label': 'Step 3 · Retrieve Inside Build Phase', 'desc': 'The test requests the matching key with matching type during its build phase and verifies the boolean status.', 'nodes': ['db', 'test'], 'wires': ['w_db_test'], 'log': '@0 config_db::get(this, "", "vif", vif) -> 1'},
                {'label': 'Step 4 · Direct Pin Access Established', 'desc': 'Reads and nonblocking writes through the virtual handle now drive and observe the live DUT pins.', 'nodes': ['test', 'if', 'dut'], 'wires': ['w_test_if', 'w_if_dut'], 'log': '@15 vif.push_valid <= 1 -> drives dut.push_valid'},
            ],
        },
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'The frozen interface definition carrying push, pop, status, and Stage 06 CSR ports.',
                'files': [
                    ('fifo_if.sv', FIFO_IF, {1, 8, 20}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Complete top module instantiating the frozen synchronous FIFO, enabling VCD dumping, publishing the virtual handle, and launching the test.',
                'files': [
                    ('tb_top.sv', TB_TOP, {9, 11, 30, 31, 32, 33}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'The configuration database is a typed wrapper over the global resource pool. Storing a handle with a null context matches against full hierarchical names from the root, which is why the string passed from the top module must match the root test instance name.',
                'files': [
                    ('frozen_sync_fifo.sv', SYNC_FIFO, {58, 86, 108, 109, 110}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'What happens if the top module calls the configuration set call after calling the test launcher?',
                'code_file': 'set_after_run.sv',
                'code': '''initial begin
  run_test("fifo_live_test");
  uvm_config_db#(virtual fifo_if)::set(null, "uvm_test_top", "vif", vif);
end''',
                'focus': {2, 3},
                'symptom': 'The build phase fatal check fires immediately reporting a missing virtual interface handle.',
                'root': 'The test launcher blocks until the entire simulation finishes; the set line executes too late (or never).',
                'fix': 'Always publish the virtual interface into the configuration database before invoking the test launcher.',
            },
            {
                'prompt': 'What happens if you omit the boolean return check when retrieving the virtual interface?',
                'code_file': 'unchecked_get.sv',
                'code': '''function void build_phase(uvm_phase phase);
  super.build_phase(phase);
  uvm_config_db#(virtual fifo_if)::get(this, "", "viff", vif);
endfunction''',
                'focus': {3},
                'symptom': 'Build completes quietly, then simulation crashes later with a null object access error on the first pin write.',
                'root': 'A typo in the key string causes the lookup to return zero and leave the virtual interface handle null.',
                'fix': 'Wrap every required lookup inside an error-checking conditional that halts immediately with a fatal message.',
            },
        ],
    },

    '01.03': {
        'problem': [
            'Without fixed execution stages, one component might try to connect to a sibling handle that has not yet been allocated, or a test might start toggling pins while another component is still allocating its scoreboard.',
            'UVM solves initialization races by dividing every simulation into a strict ordered sequence of phases so allocation, connection, stimulus, and reporting never overlap out of order.',
        ],
        'sv_limit_prose': [
            'In plain SystemVerilog, multiple initial blocks execute in arbitrary simulator order at time zero. UVM phases replace that nondeterminism with a single guaranteed call order.',
        ],
        'diff': {
            'title': 'Racing Initial Blocks vs. Ordered UVM Phases',
            'sv_file': 'race_init.sv',
            'uvm_file': 'ordered_phases.sv',
            'sv_code': '''initial begin
  // Order vs. block below is undefined
  drv_ready = 1;
end
initial begin
  if (drv_ready) drive_pin(); // may skip!
end''',
            'uvm_code': '''function void build_phase(uvm_phase phase);
  super.build_phase(phase);
  // 1. Allocate children (top-down)
endfunction
function void connect_phase(uvm_phase phase);
  super.connect_phase(phase);
  // 2. Wire handles (bottom-up)
endfunction''',
            'notes': [
                {'label': '1. Arbitrary simulator scheduling vs. fixed build step', 'sv': [1, 5], 'uvm': [1, 5]},
                {'label': '2. No race: all builds finish before any connect starts', 'sv': [6], 'uvm': [6, 7]},
            ],
        },
        'rules': [
            ('lib', 'The build phase traverses top-down from root test to leaf components so parents can configure children before children construct themselves.'),
            ('lib', 'The connect phase traverses bottom-up from leaves to test so child handles and ports exist before parents wire them together.'),
            ('lib', 'The run phase is a time-consuming task running concurrently across every component via parallel forks.'),
            ('lib', 'Extract, check, and report phases are zero-time functions executing after the run phase ends to summarize results cleanly.'),
        ],
        'stepper': {
            'title': 'Ordered Phase Execution Flow',
            'nodes': [
                ('bld', 'build (↓)', 14, 24, 88, 38),
                ('con', 'connect (↑)', 118, 24, 94, 38),
                ('run', 'run (task)', 228, 24, 88, 38),
                ('rep', 'report (↑)', 332, 24, 76, 38),
                ('test', 'fifo_live_test', 56, 98, 128, 38),
                ('env', 'fifo_env', 238, 98, 128, 38),
            ],
            'wires': [
                ('w1', 'M 102 43 L 118 43'),
                ('w2', 'M 212 43 L 228 43'),
                ('w3', 'M 316 43 L 332 43'),
                ('w_te', 'M 184 117 L 238 117'),
            ],
            'steps': [
                {'label': '1 · build_phase (top-down)', 'desc': 'The test creates the environment and fetches its virtual interface before the environment executes its own build.', 'nodes': ['bld', 'test'], 'wires': [], 'log': '@0 [TEST] build_phase complete; vif retrieved'},
                {'label': '2 · build_phase (child)', 'desc': 'Now the environment executes its build phase. Zero simulation time has elapsed.', 'nodes': ['bld', 'env'], 'wires': ['w_te'], 'log': '@0 [ENV] build_phase (top-down)'},
                {'label': '3 · connect_phase (bottom-up)', 'desc': 'Children run connect before parents so every leaf port is ready when the parent wires them.', 'nodes': ['con', 'env', 'test'], 'wires': ['w1', 'w_te'], 'log': '@0 [ENV] connect_phase (bottom-up)'},
                {'label': '4 · run_phase (concurrent task)', 'desc': 'All components launch their run tasks in parallel; simulation clock advances while objections remain raised.', 'nodes': ['run', 'test', 'env'], 'wires': ['w2'], 'log': '@15..165ns driving reset, push, simul, pop'},
                {'label': '5 · report_phase', 'desc': 'Once all objections drop, zero-time cleanup phases run and print the final check total.', 'nodes': ['rep', 'test'], 'wires': ['w3'], 'log': '@165ns [REPORT] Final checks_passed=7'},
            ],
        },
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Observing build, connect, run, and report order directly in the simulator log.',
                'files': [
                    ('phase_order.sv', '''`include "uvm_macros.svh"
package po_pkg;
  import uvm_pkg::*;
  class p_env extends uvm_env;
    `uvm_component_utils(p_env)
    function new(string name, uvm_component parent);
      super.new(name, parent);
    endfunction
    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      `uvm_info("ENV", "1. build (top-down)", UVM_LOW)
    endfunction
    function void connect_phase(uvm_phase phase);
      super.connect_phase(phase);
      `uvm_info("ENV", "2. connect (bottom-up)", UVM_LOW)
    endfunction
  endclass
endpackage''', {9, 11, 13, 15}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Full Stage 01 phase flow showing top-down build, bottom-up connect, timed run, and final report.',
                'files': [
                    ('stage01_pkg.sv', STAGE01_PKG, {12, 17, 35, 111, 141}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Only the run phase (and its parallel sub-phases) can consume simulation time. All build, connect, elaboration, extract, check, and report phases are zero-time functions executed deterministically by the phase singleton.',
                'files': [
                    ('phase_types.sv', '''// Function phases (zero simulation time, cannot use # or @):
//   build, connect, end_of_elaboration, start_of_simulation,
//   extract, check, report, final
// Task phases (advance simulation time concurrently):
//   run (and parallel reset / configure / main / shutdown)''', {1, 4}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'Why does putting a clock delay inside build phase cause a compile error?',
                'code_file': 'delay_in_build.sv',
                'code': '''function void build_phase(uvm_phase phase);
  super.build_phase(phase);
  #10;
endfunction''',
                'focus': {3},
                'symptom': 'Compilation rejects the delay control statement inside the function body.',
                'root': 'SystemVerilog forbids time-consuming statements inside functions, and build phase is intentionally declared as a zero-time function.',
                'fix': 'Move every reset, delay, and clock-edge wait into the run phase task.',
            },
            {
                'prompt': 'What breaks if you omit calling the base build phase inside a child class?',
                'code_file': 'no_super_build.sv',
                'code': '''function void build_phase(uvm_phase phase);
  // Missing super.build_phase(phase);
  env = fifo_env::type_id::create("env", this);
endfunction''',
                'focus': {2},
                'symptom': 'Inherited setup inside parent classes stops running, breaking base-class behavior and legacy automatic configuration.',
                'root': 'Overriding a virtual method completely replaces the base implementation unless explicitly chained.',
                'fix': 'Call the base build phase method as the very first line of every overridden build phase.',
            },
        ],
    },

    '01.04': {
        'problem': [
            'A UVM simulation does not stay open just because a clock generator runs forever in the top module. Without an explicit objection raised by at least one component, the run phase shuts down at time zero before the very first reset edge.',
            'Conversely, raising an objection and forgetting to drop it causes the test to hang forever until the simulator timeout kills it.',
        ],
        'sv_limit_prose': [
            'Hardcoded finish delays either cut off slow bursts too early or sit idle long after stimulus finishes. Test-owned objections keep simulation open for the exact duration of the test tasks.',
        ],
        'diff': {
            'title': 'Hardcoded Finish Delay vs. Test-Owned Objection',
            'sv_file': 'fixed_finish.sv',
            'uvm_file': 'test_objection.sv',
            'sv_code': '''initial begin
  apply_reset();
  push_four_bytes();
  // Guess when pop finishes!
  #500 $finish;
end''',
            'uvm_code': '''task run_phase(uvm_phase phase);
  phase.raise_objection(this);
  apply_reset();
  push_byte(8'hA1);
  pop_expect(8'hA1);
  // Ends immediately on completion
  phase.drop_objection(this);
endtask''',
            'notes': [
                {'label': '1. Fixed guess delay vs. exact completion lifetime', 'sv': [5], 'uvm': [2, 7]},
                {'label': '2. Clean deterministic drain with zero idle waste', 'sv': [4], 'uvm': [4, 5]},
            ],
        },
        'rules': [
            ('lib', 'Task-based phases terminate automatically at the instant total raised objections across the entire hierarchy drop to zero.'),
            ('ind', 'Standardize on test-owned objections: raise once before starting test stimulus and drop once after completion and drain.'),
            ('arch', 'Avoid raising and dropping objections inside every sequence or per-transaction loop to prevent contention and leaked counts on early exits.'),
            ('lib', 'Every raised objection must pair with a matching drop using the same source handle so reference counts return cleanly to zero.'),
        ],
        'mod_note': 'Legacy Verification Guide examples raise objections directly via a sequence property that was deprecated in UVM 1.2. Keep objection ownership in the test class; if a standalone sequence ever needs phase access, use the phase getter with a null guard.',
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'One minimal raise, timed wait, and drop verifying the objection lifecycle cleanly.',
                'files': [
                    ('min_obj.sv', '''`include "uvm_macros.svh"
package obj_pkg;
  import uvm_pkg::*;
  class obj_test extends uvm_test;
    `uvm_component_utils(obj_test)
    function new(string name, uvm_component parent);
      super.new(name, parent);
    endfunction
    task run_phase(uvm_phase phase);
      phase.raise_objection(this);
      #25;
      `uvm_info("OBJ", "Ran cleanly to 25ns", UVM_LOW)
      phase.drop_objection(this);
    endtask
  endclass
endpackage

module tb_top;
  import uvm_pkg::*;
  import obj_pkg::*;
  initial run_test("obj_test");
endmodule''', {10, 11, 13}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean (Full Stage 01 Live Bundle)',
                'note': 'Complete Stage 01 simulation driving synchronous reset, four sequential pushes, one simultaneous push and pop, four ordered drain pops, explicit byte checks, and VCD waveform generation against the frozen synchronous FIFO DUT.',
                'files': [
                    ('sync_fifo.sv', SYNC_FIFO, set()),
                    ('fifo_if.sv', FIFO_IF, {20}),
                    ('stage01_pkg.sv', STAGE01_PKG, {113, 117, 123, 126, 127, 128, 129, 137}),
                    ('tb_top.sv', TB_TOP, {31, 32, 33, 34}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Each phase maintains a hierarchical objection counter tree. Raising increments both the component count and its ancestors up to root; dropping decrements them. When root reaches zero, the phase optionally waits for a configured drain time before killing all remaining run-phase forks.',
                'files': [
                    ('obj_tree.sv', '''// Objection count rule:
//   raise_objection(this) -> count[this]++, ancestors++
//   drop_objection(this)  -> count[this]--, ancestors--
//   When count[uvm_root] == 0 (after drain time):
//     phase kills active run_phase forks & enters extract_phase''', {2, 3, 4}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'What happens when the test raises zero objections and prints right after a delay inside the run phase?',
                'code_file': 'zero_time_exit.sv',
                'code': '''task run_phase(uvm_phase phase);
  apply_reset();
  `uvm_info("DONE", "Never printed", UVM_LOW)
endtask''',
                'focus': {1, 2},
                'symptom': 'Simulation ends immediately at time zero with zero waveform activity and no completion log line.',
                'root': 'Total objection count is zero at phase entry, so the scheduler exits the run phase without advancing simulation time.',
                'fix': 'Raise a test-owned objection before the reset task and drop it only after the final check completes.',
            },
            {
                'prompt': 'What happens if an early return skips the drop call after raising an objection?',
                'code_file': 'leaked_objection.sv',
                'code': '''task run_phase(uvm_phase phase);
  phase.raise_objection(this);
  if (bad_cfg) return;
  phase.drop_objection(this);
endtask''',
                'focus': {3},
                'symptom': 'The test hangs indefinitely with zero progress until the simulator watchdog or user cancels it.',
                'root': 'Returning early leaves the objection counter at one permanently, preventing the phase from ever reaching zero.',
                'fix': 'Avoid mid-method returns between raise and drop; flag fatal configuration errors directly or ensure every exit path drops the objection.',
            },
        ],
    },
}
