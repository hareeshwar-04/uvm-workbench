`include "uvm_macros.svh"
package stage03_pkg;
  import uvm_pkg::*;

  typedef enum bit [1:0] {
    OP_PUSH     = 2'b00,
    OP_POP      = 2'b01,
    OP_PUSH_POP = 2'b10,
    OP_IDLE     = 2'b11
  } fifo_op_e;

  // -------------------------------------------------------------------------
  // Transaction (explicit do_* hooks, zero field macros)
  // -------------------------------------------------------------------------
  class fifo_txn extends uvm_sequence_item;
    rand fifo_op_e    op;
    rand logic [7:0]  data;
    rand int unsigned idle_cycles;

    // Observed / response metadata
    logic [7:0]       pop_data;
    bit               full_seen;
    bit               empty_seen;
    bit               push_ok;
    bit               pop_ok;

    constraint c_idle { idle_cycles inside {[0:1]}; }
    constraint c_data_bounds {
      data dist {
        8'h00         := 10,
        8'hFF         := 10,
        [8'h01:8'h7F] := 40,
        [8'h80:8'hFE] := 40
      };
    }

    `uvm_object_utils(fifo_txn)

    function new(string name = "fifo_txn");
      super.new(name);
      pop_data   = 8'h00;
      full_seen  = 1'b0;
      empty_seen = 1'b0;
      push_ok    = 1'b0;
      pop_ok     = 1'b0;
    endfunction

    virtual function string convert2string();
      return $sformatf("op=%s push=0x%02h pop=0x%02h full=%0b empty=%0b",
                       op.name(), data, pop_data, full_seen, empty_seen);
    endfunction

    virtual function void do_copy(uvm_object rhs);
      fifo_txn rhs_;
      super.do_copy(rhs);
      if (!$cast(rhs_, rhs)) `uvm_fatal("CAST", "fifo_txn::do_copy cast failed")
      this.op          = rhs_.op;
      this.data        = rhs_.data;
      this.idle_cycles = rhs_.idle_cycles;
      this.pop_data    = rhs_.pop_data;
      this.full_seen   = rhs_.full_seen;
      this.empty_seen  = rhs_.empty_seen;
      this.push_ok     = rhs_.push_ok;
      this.pop_ok      = rhs_.pop_ok;
    endfunction

    virtual function bit do_compare(uvm_object rhs, uvm_comparer comparer);
      fifo_txn rhs_;
      if (!$cast(rhs_, rhs)) return 1'b0;
      return super.do_compare(rhs, comparer) &&
             (this.op          === rhs_.op)          &&
             (this.data        === rhs_.data)        &&
             (this.idle_cycles === rhs_.idle_cycles) &&
             (this.pop_data    === rhs_.pop_data)    &&
             (this.full_seen   === rhs_.full_seen)   &&
             (this.empty_seen  === rhs_.empty_seen)  &&
             (this.push_ok     === rhs_.push_ok)     &&
             (this.pop_ok      === rhs_.pop_ok);
    endfunction
  endclass

  typedef uvm_sequencer #(fifo_txn) fifo_sequencer;

  // -------------------------------------------------------------------------
  // Sequences (explicit create -> start_item -> checked randomize -> finish_item)
  // No aborted pushes: fill to DEPTH=16, run push+pop bursts, then drain to 0.
  // -------------------------------------------------------------------------
  class fifo_directed_push_seq extends uvm_sequence #(fifo_txn);
    logic [7:0] vals[$];
    `uvm_object_utils(fifo_directed_push_seq)

    function new(string name = "fifo_directed_push_seq");
      super.new(name);
    endfunction

    task body();
      fifo_txn req, rsp;
      foreach (vals[i]) begin
        req = fifo_txn::type_id::create($sformatf("dpush_%0d", i));
        start_item(req);
        if (!req.randomize() with { op == OP_PUSH; data == vals[i]; idle_cycles == 0; }) begin
          `uvm_fatal("RAND", "directed push randomize failed")
        end
        finish_item(req);
        get_response(rsp);
      end
    endtask
  endclass

  class fifo_simul_seq extends uvm_sequence #(fifo_txn);
    int unsigned num_ops = 8;
    `uvm_object_utils(fifo_simul_seq)

    function new(string name = "fifo_simul_seq");
      super.new(name);
    endfunction

    task body();
      fifo_txn req, rsp;
      for (int unsigned i = 0; i < num_ops; i++) begin
        req = fifo_txn::type_id::create($sformatf("simul_%0d", i));
        start_item(req);
        if (!req.randomize() with { op == OP_PUSH_POP; idle_cycles == 0; }) begin
          `uvm_fatal("RAND", "simul randomize failed")
        end
        finish_item(req);
        get_response(rsp);
      end
    endtask
  endclass

  class fifo_pop_seq extends uvm_sequence #(fifo_txn);
    int unsigned num_pops = 16;
    `uvm_object_utils(fifo_pop_seq)

    function new(string name = "fifo_pop_seq");
      super.new(name);
    endfunction

    task body();
      fifo_txn req, rsp;
      for (int unsigned i = 0; i < num_pops; i++) begin
        req = fifo_txn::type_id::create($sformatf("pop_%0d", i));
        start_item(req);
        if (!req.randomize() with { op == OP_POP; idle_cycles == 0; }) begin
          `uvm_fatal("RAND", "pop randomize failed")
        end
        finish_item(req);
        get_response(rsp);
      end
    endtask
  endclass

  // -------------------------------------------------------------------------
  // Driver (clocking-block driven valid/ready + cycle timeout)
  // -------------------------------------------------------------------------
  class fifo_driver extends uvm_driver #(fifo_txn);
    `uvm_component_utils(fifo_driver)

    virtual fifo_if vif;
    int unsigned max_wait_cycles = 32;

    function new(string name = "fifo_driver", uvm_component parent = null);
      super.new(name, parent);
    endfunction

    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      if (!uvm_config_db#(virtual fifo_if)::get(this, "", "vif", vif)) begin
        `uvm_fatal("NO_VIF", "fifo_driver missing 'vif'")
      end
    endfunction

    task automatic drive_reset();
      vif.drv_cb.rst_n      <= 1'b0;
      vif.drv_cb.push_valid <= 1'b0;
      vif.drv_cb.push_data  <= 8'h00;
      vif.drv_cb.pop_ready  <= 1'b0;
      vif.drv_cb.csr_wr     <= 1'b0;
      vif.drv_cb.csr_rd     <= 1'b0;
      vif.drv_cb.csr_addr   <= 4'h0;
      vif.drv_cb.csr_wdata  <= 32'h0;
      repeat (3) @(vif.drv_cb);
      vif.drv_cb.rst_n <= 1'b1;
      @(vif.drv_cb);
    endtask

    task automatic drive_txn(input fifo_txn req, output fifo_txn rsp);
      bit need_push = (req.op == OP_PUSH || req.op == OP_PUSH_POP);
      bit need_pop  = (req.op == OP_POP  || req.op == OP_PUSH_POP);
      bit push_done = !need_push;
      bit pop_done  = !need_pop;
      int unsigned waited = 0;

      rsp = fifo_txn::type_id::create("rsp");
      rsp.set_id_info(req);
      rsp.copy(req);

      while (!push_done || !pop_done) begin
        if (waited >= max_wait_cycles) begin
          `uvm_fatal("TIMEOUT", $sformatf("Handshake stalled on %s", req.convert2string()))
        end
        vif.drv_cb.push_valid <= !push_done;
        vif.drv_cb.push_data  <= req.data;
        vif.drv_cb.pop_ready  <= !pop_done;
        @(vif.drv_cb);
        if (!push_done && vif.drv_cb.push_ready) begin
          push_done   = 1'b1;
          rsp.push_ok = 1'b1;
        end
        if (!pop_done && vif.drv_cb.pop_valid) begin
          pop_done     = 1'b1;
          rsp.pop_ok   = 1'b1;
          rsp.pop_data = vif.drv_cb.pop_data;
        end
        waited++;
      end

      vif.drv_cb.push_valid <= 1'b0;
      vif.drv_cb.pop_ready  <= 1'b0;
      repeat (req.idle_cycles) @(vif.drv_cb);
    endtask

    task run_phase(uvm_phase phase);
      fifo_txn req, rsp;
      drive_reset();
      forever begin
        seq_item_port.get_next_item(req);
        drive_txn(req, rsp);
        seq_item_port.item_done(rsp);
      end
    endtask
  endclass

  // -------------------------------------------------------------------------
  // Passive Monitor: samples ONLY committed pin transfers via mon_cb
  // Always allocates a fresh fifo_txn per committed cycle before ap.write()
  // -------------------------------------------------------------------------
  class fifo_monitor extends uvm_component;
    `uvm_component_utils(fifo_monitor)

    virtual fifo_if              vif;
    uvm_analysis_port #(fifo_txn) ap;
    int unsigned                 seen_commits = 0;

    function new(string name = "fifo_monitor", uvm_component parent = null);
      super.new(name, parent);
      ap = new("ap", this);
    endfunction

    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      if (!uvm_config_db#(virtual fifo_if)::get(this, "", "vif", vif)) begin
        `uvm_fatal("NO_VIF", "fifo_monitor missing 'vif'")
      end
    endfunction

    task run_phase(uvm_phase phase);
      forever begin
        bit push_fire, pop_fire;
        fifo_txn obs;
        @(vif.mon_cb);
        if (!vif.mon_cb.rst_n) continue;

        push_fire = vif.mon_cb.push_valid && vif.mon_cb.push_ready;
        pop_fire  = vif.mon_cb.pop_valid  && vif.mon_cb.pop_ready;
        if (!push_fire && !pop_fire) continue;

        // Fresh object per committed transfer prevents subscriber handle aliasing
        obs = fifo_txn::type_id::create("obs");
        obs.full_seen  = vif.mon_cb.full;
        obs.empty_seen = vif.mon_cb.empty;
        obs.push_ok    = push_fire;
        obs.pop_ok     = pop_fire;

        if (push_fire && pop_fire) begin
          obs.op       = OP_PUSH_POP;
          obs.data     = vif.mon_cb.push_data;
          obs.pop_data = vif.mon_cb.pop_data;
        end else if (push_fire) begin
          obs.op       = OP_PUSH;
          obs.data     = vif.mon_cb.push_data;
        end else begin
          obs.op       = OP_POP;
          obs.pop_data = vif.mon_cb.pop_data;
        end

        seen_commits++;
        ap.write(obs);
      end
    endtask
  endclass

  // -------------------------------------------------------------------------
  // Golden Scoreboard: checks FWFT ordering + non-zero closure in check_phase
  // -------------------------------------------------------------------------
  class fifo_scoreboard extends uvm_component;
    `uvm_component_utils(fifo_scoreboard)

    uvm_analysis_imp #(fifo_txn, fifo_scoreboard) analysis_imp;
    logic [7:0]  golden_q[$];
    int unsigned push_cnt   = 0;
    int unsigned pop_cnt    = 0;
    int unsigned simul_cnt  = 0;
    int unsigned mismatches = 0;

    function new(string name = "fifo_scoreboard", uvm_component parent = null);
      super.new(name, parent);
      analysis_imp = new("analysis_imp", this);
    endfunction

    function void write(fifo_txn t);
      logic [7:0] exp_byte;

      if (t.op == OP_PUSH_POP) simul_cnt++;

      // Frozen FWFT contract: on simultaneous commit, pop reads existing head first
      if (t.pop_ok) begin
        pop_cnt++;
        if (golden_q.size() == 0) begin
          mismatches++;
          `uvm_error("SB_UNDER", "Observed pop commit when golden queue is empty")
        end else begin
          exp_byte = golden_q.pop_front();
          if (t.pop_data !== exp_byte) begin
            mismatches++;
            `uvm_error("SB_MIS", $sformatf("Mismatch: got=0x%02h exp=0x%02h", t.pop_data, exp_byte))
          end
        end
      end

      if (t.push_ok) begin
        push_cnt++;
        golden_q.push_back(t.data);
      end
    endfunction

    function void check_phase(uvm_phase phase);
      super.check_phase(phase);
      if (push_cnt == 0 || pop_cnt == 0) begin
        `uvm_error("SB_DEAD", $sformatf("Zero traffic checked: push=%0d pop=%0d", push_cnt, pop_cnt))
      end
      if (golden_q.size() != 0) begin
        `uvm_error("SB_LEFTOVER", $sformatf("Golden queue not drained: %0d items remain", golden_q.size()))
      end
      if (push_cnt != pop_cnt) begin
        `uvm_error("SB_COUNT", $sformatf("Count mismatch: push=%0d pop=%0d", push_cnt, pop_cnt))
      end
      if (mismatches == 0 && push_cnt > 0 && push_cnt == pop_cnt && golden_q.size() == 0) begin
        `uvm_info("SB_OK", $sformatf("Checked %0d pushes, %0d pops (%0d simul), 0 mismatches",
                                     push_cnt, pop_cnt, simul_cnt), UVM_LOW)
      end
    endfunction
  endclass

  // -------------------------------------------------------------------------
  // Functional Coverage Subscriber (uvm_subscriber fan-out target)
  // -------------------------------------------------------------------------
  class fifo_cov extends uvm_subscriber #(fifo_txn);
    `uvm_component_utils(fifo_cov)

    fifo_txn sampled;
    int unsigned sample_cnt = 0;

    covergroup fifo_cg;
      option.per_instance = 1;
      cp_op: coverpoint sampled.op {
        bins push  = {OP_PUSH};
        bins pop   = {OP_POP};
        bins simul = {OP_PUSH_POP};
      }
      cp_full: coverpoint sampled.full_seen {
        bins not_full = {1'b0};
        bins is_full  = {1'b1};
      }
      cp_empty: coverpoint sampled.empty_seen {
        bins not_empty = {1'b0};
        bins is_empty  = {1'b1};
      }
      cp_data: coverpoint (sampled.push_ok ? sampled.data : sampled.pop_data) {
        bins zero = {8'h00};
        bins low  = {[8'h01:8'h7F]};
        bins high = {[8'h80:8'hFE]};
        bins max  = {8'hFF};
      }
    endgroup

    function new(string name = "fifo_cov", uvm_component parent = null);
      super.new(name, parent);
      fifo_cg = new();
    endfunction

    virtual function void write(fifo_txn t);
      sampled = t;
      fifo_cg.sample();
      sample_cnt++;
    endfunction

    function void report_phase(uvm_phase phase);
      super.report_phase(phase);
      `uvm_info("COV", $sformatf("Samples=%0d Functional coverage = %0.2f%%",
                                 sample_cnt, fifo_cg.get_coverage()), UVM_LOW)
    endfunction
  endclass

  // -------------------------------------------------------------------------
  // Environment (Stage 03: direct instantiation of all components)
  // -------------------------------------------------------------------------
  class fifo_env extends uvm_env;
    `uvm_component_utils(fifo_env)

    fifo_sequencer  sqr;
    fifo_driver     drv;
    fifo_monitor    mon;
    fifo_scoreboard sb;
    fifo_cov        cov;

    function new(string name = "fifo_env", uvm_component parent = null);
      super.new(name, parent);
    endfunction

    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      sqr = fifo_sequencer::type_id::create("sqr", this);
      drv = fifo_driver::type_id::create("drv", this);
      mon = fifo_monitor::type_id::create("mon", this);
      sb  = fifo_scoreboard::type_id::create("sb", this);
      cov = fifo_cov::type_id::create("cov", this);
    endfunction

    function void connect_phase(uvm_phase phase);
      super.connect_phase(phase);
      drv.seq_item_port.connect(sqr.seq_item_export);
      // One-to-many analysis fan-out: monitor -> scoreboard AND coverage
      mon.ap.connect(sb.analysis_imp);
      mon.ap.connect(cov.analysis_export);
    endfunction
  endclass

  // -------------------------------------------------------------------------
  // Stage 03 Test: test-owned objection + drain time + full coverage closure
  // -------------------------------------------------------------------------
  class fifo_check_test extends uvm_test;
    `uvm_component_utils(fifo_check_test)

    fifo_env env;

    function new(string name = "fifo_check_test", uvm_component parent = null);
      super.new(name, parent);
    endfunction

    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      env = fifo_env::type_id::create("env", this);
    endfunction

    task run_phase(uvm_phase phase);
      fifo_directed_push_seq fill_s;
      fifo_simul_seq         simul_s;
      fifo_pop_seq           pop_s;

      phase.raise_objection(this);
      // Drain time lets the last committed transfer propagate cleanly before phase exit
      phase.phase_done.set_drain_time(this, 20);

      // Wait for driver reset release
      repeat (6) @(env.drv.vif.drv_cb);

      // 1. Fill exactly DEPTH=16 with corner bytes (0x00, 0xFF, low, high)
      fill_s = fifo_directed_push_seq::type_id::create("fill_s");
      fill_s.vals = '{8'h00, 8'h11, 8'h22, 8'h33, 8'h44, 8'h55, 8'h66, 8'h7F,
                      8'h80, 8'h99, 8'hAA, 8'hBB, 8'hCC, 8'hDD, 8'hEE, 8'hFF};
      fill_s.start(env.sqr);

      // 2. Pop 4 items so FIFO leaves full, then run 8 simultaneous push+pop ops
      pop_s = fifo_pop_seq::type_id::create("pop_s");
      pop_s.num_pops = 4;
      pop_s.start(env.sqr);

      simul_s = fifo_simul_seq::type_id::create("simul_s");
      simul_s.num_ops = 8;
      simul_s.start(env.sqr);

      // 3. Count is 12 after 8 simultaneous ops; push 4 more to reach full=1 again
      fill_s = fifo_directed_push_seq::type_id::create("refill_s");
      fill_s.vals = '{8'h01, 8'hFE, 8'h00, 8'hFF};
      fill_s.start(env.sqr);

      // 4. Pop all 16 remaining bytes cleanly (first pop observes full_seen=1!)
      pop_s = fifo_pop_seq::type_id::create("drain_s");
      pop_s.num_pops = 16;
      pop_s.start(env.sqr);

      `uvm_info("DRAIN", $sformatf("Dropping objection @ %0t (20ns drain active)", $time), UVM_LOW)
      phase.drop_objection(this);
    endtask

    function void report_phase(uvm_phase phase);
      super.report_phase(phase);
      `uvm_info("END_TIME", $sformatf("Report phase reached @ %0t", $time), UVM_LOW)
    endfunction
  endclass
endpackage
