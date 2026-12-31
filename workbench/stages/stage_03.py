"""Stage 03 lessons — Decoupled Checking & Closure (Monitor, TLM, SB & Coverage).

Strict writing rules:
- Direct engineering English only; zero analogies.
- Zero inline SystemVerilog/UVM syntax inside narrative prose fields.
- Every Split diff line <= 56 chars for clean 1440px dual-rail rendering.
- Zero legacy macros; sync_fifo.sv strictly frozen; no Stage 04 leakage.
"""

from pathlib import Path

BASE = Path('/home/hareeshwar/.gemini/antigravity/scratch/verificationguide-dark/workbench')
FIFO_IF = (BASE / 'stages_rtl/stage_03/fifo_if.sv').read_text(encoding='utf-8')
STAGE03_PKG = (BASE / 'stages_rtl/stage_03/stage03_pkg.sv').read_text(encoding='utf-8')
TB_TOP = (BASE / 'stages_rtl/stage_03/tb_top.sv').read_text(encoding='utf-8')

STAGE_03_LESSONS = {
    '03.01': {
        'problem': [
            'In Stage 02, checking lived inside the driver and test tasks. That violates independence: if the driver mis-drives a valid signal or drops a cycle, the test compares against its own bug and reports a false pass.',
            'A passive monitor observes only the physical pins of the frozen synchronous FIFO through an input-only clocking block, detects committed transfers, and broadcasts fresh observed transaction objects without ever reading driver internals.',
        ],
        'sv_limit_prose': [
            'Sharing internal variables between stimulus and checking masks pin-level protocol bugs. Reconstructing every transfer solely from committed valid and ready edges guarantees the checker sees the exact traffic the DUT actually received and produced.',
        ],
        'diff': {
            'title': 'Driver Self-Checking vs. Passive Pin Monitor',
            'sv_file': 'coupled_check.sv',
            'uvm_file': 'passive_mon.sv',
            'sv_code': '''// Fragile: trusts what driver intended to send
task drive_push(logic [7:0] d);
  vif.push_valid <= 1'b1;
  vif.push_data  <= d;
  golden_q.push_back(d); // hides pin bugs!
endtask''',
            'uvm_code': '''task run_phase(uvm_phase phase);
  forever begin
    fifo_txn obs;
    @(vif.mon_cb);
    if (!vif.mon_cb.rst_n) continue;
    if (vif.mon_cb.push_valid &&
        vif.mon_cb.push_ready) begin
      obs = fifo_txn::type_id::create("obs");
      obs.data = vif.mon_cb.push_data;
      ap.write(obs);
    end
  end
endtask''',
            'notes': [
                {'label': '1. Never record data before ready confirms commit', 'sv': [5], 'uvm': [6, 7]},
                {'label': '2. Fresh allocation per committed clock edge', 'sv': [2], 'uvm': [8, 10]},
            ],
        },
        'rules': [
            ('arch', 'A passive monitor must declare only input signals in its clocking block and must never drive DUT pins or read driver state.'),
            ('lib', 'Only sample a push transfer when both push valid and push ready are high on the clock edge, and only sample a pop transfer when both pop valid and pop ready are high.'),
            ('ind', 'On a simultaneous push and pop edge against a first-word fall-through FIFO, record both signals in one observed transaction so the scoreboard pops the existing head before pushing the new tail.'),
            ('ind', 'Allocate a brand-new transaction object on every committed edge before broadcasting to subscribers so downstream queues never share mutated storage.'),
        ],
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Input-only monitor clocking block added to the frozen interface definition.',
                'files': [
                    ('fifo_if.sv', FIFO_IF, {34, 35, 36, 37, 38, 39, 40}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Full Stage 03 passive monitor handling reset gating, push-only, pop-only, and same-cycle simultaneous push-and-pop commits cleanly.',
                'files': [
                    ('stage03_pkg.sv', STAGE03_PKG, {239, 248, 262, 265, 266, 270, 289}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Default input skew samples interface signals immediately before the clock edge updates DUT flip-flops. That eliminates active-region races between synchronous nonblocking driver updates, DUT sequential logic, and monitor capture.',
                'files': [
                    ('sampling_skew.sv', '''// Timing at posedge clk:
//   Preponed region (#1step) -> mon_cb samples stable pre-edge values
//   Active/NBA regions       -> DUT updates wr_ptr, rd_ptr, count
//   Re-NBA / post-edge (#1)  -> drv_cb drives next-cycle stimulus''', {2, 3, 4}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'What happens when a monitor allocates one observed transaction before its forever loop and reuses it on every broadcast?',
                'code_file': 'mon_reuse_bug.sv',
                'code': '''task run_phase(uvm_phase phase);
  fifo_txn obs = fifo_txn::type_id::create("obs");
  forever begin
    @(vif.mon_cb);
    obs.data = vif.mon_cb.push_data;
    ap.write(obs);
  end
endtask''',
                'focus': {2, 5, 6},
                'symptom': 'Any subscriber storing handles inside a queue or analysis FIFO observes every prior entry overwritten with the newest byte.',
                'root': 'The broadcast passes only a handle reference without performing a deep copy, so reusing one object aliases every stored entry to identical memory.',
                'fix': 'Allocate a fresh object inside the loop body on every committed cycle before calling write.',
            },
            {
                'prompt': 'What false failure occurs if the monitor checks only push valid without checking push ready?',
                'code_file': 'ignore_ready_bug.sv',
                'code': '''@(vif.mon_cb);
if (vif.mon_cb.push_valid) begin
  obs = fifo_txn::type_id::create("obs");
  obs.data = vif.mon_cb.push_data;
  ap.write(obs);
end''',
                'focus': {2},
                'symptom': 'During full-FIFO backpressure, the scoreboard logs phantom extra pushes that the DUT never committed, triggering immediate mismatches on drain.',
                'root': 'A valid signal held across stalled cycles does not represent a transfer until ready is asserted on the same clock edge.',
                'fix': 'Gate push observation strictly on valid and ready together, and pop observation strictly on pop valid and pop ready together.',
            },
        ],
    },

    '03.02': {
        'problem': [
            'Legacy tutorials create a separate page for every possible chain of ports, exports, and implementation endpoints across nested hierarchies. Memorizing eighteen diagrams misses the fact that every transaction-level connection obeys just three structural rules.',
            'Once you know who initiates the call, who implements the method body, and which direction hierarchy forwarding runs, every blocking, nonblocking, FIFO, and analysis connection collapses into one compact mental model.',
        ],
        'sv_limit_prose': [
            'Passing raw SystemVerilog queues or untyped mailbox handles between components hides directionality, makes swapping an implementation brittle, and prevents safe fan-out to multiple checkers.',
        ],
        'diff': {
            'title': 'Raw Shared Queue vs. Typed TLM Port Connection',
            'sv_file': 'raw_queue.sv',
            'uvm_file': 'tlm_conn.sv',
            'sv_code': '''class producer;
  logic [7:0] shared_q[$]; // exposed state
  task send(logic [7:0] d);
    shared_q.push_back(d);
  endtask
endclass
// Consumer must know producer internals''',
            'uvm_code': '''class producer extends uvm_component;
  uvm_blocking_put_port #(fifo_txn) put_p;
  // Initiates call; zero knowledge of target
endclass
class consumer extends uvm_component;
  uvm_blocking_put_imp #(fifo_txn, consumer) imp;
  task put(fifo_txn t); /* impl body */ endtask
endclass''',
            'notes': [
                {'label': '1. Hidden shared state vs. explicit typed contract', 'sv': [2], 'uvm': [2, 6]},
                {'label': '2. Caller decoupled from receiver implementation', 'sv': [7], 'uvm': [3, 7]},
            ],
        },
        'rules': [
            ('lib', 'Ports initiate method calls, exports forward calls down into a child component, and implementation endpoints terminate at the class supplying the actual method body.'),
            ('lib', 'Every port connection chain runs strictly from caller port, through zero or more intermediate ports or exports, to a matching implementation endpoint.'),
            ('lib', 'Blocking methods consume time until transfer completes; nonblocking methods return immediately with boolean status; try methods never block and companion can methods query readiness.'),
            ('arch', 'Insert a built-in FIFO when producer and consumer operate on independent schedules or clock ratios and you do not want the caller blocked directly inside the receiver.'),
        ],
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'One unified table of rules replacing eighteen separate connection permutation pages.',
                'files': [
                    ('tlm_rules_cheatsheet.sv', '''// Unified TLM connection rules:
//   Caller -> Forwarder(s) -> Provider
//   port.connect(child_port)      // outward from child
//   port.connect(sibling_export)  // peer-to-peer
//   export.connect(child_imp)     // inward to impl
//   imp ALWAYS implements the method (put / get / write)
//   TLM FIFO / Analysis FIFO buffer async producer <-> consumer''', {2, 3, 4, 5, 6, 7}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Direct FIFO buffering pattern used whenever a consumer pulls observed transactions inside its own run-phase task.',
                'files': [
                    ('fifo_buffer_slice.sv', '''// Inside scoreboard when decoupled run-phase pulling is desired:
uvm_tlm_analysis_fifo #(fifo_txn) obs_fifo;

function new(string name, uvm_component parent);
  super.new(name, parent);
  obs_fifo = new("obs_fifo", this); // non-factory TLM helper
endfunction

// In env::connect_phase():
//   mon.ap.connect(sb.obs_fifo.analysis_export);
// In sb::run_phase():
//   obs_fifo.get(obs);''', {2, 6, 10, 12}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Each port stores a dynamic array of connected interface handles. Min-size and max-size constructor arguments control cardinality: standard put and get ports default to requiring exactly one target, whereas analysis ports default to zero minimum and unbounded maximum so any number of listeners can attach.',
                'files': [
                    ('cardinality_rules.sv', '''// Default port cardinality checked at end of connect_phase:
//   uvm_blocking_put_port : min_size=1, max_size=1 (strict)
//   uvm_blocking_get_port : min_size=1, max_size=1 (strict)
//   uvm_analysis_port     : min_size=0, max_size=UVM_UNBOUNDED_CONNECTIONS''', {2, 3, 4}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'What happens at elaboration time if a standard blocking put port is left unconnected?',
                'code_file': 'unconnected_put.sv',
                'code': '''function void connect_phase(uvm_phase phase);
  super.connect_phase(phase);
  // Forgot: prod.put_p.connect(cons.put_imp);
endfunction''',
                'focus': {3},
                'symptom': 'Simulation halts right before run time with a fatal connection-count error stating that the port requires at least one connection.',
                'root': 'Standard put and get ports enforce a minimum connection count of one during the port resolution check.',
                'fix': 'Connect every caller port to a matching export or implementation endpoint inside connect phase.',
            },
            {
                'prompt': 'What compile error occurs when you reverse the connection direction and connect an implementation endpoint to a port?',
                'code_file': 'reversed_connect.sv',
                'code': '''cons.put_imp.connect(prod.put_p);''',
                'focus': {1},
                'symptom': 'Compilation rejects the call because implementation endpoints do not expose a connect method targeting caller ports.',
                'root': 'Connection calls always originate on the caller port or forwarding export pointing toward the method provider.',
                'fix': 'Put the caller port on the left side and the provider endpoint inside the parentheses.',
            },
        ],
    },

    '03.03': {
        'problem': [
            'One passive monitor must feed both a golden reference scoreboard and a functional coverage subscriber simultaneously without knowing either component exists. Point-to-point ports fail because they accept only one receiver.',
            'An analysis port broadcasts every committed transaction to zero, one, or many subscribers in zero simulation time, while the golden scoreboard mirrors the exact frozen first-word fall-through FIFO semantics to catch every dropped, duplicated, or corrupted byte.',
        ],
        'sv_limit_prose': [
            'Adding direct scoreboard and coverage calls inside the monitor tightly couples every future checker back into the protocol monitor. One-to-many analysis fan-out keeps the monitor identical regardless of how many subscribers listen.',
        ],
        'diff': {
            'title': 'Direct Checker Calls vs. One-to-Many Analysis Fan-Out',
            'sv_file': 'coupled_mon.sv',
            'uvm_file': 'analysis_fanout.sv',
            'sv_code': '''// Monitor must edit code per new listener
sb.check_item(obs);
cov.sample_item(obs);
// Adding a logger forces monitor edits''',
            'uvm_code': '''// In env connect_phase (monitor unchanged):
mon.ap.connect(sb.analysis_imp);
mon.ap.connect(cov.analysis_export);

// In monitor run_phase:
ap.write(obs); // broadcasts to all''',
            'notes': [
                {'label': '1. Adding subscribers never touches monitor code', 'sv': [2, 3], 'uvm': [2, 3]},
                {'label': '2. Single zero-time broadcast notifies every listener', 'sv': [4], 'uvm': [6]},
            ],
        },
        'rules': [
            ('lib', 'Analysis write callbacks are zero-time functions, so subscribers execute synchronously during the broadcast and must never consume simulation time.'),
            ('lib', 'On a simultaneous push and pop against the frozen first-word fall-through FIFO, the scoreboard must pop and compare the existing head before pushing the incoming tail.'),
            ('ind', 'Check three closure conditions inside the check phase: zero mismatches, non-zero push and pop commit counts, and an empty golden queue after final drain.'),
            ('arch', 'Never let a silent unconnected analysis port pass a test: asserting non-zero commit counts catches dead monitors immediately.'),
        ],
        'stepper': {
            'title': 'One-to-Many Analysis Port Fan-Out',
            'nodes': [
                ('dut', 'sync_fifo', 14, 62, 88, 38),
                ('mon', 'fifo_monitor', 132, 62, 102, 38),
                ('sb', 'fifo_scoreboard', 278, 18, 128, 38),
                ('cov', 'fifo_cov', 278, 106, 128, 38),
            ],
            'wires': [
                ('w_dm', 'M 102 81 L 132 81'),
                ('w_ms', 'M 234 74 L 278 37'),
                ('w_mc', 'M 234 88 L 278 125'),
            ],
            'steps': [
                {'label': '1 · Pin Commit Detected', 'desc': 'The monitor samples both valid and ready high through its clocking block after reset is released.', 'nodes': ['dut', 'mon'], 'wires': ['w_dm'], 'log': 'mon_cb: push_fire || pop_fire -> allocate fresh obs'},
                {'label': '2 · Fan-Out to Scoreboard', 'desc': 'The analysis port invokes the scoreboard write function synchronously with the observed handle.', 'nodes': ['mon', 'sb'], 'wires': ['w_ms'], 'log': 'ap.write(obs) -> sb.write(obs)'},
                {'label': '3 · FWFT Pop-Before-Push Check', 'desc': 'If both push and pop committed on the same edge, the scoreboard compares the popped byte to the existing queue head before appending the new tail.', 'nodes': ['sb'], 'wires': [], 'log': 'sb: pop_front == pop_data; push_back(data)'},
                {'label': '4 · Fan-Out to Coverage Subscriber', 'desc': 'The exact same broadcast next invokes the coverage subscriber write function to sample the covergroup.', 'nodes': ['mon', 'cov'], 'wires': ['w_mc'], 'log': 'ap.write(obs) -> cov.write(obs) -> fifo_cg.sample()'},
                {'label': '5 · Check Phase Closure', 'desc': 'After final drain, the check phase confirms non-zero commits, matching push/pop totals, empty golden queue, and zero mismatches.', 'nodes': ['sb', 'cov'], 'wires': [], 'log': 'check_phase: SB_OK + COV percentage reported'},
            ],
        },
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'One-to-many connection wiring inside the environment connect phase.',
                'files': [
                    ('fanout_connect.sv', '''function void connect_phase(uvm_phase phase);
  super.connect_phase(phase);
  drv.seq_item_port.connect(sqr.seq_item_export);
  mon.ap.connect(sb.analysis_imp);
  mon.ap.connect(cov.analysis_export);
endfunction''', {4, 5}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Complete Stage 03 golden scoreboard enforcing FWFT ordering and non-zero closure checks.',
                'files': [
                    ('stage03_pkg.sv', STAGE03_PKG, {297, 309, 318, 332, 338, 341, 344, 347, 350}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Because analysis ports have minimum size zero, leaving them unconnected raises no error at elaboration time. That design lets optional listeners attach freely in top-level environments, which is why every real scoreboard must assert non-zero observed traffic during the check phase.',
                'files': [
                    ('non_zero_check.sv', '''// Dead-monitor guard inside fifo_scoreboard::check_phase():
if (push_cnt == 0 || pop_cnt == 0)
  `uvm_error("SB_DEAD", "Zero traffic observed")''', {2, 3}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'What bug occurs on a simultaneous push and pop commit if the scoreboard pushes the new byte before popping the expected head?',
                'code_file': 'wrong_fwft_order.sv',
                'code': '''function void write(fifo_txn t);
  if (t.push_ok) golden_q.push_back(t.data);
  if (t.pop_ok)  compare(golden_q.pop_front(), t.pop_data);
endfunction''',
                'focus': {2, 3},
                'symptom': 'Whenever depth is greater than zero, push-then-pop still returns the old head and hides the ordering bug. On an erroneous simultaneous commit when the golden queue is empty, pushing first silently passes instead of flagging underflow.',
                'root': 'In the frozen first-word fall-through contract, a popped word reads state prior to the same-edge write. Pushing before popping conceals an empty-queue underflow error because the freshly pushed byte becomes the popped head.',
                'fix': 'Always pop and verify the existing head first, then push the newly committed byte onto the back of the golden queue.',
            },
            {
                'prompt': 'Why does a simulation report zero mismatches and pass silently if you forget to connect the monitor analysis port to the scoreboard?',
                'code_file': 'dead_monitor.sv',
                'code': '''// Forgot mon.ap.connect(sb.analysis_imp);
// Without check_phase count check -> 0 mismatches -> FALSE PASS!''',
                'focus': {1, 2},
                'symptom': 'Elaboration succeeds without complaint, the scoreboard checks zero bytes, and the run finishes with zero errors.',
                'root': 'Analysis ports permit zero connected subscribers by design, so an omitted connect line disables checking silently.',
                'fix': 'Fail the check phase whenever observed push or pop commit counts equal zero.',
            },
        ],
    },

    '03.04': {
        'problem': [
            'Passing zero mismatches proves only that the traffic you generated worked correctly. Without functional coverage, you cannot tell whether the test actually reached full, empty, zero, max, and simultaneous push-and-pop corners. Without end-of-test drain time, dropping the objection immediately after the last driver item finishes can terminate simulation before the final committed transfer propagates through monitoring and checking.',
        ],
        'sv_limit_prose': [
            'Manual integer counters quickly miss combinations and require fragile custom reporting. A covergroup inside a dedicated coverage subscriber integrates cleanly into the fan-out architecture alongside an explicit phase drain window.',
        ],
        'diff': {
            'title': 'Ad-Hoc Flag Counters vs. Coverage Subscriber + Drain',
            'sv_file': 'manual_cov.sv',
            'uvm_file': 'cov_sub.sv',
            'sv_code': '''if (data == 8'hFF) saw_ff = 1;
if (full)          saw_full = 1;
// Easy to miss bins; no % report
// Immediate $finish cuts last check!''',
            'uvm_code': '''class fifo_cov extends uvm_subscriber #(fifo_txn);
  covergroup fifo_cg;
    cp_op: coverpoint sampled.op;
    cp_full: coverpoint sampled.full_seen;
  endgroup
  function void write(fifo_txn t);
    sampled = t; fifo_cg.sample();
  endfunction
endclass''',
            'notes': [
                {'label': '1. Structured covergroup reports exact percentage', 'sv': [1, 2, 3], 'uvm': [2, 3, 4]},
                {'label': '2. Decoupled subscriber receives monitor broadcast', 'sv': [4], 'uvm': [6, 7]},
            ],
        },
        'rules': [
            ('lib', 'The base subscriber class supplies a ready-made analysis export wired directly into your overridden write method.'),
            ('ind', 'Set per-instance coverage tracking inside every covergroup so multiple future agents report independent metrics cleanly.'),
            ('ind', 'Configure an explicit phase drain time on the test run phase so the final committed pin transfer finishes sampling and checking before shutdown.'),
            ('arch', 'Stage 03 instantiates sequencer, driver, monitor, scoreboard, and coverage subscriber directly inside the environment before introducing reusable agents in Stage 04.'),
        ],
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Setting a two-cycle drain time on the test run phase so the last observed edge completes cleanly.',
                'files': [
                    ('drain_slice.sv', '''task run_phase(uvm_phase phase);
  phase.raise_objection(this);
  phase.phase_done.set_drain_time(this, 20);
  // Stimulus completes, then UVM waits 20 time units before exit
  phase.drop_objection(this);
endtask''', {2, 3, 5}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean (Full Stage 03 Live Bundle)',
                'note': 'Complete Stage 03 bundle against the frozen synchronous FIFO RTL: passive monitor, one-to-many fan-out, golden scoreboard, functional coverage subscriber, and verified drain window.',
                'files': [
                    ('fifo_if.sv', FIFO_IF, {34, 35, 36, 37, 38, 39, 40}),
                    ('stage03_pkg.sv', STAGE03_PKG, {359, 365, 380, 395, 409, 435, 436, 464}),
                    ('tb_top.sv', TB_TOP, {32}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Calling drop objection only marks the component ready to finish. The objection timer schedules a delayed exit for the configured drain interval, letting clocking-block monitors sample the final committed transaction and propagate write callbacks synchronously before entering the extract and check phases.',
                'files': [
                    ('drain_timeline.sv', '''// End-of-test sequence with 20ns drain:
//   t = T_last   : test calls phase.drop_objection(this)
//   t = T_last+5 : final posedge -> mon_cb samples & calls ap.write()
//   t = T_last+20: drain expires -> extract/check/report execute''', {2, 3, 4}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'Why does the golden scoreboard report one leftover item when drain time is zero?',
                'code_file': 'no_drain_time.sv',
                'code': '''task run_phase(uvm_phase phase);
  phase.raise_objection(this);
  pop_s.start(env.sqr);
  // No set_drain_time: run_phase dies before mon_cb sees final pop
  phase.drop_objection(this);
endtask''',
                'focus': {4, 5},
                'symptom': 'The check phase flags one remaining entry in the golden queue and push count exceeds pop count by one.',
                'root': 'Dropping the final objection immediately ends the run phase on the same time step, terminating the monitor before the last committed pin transfer is sampled.',
                'fix': 'Set a phase drain time spanning at least one to two clock cycles so the monitor captures and broadcasts the final edge cleanly.',
            },
            {
                'prompt': 'Why is reporting one hundred percent coverage meaningless if the scoreboard is missing or unchecked?',
                'code_file': 'cov_without_check.sv',
                'code': '''// Covergroup hits 100.00%, yet sb.check_phase() never ran!
// Coverage measures ONLY stimulus/state observation — never correctness.''',
                'focus': {1, 2},
                'symptom': 'Coverage dashboards look green even while the DUT outputs corrupted bytes on every pop.',
                'root': 'Covergroups record which bins were sampled, not whether output values matched golden expectations.',
                'fix': 'Require both functional coverage closure and non-zero zero-mismatch scoreboard closure before signing off any stage.',
            },
        ],
    },
}
