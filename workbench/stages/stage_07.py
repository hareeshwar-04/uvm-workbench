"""Stage 07 lessons — Under the Hood & Production Discipline (Final Stage).

Strict writing rules:
- Direct engineering English only; zero analogies.
- Zero inline SystemVerilog/UVM syntax inside narrative prose fields.
- Every Split diff line <= 51 chars (zero horizontal clipping at 1440px).
- Zero legacy sequence/field macros; sync_fifo.sv strictly frozen.
"""

from pathlib import Path

BASE = Path('/home/hareeshwar/.gemini/antigravity/scratch/verificationguide-dark/workbench')
FIFO_IF = (BASE / 'stages_rtl/stage_07/fifo_if.sv').read_text(encoding='utf-8')
STAGE07_PKG = (BASE / 'stages_rtl/stage_07/stage07_pkg.sv').read_text(encoding='utf-8')
TB_TOP = (BASE / 'stages_rtl/stage_07/tb_top.sv').read_text(encoding='utf-8')

STAGE_07_LESSONS = {
    '07.01': {
        'problem': [
            'Most experienced engineers still treat the factory registry and configuration database as black boxes until an override refuses to match or a lookup silently fails inside a deep chip hierarchy. Knowing the exact proxy classes, override queues, and resource-pool matching algorithm removes all guesswork.',
        ],
        'sv_limit_prose': [
            'Static package imports bind types permanently at compile time, while global lookup tables lack scope-aware precedence queues or runtime topology inspection.',
        ],
        'diff': {
            'title': 'Blind Guesswork vs. Runtime Factory & Pool Dumps',
            'sv_file': 'guess_override.sv',
            'uvm_file': 'inspect_internals.sv',
            'sv_code': '''// Guessing why a cfg lookup missed:
// Print strings manually across 5 files
// No view of live hierarchy or overrides''',
            'uvm_code': '''// Inspect exact live UVM registries at t=0:
uvm_root::get().print_topology();
uvm_factory::get().print();
rq = rp.lookup_name("uvm_test_top.env",
                    "cfg", null, 0);''',
            'notes': [
                {'label': '1. Print exact instantiated tree and active overrides', 'sv': [2], 'uvm': [2, 3]},
                {'label': '2. Query live resource pool scopes directly', 'sv': [3], 'uvm': [4, 5]},
            ],
        },
        'rules': [
            ('lib', 'Each factory utility macro generates a lightweight singleton proxy wrapper subclass registering both the string type name and type handle into two lookup maps inside the global factory.'),
            ('lib', 'Override queues store instance overrides separately from type overrides; during creation, instance-path glob matches are evaluated first in insertion order, followed by type overrides.'),
            ('lib', 'The configuration database is a typed front end over the global resource pool; lookups match both name and scope glob, breaking ties by build-phase precedence (shallower caller wins) and write order.'),
            ('ind', 'Call topology printing, factory printing, and targeted pool lookups inside end of elaboration during debug so you verify exact runtime structure without drowning logs in raw object dumps.'),
        ],
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Exact runtime introspection calls executed in the Stage 07 baseline test.',
                'files': [
                    ('internals_calls.sv', '''function void end_of_elaboration_phase(uvm_phase phase);
  uvm_resource_pool rp = uvm_resource_pool::get();
  uvm_resource_types::rsrc_q_t rq;
  super.end_of_elaboration_phase(phase);
  uvm_root::get().print_topology();
  uvm_factory::get().print();
  rq = rp.lookup_name("uvm_test_top.env", "cfg", null, 0);
endfunction''', {2, 5, 6, 7}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Exact Stage 07 introspection block reporting 47 registered factory types and confirming the exact environment config resource match.',
                'files': [
                    ('stage07_pkg.sv', STAGE07_PKG, {514, 539, 543, 544, 546}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Verbatim Vivado Simulator v2025.2 output from running the Stage 07 baseline test. Note why targeted pool queries beat raw full-pool dumps when objects carry large base-class fields.',
                'files': [
                    ('xsim_internals_out.sv', '''// Verbatim Vivado XSIM 2025.2 output (fifo_hole_test):
//   All types registered with the factory: 47 total
//   [RSRC_POOL] lookup_name('uvm_test_top.env', 'cfg')
//               matched 1 resource(s); vif_exists=1
//   Note: Calling uvm_config_db#(fifo_env_cfg)::dump() dumps raw
//         4096-bit internal printer state; prefer targeted queries.''', {2, 3, 4}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'Interview Recall: If both a type override and an instance override target the same component path, which one wins during creation?',
                'code_file': 'inst_vs_type.sv',
                'code': '''// Both registered before super.build_phase():
fifo_txn::type_id::set_type_override(type_a_txn::get_type());
fifo_txn::type_id::set_inst_override(inst_b_txn::get_type(),
                                     "env.fifo_agt.sqr.*", this);''',
                'focus': {2, 3, 4},
                'symptom': 'Only transactions under the targeted sequencer receive the instance replacement while every other location receives the type replacement.',
                'root': 'The factory checks the instance override queue before falling back to the global type override table.',
                'fix': 'Use type overrides for global test swaps and instance overrides solely when one specific path must deviate from the global override.',
            },
            {
                'prompt': 'Interview Recall: Why does overriding a parameterized class with a string name fail while proxy type override succeeds?',
                'code_file': 'param_override.sv',
                'code': '''// Parameterized classes have distinct specializations:
//   my_txn #(8) and my_txn #(16) cannot share one string key!''',
                'focus': {2},
                'symptom': 'String-based override calls match zero specializations or print an unregistered-type warning at runtime.',
                'root': 'Parameter utility macros do not register an unambiguous string name unless explicitly aliased; type proxy handles remain unique per specialization.',
                'fix': 'Always register parameterized classes with parameter utility macros and override by type handle rather than string name.',
            },
        ],
    },

    '07.02': {
        'problem': [
            'When a regression hangs past its expected finish time with zero errors printed, engineers often kill the simulation blindly and guess which thread never exited. Understanding the directed acyclic phase graph and reading live objection traces pinpoints the exact offending component in seconds.',
        ],
        'sv_limit_prose': [
            'Arbitrary fork blocks and global stop flags provide no shared hierarchy graph, no drain-time handshake, and no built-in attribution showing which component is still holding simulation alive.',
        ],
        'diff': {
            'title': 'Timeout Guesswork vs. Live Objection Trace',
            'sv_file': 'blind_hang.sv',
            'uvm_file': 'trace_hang.sv',
            'sv_code': '''// Simulation hits watchdog with zero clues:
initial #10000 $fatal("timeout!");
// Which thread forgot to drop? Unknown.''',
            'uvm_code': '''// Enable exact raise/drop/drain attribution:
if ($test$plusargs("UVM_OBJECTION_TRACE"))
  void'(phase.phase_done.trace_mode(1));
// Plusarg: -testplusarg UVM_OBJECTION_TRACE
// Prints exact [OBJTN_TRC] timestamps!''',
            'notes': [
                {'label': '1. Attribute every raise and drop to its owner', 'sv': [2], 'uvm': [2, 3]},
                {'label': '2. Watch exact drain timer to all-dropped exit', 'sv': [3], 'uvm': [4, 5]},
            ],
        },
        'rules': [
            ('lib', 'Common phases form a strict directed acyclic graph: build runs top-down, connect and end-of-elaboration and start-of-simulation run bottom-up, run executes concurrently across all components, and extract through final clean up bottom-up.'),
            ('lib', 'The run-time schedule executes twelve sub-phases in parallel alongside the main run phase; the simulation advances past the common run node only after all active task domains drop every objection to zero.'),
            ('ind', 'Keep objection ownership centralized in the top test so every raise and drop pairs visibly in one place; enable objection tracing whenever a test hangs or exits unexpectedly.'),
            ('ind', 'On Vivado Simulator, calling phase objection trace mode explicitly under a command-line plusarg ensures objection traces print reliably even when precompiled library defaults suppress passive tracing.'),
        ],
        'stepper': {
            'title': 'Phase Execution Graph & Objection Count Transitions',
            'nodes': [
                ('bld', 'build (TD)', 10, 20, 82, 34),
                ('con', 'connect (BU)', 114, 20, 92, 34),
                ('eoe', 'eoe / sos (BU)', 228, 20, 96, 34),
                ('run', 'run (parallel)', 114, 110, 102, 38),
                ('ext', 'extract..final', 250, 110, 104, 38),
                ('obj', 'objection=0/1', 10, 110, 84, 38),
            ],
            'wires': [
                ('w_bc', 'M 92 37 L 114 37'),
                ('w_ce', 'M 206 37 L 228 37'),
                ('w_er', 'M 276 54 L 165 110'),
                ('w_or', 'M 94 129 L 114 129'),
                ('w_re', 'M 216 129 L 250 129'),
            ],
            'steps': [
                {'label': '1 · Build Top-Down (t=0)', 'desc': 'Test builds first, passes config downward, then environment, agents, and sub-components construct top-down.', 'nodes': ['bld'], 'wires': [], 'log': 't=0: build_phase top-down (count=0, total=0)'},
                {'label': '2 · Connect Bottom-Up (t=0)', 'desc': 'Ports, exports, and analysis wrappers bind upward before end of elaboration prints topology and checks port counts.', 'nodes': ['con', 'eoe'], 'wires': ['w_bc', 'w_ce'], 'log': 't=0: connect -> end_of_elaboration -> start_of_sim'},
                {'label': '3 · Raise Objection (t=0)', 'desc': 'Test raises one objection on run phase, propagating total count up to root so simulation stays open.', 'nodes': ['obj', 'run'], 'wires': ['w_er', 'w_or'], 'log': '@ 0: [OBJTN_TRC] uvm_test_top raised 1: count=1 total=1'},
                {'label': '4 · Drop + Drain Window (555ns)', 'desc': 'Test drops its objection at 555ns; the 20ns drain timer holds run open until final monitor samples finish at 575ns.', 'nodes': ['obj', 'run'], 'wires': ['w_or'], 'log': '@ 555000: dropped 1 -> @ 575000: all_dropped 1 (total=0)'},
                {'label': '5 · Cleanup Phases (575ns)', 'desc': 'Once total hits zero, extract, check, report, and final phases run cleanly and report summary counters.', 'nodes': ['ext'], 'wires': ['w_re'], 'log': '@ 575000: SB_OK + PERF_OK + CLOSURE_OK + SVA_NONVAC_OK'},
            ],
        },
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Enabling live objection tracing via standard command-line plusarg.',
                'files': [
                    ('obj_trace_slice.sv', '''if ($test$plusargs("UVM_OBJECTION_TRACE")) begin
  void'(phase.phase_done.trace_mode(1));
end
phase.raise_objection(this);
phase.phase_done.set_drain_time(this, 20);''', {1, 2, 4, 5}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Exact Stage 07 trace enablement inside both baseline and closure tests.',
                'files': [
                    ('stage07_pkg.sv', STAGE07_PKG, {561, 610}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Verbatim Vivado Simulator v2025.2 objection trace showing exact raise, root propagation, drop, and drain-delayed all-dropped timestamps.',
                'files': [
                    ('xsim_objtn_trace.sv', '''// Verbatim Vivado XSIM 2025.2 output (+UVM_OBJECTION_TRACE):
//   @ 0:      uvm_test_top raised 1 objection(s): count=1 total=1
//   @ 0:      uvm_top added 1 objection(s):       count=0 total=1
//   @ 555000: uvm_test_top dropped 1 objection(s):     count=0 total=0
//   @ 575000: uvm_test_top all_dropped 1 objection(s): count=0 total=0
//   @ 575000: uvm_top subtracted 1 (all_dropped):      count=0 total=0''', {2, 4, 5}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'Interview Recall: Why is mixing a custom main phase objection with a concurrent run phase sequence often a subtle hang trap?',
                'code_file': 'domain_mix_trap.sv',
                'code': '''// One component holds run_phase objection; another uses main_phase:
task main_phase(uvm_phase phase);
  phase.raise_objection(this); // blocks post_main until dropped
endtask''',
                'focus': {2, 3},
                'symptom': 'The test appears finished in run phase logs, yet cleanup phases never execute or post-shutdown jumps hang.',
                'root': 'Run phase and the twelve task sub-phases synchronize at the end of the parallel schedule; any single un-dropped objection stalls the join node.',
                'fix': 'Standardize the team on either run phase alone or the task sub-phases, never mixing both casually, and trace leaks via objection trace mode.',
            },
            {
                'prompt': 'Interview Recall: Why does jumping backwards with phase jump create hard-to-debug hangs on real chips?',
                'code_file': 'jump_trap.sv',
                'code': '''// Abrupt phase.jump() kills forked processes mid-handshake!
phase.jump(uvm_reset_phase::get());''',
                'focus': {2},
                'symptom': 'Driver-sequencer handshakes, stale FIFOs, and leaked objections remain corrupted after the jump unless every component overrides phase ready to end and cleanup hooks.',
                'root': 'Jumping terminates running phase threads abruptly instead of cooperatively unwinding state like the explicit Stage 05 reset agent.',
                'fix': 'Prefer an independent reset agent and reset-aware driver/scoreboard flush (Stage 05) over abrupt phase jumps.',
            },
        ],
    },

    '07.03': {
        'problem': [
            'A testbench that runs in ten seconds on fifty transactions can blow up to gigabytes of RAM or crawl for hours on a ten-million-cycle chip regression. Three repeat offenders dominate production slowdowns: unbounded scoreboard queues, unconditional string formatting on disabled verbosity levels, and heavy field-automation macros.',
        ],
        'sv_limit_prose': [
            'Dynamic queues grow silently without warning until the simulator runs out of memory, and eager string formatting evaluates expensive calls even when messages are suppressed.',
        ],
        'diff': {
            'title': 'Leaking History & Eager Format vs. Bounded Hygiene',
            'sv_file': 'perf_traps.sv',
            'uvm_file': 'perf_hygiene.sv',
            'sv_code': '''// 1. Unbounded queue leaks across 10M cycles!
all_txns_forever.push_back(t);
// 2. Always formats even when UVM_HIGH is off:
msg = $sformatf("tx=%s", t.convert2string());''',
            'uvm_code': '''// 1. Pop on consume + assert max_depth <= 16
if (golden_q.size() > max_q_depth)
  max_q_depth = golden_q.size();
// 2. Gate expensive formatting explicitly:
if (uvm_report_enabled(UVM_HIGH, UVM_INFO))
  `uvm_info("SB", t.convert2string(), UVM_HIGH)''',
            'notes': [
                {'label': '1. Keep scoreboard memory strictly bounded to DUT depth', 'sv': [2], 'uvm': [2, 3]},
                {'label': '2. Guard expensive formatting behind verbosity check', 'sv': [4], 'uvm': [5, 6]},
            ],
        },
        'rules': [
            ('ind', 'Never retain every historical transaction object in an unbounded queue; pop entries as soon as checked and assert a high-water depth bound in check phase.'),
            ('ind', 'Gate multi-line or loop-heavy log string formatting behind explicit report-enabled checks so disabled verbosity levels pay near-zero CPU cost.'),
            ('arch', 'Avoid heavy field-automation macros on high-volume transaction items; explicit manual copy, compare, and string methods compile faster, run faster, and keep stack traces transparent.'),
            ('conv', 'Track regression peak memory and simulation time per test right alongside error counts so leaks surface on the exact commit that introduced them.'),
        ],
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Bounded scoreboard tracking and skipped-format counter from Stage 07.',
                'files': [
                    ('perf_slice.sv', '''if (t.push_ok) begin
  golden_q.push_back(t.data);
  if (golden_q.size() > max_q_depth) max_q_depth = golden_q.size();
end
if (uvm_report_enabled(UVM_HIGH, UVM_INFO, "SB_TRACE")) begin
  `uvm_info("SB_TRACE", $sformatf("%s depth=%0d", t.convert2string(), golden_q.size()), UVM_HIGH)
end else begin
  skipped_fmt++;
end''', {3, 5, 8}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Full Stage 07 bounded scoreboard asserting depth never exceeds sixteen and final queue drains completely.',
                'files': [
                    ('stage07_pkg.sv', STAGE07_PKG, {326, 331, 362, 366, 369, 379, 383}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Why field-automation macros cost compile and runtime overhead: each field macro expands into a nested case statement spanning copy, compare, pack, unpack, record, and print branches—multiplying elaborated code size on every transaction class even when you only ever need copy and string formatting.',
                'files': [
                    ('xsim_perf_out.sv', '''// Observed Vivado Simulator v2025.2 output:
//   fifo_hole_test    : max_depth=12 (<=16) final_depth=0 skipped_fmt=28
//   fifo_closure_test : max_depth=16 (<=16) final_depth=0 skipped_fmt=50
// Peak memory flat across burst sizes; zero retained transaction handles.''', {2, 3}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'Interview Recall: Why does keeping a scoreboard copy of every observed transaction handle cause massive RAM growth during overnight regressions?',
                'code_file': 'unbounded_leak.sv',
                'code': '''fifo_txn history[$];
function void write(fifo_txn t);
  history.push_back(t); // NEVER popped!
endfunction''',
                'focus': {1, 3},
                'symptom': 'Short smoke tests finish fast, yet overnight million-transaction runs exhaust host memory and terminate with out-of-memory kills.',
                'root': 'Holding references inside a persistent queue prevents simulator garbage collection from reclaiming completed transaction objects.',
                'fix': 'Pop and discard entries immediately upon comparison, enforce a high-water depth assertion, and dump rolling logs only on failure.',
            },
            {
                'prompt': 'Interview Recall: Why does building a formatted string variable before calling a high-verbosity info macro waste CPU time in production regressions?',
                'code_file': 'eager_format.sv',
                'code': '''string s = $sformatf("full=%0b data=0x%02h", t.full_seen, t.data);
`uvm_info("DBG", s, UVM_HIGH) // string ALREADY built before filter!''',
                'focus': {1},
                'symptom': 'Regressions spend a measurable fraction of CPU formatting strings that default medium verbosity discards completely.',
                'root': 'The info macro checks verbosity internally before printing, yet any statement executed on the line prior has already paid the formatting cost.',
                'fix': 'Place expensive formatting strictly inside the macro argument list or guard multi-line formatting inside a report-enabled check.',
            },
        ],
    },

    '07.04': {
        'problem': [
            'A testbench can print zero mismatches and one hundred percent single-variable coverage while leaving critical operating interactions completely untested—and concurrent assertions can pass silently simply because their antecedent condition never fired once. True sign-off requires cross-coverage closure plus non-vacuity proof on every assertion.',
        ],
        'sv_limit_prose': [
            'Single-variable coverpoints prove only that each value occurred independently somewhere in the run, not that simultaneous states collided. Likewise, an implication assertion passes vacuously whenever its left side stays false.',
        ],
        'diff': {
            'title': 'Fake 100% Single Bins vs. Cross + Non-Vacuous Closure',
            'sv_file': 'fake_100_cov.sv',
            'uvm_file': 'real_closure.sv',
            'sv_code': '''// Misleading: BOTH hit 100% on baseline test!
cp_op:    coverpoint cur_op;   // 100.00%
cp_data:  coverpoint cur_data; // 100.00%
// NEVER tested pop while FIFO was FULL!''',
            'uvm_code': '''// Cross exposes exact untested hole (80.00%):
cx_op_state: cross cp_op, cp_state {
  ignore_bins i1 = binsof(cp_op.pop) &&
                   binsof(cp_state.empty);
  ignore_bins i2 = binsof(cp_op.push) &&
                   binsof(cp_state.full);
  // plus simul@empty, simul@full excluded
}''',
            'notes': [
                {'label': '1. Single coverpoints hide missing boundary collisions', 'sv': [2, 3, 4], 'uvm': [1]},
                {'label': '2. Cross plus ignore bins measure true reachable space', 'sv': [4], 'uvm': [2, 3, 4, 5, 6]},
            ],
        },
        'rules': [
            ('ind', 'Cross operation modes against FIFO boundary states and exclude only physically impossible combinations with explicit ignore bins so every reported percent reflects real reachable hardware behavior.'),
            ('ind', 'Never trust passing assertions without non-vacuity proof: verify every antecedent condition fired at least once during regression closure.'),
            ('ind', 'Vivado Simulator v2025.2 ignores concurrent cover property statements with a synthesis-style warning; pair concurrent assert properties with portable edge-triggered hit counters when targeting XSIM, and enable native cover property on commercial simulators that support it.'),
            ('arch', 'Close coverage holes by adding targeted constrained sequences driven straight from uncovered cross bins—never by deleting legitimate bins or loosening scoreboard checks.'),
        ],
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Portable antecedent-hit tracker alongside exact Vivado warning reference.',
                'files': [
                    ('fifo_if.sv', FIFO_IF, {53, 99, 103, 105, 106, 107}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean (Full Stage 07 Live Bundle)',
                'note': 'Complete Stage 07 closure bundle proving baseline hole detection (80% cross, zero full-stall hit) followed by targeted closure to 100.00% across every bin, cross, and non-vacuity check.',
                'files': [
                    ('fifo_if.sv', FIFO_IF, {99, 105, 106, 107}),
                    ('stage07_pkg.sv', STAGE07_PKG, {392, 419, 442, 594, 625, 642, 648}),
                    ('tb_top.sv', TB_TOP, {32, 33}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Verbatim Vivado Simulator v2025.2 baseline versus closure comparison and exact cover-property warning observed before switching to the portable tracker.',
                'files': [
                    ('xsim_closure_truth.sv', '''// Verbatim Vivado XSIM 2025.2 baseline vs. closure comparison:
//   fifo_hole_test    : cp_op=100.00% cp_state=66.67% cp_data=100.00%
//                       cx_op_state=80.00% total=86.67% | full_stall=0 (VACUOUS!)
//   fifo_closure_test : cp_op=100.00% cp_state=100.00% cp_data=100.00%
//                       cx_op_state=100.00% total=100.00% | ALL 4 covers > 0!
//
// Native `cover property` warning observed in Vivado XSIM 2025.2 xelab:
//   WARNING: [XSIM 43-4127] The "System Verilog Cover" is not supported yet
//            for simulation. The statement will be ignored.''', {2, 3, 4, 5, 8, 9}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'Interview Recall: A baseline test reports one hundred percent operation coverage, yet a bug only happens when popping a full FIFO. Why did coverage miss it?',
                'code_file': 'cross_hole_trap.sv',
                'code': '''// Baseline pushed max 12 (< DEPTH=16):
//   cp_op    -> 100.00% (saw push, pop, simul)
//   cp_state ->  66.67% (never saw full!)
//   cx_op_state -> 80.00% (missed pop@full!)''',
                'focus': {3, 4},
                'symptom': 'Individual operation bins report green even though the FIFO never reached maximum depth once during the test.',
                'root': 'Single-variable coverpoints flatten multi-dimensional interactions and conceal untested state combinations.',
                'fix': 'Add explicit cross coverage between operation type and boundary state, then write a targeted sequence driving the FIFO to full before popping.',
            },
            {
                'prompt': 'Interview Recall: How can a concurrent implication assertion report zero failures across an entire regression even if the checked logic is broken?',
                'code_file': 'vacuous_assert.sv',
                'code': '''property p_push_valid_stable;
  @(posedge clk) disable iff (rst_n !== 1'b1)
    (push_valid && !push_ready) |=> (push_valid && $stable(push_data));
endproperty
// If full was never reached, (push_valid && !push_ready) stayed 0!''',
                'focus': {3, 5},
                'symptom': 'Assertion summary reads zero failures while the stall path was never actually exercised once.',
                'root': 'Implication passes vacuously on every clock cycle where the antecedent evaluates false.',
                'fix': 'Track explicit hit counts on every assertion antecedent and fail closure if any required hit count equals zero.',
            },
        ],
    },
}
