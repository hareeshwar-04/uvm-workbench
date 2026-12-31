"""Stage 00 lessons — The SV Breaking Point & Day-1 Visibility.

Strict writing rules:
- Direct engineering English only; zero analogies.
- Zero inline SystemVerilog/UVM syntax inside narrative prose fields.
- Every Split diff line <= 56 chars for clean 1440px dual-rail rendering.
- No legacy OVM/UVM 1.0 macros.
"""

STAGE_00_LESSONS = {
    '00.01': {
        'problem': [
            'A small SystemVerilog testbench starts fast with one top module, direct pin toggles, and ad-hoc print statements. As soon as a block gains a second interface, error-injection tests, or a nightly regression of fifty seeds, every new test requires copying the entire testbench file and editing hardcoded paths.',
            'Three concrete failures appear first: changing one interface signal breaks every copied test, silent pass-through prints hide real mismatches inside megabytes of text, and simulation shutdown relies on brittle hardcoded delays that either clip the last transaction or waste hours idling.',
        ],
        'sv_limit_prose': [
            'In plain module-based SystemVerilog, stimulus, checking, and DUT instantiation live inside one rigid hierarchy. Compare the tightly coupled testbench against the decoupled UVM test shell below.',
        ],
        'diff': {
            'title': 'Hardcoded Module Stimulus vs. Decoupled Test Shell',
            'sv_file': 'tb_plain.sv',
            'uvm_file': 'vis_test.sv',
            'sv_code': '''module tb_plain;
  logic clk = 0;
  logic rst_n = 0;
  sync_fifo dut (.clk(clk), .rst_n(rst_n));

  initial begin
    #20 rst_n = 1;
    $display("TEST STARTED");
    #50 $display("DONE");
    $finish;
  end
endmodule''',
            'uvm_code': '''class vis_test extends uvm_test;
  `uvm_component_utils(vis_test)

  function new(string name, uvm_component parent);
    super.new(name, parent);
  endfunction

  task run_phase(uvm_phase phase);
    phase.raise_objection(this);
    `uvm_info("STAGE00", "Test started", UVM_LOW)
    phase.drop_objection(this);
  endtask
endclass''',
            'notes': [
                {'label': '1. Hardcoded termination vs. phase lifetime control', 'sv': [9, 10], 'uvm': [9, 11]},
                {'label': '2. Unfiltered stdout print vs. structured reporting', 'sv': [8], 'uvm': [10]},
            ],
        },
        'rules': [
            ('arch', 'Separate test intent from hardware wiring so dozens of directed and random tests share one compiled design snapshot.'),
            ('ind', 'Establish structured severity counts and deterministic exit control on day one before toggling any hardware signal.'),
            ('lib', 'Every UVM run executes inside a standardized phase schedule coordinated from one root object that owns the test hierarchy.'),
            ('conv', 'Keep each test inside a dedicated class file rather than adding conditional switches inside the top simulation module.'),
        ],
        'mod_note': 'Legacy tutorials often put test logic straight inside an initial block alongside clock generation and the DUT instance. Modern UVM keeps only clock, reset-independent wiring, the DUT, and the single test launcher inside the top module.',
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'The smallest compilable program proving the UVM library compiles, registers a test class, and prints a structured message before exiting.',
                'files': [
                    ('hello_uvm.sv', '''`include "uvm_macros.svh"
module tb_top;
  import uvm_pkg::*;
  initial begin
    `uvm_info("S00", "UVM library live", UVM_LOW)
    $finish;
  end
endmodule''', {5}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'A package isolates user classes from the global scope, keeping compilation order explicit and reusable across every later stage.',
                'files': [
                    ('stage00_min_pkg.sv', '''`include "uvm_macros.svh"
package stage00_min_pkg;
  import uvm_pkg::*;

  class vis_test extends uvm_test;
    `uvm_component_utils(vis_test)
    function new(string name, uvm_component parent);
      super.new(name, parent);
    endfunction
    task run_phase(uvm_phase phase);
      phase.raise_objection(this);
      `uvm_info("S00", "Package test running", UVM_LOW)
      phase.drop_objection(this);
    endtask
  endclass
endpackage

module tb_top;
  import uvm_pkg::*;
  import stage00_min_pkg::*;
  initial run_test("vis_test");
endmodule''', {2, 5, 21}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'The header include brings preprocessor macros into the current compilation unit, while the package import exposes base classes and enums. Putting the macro include inside the package keeps every class self-contained, and calling the launcher triggers lookup by string name, constructs the root hierarchy, and starts the phase scheduler.',
                'files': [
                    ('compile_order.sv', '''// Order required by the SystemVerilog LRM:
// 1. `include "uvm_macros.svh"  -> defines `uvm_* macros
// 2. import uvm_pkg::*;          -> imports base types
// 3. run_test("vis_test")        -> creates root & phases''', {2, 3, 4}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'What happens if you import the UVM package but forget to include the UVM macro header file?',
                'code_file': 'missing_macro_hdr.sv',
                'code': '''package bad_pkg;
  import uvm_pkg::*;
  class t extends uvm_test;
    `uvm_component_utils(t)
  endclass
endpackage''',
                'focus': {4},
                'symptom': 'Compilation aborts immediately with an undefined macro error on the component utility registration line.',
                'root': 'SystemVerilog packages export types, classes, and functions, never preprocessor macros. Macro definitions must be included explicitly in each compilation unit.',
                'fix': 'Place the UVM macro header include directive at the top of the file before the package declaration.',
            },
            {
                'prompt': 'What happens if you call the test launcher with a quoted name that does not match any registered class?',
                'code_file': 'bad_test_name.sv',
                'code': '''module tb_top;
  import uvm_pkg::*;
  initial run_test("typo_test");
endmodule''',
                'focus': {3},
                'symptom': 'Simulation stops at time zero with a fatal error stating that the requested test name could not be created from the factory.',
                'root': 'The launcher looks up the exact string inside the global factory table. Unregistered names or casing mismatches fail runtime instantiation.',
                'fix': 'Match the string passed to the launcher with the exact registered class name, or pass the test name via the simulator command line.',
            },
        ],
    },

    '00.02': {
        'problem': [
            'In plain SystemVerilog, packets, drivers, monitors, and configuration structs are all plain classes with identical lifetimes. Nothing stops a testbench from instantiating a long-lived driver inside a temporary loop or forgetting to clean up ownership when a simulation scales across multiple subsystems.',
            'UVM solves lifetime confusion by enforcing a strict two-branch inheritance split at the root of the entire class library: short-lived data objects versus quasi-static hierarchy components.',
        ],
        'sv_limit_prose': [
            'Plain SystemVerilog does not enforce parent-child ownership or separate structural build phases from transient stimulus objects. Notice how the UVM split makes constructor signatures declare lifetime intent immediately.',
        ],
        'diff': {
            'title': 'Untyped Plain Classes vs. Object / Component Split',
            'sv_file': 'plain_classes.sv',
            'uvm_file': 'uvm_split.sv',
            'sv_code': '''class pkt;
  logic [7:0] data;
  function new(); endfunction
endclass

class drv;
  pkt q[$];
  function new(); endfunction
endclass''',
            'uvm_code': '''class fifo_txn extends uvm_object;
  `uvm_object_utils(fifo_txn)
  function new(string name = "fifo_txn");
    super.new(name);
  endfunction
endclass

class fifo_env extends uvm_component;
  `uvm_component_utils(fifo_env)
  function new(string name, uvm_component parent);
    super.new(name, parent);
  endfunction
endclass''',
            'notes': [
                {'label': '1. One-argument object constructor (transient)', 'sv': [3], 'uvm': [3, 4]},
                {'label': '2. Two-argument component constructor (hierarchy)', 'sv': [8], 'uvm': [10, 11]},
            ],
        },
        'rules': [
            ('lib', 'Data items, sequences, and configuration structs derive from the base object class and take only a single name argument in their constructor.'),
            ('lib', 'Drivers, monitors, agents, scoreboards, environments, and tests derive from the base component class and require both a name and a parent handle.'),
            ('lib', 'Components are constructed strictly during the build phase and remain alive for the entire simulation; objects are created and reclaimed dynamically during runtime.'),
            ('arch', 'Never place pin-driving loops inside data objects, and never allocate per-transaction components inside the run phase.'),
        ],
        'stepper': {
            'title': 'UVM Base Class Inheritance Tree',
            'nodes': [
                ('void', 'uvm_void', 14, 22, 82, 34),
                ('obj', 'uvm_object', 120, 22, 92, 34),
                ('txn', 'seq_item/seq', 240, 12, 108, 30),
                ('cfg', 'config/reg', 240, 50, 108, 30),
                ('comp', 'uvm_component', 120, 96, 108, 34),
                ('test', 'test / env / agt', 256, 88, 120, 30),
                ('leaf', 'drv / mon / sb', 256, 126, 120, 30),
            ],
            'wires': [
                ('w1', 'M 96 39 L 120 39'),
                ('w2', 'M 212 34 L 240 27'),
                ('w3', 'M 212 44 L 240 65'),
                ('w4', 'M 166 56 L 166 96'),
                ('w5', 'M 228 110 L 256 103'),
                ('w6', 'M 228 118 L 256 141'),
            ],
            'steps': [
                {'label': 'Root · Abstract Base', 'desc': 'Every UVM class descends from one empty root base class that enables polymorphic handles across the library.', 'nodes': ['void'], 'wires': [], 'log': 'root: uvm_void (no fields, no methods)'},
                {'label': 'Branch 1 · Data & Config Base', 'desc': 'The base object class adds name, copy, compare, print, and factory support for transient records.', 'nodes': ['obj'], 'wires': ['w1'], 'log': 'uvm_object: constructor(string name)'},
                {'label': 'Transient Children', 'desc': 'Transactions, sequences, config containers, and register models all inherit from the object branch.', 'nodes': ['obj', 'txn', 'cfg'], 'wires': ['w2', 'w3'], 'log': 'created & garbage-collected during run_phase'},
                {'label': 'Branch 2 · Structural Hierarchy', 'desc': 'The base component class extends the report object branch and adds parent pointers, child maps, and phases.', 'nodes': ['comp'], 'wires': ['w4'], 'log': 'uvm_component: constructor(string name, parent)'},
                {'label': 'Permanent Testbench Tree', 'desc': 'Tests, environments, agents, drivers, monitors, and scoreboards form a fixed tree built before time advances.', 'nodes': ['comp', 'test', 'leaf'], 'wires': ['w5', 'w6'], 'log': 'tree frozen before connect_phase completes'},
            ],
        },
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Two minimal classes demonstrating the exact constructor signature difference required by the base class library.',
                'files': [
                    ('two_branches.sv', '''`include "uvm_macros.svh"
package two_branches_pkg;
  import uvm_pkg::*;

  class mini_obj extends uvm_object;
    `uvm_object_utils(mini_obj)
    function new(string name = "mini_obj");
      super.new(name);
    endfunction
  endclass

  class mini_comp extends uvm_component;
    `uvm_component_utils(mini_comp)
    function new(string name = "mini_comp", uvm_component parent = null);
      super.new(name, parent);
    endfunction
  endclass
endpackage''', {5, 7, 12, 14}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Passing the parent pointer registers every child inside the hierarchy so full dotted path names print automatically in logs and configuration lookups.',
                'files': [
                    ('hierarchy_paths.sv', '''`include "uvm_macros.svh"
package hier_pkg;
  import uvm_pkg::*;

  class child_comp extends uvm_component;
    `uvm_component_utils(child_comp)
    function new(string name, uvm_component parent);
      super.new(name, parent);
    endfunction
    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      `uvm_info("PATH", {"My full name: ", get_full_name()}, UVM_LOW)
    endfunction
  endclass

  class parent_test extends uvm_test;
    child_comp child;
    `uvm_component_utils(parent_test)
    function new(string name, uvm_component parent);
      super.new(name, parent);
    endfunction
    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      child = child_comp::type_id::create("child", this);
    endfunction
  endclass
endpackage

module tb_top;
  import uvm_pkg::*;
  import hier_pkg::*;
  initial run_test("parent_test");
endmodule''', {12, 24}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Between the base object and base component sits an intermediate reporting class. That is why every component owns an independent verbosity table and report handler while plain data objects fall back to the global reporter.',
                'files': [
                    ('inheritance_chain.sv', '''// Actual UVM 1.2 inheritance chain for components:
//   uvm_void
//     -> uvm_object
//          -> uvm_report_object
//               -> uvm_component
//                    -> uvm_test / uvm_env / uvm_agent ...
//
// Passing null as parent attaches a component under uvm_root.''', {4, 5, 8}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'What happens if a component constructor forgets to pass its parent handle upward to the base constructor?',
                'code_file': 'dropped_parent.sv',
                'code': '''class child_comp extends uvm_component;
  `uvm_component_utils(child_comp)
  function new(string name, uvm_component parent);
    super.new(name, null);
  endfunction
endclass''',
                'focus': {4},
                'symptom': 'The child appears orphaned at the top level instead of beneath its intended parent, and relative configuration lookups fail to find it.',
                'root': 'Passing a null parent attaches the component directly to the global root instead of registering it inside the parent child map.',
                'fix': 'Always forward the exact parent parameter into the base constructor call.',
            },
            {
                'prompt': 'What compile error occurs if you construct a component inside a dynamic task during simulation time?',
                'code_file': 'late_component.sv',
                'code': '''task run_phase(uvm_phase phase);
  child_comp late_c;
  phase.raise_objection(this);
  late_c = child_comp::type_id::create("late_c", this);
  phase.drop_objection(this);
endtask''',
                'focus': {4},
                'symptom': 'Compilation succeeds, then runtime halts with a fatal error forbidding component creation after the build phase.',
                'root': 'The library locks the component hierarchy once the build phase finishes so connections and path lookups stay deterministic.',
                'fix': 'Create every structural component inside the build phase, and create only data objects during the run phase.',
            },
        ],
    },

    '00.03': {
        'problem': [
            'Raw print statements mix debug traces, warnings, and critical mismatches into one flat text stream. You cannot silence noisy cycle-by-cycle prints during a long nightly run, you cannot raise detail for one failing component without recompiling, and automated scripts cannot tell whether a test passed or failed.',
            'UVM reporting gives you structured severity levels, component-scoped verbosity filtering, message identifiers, and runtime command-line selection from day one.',
        ],
        'sv_limit_prose': [
            'Replacing raw prints with severity-tagged macros lets the exact same compiled snapshot run quiet in regression and verbose during interactive debugging.',
        ],
        'diff': {
            'title': 'Raw Display Calls vs. Filtered UVM Reporting',
            'sv_file': 'noisy_prints.sv',
            'uvm_file': 'uvm_reporting.sv',
            'sv_code': '''initial begin
  $display("DEBUG: cycle 1 data=%0h", d);
  $display("ERROR: bad state");
  // Cannot filter at runtime
  // Cannot count errors automatically
end''',
            'uvm_code': '''task run_phase(uvm_phase phase);
  phase.raise_objection(this);
  `uvm_info("S00", "Cycle detail", UVM_HIGH)
  `uvm_info("S00", "Milestone ok", UVM_LOW)
  `uvm_warning("S00", "Check threshold")
  phase.drop_objection(this);
endtask''',
            'notes': [
                {'label': '1. Verbosity levels suppress trace without recompile', 'sv': [2], 'uvm': [3, 4]},
                {'label': '2. Severity enum feeds automatic summary counts', 'sv': [3], 'uvm': [5]},
            ],
        },
        'rules': [
            ('ind', 'Reserve low verbosity for concise test milestones, medium for transaction summaries, and high or debug for cycle-level pin traces.'),
            ('lib', 'Severity macros automatically record the source file, line number, simulation timestamp, hierarchy path, and message identifier.'),
            ('lib', 'The built-in command-line processor reads plusargs at runtime without requiring recompilation of the simulation snapshot.'),
            ('conv', 'Use short uppercase identifier tags so regression scripts and log searches can group messages cleanly.'),
        ],
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Three severity macros and three verbosity levels demonstrating default filtering inside the simulator.',
                'files': [
                    ('reporting_min.sv', '''`include "uvm_macros.svh"
module tb_top;
  import uvm_pkg::*;
  initial begin
    `uvm_info("DEMO", "Always shown at LOW", UVM_LOW)
    `uvm_info("DEMO", "Shown at default MEDIUM", UVM_MEDIUM)
    `uvm_info("DEMO", "Hidden unless HIGH", UVM_HIGH)
    `uvm_warning("DEMO", "Counted as warning")
    $finish;
  end
endmodule''', {5, 6, 7}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Querying the singleton command-line processor inside the test lets one compiled snapshot switch tags and verbosity per run.',
                'files': [
                    ('stage00_cmdline.sv', '''`include "uvm_macros.svh"
package cmd_pkg;
  import uvm_pkg::*;

  class cmd_test extends uvm_test;
    `uvm_component_utils(cmd_test)
    function new(string name, uvm_component parent);
      super.new(name, parent);
    endfunction
    task run_phase(uvm_phase phase);
      uvm_cmdline_processor clp = uvm_cmdline_processor::get_inst();
      string tag = "default";
      phase.raise_objection(this);
      void'(clp.get_arg_value("+RUN_TAG=", tag));
      `uvm_info("STAGE00", $sformatf("Run tag: %s", tag), UVM_LOW)
      `uvm_info("STAGE00", "High verbosity trace", UVM_HIGH)
      phase.drop_objection(this);
    endtask
  endclass
endpackage

module tb_top;
  import uvm_pkg::*;
  import cmd_pkg::*;
  initial run_test("cmd_test");
endmodule''', {11, 14, 15}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Evaluating formatted strings before checking verbosity wastes CPU time in large regressions. Wrapping string formatting inside the info macro automatically skips formatting whenever the message is filtered out.',
                'files': [
                    ('fast_logging.sv', '''// Slow: $sformatf runs even when UVM_HIGH is suppressed:
//   `uvm_info("ID", $sformatf("x=%0h", x), UVM_HIGH)
// Fast: guard expensive formatting manually:
//   if (uvm_report_enabled(UVM_HIGH))
//     `uvm_info("ID", $sformatf("x=%0h", x), UVM_HIGH)''', {4, 5}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'Why does a high-verbosity diagnostic print fail to appear even though the code definitely executed?',
                'code_file': 'hidden_high.sv',
                'code': '''`uvm_info("TRACE", "Handshake pulse seen", UVM_HIGH)''',
                'focus': {1},
                'symptom': 'The line executes without error, yet nothing shows up in the simulator console log.',
                'root': 'The default simulator verbosity threshold is medium, which suppresses every message tagged high, full, or debug.',
                'fix': 'Pass the runtime verbosity plusarg selecting high or full on the simulator command line when debugging.',
            },
            {
                'prompt': 'Why can an unconditional format call inside a tight loop slow down a regression even when verbosity is low?',
                'code_file': 'expensive_fmt.sv',
                'code': '''repeat (100000) begin
  `uvm_info("LOOP", $sformatf("big=%0h", val), UVM_DEBUG)
end''',
                'focus': {2},
                'symptom': 'Logs remain tiny, yet simulation runtime spikes noticeably.',
                'root': 'Depending on compiler expansion, formatting arguments may be evaluated on every loop iteration unless guarded by an enabled-verbosity check.',
                'fix': 'Guard heavy formatting calls with the report-enabled check before building the string.',
            },
        ],
    },

    '00.04': {
        'problem': [
            'Negative tests intentionally trigger fault conditions such as illegal commands, parity faults, or timeouts. If those expected errors remain counted as failures, regression dashboards break and engineers lose trust in error counts. Conversely, disabling error reporting globally hides unrelated real bugs.',
            'Report catchers intercept specific messages cleanly, let you demote or annotate only the exact expected signature, and preserve strict failure counts for every unexpected error.',
        ],
        'sv_limit_prose': [
            'Plain SystemVerilog flags cannot intercept third-party or base-class error messages without editing the source file that raised them.',
        ],
        'diff': {
            'title': 'Editing Source Prints vs. Scoped Report Catcher',
            'sv_file': 'hack_flag.sv',
            'uvm_file': 'catcher_slice.sv',
            'sv_code': '''if (err_cond && !ignore_all_errors) begin
  $display("ERROR: negative condition");
  // Risk: silences unrelated bugs too
end''',
            'uvm_code': '''class expected_demoter extends uvm_report_catcher;
  `uvm_object_utils(expected_demoter)
  function new(string name = "expected_demoter");
    super.new(name);
  endfunction
  function action_e catch();
    if (get_id() == "NEG_TEST")
      set_severity(UVM_INFO);
    return THROW;
  endfunction
endclass''',
            'notes': [
                {'label': '1. Global disable flag hides real bugs', 'sv': [1], 'uvm': [7]},
                {'label': '2. Demotes exact id while keeping full log trail', 'sv': [2], 'uvm': [8, 9]},
            ],
        },
        'rules': [
            ('lib', 'Returning throw passes the modified message onward to normal printing and counting; returning caught suppresses printing completely.'),
            ('ind', 'Always prefer demoting an expected error to info with a clear annotation instead of silently dropping it, so reviewers can still audit the event.'),
            ('arch', 'Filter tightly on both severity and message identifier and attach catchers to the narrowest component handle possible.'),
            ('ind', 'A passing regression must finish with zero errors and zero fatals in the final report summary.'),
        ],
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'A complete Stage 00 runnable testbench combining reporting, verbosity, command-line tagging, and an expected-error demoter.',
                'files': [
                    ('stage00_tb.sv', '''`include "uvm_macros.svh"
package stage00_pkg;
  import uvm_pkg::*;

  class expected_demoter extends uvm_report_catcher;
    `uvm_object_utils(expected_demoter)

    function new(string name = "expected_demoter");
      super.new(name);
    endfunction

    virtual function action_e catch();
      if (get_severity() == UVM_ERROR && get_id() == "NEG_TEST") begin
        set_severity(UVM_INFO);
        set_message({"[DEMOTED] ", get_message()});
      end
      return THROW;
    endfunction
  endclass

  class vis_test extends uvm_test;
    `uvm_component_utils(vis_test)

    function new(string name = "vis_test", uvm_component parent = null);
      super.new(name, parent);
    endfunction

    task run_phase(uvm_phase phase);
      uvm_cmdline_processor clp = uvm_cmdline_processor::get_inst();
      expected_demoter catcher  = expected_demoter::type_id::create("catcher");
      string tag = "default";

      phase.raise_objection(this);
      void'(clp.get_arg_value("+RUN_TAG=", tag));

      `uvm_info("STAGE00", $sformatf("Run tag: %s", tag), UVM_LOW)
      `uvm_info("STAGE00", "Medium verbosity trace", UVM_MEDIUM)
      `uvm_info("STAGE00", "High verbosity trace", UVM_HIGH)

      uvm_report_cb::add(null, catcher);
      `uvm_error("NEG_TEST", "Simulated negative-test condition")
      `uvm_info("STAGE00", "Visibility checks complete", UVM_LOW)
      phase.drop_objection(this);
    endtask
  endclass
endpackage

module tb_top;
  import uvm_pkg::*;
  import stage00_pkg::*;
  initial run_test("vis_test");
endmodule''', {13, 14, 15, 40, 41}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Verify expected demotion counts explicitly at report time so a negative test cannot falsely pass if the expected fault never actually fired.',
                'files': [
                    ('count_demotions.sv', '''// Inside your catcher class, track int demoted_cnt;
// Increment demoted_cnt++ inside the matching branch.
// In report_phase(), check:
//   if (catcher.demoted_cnt != 1)
//     `uvm_error("NEG_MISS", "Expected error never fired")''', {1, 2, 4, 5}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Report catchers sit on the callback queue managed by the report callback registry. Catchers run synchronously on the calling thread before the message reaches the report server, which keeps error counts atomic and deterministic.',
                'files': [
                    ('catcher_flow.sv', '''// Runtime path of `uvm_error(...):
//   1. uvm_report_handler checks severity/action
//   2. Registered uvm_report_catcher::catch() callbacks execute
//   3. If THROW: uvm_report_server prints & increments counts
//   4. If CAUGHT: processing stops; nothing printed or counted''', {3, 4, 5}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'What happens if your negative-test catcher returns caught instead of throw and the fault silently stops firing?',
                'code_file': 'silent_catcher.sv',
                'code': '''function action_e catch();
  if (get_severity() == UVM_ERROR)
    return CAUGHT;
  return THROW;
endfunction''',
                'focus': {2, 3},
                'symptom': 'Every single error across the entire testbench vanishes from the log, turning broken designs into false green runs.',
                'root': 'Matching only on severity without an identifier check suppresses all errors indiscriminately, and returning caught hides evidence from log review.',
                'fix': 'Filter on both severity and exact message identifier, demote to info with a clear prefix, return throw, and assert the expected demotion count.',
            },
            {
                'prompt': 'What happens if you instantiate a catcher object but forget to register it with the report callback queue?',
                'code_file': 'unregistered_catcher.sv',
                'code': '''expected_demoter c = expected_demoter::type_id::create("c");
`uvm_error("NEG_TEST", "Simulated negative-test condition")''',
                'focus': {1},
                'symptom': 'The expected error prints unmodified and the simulation fails with one error in the final summary.',
                'root': 'Creating an object does not attach it to any callback list; the report pipeline never invokes the catcher method until explicitly registered.',
                'fix': 'Register the catcher handle with the report callback add call before triggering the negative-test stimulus.',
            },
        ],
    },
}
