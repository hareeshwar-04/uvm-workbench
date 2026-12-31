"""Stage 05 lessons — Real-Chip Verification Complexity.

Strict writing rules:
- Direct engineering English only; zero analogies.
- Zero inline SystemVerilog/UVM syntax inside narrative prose fields.
- Every Split diff line <= 56 chars for clean 1440px dual-rail rendering.
- Zero legacy sequence/field macros; zero Stage 06 RAL/CSR leakage.
- sync_fifo.sv strictly frozen; CSR tied idle.
"""

from pathlib import Path

BASE = Path('/home/hareeshwar/.gemini/antigravity/scratch/verificationguide-dark/workbench')
FIFO_IF = (BASE / 'stages_rtl/stage_05/fifo_if.sv').read_text(encoding='utf-8')
STAGE05_PKG = (BASE / 'stages_rtl/stage_05/stage05_pkg.sv').read_text(encoding='utf-8')
TB_TOP = (BASE / 'stages_rtl/stage_05/tb_top.sv').read_text(encoding='utf-8')

STAGE_05_LESSONS = {
    '05.01': {
        'problem': [
            'Real chips never run one isolated interface. As soon as reset moves onto its own independent agent alongside the data agent, one single-agent sequence can no longer coordinate reset pulses, active data streams, and recovery bursts together.',
            'A virtual sequence runs with no direct item type of its own and launches child sequences across multiple independent sequencers. Passing explicit sequencer handles keeps it reusable and free of hidden macro coupling.',
        ],
        'sv_limit_prose': [
            'Forking unrelated procedural tasks inside one top-level test module loses sequencer arbitration, leaks reset ownership across drivers, and stops cleanly reusing child stimulus sequences.',
        ],
        'diff': {
            'title': 'Macro-Coupled Virtual Sequencer vs. Explicit Handles',
            'sv_file': 'p_seqr_macro.sv',
            'uvm_file': 'explicit_vseq.sv',
            'sv_code': '''class old_vseq extends uvm_sequence;
  // Locks sequence to one virtual sequencer
  `uvm_declare_p_sequencer(my_fixed_vsqr)
  task body();
    rst_s.start(p_sequencer.rst_sqr);
    data_s.start(p_sequencer.fifo_sqr);
  endtask
endclass''',
            'uvm_code': '''class fifo_reset_vseq extends uvm_sequence;
  fifo_sequencer fifo_sqr; // assigned by test
  rst_sequencer  rst_sqr;  // assigned by test
  task body();
    init_rst.start(rst_sqr);
    post_s.start(fifo_sqr);
  endtask
endclass // run via vseq.start(null)''',
            'notes': [
                {'label': '1. Zero coupling to a custom virtual sequencer type', 'sv': [3], 'uvm': [2, 3]},
                {'label': '2. Test wires handles explicitly and starts on null', 'sv': [5, 6], 'uvm': [5, 6, 8]},
            ],
        },
        'rules': [
            ('ind', 'Assign target child sequencer handles explicitly on the virtual sequence and start it on a null sequencer instead of creating a redundant virtual sequencer wrapper.'),
            ('arch', 'Give reset its own lightweight agent owning the reset signal exclusively so the data driver never suffers multi-driver contention on reset.'),
            ('lib', 'Inside a standard sequence, the base sequencer handle carries the generic base type, whereas declaring a typed parent sequencer macro downcasts it automatically and fails loudly at runtime if started on the wrong hierarchy.'),
            ('ind', 'When multiple sequences contend for one sequencer, pick explicit arbitration priority or exclusive lock and grab ownership—releasing lock promptly inside the same sequence before returning.'),
        ],
        'mod_note': 'Many online guides add a separate virtual sequencer component plus the parent-sequencer declaration macro. Modern verification teams drop both whenever possible: plain explicit sequencer handles on the virtual sequence eliminate type-mismatch crashes and work identically across block and chip environments.',
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Lightweight independent reset agent owning the reset pin via its own clocking block.',
                'files': [
                    ('rst_agent_slice.sv', '''class rst_agent extends uvm_agent;
  `uvm_component_utils(rst_agent)
  rst_cfg       cfg;
  rst_sequencer sqr;
  rst_driver    drv;
  // Drives ONLY vif.rst_cb.rst_n; fifo_driver samples rst_n as input
endclass''', {3, 4, 5, 6}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Exact Stage 05 dual-agent virtual sequence coordinating initial reset, concurrent mid-flight push and reset interruption, and post-reset recovery burst.',
                'files': [
                    ('stage05_pkg.sv', STAGE05_PKG, {61, 97, 644, 648, 695, 714, 798}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Arbitration controls how a sequencer picks among concurrent child sequences. Lock waits politely in the arbitration queue until its turn and holds exclusive access until unlock; grab cuts straight to the front of the queue on the next arbitration cycle.',
                'files': [
                    ('arbitration_modes.sv', '''// Sequencer arbitration modes (set via sqr.set_arbitration(...)):
//   UVM_SEQ_ARB_FIFO          : round-robin FIFO (default)
//   UVM_SEQ_ARB_STRICT_FIFO   : highest priority, then FIFO
//   UVM_SEQ_ARB_WEIGHTED      : random weighted by priority
//
// Exclusive access inside a sequence body:
//   lock();   // waits in queue; blocks others until unlock()
//   grab();   // jumps to front immediately; blocks until ungrab()''', {2, 3, 7, 8}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'What happens when a virtual sequence starts on null without assigning its child sequencer handles first?',
                'code_file': 'vseq_null_sqr.sv',
                'code': '''vseq = fifo_reset_vseq::type_id::create("vseq");
// Forgot: vseq.fifo_sqr = env.fifo_agt.sqr;
// Forgot: vseq.rst_sqr  = env.rst_agt.sqr;
vseq.start(null);''',
                'focus': {2, 3, 4},
                'symptom': 'Simulation aborts immediately at time zero with a fatal null-handle check or null-object dereference when launching the first child sequence.',
                'root': 'Starting a virtual sequence on null leaves every manually declared sequencer reference uninitialized unless explicitly assigned before start.',
                'fix': 'Guard the entry of body with explicit null checks on every required sequencer handle and wire all handles in the test before starting.',
            },
            {
                'prompt': 'What deadlock occurs if two concurrent sequences call lock and one exits early via return without calling unlock?',
                'code_file': 'leaked_lock.sv',
                'code': '''task body();
  lock();
  if (abort_flag) return; // NEVER calls unlock()!
  unlock();
endtask''',
                'focus': {2, 3, 4},
                'symptom': 'Every other sequence waiting on that sequencer stalls indefinitely and the test hangs until simulator timeout.',
                'root': 'The sequencer grant table retains exclusive ownership until unlock or ungrab clears it; returning early bypasses cleanup.',
                'fix': 'Guarantee unlock runs on every exit path (never return between lock and unlock).',
            },
        ],
    },

    '05.02': {
        'problem': [
            'Sometimes a single test needs to insert a wait cycle, log custom telemetry, or corrupt one byte inside an existing driver without rewriting or subclassing the entire driver class. Subclassing for every minor hook explodes the inheritance tree when two independent features must combine.',
            'Callbacks attach zero, one, or multiple lightweight hook objects onto a specific driver or sequence instance at runtime without modifying or overriding the driver class itself.',
        ],
        'sv_limit_prose': [
            'Factory overrides replace exactly one whole class type at a time. Combining two independent test tweaks via inheritance forces a manual third subclass that merges both behaviors.',
        ],
        'diff': {
            'title': 'Driver Subclass Override vs. Composable Callback Hook',
            'sv_file': 'subclass_tweak.sv',
            'uvm_file': 'callback_hook.sv',
            'sv_code': '''// One-off subclass per tweak; hard to combine two
class stall_drv extends fifo_driver;
  // Duplicate drive logic just to add 1 stall
endclass
// Adding error + stall needs a 3rd merged class!''',
            'uvm_code': '''// Base driver registers hook once:
`uvm_register_cb(fifo_driver, fifo_drv_cb)
`uvm_do_callbacks(fifo_driver, fifo_drv_cb,
                  pre_drive(this, req))
// Test attaches any stack of hooks per instance:
uvm_callbacks#(fifo_driver, fifo_drv_cb)::add(
  env.fifo_agt.drv, cb);''',
            'notes': [
                {'label': '1. Driver stays untouched and un-subclassed', 'sv': [2, 3], 'uvm': [2, 3, 4]},
                {'label': '2. Multiple hooks stack cleanly per instance', 'sv': [5], 'uvm': [6, 7]},
            ],
        },
        'rules': [
            ('ind', 'Choose callbacks for small, stackable runtime hooks such as stall injection, error flipping, or telemetry inside a fixed driver; choose factory overrides when replacing an entire class hierarchy, transaction constraint policy, or component behavior.'),
            ('lib', 'Register the callback base type inside the host component using the callback registration macro, and invoke registered hooks explicitly at the chosen execution point.'),
            ('ind', 'Attach concrete callbacks in connect phase or start of simulation so the target driver handle is already constructed before registration.'),
            ('arch', 'Never scatter hidden side effects across dozens of global callbacks; document every hook point clearly because callbacks are invisible at the call site of the parent test.'),
        ],
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Decision matrix comparing callbacks against factory overrides.',
                'files': [
                    ('cb_vs_factory.sv', '''// Choose CALLBACKS when:
//   - Surgical hook inside a loop (inject stall, flip 1 bit, log)
//   - Two or more orthogonal tweaks must coexist on the same driver
//   - Zero desire to duplicate or subclass driver internals
//
// Choose FACTORY OVERRIDES when:
//   - Replacing an entire transaction class or constraint set
//   - Swapping a whole component implementation (e.g. BFM v2)''', {1, 2, 3, 6, 7, 8}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Exact Stage 05 callback registered on the FIFO driver and executed live across 48 transactions, injecting 12 stall cycles with zero driver subclassing.',
                'files': [
                    ('stage05_pkg.sv', STAGE05_PKG, {228, 241, 243, 318, 337, 814, 826, 849}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'The callback container stores a keyed queue of hook handles per host object instance and per type. Invoking the hook macro loops over every matching handle in insertion order, executing virtual methods cleanly even when zero callbacks are attached.',
                'files': [
                    ('xsim_cb_output.sv', '''// Observed Vivado Simulator v2025.2 output from fifo_cb_test:
//   [SB_OK] Checked 28 pushes, 28 pops (8 simul), 0 mismatches (flushed=0)
//   [CB_OK] Driver callback invoked 48 times (12 stall cycles injected)
//   [COV] Samples=48 Functional coverage = 100.00%
//   [SVA_OK] Concurrent SVA assertions passed 193 evaluations, 0 failures''', {3}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'What happens when a test calls callback add on a driver that forgot the callback registration macro?',
                'code_file': 'unregistered_cb.sv',
                'code': '''class fifo_driver extends uvm_driver #(fifo_txn);
  `uvm_component_utils(fifo_driver)
  // Missing: `uvm_register_cb(fifo_driver, fifo_drv_cb)
endclass''',
                'focus': {3},
                'symptom': 'The test compiles and runs, yet the callback counter stays at zero and no stall cycles are injected.',
                'root': 'Without the registration macro tying the driver type to the callback base type, the library emits a warning or skips dispatching attached hooks.',
                'fix': 'Declare the callback registration macro directly inside the host driver class alongside its component utility macro.',
            },
            {
                'prompt': 'Why does a registered and added callback still record zero invocations if the hook macro line is missing inside run phase?',
                'code_file': 'missing_do_cb.sv',
                'code': '''task run_phase(uvm_phase phase);
  seq_item_port.get_next_item(req);
  // Missing: `uvm_do_callbacks(...)
  drive_txn(req, rsp);
  seq_item_port.item_done(rsp);
endtask''',
                'focus': {3},
                'symptom': 'No warning or error fires, yet callback execution counts remain zero at check phase.',
                'root': 'Registering and adding a callback only populates the lookup queue; nothing executes unless the host explicitly dispatches the hook macro at the target line.',
                'fix': 'Invoke the callback dispatch macro at the exact point in the driver loop where hooks should execute, and assert non-zero hit counts inside negative-free callback tests.',
            },
        ],
    },

    '05.03': {
        'problem': [
            'Legacy tutorials split events, event pools, wait methods, data payloads, event callbacks, barriers, and heartbeats into thirteen tiny separate pages. In real verification benches, they all solve one compact problem: synchronizing concurrent threads that do not share a direct parent-child transaction stream.',
        ],
        'sv_limit_prose': [
            'Raw Verilog named events lose edge-triggered notifications whenever a waiter arrives one delta or one nanosecond after a trigger, carry no typed data payload, and provide no multi-thread barrier or liveness watchdog.',
        ],
        'diff': {
            'title': 'Raw Verilog Event vs. Pooled UVM Sync Primitives',
            'sv_file': 'raw_event.sv',
            'uvm_file': 'uvm_sync.sv',
            'sv_code': '''event rst_done; // no payload, no global lookup
// Thread A: -> rst_done; (at 176ns)
// Thread B: @rst_done;   (at 185ns -> HANG!)''',
            'uvm_code': '''uvm_event ev;
ev = uvm_event_pool::get_global_pool().get("rst");
ev.reset();
fork
  ev.wait_trigger(); // blocks BEFORE trigger fires
  begin /* reset */ ev.trigger(); end
join''',
            'notes': [
                {'label': '1. Global pool shares named handles across hierarchy', 'sv': [1], 'uvm': [2]},
                {'label': '2. Reset + concurrent wait avoids missed wakeup', 'sv': [2, 3], 'uvm': [3, 4, 5]},
            ],
        },
        'rules': [
            ('lib', 'Standard trigger waiting blocks until the next trigger event occurs after the call; persistent trigger waiting returns immediately only for a trigger occurring in the same time step, so arriving in a later time step still misses it.'),
            ('ind', 'Always reset a pooled event before launching a reset-and-wait fork so stale trigger state from an earlier cycle never releases a waiter prematurely.'),
            ('lib', 'A barrier blocks every participating thread until the exact configured participant threshold arrives, then releases all threads together.'),
            ('ind', 'Use a heartbeat monitor only as a coarse liveness watchdog checking that active components keep raising objections within a window; prefer driver handshake timeouts for tight cycle-level hang detection.'),
        ],
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'One unified cheat sheet covering event, event pool, data payload, event callback, barrier, and heartbeat.',
                'files': [
                    ('sync_primitives.sv', '''// 1. uvm_event + global pool (carry optional uvm_object payload):
uvm_event ev = uvm_event_pool::get_global_pool().get("reset_done");
ev.trigger(payload_obj);       // wake waiters (+ optional data)
ev.wait_trigger();             // waits for trigger AFTER entry
ev.wait_ptrigger();            // returns if triggered in SAME step
ev.add_callback(my_ev_cb);     // optional pre/post trigger hook

// 2. uvm_barrier (N threads sync at one checkpoint):
uvm_barrier b = new("b", 2);
b.wait_for();                  // blocks until 2nd thread arrives

// 3. uvm_heartbeat (flags hung components raising zero objections):
//   Requires an active uvm_callbacks_objection + window event''', {2, 3, 4, 5, 9, 10, 12}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Exact Stage 05 pooled reset event linking the environment reset watcher directly to the dual-agent virtual sequence.',
                'files': [
                    ('stage05_pkg.sv', STAGE05_PKG, {695, 738}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'During Stage 05 bring-up on Vivado Simulator, calling persistent wait after the reset sequence finished its post-idle delay missed the earlier rising-edge trigger by nine nanoseconds and hung forever. Resetting the event and blocking concurrently before the reset edge solved the race deterministically.',
                'files': [
                    ('event_race_trace.sv', '''// Real Stage 05 bring-up timing on Vivado XSIM 2025.2:
//   t = 176ns : posedge rst_n fires -> env calls reset_done_ev.trigger()
//   t = 185ns : mid_rst post-idle ends -> too late for wait_ptrigger()!
// Fix: ev.reset() BEFORE fork, then wait_trigger() in parallel branch.''', {2, 3, 4}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'Why did calling persistent trigger wait after a reset sequence returned still hang simulation?',
                'code_file': 'missed_ptrigger.sv',
                'code': '''mid_rst.start(rst_sqr);       // posedge rst_n fired @ 176ns, finished @ 185ns
reset_done_ev.wait_ptrigger(); // called @ 185ns -> misses 176ns trigger!''',
                'focus': {1, 2},
                'symptom': 'The test stalls right after reset releases even though the reset watcher executed trigger cleanly.',
                'root': 'Persistent trigger wait checks only the current simulation step unless the event remains on; because post-idle cycles elapsed after the rising edge, the waiter arrived nine nanoseconds late.',
                'fix': 'Call reset on the event before starting the reset sequence and launch wait trigger inside a concurrent fork branch so it is already blocked before the rising edge fires.',
            },
            {
                'prompt': 'What happens when a barrier is configured for three threads but only two threads ever reach it?',
                'code_file': 'barrier_deadlock.sv',
                'code': '''uvm_barrier b = new("b", 3); // waits for 3 callers
fork
  begin /* thread 1 */ b.wait_for(); end
  begin /* thread 2 */ b.wait_for(); end
join''',
                'focus': {1},
                'symptom': 'Both threads block permanently at the barrier call until simulator timeout.',
                'root': 'A barrier releases only when the arrival counter equals the configured threshold.',
                'fix': 'Set the barrier threshold strictly equal to the guaranteed number of participating threads or adjust it dynamically whenever an optional agent is passive.',
            },
        ],
    },

    '05.04': {
        'problem': [
            'Real silicon resets mid-traffic without waiting politely for the testbench to drain. If a driver leaves valid stuck high, a sequencer keeps waiting for an uncompleted item, or a scoreboard retains dead pre-reset bytes in its golden queue and analysis FIFO, every post-reset transaction fails falsely.',
            'At the same time, protocol invariants such as never asserting full and empty simultaneously, keeping occupancy within depth, clearing state on reset, and holding valid stable under backpressure belong in concurrent assertions routed directly into UVM error counts.',
        ],
        'sv_limit_prose': [
            'Checking invariants solely in procedural scoreboard code misses cycle-accurate pin violations during idle or backpressure windows, and unrouted assertion failures bypass regression summaries.',
        ],
        'diff': {
            'title': 'Unchecked Reset vs. Reset-Safe Driver + Flush + SVA',
            'sv_file': 'unsafe_rst.sv',
            'uvm_file': 'safe_rst_sva.sv',
            'sv_code': '''// Mid-sim reset leaves stale state & hung item:
@(negedge vif.rst_n);
// 1. Driver never calls item_done -> HANG
// 2. golden_q keeps dead pre-reset bytes!
// 3. No SVA checking pin invariants''',
            'uvm_code': '''// Race drive_txn against negedge rst_n
fork
  drive_txn(req, rsp);
  @(negedge vif.rst_n);
join_any
disable fork;
if (rsp.aborted) drive_idle();
seq_item_port.item_done(rsp); // balanced
sb.flush_on_reset(); // purge q & obs_fifo''',
            'notes': [
                {'label': '1. Abort pins to idle and balance item handshake', 'sv': [3], 'uvm': [2, 3, 4, 5, 6, 7, 8]},
                {'label': '2. Flush both golden queue and analysis FIFO', 'sv': [4], 'uvm': [9]},
            ],
        },
        'rules': [
            ('ind', 'On mid-simulation reset assertion, abort active pin driving, return valid and ready outputs to idle immediately, and still complete the active sequencer handshake so nothing deadlocks.'),
            ('ind', 'Flush both the scoreboard golden queue and any buffered analysis FIFO on reset before launching post-reset traffic.'),
            ('lib', 'Hold reset low from simulation start and guard active concurrent properties against non-one reset states so uninitialized startup edges never fire spurious assertion errors.'),
            ('ind', 'Route every concurrent assertion failure action directly into a UVM error macro so assertion failures increment regression error counts automatically.'),
        ],
        'stepper': {
            'title': 'Mid-Simulation Reset Recovery Sequence',
            'nodes': [
                ('rst', 'rst_agent', 10, 18, 86, 36),
                ('drv', 'fifo_driver', 126, 18, 92, 36),
                ('dut', 'sync_fifo', 248, 18, 82, 36),
                ('sva', 'fifo_if SVA', 346, 18, 66, 36),
                ('mon', 'fifo_monitor', 126, 110, 96, 36),
                ('sb', 'sb + obs_fifo', 260, 110, 120, 36),
            ],
            'wires': [
                ('w_rd', 'M 96 36 L 126 36'),
                ('w_dd', 'M 218 36 L 248 36'),
                ('w_ds', 'M 330 36 L 346 36'),
                ('w_dm', 'M 289 54 L 174 110'),
                ('w_ms', 'M 222 128 L 260 128'),
            ],
            'steps': [
                {'label': '1 · Pre-Reset Traffic Active', 'desc': 'The data agent fills the FIFO with live entries while the monitor forwards committed pushes into the analysis FIFO and golden queue.', 'nodes': ['drv', 'dut', 'mon', 'sb'], 'wires': ['w_dd', 'w_dm', 'w_ms'], 'log': 't < 130ns: FIFO non-empty; 8 golden entries tracked'},
                {'label': '2 · Reset Agent Asserts LOW', 'desc': 'The independent reset agent drives reset low mid-flight while the active push stream is still running.', 'nodes': ['rst', 'dut', 'sva'], 'wires': ['w_rd', 'w_dd', 'w_ds'], 'log': 't = 130ns: [RST_DRV] Asserting rst_n LOW for 4 cycles'},
                {'label': '3 · Driver Aborts & Idles Pins', 'desc': 'The driver catches the falling reset edge, cancels driving, forces valid and ready low, marks the response aborted, and completes the handshake cleanly.', 'nodes': ['drv'], 'wires': [], 'log': 't = 136ns: [DRV_RST] Pins idled, item aborted cleanly'},
                {'label': '4 · Scoreboard & FIFO Flushed', 'desc': 'The environment watcher flushes both the stale golden queue and buffered analysis FIFO before post-reset checking begins.', 'nodes': ['sb'], 'wires': [], 'log': 't = 137ns: [RST_FLUSH] Flushed 8 stale golden entries'},
                {'label': '5 · Recovery Burst & SVA Pass', 'desc': 'Reset releases, the pooled event wakes the virtual sequence, and a full post-reset burst passes with zero mismatches and zero assertion failures.', 'nodes': ['rst', 'drv', 'dut', 'sva', 'sb'], 'wires': ['w_rd', 'w_dd', 'w_ds', 'w_dm', 'w_ms'], 'log': 't = 685ns: SB_OK (flushed=8) + SVA_OK 190 evals, 0 fail'},
            ],
        },
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Concurrent interface assertions checking frozen FIFO invariants and routing failures into UVM error counts.',
                'files': [
                    ('fifo_if.sv', FIFO_IF, {56, 58, 62, 65, 67, 71, 74, 76, 80, 83, 85, 89, 92, 94, 98, 101}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean (Full Stage 05 Live Bundle)',
                'note': 'Complete Stage 05 multi-test bundle against the frozen synchronous FIFO RTL: dual agents, explicit-handle virtual sequence, callback hook, mid-sim reset flush, analysis FIFO, and concurrent SVA.',
                'files': [
                    ('fifo_if.sv', FIFO_IF, {30, 36, 58, 67, 76, 85, 94}),
                    ('stage05_pkg.sv', STAGE05_PKG, {318, 330, 474, 478, 752, 798, 806}),
                    ('tb_top.sv', TB_TOP, {32, 33}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Both Stage 05 tests run from one compiled Vivado snapshot. Notice how the reset test evaluates 56 coverage samples (8 pre-reset plus 48 post-reset) and discards exactly 8 stale golden entries, while the callback test records 48 invocations and 12 injected stall cycles.',
                'files': [
                    ('xsim_stage05_results.sv', '''// Observed Vivado XSIM 2025.2 results (single stage05_sim snapshot):
//   fifo_reset_test : [RST_FLUSH] 8 stale entries; SB_OK 28/28 (flushed=8);
//                     COV 100.00% (56 samples); SVA_OK 190 evals, 0 fail
//   fifo_cb_test    : CB_OK 48 hits (12 stalls); SB_OK 28/28 (flushed=0);
//                     COV 100.00% (48 samples); SVA_OK 193 evals, 0 fail''', {2, 3, 4, 5}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'Why does the sequencer hang permanently after a mid-simulation reset if the driver cancels driving without completing the item?',
                'code_file': 'hung_reset_seq.sv',
                'code': '''fork
  drive_txn(req, rsp);
  @(negedge vif.rst_n);
join_any
disable fork;
if (vif.rst_n !== 1'b1) continue; // SKIPS item_done!''',
                'focus': {6},
                'symptom': 'After reset releases, the next sequence hangs forever inside start item or finish item.',
                'root': 'Skipping completion leaves the driver-sequencer protocol locked on the aborted transaction.',
                'fix': 'Mark the response object aborted, idle all pins, and still invoke completion before looping back to wait for reset release.',
            },
            {
                'prompt': 'What scoreboard failure fires immediately after reset release if you reset counters but forget to delete the golden queue and flush the analysis FIFO?',
                'code_file': 'stale_sb_reset.sv',
                'code': '''function void flush_on_reset();
  push_cnt = 0; pop_cnt = 0;
  // Forgot: golden_q.delete(); obs_fifo.flush();
endfunction''',
                'focus': {3},
                'symptom': 'The very first post-reset pop compares against a dead byte pushed before reset and logs a burst of false mismatch errors, followed by leftover-item errors at end of test.',
                'root': 'Hardware reset clears memory pointers instantly while software queues and analysis FIFOs preserve old entries unless explicitly purged.',
                'fix': 'Delete the golden queue and flush the analysis FIFO on reset assertion before re-enabling post-reset stimulus.',
            },
        ],
    },
}
