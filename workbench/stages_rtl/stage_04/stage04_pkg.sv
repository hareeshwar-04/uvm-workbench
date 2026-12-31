`include "uvm_macros.svh"
package stage04_pkg;
  import uvm_pkg::*;

  typedef enum bit [1:0] {
    OP_PUSH     = 2'b00,
    OP_POP      = 2'b01,
    OP_PUSH_POP = 2'b10,
    OP_IDLE     = 2'b11
  } fifo_op_e;

  // -------------------------------------------------------------------------
  // Base Transaction (explicit do_* hooks, zero field macros)
  // -------------------------------------------------------------------------
  class fifo_txn extends uvm_sequence_item;
    rand fifo_op_e    op;
    rand logic [7:0]  data;
    rand int unsigned idle_cycles;

    logic [7:0]       pop_data;
    bit               full_seen;
    bit               empty_seen;
    bit               push_ok;
    bit               pop_ok;

    constraint c_idle { idle_cycles inside {[0:1]}; }
    constraint c_data_bounds {
      data dist {
        8'h00         := 20,
        8'hFF         := 20,
        [8'h01:8'h7F] := 30,
        [8'h80:8'hFE] := 30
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

    virtual function void do_print(uvm_printer printer);
      super.do_print(printer);
      printer.print_string("op", op.name());
      printer.print_field("data", data, 8, UVM_HEX);
      printer.print_field("pop_data", pop_data, 8, UVM_HEX);
    endfunction
  endclass

  // -------------------------------------------------------------------------
  // Derived Transaction for Factory Type Override (zero edits to env/agent/seq)
  // Overrides c_data_bounds cleanly so every created item carries corner bytes.
  // -------------------------------------------------------------------------
  class fifo_corner_txn extends fifo_txn;
    `uvm_object_utils(fifo_corner_txn)

    constraint c_data_bounds {
      data dist {
        8'h00 := 25,
        8'h5A := 25,
        8'hA5 := 25,
        8'hFF := 25
      };
    }

    function new(string name = "fifo_corner_txn");
      super.new(name);
    endfunction
  endclass

  // -------------------------------------------------------------------------
  // Structured Configuration Objects (replace scattered vif config_db lookups)
  // -------------------------------------------------------------------------
  class fifo_agent_cfg extends uvm_object;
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
    bit            has_scoreboard = 1'b1;
    bit            has_coverage   = 1'b1;

    function new(string name = "fifo_env_cfg");
      super.new(name);
    endfunction
  endclass

  typedef uvm_sequencer #(fifo_txn) fifo_sequencer;

  // -------------------------------------------------------------------------
  // Reusable Stimulus Sequence (explicit create -> start_item -> randomize -> finish_item)
  // -------------------------------------------------------------------------
  class fifo_burst_seq extends uvm_sequence #(fifo_txn);
    int unsigned fill_n  = 16;
    int unsigned pop_n   = 4;
    int unsigned simul_n = 8;
    int unsigned drain_n = 16;
    `uvm_object_utils(fifo_burst_seq)

    function new(string name = "fifo_burst_seq");
      super.new(name);
    endfunction

    task automatic send_op(input fifo_op_e kind, input string lbl);
      fifo_txn req, rsp;
      req = fifo_txn::type_id::create(lbl);
      start_item(req);
      if (!req.randomize() with { op == kind; idle_cycles == 0; }) begin
        `uvm_fatal("RAND", $sformatf("Randomize failed on %s", lbl))
      end
      finish_item(req);
      get_response(rsp);
    endtask

    task body();
      // 1. Fill FIFO to DEPTH=16 (observes empty->full transitions)
      for (int unsigned i = 0; i < fill_n; i++)  send_op(OP_PUSH,     $sformatf("fill_%0d", i));
      // 2. Pop 4 words so count=12, then issue 8 simultaneous push+pop transfers
      for (int unsigned i = 0; i < pop_n; i++)   send_op(OP_POP,      $sformatf("pop_%0d", i));
      for (int unsigned i = 0; i < simul_n; i++) send_op(OP_PUSH_POP, $sformatf("simul_%0d", i));
      // 3. Refill 4 words to reach full=1 again, then drain all 16 words
      for (int unsigned i = 0; i < pop_n; i++)   send_op(OP_PUSH,     $sformatf("refill_%0d", i));
      for (int unsigned i = 0; i < drain_n; i++) send_op(OP_POP,      $sformatf("drain_%0d", i));
    endtask
  endclass

  // -------------------------------------------------------------------------
  // Driver: consumes structured fifo_agent_cfg (no direct raw vif lookup)
  // -------------------------------------------------------------------------
  class fifo_driver extends uvm_driver #(fifo_txn);
    `uvm_component_utils(fifo_driver)

    fifo_agent_cfg  cfg;
    virtual fifo_if vif;

    function new(string name = "fifo_driver", uvm_component parent = null);
      super.new(name, parent);
    endfunction

    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      if (!uvm_config_db#(fifo_agent_cfg)::get(this, "", "cfg", cfg) || cfg.vif == null) begin
        `uvm_fatal("NO_CFG", "fifo_driver missing valid fifo_agent_cfg or vif")
      end
      vif = cfg.vif;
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
        if (waited >= cfg.max_wait_cycles) begin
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
  // Passive Monitor: consumes structured fifo_agent_cfg
  // -------------------------------------------------------------------------
  class fifo_monitor extends uvm_component;
    `uvm_component_utils(fifo_monitor)

    fifo_agent_cfg                cfg;
    virtual fifo_if               vif;
    uvm_analysis_port #(fifo_txn) ap;
    int unsigned                  seen_commits = 0;

    function new(string name = "fifo_monitor", uvm_component parent = null);
      super.new(name, parent);
      ap = new("ap", this);
    endfunction

    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      if (!uvm_config_db#(fifo_agent_cfg)::get(this, "", "cfg", cfg) || cfg.vif == null) begin
        `uvm_fatal("NO_CFG", "fifo_monitor missing valid fifo_agent_cfg or vif")
      end
      vif = cfg.vif;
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
  // Reusable Agent: Active/Passive gating + agent-level analysis port wrapper
  // -------------------------------------------------------------------------
  class fifo_agent extends uvm_agent;
    `uvm_component_utils(fifo_agent)

    fifo_agent_cfg                cfg;
    fifo_sequencer                sqr;
    fifo_driver                   drv;
    fifo_monitor                  mon;
    uvm_analysis_port #(fifo_txn) ap;

    function new(string name = "fifo_agent", uvm_component parent = null);
      super.new(name, parent);
      ap = new("ap", this);
    endfunction

    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      if (!uvm_config_db#(fifo_agent_cfg)::get(this, "", "cfg", cfg)) begin
        `uvm_fatal("NO_CFG", "fifo_agent missing fifo_agent_cfg")
      end
      is_active = cfg.is_active;

      mon = fifo_monitor::type_id::create("mon", this);
      uvm_config_db#(fifo_agent_cfg)::set(this, "mon", "cfg", cfg);

      if (is_active == UVM_ACTIVE) begin
        sqr = fifo_sequencer::type_id::create("sqr", this);
        drv = fifo_driver::type_id::create("drv", this);
        uvm_config_db#(fifo_agent_cfg)::set(this, "drv", "cfg", cfg);
      end
    endfunction

    function void connect_phase(uvm_phase phase);
      super.connect_phase(phase);
      // Forward monitor analysis port outward so env never peeks inside agent
      mon.ap.connect(this.ap);
      if (is_active == UVM_ACTIVE) begin
        drv.seq_item_port.connect(sqr.seq_item_export);
      end
    endfunction
  endclass

  // -------------------------------------------------------------------------
  // Golden Scoreboard (FWFT pop-before-push + observed history telemetry)
  // -------------------------------------------------------------------------
  class fifo_scoreboard extends uvm_component;
    `uvm_component_utils(fifo_scoreboard)

    uvm_analysis_imp #(fifo_txn, fifo_scoreboard) analysis_imp;
    logic [7:0]  golden_q[$];
    logic [7:0]  pushed_hist[$];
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
        pushed_hist.push_back(t.data);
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
  // Functional Coverage Subscriber
  // -------------------------------------------------------------------------
  class fifo_cov extends uvm_subscriber #(fifo_txn);
    `uvm_component_utils(fifo_cov)

    fifo_txn     sampled;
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
  // Reusable Environment: connects ONLY to agt.ap (never reaches into agt.mon)
  // -------------------------------------------------------------------------
  class fifo_env extends uvm_env;
    `uvm_component_utils(fifo_env)

    fifo_env_cfg    cfg;
    fifo_agent      agt;
    fifo_scoreboard sb;
    fifo_cov        cov;

    function new(string name = "fifo_env", uvm_component parent = null);
      super.new(name, parent);
    endfunction

    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      if (!uvm_config_db#(fifo_env_cfg)::get(this, "", "cfg", cfg) || cfg.agt_cfg == null) begin
        `uvm_fatal("NO_CFG", "fifo_env missing valid fifo_env_cfg or agt_cfg")
      end

      agt = fifo_agent::type_id::create("agt", this);
      uvm_config_db#(fifo_agent_cfg)::set(this, "agt", "cfg", cfg.agt_cfg);

      if (cfg.has_scoreboard) sb  = fifo_scoreboard::type_id::create("sb", this);
      if (cfg.has_coverage)   cov = fifo_cov::type_id::create("cov", this);
    endfunction

    function void connect_phase(uvm_phase phase);
      super.connect_phase(phase);
      if (cfg.has_scoreboard) agt.ap.connect(sb.analysis_imp);
      if (cfg.has_coverage)   agt.ap.connect(cov.analysis_export);
    endfunction
  endclass

  // -------------------------------------------------------------------------
  // Test 1: Base Active Test (structured cfg + test-owned objection + drain)
  // -------------------------------------------------------------------------
  class fifo_base_test extends uvm_test;
    `uvm_component_utils(fifo_base_test)

    fifo_env     env;
    fifo_env_cfg env_cfg;

    function new(string name = "fifo_base_test", uvm_component parent = null);
      super.new(name, parent);
    endfunction

    virtual function void configure_env();
      virtual fifo_if vif;
      if (!uvm_config_db#(virtual fifo_if)::get(this, "", "vif", vif)) begin
        `uvm_fatal("NO_VIF", "Test missing top-level 'vif' handle")
      end
      env_cfg = fifo_env_cfg::type_id::create("env_cfg");
      env_cfg.agt_cfg = fifo_agent_cfg::type_id::create("agt_cfg");
      env_cfg.agt_cfg.vif             = vif;
      env_cfg.agt_cfg.is_active       = UVM_ACTIVE;
      env_cfg.agt_cfg.max_wait_cycles = 32;
      env_cfg.has_scoreboard          = 1'b1;
      env_cfg.has_coverage            = 1'b1;
    endfunction

    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      configure_env();
      uvm_config_db#(fifo_env_cfg)::set(this, "env", "cfg", env_cfg);
      env = fifo_env::type_id::create("env", this);
    endfunction

    task run_phase(uvm_phase phase);
      fifo_burst_seq seq;
      phase.raise_objection(this);
      phase.phase_done.set_drain_time(this, 20);

      repeat (6) @(env_cfg.agt_cfg.vif.drv_cb);

      seq = fifo_burst_seq::type_id::create("seq");
      seq.start(env.agt.sqr);

      `uvm_info("DRAIN", $sformatf("Dropping objection @ %0t (20ns drain active)", $time), UVM_LOW)
      phase.drop_objection(this);
    endtask
  endclass

  // -------------------------------------------------------------------------
  // Test 2: Factory Type Override Test (zero edits to env, agent, or sequence)
  // -------------------------------------------------------------------------
  class fifo_override_test extends fifo_base_test;
    `uvm_component_utils(fifo_override_test)

    function new(string name = "fifo_override_test", uvm_component parent = null);
      super.new(name, parent);
    endfunction

    function void build_phase(uvm_phase phase);
      // MUST register override BEFORE super.build_phase creates child hierarchy
      fifo_txn::type_id::set_type_override(fifo_corner_txn::get_type());
      super.build_phase(phase);
    endfunction

    function void end_of_elaboration_phase(uvm_phase phase);
      super.end_of_elaboration_phase(phase);
      `uvm_info("FACTORY", "Printing live factory override table:", UVM_LOW)
      uvm_factory::get().print();
    endfunction

    function void check_phase(uvm_phase phase);
      int unsigned bad_bytes = 0;
      fifo_txn probe = fifo_txn::type_id::create("probe");
      super.check_phase(phase);

      if (probe.get_type_name() != "fifo_corner_txn") begin
        `uvm_error("OVR_FAIL", $sformatf("Expected fifo_corner_txn, got %s", probe.get_type_name()))
      end
      foreach (env.sb.pushed_hist[i]) begin
        logic [7:0] b = env.sb.pushed_hist[i];
        if (!(b inside {8'h00, 8'h5A, 8'hA5, 8'hFF})) bad_bytes++;
      end
      if (bad_bytes != 0 || env.sb.pushed_hist.size() == 0) begin
        `uvm_error("OVR_DATA", $sformatf("bad_bytes=%0d total=%0d", bad_bytes, env.sb.pushed_hist.size()))
      end else begin
        `uvm_info("OVR_OK", $sformatf("Factory override verified: %0d/%0d DUT-observed pushes in {00,5A,A5,FF}",
                                      env.sb.pushed_hist.size(), env.sb.pushed_hist.size()), UVM_LOW)
      end
    endfunction
  endclass

  // -------------------------------------------------------------------------
  // Test 3: Passive Mode Topology Check (no driver or sequencer created)
  // -------------------------------------------------------------------------
  class fifo_passive_test extends fifo_base_test;
    `uvm_component_utils(fifo_passive_test)

    function new(string name = "fifo_passive_test", uvm_component parent = null);
      super.new(name, parent);
    endfunction

    virtual function void configure_env();
      super.configure_env();
      env_cfg.agt_cfg.is_active = UVM_PASSIVE;
      env_cfg.has_scoreboard    = 1'b0;
      env_cfg.has_coverage      = 1'b0;
    endfunction

    function void end_of_elaboration_phase(uvm_phase phase);
      super.end_of_elaboration_phase(phase);
      if (env.agt.drv != null || env.agt.sqr != null || env.agt.mon == null ||
          env.sb != null || env.cov != null) begin
        `uvm_fatal("PASSIVE_FAIL", "Unexpected component built in UVM_PASSIVE mode")
      end
      `uvm_info("PASSIVE_OK", "UVM_PASSIVE verified: drv=null sqr=null mon=built sb=null cov=null", UVM_LOW)
    endfunction

    task run_phase(uvm_phase phase);
      phase.raise_objection(this);
      repeat (2) @(env_cfg.agt_cfg.vif.mon_cb);
      phase.drop_objection(this);
    endtask
  endclass
endpackage
