"""Stage 04 lessons — Packaging for Reuse (Agents, Config Objects & Factory Power).

Strict writing rules:
- Direct engineering English only; zero analogies.
- Zero inline SystemVerilog/UVM syntax inside narrative prose fields.
- Every Split diff line <= 56 chars for clean 1440px dual-rail rendering.
- Zero legacy macros; sync_fifo.sv strictly frozen; no Stage 05 leakage.
"""

from pathlib import Path

BASE = Path('/home/hareeshwar/.gemini/antigravity/scratch/verificationguide-dark/workbench')
FIFO_IF = (BASE / 'stages_rtl/stage_04/fifo_if.sv').read_text(encoding='utf-8')
STAGE04_PKG = (BASE / 'stages_rtl/stage_04/stage04_pkg.sv').read_text(encoding='utf-8')
TB_TOP = (BASE / 'stages_rtl/stage_04/tb_top.sv').read_text(encoding='utf-8')

STAGE_04_LESSONS = {
    '04.01': {
        'problem': [
            'In Stage 03, the environment instantiated driver, sequencer, and monitor directly. That works at block level, but when this synchronous FIFO integrates inside a full chip, another block drives the pins and your testbench only needs passive observation.',
            'Without an encapsulated agent carrying an explicit active or passive mode switch and an exported analysis port wrapper, every subsystem integration forces manual rewiring of internal driver, sequencer, and monitor handles.',
        ],
        'sv_limit_prose': [
            'Flat module hierarchies lack a standardized switch that omits stimulus hardware in passive mode while keeping protocol checking alive. Exposing internal sub-component handles directly also breaks reuse whenever internal agent structure changes.',
        ],
        'diff': {
            'title': 'Flat Env Wiring vs. Encapsulated Active/Passive Agent',
            'sv_file': 'flat_env.sv',
            'uvm_file': 'agent_wrap.sv',
            'sv_code': '''// Env owns raw sub-components & peeks inward
drv = fifo_driver::type_id::create("drv", this);
sqr = fifo_sequencer::type_id::create("sqr", this);
mon = fifo_monitor::type_id::create("mon", this);
mon.ap.connect(sb.analysis_imp);''',
            'uvm_code': '''// Inside fifo_agent::build_phase / connect_phase:
mon = fifo_monitor::type_id::create("mon", this);
if (is_active == UVM_ACTIVE) begin
  sqr = fifo_sequencer::type_id::create("sqr", this);
  drv = fifo_driver::type_id::create("drv", this);
end
mon.ap.connect(this.ap); // env uses ONLY agt.ap''',
            'notes': [
                {'label': '1. Driver and sequencer skipped cleanly in passive mode', 'sv': [2, 3], 'uvm': [3, 4, 5]},
                {'label': '2. Agent wrapper hides internal monitor hierarchy', 'sv': [5], 'uvm': [7]},
            ],
        },
        'rules': [
            ('arch', 'Bundle sequencer, driver, and monitor inside one reusable agent so block-level testbenches survive system-level integration unchanged.'),
            ('lib', 'In passive mode, neither create nor connect the driver or sequencer; only instantiate and run the passive monitor.'),
            ('arch', 'Declare an analysis port wrapper on the agent itself and forward the internal monitor analysis port to it so the parent environment never accesses internal monitor fields.'),
            ('ind', 'Mirror the configured active or passive enum onto the base agent mode field inside build phase so standard hierarchy inspection reflects runtime topology.'),
        ],
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Conditional construction inside build phase paired with matching gating inside connect phase.',
                'files': [
                    ('agent_slice.sv', '''class fifo_agent extends uvm_agent;
  `uvm_component_utils(fifo_agent)
  uvm_analysis_port #(fifo_txn) ap;
  fifo_sequencer sqr;
  fifo_driver    drv;
  fifo_monitor   mon;

  function void build_phase(uvm_phase phase);
    super.build_phase(phase);
    mon = fifo_monitor::type_id::create("mon", this);
    if (is_active == UVM_ACTIVE) begin
      sqr = fifo_sequencer::type_id::create("sqr", this);
      drv = fifo_driver::type_id::create("drv", this);
    end
  endfunction
endclass''', {10, 11, 12, 13}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Full Stage 04 agent with typed configuration object lookup, active/passive gating, and agent-level analysis port forwarding.',
                'files': [
                    ('stage04_pkg.sv', STAGE04_PKG, {319, 330, 335, 338, 340, 343, 353, 354, 355}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'During connect phase, every passive test verifies that driver and sequencer handles remain null while monitor and analysis wrapper stay live. Stage 04 verifies this directly via the passive test snapshot.',
                'files': [
                    ('passive_verify.sv', '''// From Stage 04 fifo_passive_test::end_of_elaboration_phase:
if (env.agt.drv != null || env.agt.sqr != null ||
    env.agt.mon == null) begin
  `uvm_fatal("PASSIVE_FAIL", "Unexpected component built")
end''', {2, 3, 4}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'What happens in connect phase when an agent switches to passive mode but forgets to guard the driver-to-sequencer connect call?',
                'code_file': 'unguarded_connect.sv',
                'code': '''function void connect_phase(uvm_phase phase);
  super.connect_phase(phase);
  mon.ap.connect(this.ap);
  // Missing: if (is_active == UVM_ACTIVE)
  drv.seq_item_port.connect(sqr.seq_item_export);
endfunction''',
                'focus': {4, 5},
                'symptom': 'Simulation aborts with a null-object dereference fatal error before reaching run phase.',
                'root': 'Build phase skipped constructing both driver and sequencer handles in passive mode, leaving both references null when connect phase executes.',
                'fix': 'Guard the driver-to-sequencer connection with the exact same active mode condition used in build phase.',
            },
            {
                'prompt': 'Why does connecting directly to the internal monitor analysis port from the environment hurt reuse even though it compiles?',
                'code_file': 'reach_into_mon.sv',
                'code': '''// Inside fifo_env::connect_phase:
agt.mon.ap.connect(sb.analysis_imp); // leaks internals''',
                'focus': {2},
                'symptom': 'Everything passes at block level, yet renaming the monitor or wrapping a protocol sub-monitor inside the agent breaks every parent environment referencing that internal path.',
                'root': 'Bypassing the agent boundary couples parent environments directly to private child component names and structure.',
                'fix': 'Forward the monitor analysis port outward to an agent-level analysis port wrapper and connect the environment solely to the agent wrapper.',
            },
        ],
    },

    '04.02': {
        'problem': [
            'Passing virtual interfaces, active modes, timeout limits, and scoreboard enable flags as separate database entries scatters configuration keys across four files. Adding one new knob forces edits and new string keys everywhere.',
            'Even worse, guessing configuration scope strings without understanding exact key concatenation produces silent misses where a child never sees what the test intended to set.',
        ],
        'sv_limit_prose': [
            'Individual global parameters or scattered string keys lack grouping, compile-time type safety across related knobs, and clean downward propagation from test to environment to agent.',
        ],
        'diff': {
            'title': 'Scattered Interface Lookups vs. Typed Config Object',
            'sv_file': 'scattered_cfg.sv',
            'uvm_file': 'typed_cfg.sv',
            'sv_code': '''// Separate fragile string keys per field
uvm_config_db#(virtual fifo_if)::set(
  null, "uvm_test_top.env.*", "vif", vif);
uvm_config_db#(bit)::set(
  null, "uvm_test_top.env.agt", "active", 1);
uvm_config_db#(int)::set(
  null, "uvm_test_top.env.agt.drv", "tmo", 32);''',
            'uvm_code': '''// One typed object carries all knobs together
env_cfg = fifo_env_cfg::type_id::create("env_cfg");
env_cfg.agt_cfg =
  fifo_agent_cfg::type_id::create("agt_cfg");
env_cfg.agt_cfg.vif = vif;
env_cfg.agt_cfg.is_active = UVM_ACTIVE;
uvm_config_db#(fifo_env_cfg)::set(
  this, "env", "cfg", env_cfg);''',
            'notes': [
                {'label': '1. Related settings bundled inside typed objects', 'sv': [2, 4, 6], 'uvm': [2, 3, 5, 6]},
                {'label': '2. Single relative context handoff down the tree', 'sv': [3, 5, 7], 'uvm': [7, 8]},
            ],
        },
        'rules': [
            ('ind', 'Bundle virtual interface handle, active mode, timeout guard, and checker enable flags into typed configuration objects instead of scattering separate database keys.'),
            ('lib', 'Key construction concatenates the context full name with a dot and the instance name suffix whenever context is non-null; a null context treats the instance string as an absolute root path.'),
            ('lib', 'Wildcards match scope strings using glob rules, and literal dot-dot sequences do not perform parent directory traversal inside database lookup paths.'),
            ('arch', 'Never read a sibling component scope with cross-scope get calls; always pass configuration downward from the owning parent so components stay location-independent.'),
        ],
        'mod_note': 'Legacy tutorials rely on field macros to auto-populate integer and enum configuration properties inside build phase. Modern teams fetch one typed configuration object handle explicitly with a checked return value so every lookup is visible, fast, and debuggable.',
        'stepper': {
            'title': 'Config DB Key Construction & Scope Precedence',
            'nodes': [
                ('top', 'tb_top', 10, 62, 68, 36),
                ('tst', 'uvm_test_top', 98, 62, 96, 36),
                ('env', 'env', 214, 62, 62, 36),
                ('agt', 'agt', 296, 62, 56, 36),
                ('drv', 'drv', 366, 20, 46, 34),
                ('mon', 'mon', 366, 106, 46, 34),
            ],
            'wires': [
                ('w_tt', 'M 78 80 L 98 80'),
                ('w_te', 'M 194 80 L 214 80'),
                ('w_ea', 'M 276 80 L 296 80'),
                ('w_ad', 'M 352 72 L 366 37'),
                ('w_am', 'M 352 88 L 366 123'),
            ],
            'steps': [
                {'label': '1 · Top Handoff', 'desc': 'Top module passes a null context and explicit root target string so the test receives the single raw virtual interface handle.', 'nodes': ['top', 'tst'], 'wires': ['w_tt'], 'log': 'set(null, "uvm_test_top", "vif", vif)'},
                {'label': '2 · Test Wraps Config', 'desc': 'The test constructs both typed config objects and publishes the environment config downward using its own context.', 'nodes': ['tst', 'env'], 'wires': ['w_te'], 'log': 'key = "uvm_test_top" + "." + "env" -> "uvm_test_top.env"'},
                {'label': '3 · Env Forwards Agent Config', 'desc': 'The environment reads its own config object, checks the return status, and hands only the agent slice downward.', 'nodes': ['env', 'agt'], 'wires': ['w_ea'], 'log': 'set(this, "agt", "cfg", cfg.agt_cfg) -> "uvm_test_top.env.agt"'},
                {'label': '4 · Agent Feeds Active Children', 'desc': 'The agent always passes the agent config to monitor, and passes it to driver only when active mode is enabled.', 'nodes': ['agt', 'drv', 'mon'], 'wires': ['w_ad', 'w_am'], 'log': 'get(this, "", "cfg", cfg) -> exact match in mon and drv'},
                {'label': '5 · Precedence Rule', 'desc': 'During build phase, entries set higher in the hierarchy take precedence over lower-level entries matching the same target key.', 'nodes': ['tst', 'env', 'agt'], 'wires': ['w_te', 'w_ea'], 'log': 'precedence: uvm_test_top > env > agt (last-write wins at tie)'},
            ],
        },
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Typed agent and environment configuration objects replacing scattered virtual interface and flag keys.',
                'files': [
                    ('cfg_objects.sv', '''class fifo_agent_cfg extends uvm_object;
  `uvm_object_utils(fifo_agent_cfg)
  virtual fifo_if         vif;
  uvm_active_passive_enum is_active       = UVM_ACTIVE;
  int unsigned            max_wait_cycles = 32;
  function new(string name = "fifo_agent_cfg");
    super.new(name);
  endfunction
endclass

class fifo_env_cfg extends uvm_object;
  `uvm_object_utils(fifo_env_cfg)
  fifo_agent_cfg agt_cfg;
  bit has_scoreboard = 1'b1;
  bit has_coverage   = 1'b1;
  function new(string name = "fifo_env_cfg");
    super.new(name);
  endfunction
endclass''', {1, 3, 4, 11, 13, 14, 15}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Exact Stage 04 downward configuration flow from top test through environment into reusable agent, driver, and monitor.',
                'files': [
                    ('stage04_pkg.sv', STAGE04_PKG, {112, 124, 190, 275, 335, 490, 521, 523, 538}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Both dot-dot syntax and sibling lookups violate how the database actually stores string keys inside the resource pool. The lookup engine performs string matching, not filesystem path resolution.',
                'files': [
                    ('key_concat_rules.sv', '''// Effective full key stored by uvm_config_db::set(cntxt, inst, field, val):
//   cntxt == null -> key = inst
//   cntxt != null -> key = {cntxt.get_full_name(), ".", inst}
//
// WARNING: ".." is matched as LITERAL characters, NOT parent dir!
//   set(this, "../other_agt", "cfg", c)  // NEVER matches sibling!''', {2, 3, 5, 6}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'What happens when a parent sets a config key with a scope typo and the child omits checking the get return bit?',
                'code_file': 'scope_typo.sv',
                'code': '''// In test build_phase: typo "agent" instead of "agt"
uvm_config_db#(fifo_agent_cfg)::set(
  this, "env.agent", "cfg", env_cfg.agt_cfg);
// In agent build_phase: unchecked get!
void'(uvm_config_db#(fifo_agent_cfg)::get(this, "", "cfg", cfg));''',
                'focus': {3, 5},
                'symptom': 'No warning fires on the failed lookup, the handle remains null, and simulation crashes later when the child dereferences a field on the null object.',
                'root': 'String lookup compares exact scoped keys; an unmatched key simply returns zero without modifying the output handle.',
                'fix': 'Always test the lookup return bit and abort immediately with a clear fatal message identifying the missing key and scope.',
            },
            {
                'prompt': 'Why does a relative path containing dot-dot fail to pass configuration from one sibling agent to another?',
                'code_file': 'dotdot_trap.sv',
                'code': '''// Inside agt_a: attempting to reach sibling agt_b
uvm_config_db#(fifo_agent_cfg)::get(
  this, "../agt_b", "cfg", cfg);''',
                'focus': {3},
                'symptom': 'The lookup silently returns zero even though the sibling agent holds an identical field name.',
                'root': 'The database performs literal string concatenation and glob matching; dot-dot characters are never normalized as parent traversal.',
                'fix': 'Pass shared configuration strictly downward from a common ancestor component such as the environment or top test.',
            },
        ],
    },

    '04.03': {
        'problem': [
            'Directed corner tests and error-injection tests often need specialized transaction constraints or modified driver behavior. Editing the shared environment, agent, or base sequence for one test risks breaking every other regression test.',
            'The factory lets a test swap a registered base class for a derived subclass at runtime using either a global type override or a targeted instance override—compiled once and selected per run with zero edits to shared files.',
        ],
        'sv_limit_prose': [
            'Direct constructor calls lock concrete types at compile time. Supporting alternate transactions or drivers in plain SystemVerilog forces conditional branches or duplicated testbench hierarchies.',
        ],
        'diff': {
            'title': 'Hardcoded Subclass Switch vs. Factory Type Override',
            'sv_file': 'hardcoded_mode.sv',
            'uvm_file': 'factory_ovr.sv',
            'sv_code': '''// Shared sequence polluted with test flags
if (corner_mode)
  req = new_corner_txn();
else
  req = new_base_txn();
// Every new test edits shared files!''',
            'uvm_code': '''// In fifo_override_test::build_phase (seq untouched):
fifo_txn::type_id::set_type_override(
  fifo_corner_txn::get_type());
super.build_phase(phase);
// Sequence still calls fifo_txn::type_id::create()''',
            'notes': [
                {'label': '1. Base sequence stays identical across tests', 'sv': [2, 3, 4, 5], 'uvm': [5]},
                {'label': '2. Override registered cleanly before child build', 'sv': [6], 'uvm': [2, 3, 4]},
            ],
        },
        'rules': [
            ('lib', 'A factory override affects only calls made through factory creation after the override is registered; direct constructor calls bypass the factory completely.'),
            ('lib', 'Type overrides replace every creation of the requested base type across the simulation, whereas instance overrides replace only creations matching a specific hierarchical instance path.'),
            ('ind', 'Register overrides inside the test build phase before calling parent build so child components and sequences observe the replacement consistently.'),
            ('ind', 'Print the live factory configuration table in end of elaboration during debug or regression bring-up to confirm every intended override actually took effect.'),
        ],
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Type override vs. targeted instance override side by side.',
                'files': [
                    ('override_forms.sv', '''// Type override: replaces EVERY fifo_txn creation
fifo_txn::type_id::set_type_override(
  fifo_corner_txn::get_type());

// Instance override: replaces ONLY one targeted path
fifo_txn::type_id::set_inst_override(
  fifo_corner_txn::get_type(),
  "env.agt.sqr.*", this);''', {2, 3, 6, 7, 8}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Exact Stage 04 override test proving that zero edits to environment, agent, or sequence redirect all 28 DUT-observed push bytes to corner values and raise coverage from 87.50% to 100.00%.',
                'files': [
                    ('stage04_pkg.sv', STAGE04_PKG, {92, 95, 560, 569, 576, 594}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'When one snapshot is compiled once and executed with different runtime test names, the override test table records the exact active substitution right before run phase starts.',
                'files': [
                    ('xsim_factory_table.sv', '''// Actual Vivado Simulator v2025.2 output from fifo_override_test:
//   #### Factory Configuration (*)
//   No instance overrides are registered with this factory
//   Type Overrides:
//     Requested Type  Override Type
//     fifo_txn        fifo_corner_txn
//   All types registered with the factory: 43 total''', {5, 6}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'Why does a factory override registered after creating a component or item leave the original base class active?',
                'code_file': 'late_override.sv',
                'code': '''function void build_phase(uvm_phase phase);
  super.build_phase(phase); // builds env and children FIRST
  // Too late! Existing objects were already allocated.
  fifo_driver::type_id::set_type_override(
    bad_driver::get_type());
endfunction''',
                'focus': {2, 4, 5},
                'symptom': 'The factory override table prints the requested replacement, yet the old driver instance runs throughout the entire simulation.',
                'root': 'Overrides are consulted only at the moment creation executes; registering after allocation never retroactively swaps existing handles.',
                'fix': 'Register every type or instance override before invoking parent build or calling create on the target type.',
            },
            {
                'prompt': 'What happens when a derived override subclass omits factory registration macros?',
                'code_file': 'unregistered_ovr.sv',
                'code': '''class fifo_corner_txn extends fifo_txn;
  // Missing `uvm_object_utils(fifo_corner_txn)!
  function new(string name = "fifo_corner_txn");
    super.new(name);
  endfunction
endclass''',
                'focus': {2},
                'symptom': 'Attempting to fetch the derived type proxy fails to compile or silently resolves back to the inherited base proxy, never substituting the subclass.',
                'root': 'Without the registration macro, no unique proxy wrapper is generated or registered inside the factory lookup table for the derived class.',
                'fix': 'Add the appropriate object or component factory utility macro inside every base and derived class that participates in overrides.',
            },
        ],
    },

    '04.04': {
        'problem': [
            'Once tests combine structured configuration objects, downward build propagation, and factory overrides, most real bring-up failures are silent ordering or lookup bugs—not syntax errors. A single direct constructor call or reversed build-phase sequence disables reuse without printing a single error.',
        ],
        'sv_limit_prose': [
            'Because class-based testbenches assemble dynamically at runtime, wrong lookup order or bypassed factory calls do not fail compilation. Verification teams rely on strict build discipline and runtime topology checks to catch them immediately.',
        ],
        'diff': {
            'title': 'Bypassed Factory vs. Checked Multi-Test Build Hygiene',
            'sv_file': 'silent_bypass.sv',
            'uvm_file': 'checked_build.sv',
            'sv_code': '''// Direct new() ignores ALL factory overrides
req = new("req");
// Child sets cfg before test expects override
// No check_phase verifying runtime type!''',
            'uvm_code': '''// Always allocate via factory create()
req = fifo_txn::type_id::create(lbl);
// Test calls set_type_override BEFORE super.build
// Compile once -> run 3 tests via +UVM_TESTNAME''',
            'notes': [
                {'label': '1. Direct allocation silently skips factory table', 'sv': [2], 'uvm': [2]},
                {'label': '2. Top-down test precedence drives all 3 runs', 'sv': [3, 4], 'uvm': [3, 4]},
            ],
        },
        'rules': [
            ('lib', 'During top-down build phase, configuration calls executed by higher-level components hold higher precedence than calls targeting the same key from lower-level components.'),
            ('ind', 'Always invoke parent build phase first inside custom build methods, except when registering factory overrides that must precede child construction in parent build.'),
            ('ind', 'Compile one simulation snapshot and select distinct test classes at runtime using the standard command-line test selector plusarg.'),
            ('conv', 'Verify both active and passive topologies automatically inside end of elaboration so configuration regressions fail immediately at time zero.'),
        ],
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Compile once on Vivado Simulator and run all three Stage 04 test classes from the exact same snapshot.',
                'files': [
                    ('run_multi_test.sv', '''// Compile ONCE:
//   xvlog -sv -L uvm sync_fifo.sv fifo_if.sv stage04_pkg.sv tb_top.sv
//   xelab -L uvm -debug typical tb_top -s stage04_sim
// Run THREE tests without recompiling:
//   xsim stage04_sim -R -testplusarg UVM_TESTNAME=fifo_base_test
//   xsim stage04_sim -R -testplusarg UVM_TESTNAME=fifo_override_test
//   xsim stage04_sim -R -testplusarg UVM_TESTNAME=fifo_passive_test''', {5, 6, 7}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean (Full Stage 04 Live Bundle)',
                'note': 'Complete Stage 04 multi-test bundle against the frozen synchronous FIFO RTL: reusable active/passive agent, typed config objects, base test, factory override test, and passive topology check.',
                'files': [
                    ('fifo_if.sv', FIFO_IF, {34, 35, 36, 37, 38, 39, 40}),
                    ('stage04_pkg.sv', STAGE04_PKG, {511, 537, 538, 560, 569, 603, 612, 623}),
                    ('tb_top.sv', TB_TOP, {33, 34}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'If multiple components write the same database key before a child reads it, build-phase precedence resolves ties by hierarchy depth first (shallower wins) and call order second (latest write wins at equal depth). Note the exact observed Vivado results across all three Stage 04 tests.',
                'files': [
                    ('precedence_results.sv', '''// Observed Vivado XSIM 2025.2 results (single stage04_sim snapshot):
//   fifo_base_test     : 28 pushes, 28 pops (8 simul), 0 mis, 87.50% cov
//   fifo_override_test : 28/28 corner pushes {00,5A,A5,FF}, 0 mis, 100.00% cov
//   fifo_passive_test  : drv=null sqr=null mon=built sb=null cov=null, 0 err''', {2, 3, 4}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'Why does every test override silently fail on a sequence that allocates items with direct new instead of factory creation?',
                'code_file': 'direct_new_trap.sv',
                'code': '''task body();
  fifo_txn req = new("req"); // bypasses factory registry!
  start_item(req);
  if (!req.randomize()) `uvm_fatal("RAND", "fail")
  finish_item(req);
endtask''',
                'focus': {2},
                'symptom': 'The factory configuration table clearly lists the override, yet every transaction created by the sequence still has the base type name and base constraints.',
                'root': 'Direct constructor allocation instantiates the literal declared class type and never consults the factory override registry.',
                'fix': 'Allocate every transaction and component participating in reuse via factory type creation.',
            },
            {
                'prompt': 'Why does an environment configuration call fail to override a value previously set by the test?',
                'code_file': 'precedence_trap.sv',
                'code': '''// In fifo_base_test::build_phase (higher precedence):
uvm_config_db#(fifo_agent_cfg)::set(this, "env.agt", "cfg", active_cfg);
// In fifo_env::build_phase (lower precedence -> LOSES!):
uvm_config_db#(fifo_agent_cfg)::set(this, "agt", "cfg", passive_cfg);''',
                'focus': {2, 4},
                'symptom': 'The agent still builds in active mode even though the environment executed its write later in time.',
                'root': 'During build phase, the configuration database ranks shallower hierarchy callers higher than deeper callers regardless of execution order.',
                'fix': 'Move test-specific configuration overrides up into the test build phase or let the test mutate the shared config object before handing it downward.',
            },
        ],
    },
}
