"""Stage 02 lessons — The Stimulus Engine (Transactions, Sequences & Handshake).

Strict writing rules:
- Direct engineering English only; zero analogies.
- Zero inline SystemVerilog/UVM syntax inside narrative prose fields.
- Every Split diff line <= 56 chars for clean 1440px dual-rail rendering.
- No legacy OVM/UVM 1.0 macros; sync_fifo.sv strictly frozen.
"""

from pathlib import Path

BASE = Path('/home/hareeshwar/.gemini/antigravity/scratch/verificationguide-dark/workbench')
SYNC_FIFO = (BASE / 'rtl/sync_fifo.sv').read_text(encoding='utf-8')
FIFO_IF = (BASE / 'stages_rtl/stage_02/fifo_if.sv').read_text(encoding='utf-8')
STAGE02_PKG = (BASE / 'stages_rtl/stage_02/stage02_pkg.sv').read_text(encoding='utf-8')
TB_TOP = (BASE / 'stages_rtl/stage_02/tb_top.sv').read_text(encoding='utf-8')

STAGE_02_LESSONS = {
    '02.01': {
        'problem': [
            'In Stage 01, every push and pop was driven by hand-coded task calls directly inside the test. That works for nine directed bytes, but it collapses once you want constrained-random traffic with weighted boundary values, reusable error patterns, or clean deep copies for debugging.',
            'To decouple stimulus intent from pin timing, you first model one operation as a dedicated transaction class with constrained-random fields and explicit, fast copy, compare, print, and string hooks.',
        ],
        'sv_limit_prose': [
            'Legacy tutorials often wrap transaction fields in heavy automation macros. Those macros expand into opaque branching code that slows simulation and complicates stepping through mismatches. Explicit manual hooks keep execution fast, readable, and fully debuggable.',
        ],
        'diff': {
            'title': 'Field Automation Macros vs. Explicit Manual Hooks',
            'sv_file': 'macro_txn.sv',
            'uvm_file': 'manual_txn.sv',
            'sv_code': '''class old_txn extends uvm_sequence_item;
  rand logic [7:0] data;
  `uvm_object_utils_begin(old_txn)
    // Hidden bloat, slow runtime checks
    `uvm_field_int(data, UVM_ALL_ON)
  `uvm_object_utils_end
  function new(string name = "old_txn");
    super.new(name);
  endfunction
endclass''',
            'uvm_code': '''class fifo_txn extends uvm_sequence_item;
  rand logic [7:0] data;
  `uvm_object_utils(fifo_txn)
  function new(string name = "fifo_txn");
    super.new(name);
  endfunction
  function void do_copy(uvm_object rhs);
    fifo_txn rhs_;
    super.do_copy(rhs);
    if (!$cast(rhs_, rhs)) `uvm_fatal("CAST", "bad")
    this.data = rhs_.data;
  endfunction
endclass''',
            'notes': [
                {'label': '1. Plain registration macro avoids hidden code bloat', 'sv': [3, 5, 6], 'uvm': [3]},
                {'label': '2. Explicit chained copy with checked cast', 'sv': [4], 'uvm': [7, 9, 10, 11]},
            ],
        },
        'rules': [
            ('lib', 'Sequence items derive from the base sequence-item class and use a single-argument constructor because they are transient data objects.'),
            ('ind', 'Register only the plain object utility macro and write explicit copy, compare, print, and string-conversion hooks rather than field automation macros.'),
            ('lib', 'Every overridden copy, compare, and print hook must chain to the parent class implementation and verify the dynamic type cast before touching subclass fields.'),
            ('ind', 'Add weighted boundary constraints for edge values such as all zeros, all ones, full bursts, empty waits, and simultaneous push-and-pop cycles.'),
        ],
        'mod_note': 'Legacy Verification Guide pages place dozens of field automation macros inside every transaction. Production verification teams avoid them because they inflate compile times, execute runtime flag checks on every field, and hide simple assignment errors during interactive debug.',
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'A compact sequence item with weighted data constraints, checked cast inside copy, and a readable string helper.',
                'files': [
                    ('min_txn.sv', '''class min_txn extends uvm_sequence_item;
  rand logic [7:0] data;
  constraint c_bounds { data dist { 8'h00 := 5, 8'hFF := 5, [8'h01:8'hFE] := 90 }; }
  `uvm_object_utils(min_txn)

  function new(string name = "min_txn");
    super.new(name);
  endfunction

  virtual function string convert2string();
    return $sformatf("data=0x%02h", data);
  endfunction

  virtual function void do_copy(uvm_object rhs);
    min_txn rhs_;
    super.do_copy(rhs);
    if (!$cast(rhs_, rhs)) `uvm_fatal("CAST", "do_copy cast failed")
    this.data = rhs_.data;
  endfunction
endclass''', {3, 4, 14, 16, 17}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Full Stage 02 transaction including operation enum, boundary weights, non-randomized response fields, and verified copy, compare, and print hooks.',
                'files': [
                    ('stage02_pkg.sv', STAGE02_PKG, {15, 27, 43, 55, 71, 84}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Callers invoke copy, compare, clone, and print on the base class, never the internal hook names directly. Clone internally creates a fresh object through the factory and immediately invokes your copy hook, which is why our Stage 02 runtime self-check verifies clone, copy, and mutated-clone comparison together.',
                'files': [
                    ('hook_dispatch.sv', '''// Runtime self-check inside fifo_stim_test:
//   orig.clone()   -> factory create + do_copy(orig)
//   copied.copy(x) -> calls do_copy(x) directly
//   a.compare(b)   -> initializes comparer, calls do_compare(b)
//   a.print()      -> configures printer, calls do_print(printer)''', {2, 3, 4, 5}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'What happens if you add a new field to the transaction class and forget to copy it inside your manual copy hook?',
                'code_file': 'missed_field_copy.sv',
                'code': '''virtual function void do_copy(uvm_object rhs);
  fifo_txn rhs_;
  super.do_copy(rhs);
  if (!$cast(rhs_, rhs)) `uvm_fatal("CAST", "bad")
  this.op = rhs_.op;
  // Forgot this.data = rhs_.data;
endfunction''',
                'focus': {6},
                'symptom': 'Cloned and copied transactions silently carry zero or default values in the omitted field, causing phantom mismatches.',
                'root': 'Manual hooks only copy the fields you list explicitly; no compiler warning fires when a new field is skipped.',
                'fix': 'Update copy, compare, and print together every time you edit a transaction field, and keep a runtime clone-and-compare self-check enabled.',
            },
            {
                'prompt': 'What happens if your compare hook returns a match without casting and checking the incoming argument type?',
                'code_file': 'unchecked_compare.sv',
                'code': '''virtual function bit do_compare(uvm_object rhs, uvm_comparer comparer);
  fifo_txn rhs_;
  void'($cast(rhs_, rhs));
  return (this.data === rhs_.data);
endfunction''',
                'focus': {3},
                'symptom': 'Comparing against an unrelated object type crashes with a null handle dereference instead of cleanly reporting inequality.',
                'root': 'Ignoring the cast return value leaves the derived handle null when the runtime object type differs.',
                'fix': 'Return zero immediately whenever the cast fails, and chain to the parent compare method before checking subclass fields.',
            },
        ],
    },

    '02.02': {
        'problem': [
            'Once stimulus lives inside reusable scenarios, sequences need to generate transactions dynamically, constrain them per test goal, and wait until the driver accepts each item. Calling randomization directly inside a loop without synchronizing with the sequencer produces items out of order or violates late randomization timing.',
            'Old tutorials hide the sequence execution steps inside convenience macros. When a constraint fails or a handshake stalls, those macros obscure which exact step blocked.',
        ],
        'sv_limit_prose': [
            'Legacy convenience macros pack object creation, arbitration waiting, randomization, and completion waiting into one opaque line. Writing the four steps explicitly makes constraint checks and debug breakpoints immediate.',
        ],
        'diff': {
            'title': 'Hidden Convenience Macro vs. Explicit Sequence Steps',
            'sv_file': 'legacy_macro.sv',
            'uvm_file': 'explicit_seq.sv',
            'sv_code': '''task body();
  // Legacy macro hides 4 steps and
  // makes constraint debug opaque
  `uvm_do_with(req, {
    op == OP_PUSH;
    idle_cycles == 0;
  })
endtask''',
            'uvm_code': '''task body();
  fifo_txn req, rsp;
  req = fifo_txn::type_id::create("req");
  start_item(req);
  if (!req.randomize() with { op == OP_PUSH; })
    `uvm_fatal("RAND", "randomize failed")
  finish_item(req);
  get_response(rsp);
endtask''',
            'notes': [
                {'label': '1. Explicit factory creation before arbitration', 'sv': [4], 'uvm': [3, 4]},
                {'label': '2. Checked randomize after grant (late randomization)', 'sv': [5, 6], 'uvm': [5, 6, 7]},
            ],
        },
        'rules': [
            ('lib', 'A sequence is a transient data object parameterized on the transaction type whose stimulus runs inside its body task.'),
            ('ind', 'Always write explicit creation, start request, checked randomization, and finish request steps rather than hidden sequence convenience macros.'),
            ('ind', 'Always check the return value of every randomization call and raise a fatal error immediately if constraints become unsatisfiable.'),
            ('arch', 'Randomize after the start request returns so constraints can reflect the latest live simulation state right before the driver takes the item.'),
        ],
        'mod_note': 'Legacy Verification Guide sequences use convenience macros in dozens of examples. All convenience macros are banned in this workbench because they conceal late randomization, error checking, and handshake blocking points.',
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'A single explicit push sequence generating one constrained transaction and awaiting the driver response.',
                'files': [
                    ('one_push_seq.sv', '''class one_push_seq extends uvm_sequence #(fifo_txn);
  `uvm_object_utils(one_push_seq)
  function new(string name = "one_push_seq");
    super.new(name);
  endfunction
  task body();
    fifo_txn req, rsp;
    req = fifo_txn::type_id::create("req");
    start_item(req);
    if (!req.randomize() with { op == OP_PUSH; })
      `uvm_fatal("RAND", "randomize failed")
    finish_item(req);
    get_response(rsp);
  endtask
endclass''', {8, 9, 10, 12, 13}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Our three reusable Stage 02 sequences: full-backpressure fill, drain, and weighted randomized stress.',
                'files': [
                    ('stage02_pkg.sv', STAGE02_PKG, {98, 120, 141}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'Calling the start request blocks until the sequencer grants this sequence access based on its arbitration mode and the driver pulls an item. Randomizing between start and finish guarantees constraints evaluate at the exact cycle the item is handed over, not cycles earlier while waiting in queue.',
                'files': [
                    ('late_rand.sv', '''// Exact execution order on one transaction:
//   1. create()       -> allocate fresh fifo_txn
//   2. start_item()   -> wait for sequencer grant & driver pull
//   3. randomize()    -> solve constraints with fresh state
//   4. finish_item()  -> send handle, block until item_done()
//   5. get_response() -> pull rsp queued by item_done(rsp)''', {2, 3, 4, 5, 6}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'What happens if you pass conflicting inline constraints and omit checking the randomize return value?',
                'code_file': 'unchecked_rand.sv',
                'code': '''start_item(req);
req.randomize() with { idle_cycles == 5; }; // c_idle allows 0..2
finish_item(req);''',
                'focus': {2},
                'symptom': 'Randomization silently fails, leaving previous stale or zero values inside the transaction with zero error raised.',
                'root': 'In SystemVerilog, a failed randomize returns zero rather than aborting simulation.',
                'fix': 'Wrap every randomize call in a conditional check that reports a fatal error immediately when zero is returned.',
            },
            {
                'prompt': 'What happens if you call finish before start on a sequence item?',
                'code_file': 'bad_seq_order.sv',
                'code': '''req = fifo_txn::type_id::create("req");
finish_item(req);
start_item(req);''',
                'focus': {2, 3},
                'symptom': 'Simulation stops with a fatal runtime error reporting that finish was called before the sequencer granted the item.',
                'root': 'The internal sequence state machine requires a completed start request before handing the transaction to the driver.',
                'fix': 'Always execute creation, then start, then checked randomization, then finish in strict order.',
            },
        ],
    },

    '02.03': {
        'problem': [
            'The sequencer arbitrates competing sequences while the driver converts each accepted transaction into cycle-accurate valid and ready pin transitions on the frozen synchronous FIFO. If either side breaks the handshake contract, items vanish or simulation deadlocks permanently.',
            'On real interfaces, the driver must also hold valid and data unchanged across every stalled backpressure cycle, sample ready safely without clock races, and protect itself from infinite waits with a cycle timeout.',
        ],
        'sv_limit_prose': [
            'Driving interface signals directly from an unstructured loop invites sampling races at the clock edge and mixes stimulus generation with pin timing. A clocking block inside the interface plus the blocking sequencer-driver handshake cleanly separates both concerns.',
        ],
        'diff': {
            'title': 'Raw Signal Drive vs. Clocking-Block Valid/Ready Handshake',
            'sv_file': 'racy_drive.sv',
            'uvm_file': 'clean_drv.sv',
            'sv_code': '''task drive_push(logic [7:0] d);
  // Race: drives at posedge, ignores full!
  vif.push_valid = 1'b1;
  vif.push_data  = d;
  @(posedge vif.clk);
  vif.push_valid = 1'b0; // drops item if full
endtask''',
            'uvm_code': '''task drive_push(logic [7:0] d);
  vif.drv_cb.push_valid <= 1'b1;
  vif.drv_cb.push_data  <= d;
  do begin
    @(vif.drv_cb); // sample pre-edge ready
  end while (!vif.drv_cb.push_ready);
  vif.drv_cb.push_valid <= 1'b0;
endtask''',
            'notes': [
                {'label': '1. Drops push when full vs. holds valid/data until ready', 'sv': [5, 6], 'uvm': [4, 5, 6]},
                {'label': '2. Blocking write race vs. clocking-block skew', 'sv': [3, 4], 'uvm': [2, 3]},
            ],
        },
        'rules': [
            ('lib', 'The base sequencer and base driver already declare matching sequence-item export and port endpoints; the parent connects them during the connect phase.'),
            ('ind', 'Drive valid and data via a clocking block and keep both stable until ready is sampled high on the clock edge.'),
            ('lib', 'In the blocking loop, every item pulled by get-next-item must finish with a matching item-done call before the driver can pull the next item.'),
            ('ind', 'Add a cycle-timeout guard inside wait loops so a broken ready signal reports a clear diagnostic instead of hanging the simulator indefinitely.'),
        ],
        'stepper': {
            'title': 'Blocking Sequencer–Driver–DUT Handshake',
            'nodes': [
                ('seq', 'fifo_seq', 14, 24, 92, 38),
                ('sqr', 'fifo_sqr', 146, 24, 94, 38),
                ('drv', 'fifo_drv', 280, 24, 96, 38),
                ('cb', 'drv_cb (vif)', 146, 102, 114, 38),
                ('dut', 'sync_fifo', 290, 102, 110, 38),
            ],
            'wires': [
                ('w_ss', 'M 106 43 L 146 43'),
                ('w_sd', 'M 240 43 L 280 43'),
                ('w_dc', 'M 328 62 L 203 102'),
                ('w_cd', 'M 260 121 L 290 121'),
            ],
            'steps': [
                {'label': 'Step 1 · Sequence calls start_item', 'desc': 'The sequence allocates a transaction and waits for sequencer arbitration grant.', 'nodes': ['seq', 'sqr'], 'wires': ['w_ss'], 'log': 'seq -> sqr: start_item(req) [blocks]'},
                {'label': 'Step 2 · Driver calls get_next_item', 'desc': 'The driver requests the next transaction. Now the sequencer unblocks the sequence.', 'nodes': ['sqr', 'drv'], 'wires': ['w_sd'], 'log': 'drv -> sqr: get_next_item(req)'},
                {'label': 'Step 3 · Sequence randomizes & calls finish_item', 'desc': 'The sequence solves constraints with fresh state and hands the object pointer to the driver.', 'nodes': ['seq', 'sqr', 'drv'], 'wires': ['w_ss', 'w_sd'], 'log': 'seq: randomize ok -> finish_item(req) [blocks]'},
                {'label': 'Step 4 · Driver holds valid/data until ready', 'desc': 'The driver updates signals through the clocking block and holds them steady across any backpressure cycles.', 'nodes': ['drv', 'cb', 'dut'], 'wires': ['w_dc', 'w_cd'], 'log': 'drv_cb: hold valid & data until push_ready==1'},
                {'label': 'Step 5 · Driver calls item_done(rsp)', 'desc': 'The driver signals completion and returns a response object; both sides unblock for the next item.', 'nodes': ['drv', 'sqr', 'seq'], 'wires': ['w_sd', 'w_ss'], 'log': 'drv -> sqr: item_done(rsp) -> seq get_response()'},
            ],
        },
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'The non-blocking alternative when a driver must drive idle bus patterns whenever no sequence item is waiting.',
                'files': [
                    ('try_next_item_slice.sv', '''forever begin
  seq_item_port.try_next_item(req);
  if (req == null) begin
    // No pending sequence item: drive idle cycle
    vif.drv_cb.push_valid <= 1'b0;
    vif.drv_cb.pop_ready  <= 1'b0;
    @(vif.drv_cb);
  end else begin
    drive_txn(req, rsp);
    seq_item_port.item_done(rsp);
  end
end''', {2, 3, 9, 10}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean (Full Stage 02 Bundle)',
                'note': 'Complete Stage 02 bundle using the frozen synchronous FIFO DUT, driver clocking block, manual transaction hooks with runtime self-check, full-backpressure fill, drain, and weighted randomized stress.',
                'files': [
                    ('fifo_if.sv', FIFO_IF, {27, 28, 29, 30, 31}),
                    ('stage02_pkg.sv', STAGE02_PKG, {168, 204, 217, 224, 240, 263, 264, 265}),
                    ('tb_top.sv', TB_TOP, {31}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'When an item finishes with a response argument, the sequencer copies the sequence and transaction identifiers and pushes the response into the calling sequence response queue. That queue defaults to depth eight — if a driver returns responses and the sequence never drains them, the sequencer logs a response-queue overflow error.',
                'files': [
                    ('rsp_queue_note.sv', '''// Response hygiene options:
//   A) Return item_done(rsp) AND call get_response(rsp) in sequence
//   B) Return bare item_done() when the sequence needs no response
//   C) Copy identifiers first: rsp.set_id_info(req)''', {2, 3, 4}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'What happens if the driver finishes driving pins but forgets to call item-done?',
                'code_file': 'missing_item_done.sv',
                'code': '''forever begin
  seq_item_port.get_next_item(req);
  drive_txn(req, rsp);
  // Forgot seq_item_port.item_done(rsp);
end''',
                'focus': {4},
                'symptom': 'Simulation stops progressing cleanly after the very first transaction; the second pull triggers a fatal protocol violation or permanent hang.',
                'root': 'The sequence remains blocked inside its finish call waiting for completion, and calling get-next-item twice without item-done breaks the sequencer handshake state.',
                'fix': 'Always pair every pull call with exactly one completion call before looping back.',
            },
            {
                'prompt': 'What happens when the driver passes back a response object without calling set-id-info first?',
                'code_file': 'missing_id_info.sv',
                'code': '''rsp = fifo_txn::type_id::create("rsp");
rsp.copy(req);
// Missing rsp.set_id_info(req);
seq_item_port.item_done(rsp);''',
                'focus': {3},
                'symptom': 'The sequencer fails to route the response to the waiting sequence and reports an invalid sequence identifier error.',
                'root': 'A freshly created response object lacks the internal sequence and transaction identifiers assigned to the original request.',
                'fix': 'Copy the routing metadata from the request handle before returning the response.',
            },
        ],
    },

    '02.04': {
        'problem': [
            'Most hard-to-find stimulus bugs do not crash compilation. A sequence quietly reuses one handle and overwrites an in-flight transaction before the driver finishes toggling pins, a driver deadlocks against a full FIFO with no pop scheduled, or an overflowing response queue breaks a long stress run.',
            'Recognizing these three failure modes early saves hours of waveform debugging before you add passive monitors and scoreboards in Stage 03.',
        ],
        'sv_limit_prose': [
            'SystemVerilog class variables store object handles, not independent value copies. Reusing one allocated object across loop iterations mutates the exact memory currently held by the driver.',
        ],
        'diff': {
            'title': 'Reused Handle Aliasing vs. Fresh Per-Item Allocation',
            'sv_file': 'aliased_handle.sv',
            'uvm_file': 'fresh_alloc.sv',
            'sv_code': '''fifo_txn req = fifo_txn::type_id::create("req");
for (int i = 0; i < 4; i++) begin
  start_item(req);
  if (!req.randomize()) `uvm_fatal("R", "fail")
  finish_item(req); // overwrites same object!
end''',
            'uvm_code': '''for (int i = 0; i < 4; i++) begin
  fifo_txn req;
  req = fifo_txn::type_id::create($sformatf("t%0d", i));
  start_item(req);
  if (!req.randomize()) `uvm_fatal("R", "fail")
  finish_item(req); // unique object per transfer
end''',
            'notes': [
                {'label': '1. Same handle mutated each loop vs. fresh allocation', 'sv': [1, 5], 'uvm': [2, 3]},
                {'label': '2. Unique instance names aid debug log tracing', 'sv': [1], 'uvm': [3]},
            ],
        },
        'rules': [
            ('ind', 'Allocate a fresh transaction object inside the loop body for every iteration so previously handed-off handles are never mutated in flight.'),
            ('ind', 'Treat the request handle as read-only inside the driver and allocate a separate response object when returning read data or status.'),
            ('arch', 'Pair full-push tests with drain or simultaneous pop traffic — or include a bounded backpressure wait guard — so valid-ready stalls never masquerade as hangs.'),
            ('lib', 'Match every returned response with a consumer read inside the sequence to prevent response-queue overflow errors.'),
        ],
        'levels': [
            {
                'label': 'Level 1 · Minimal Slice',
                'note': 'Demonstrating how mutating a cloned handle never alters the original transaction when copy hooks are written properly.',
                'files': [
                    ('alias_check.sv', '''// Verified pattern used in stage02_pkg::verify_txn_hooks():
base_h = orig.clone();
if (!$cast(cloned, base_h)) `uvm_fatal("CAST", "clone cast failed")
cloned.data = orig.data ^ 8'hFF;
if (cloned.compare(orig)) `uvm_fatal("ALIAS", "handles share storage!")''', {2, 4, 5}),
                ],
            },
            {
                'label': 'Level 2 · Industry-Clean',
                'note': 'Full Stage 02 test running hook self-checks, full backpressure recovery, drain, and weighted randomized stress.',
                'files': [
                    ('stage02_pkg.sv', STAGE02_PKG, {289, 315, 323, 330, 336}),
                ],
            },
            {
                'label': 'Level 3 · Under the Hood',
                'note': 'The sequencer passes only a handle reference between the sequence and driver without performing a deep copy. When the sequence re-randomizes the same handle on the next iteration before a queued consumer finishes inspecting it, both sides silently see the newest field values.',
                'files': [
                    ('handle_lifetime.sv', '''// Safe ownership timeline:
//   Sequence allocates req  -> owns req until finish_item()
//   Driver receives req     -> reads req fields only
//   Driver allocates rsp    -> copies req + response metadata
//   Sequence reads rsp      -> inspects status, lets GC reclaim''', {2, 3, 4, 5}),
                ],
            },
        ],
        'debug': [
            {
                'prompt': 'Why does every transaction logged by a driver look identical to the very last generated packet?',
                'code_file': 'same_handle_bug.sv',
                'code': '''fifo_txn req = fifo_txn::type_id::create("req");
repeat (8) begin
  start_item(req);
  if (!req.randomize()) `uvm_fatal("R", "fail")
  finish_item(req);
end''',
                'focus': {1, 4},
                'symptom': 'Queued copies or delayed consumers print identical data values matching the final iteration across all eight entries.',
                'root': 'Allocating the object once outside the loop causes every iteration to overwrite the same underlying memory referenced by stored handles.',
                'fix': 'Move the factory creation call inside the loop body so each transaction owns distinct storage.',
            },
            {
                'prompt': 'What happens after nine transactions when the driver returns responses but the sequence never calls get-response?',
                'code_file': 'rsp_overflow.sv',
                'code': '''// Driver calls seq_item_port.item_done(rsp);
// Sequence omits get_response(rsp);
repeat (12) begin
  req = fifo_txn::type_id::create("req");
  start_item(req);
  if (!req.randomize()) `uvm_fatal("R", "fail")
  finish_item(req);
end''',
                'focus': {1, 2},
                'symptom': 'The simulator emits a response-queue overflow error once the default eight-entry queue fills up and drops new responses.',
                'root': 'Unconsumed responses accumulate inside the internal sequence queue until its fixed bound overflows.',
                'fix': 'Either drain every response inside the sequence loop or switch the driver to bare completion when no response payload is needed.',
            },
        ],
    },
}
