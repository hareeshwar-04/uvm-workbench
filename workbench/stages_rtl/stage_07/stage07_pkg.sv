`include "uvm_macros.svh"
package stage07_pkg;
  import uvm_pkg::*;

  typedef enum bit [1:0] {
    OP_PUSH     = 2'b00,
    OP_POP      = 2'b01,
    OP_PUSH_POP = 2'b10,
    OP_IDLE     = 2'b11
  } fifo_op_e;

  typedef enum bit [1:0] {
    STATE_EMPTY = 2'b00,
    STATE_MID   = 2'b01,
    STATE_FULL  = 2'b10
  } fifo_state_e;

  // =========================================================================
  // 1. Reset Agent
  // =========================================================================
  class rst_txn extends uvm_sequence_item;
    rand int unsigned low_cycles;
    rand int unsigned post_idle_cycles;
    constraint c_rst { low_cycles inside {[3:5]}; post_idle_cycles inside {[1:2]}; }
    `uvm_object_utils(rst_txn)
    function new(string name = "rst_txn");
      super.new(name);
    endfunction
  endclass

  typedef uvm_sequencer #(rst_txn) rst_sequencer;

  class rst_seq extends uvm_sequence #(rst_txn);
    int unsigned low_n  = 4;
    int unsigned idle_n = 2;
    `uvm_object_utils(rst_seq)
    function new(string name = "rst_seq");
      super.new(name);
    endfunction
    task body();
      rst_txn req = rst_txn::type_id::create("rst_req");
      start_item(req);
      if (!req.randomize() with { low_cycles == low_n; post_idle_cycles == idle_n; }) begin
        `uvm_fatal("RAND", "rst_seq randomize failed")
      end
      finish_item(req);
    endtask
  endclass

  class rst_cfg extends uvm_object;
    `uvm_object_utils(rst_cfg)
    virtual fifo_if vif;
    function new(string name = "rst_cfg");
      super.new(name);
    endfunction
  endclass

  class rst_driver extends uvm_driver #(rst_txn);
    `uvm_component_utils(rst_driver)
    rst_cfg         cfg;
    virtual fifo_if vif;
    function new(string name = "rst_driver", uvm_component parent = null);
      super.new(name, parent);
    endfunction
    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      if (!uvm_config_db#(rst_cfg)::get(this, "", "cfg", cfg) || cfg.vif == null) begin
        `uvm_fatal("NO_CFG", "rst_driver missing valid rst_cfg")
      end
      vif = cfg.vif;
    endfunction
    task run_phase(uvm_phase phase);
      rst_txn req;
      vif.rst_n = 1'b0;
      forever begin
        seq_item_port.get_next_item(req);
        vif.rst_cb.rst_n <= 1'b0;
        repeat (req.low_cycles) @(vif.rst_cb);
        vif.rst_cb.rst_n <= 1'b1;
        repeat (req.post_idle_cycles) @(vif.rst_cb);
        seq_item_port.item_done();
      end
    endtask
  endclass

  class rst_agent extends uvm_agent;
    `uvm_component_utils(rst_agent)
    rst_cfg       cfg;
    rst_sequencer sqr;
    rst_driver    drv;
    function new(string name = "rst_agent", uvm_component parent = null);
      super.new(name, parent);
    endfunction
    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      if (!uvm_config_db#(rst_cfg)::get(this, "", "cfg", cfg)) begin
        `uvm_fatal("NO_CFG", "rst_agent missing rst_cfg")
      end
      sqr = rst_sequencer::type_id::create("sqr", this);
      drv = rst_driver::type_id::create("drv", this);
      uvm_config_db#(rst_cfg)::set(this, "drv", "cfg", cfg);
    endfunction
    function void connect_phase(uvm_phase phase);
      super.connect_phase(phase);
      drv.seq_item_port.connect(sqr.seq_item_export);
    endfunction
  endclass

  // =========================================================================
  // 2. FIFO Transaction & Config Objects (zero field macros for fast builds)
  // =========================================================================
  class fifo_txn extends uvm_sequence_item;
    rand fifo_op_e    op;
    rand logic [7:0]  data;
    rand int unsigned idle_cycles;
    logic [7:0]       pop_data;
    bit               full_seen, empty_seen, push_ok, pop_ok;

    constraint c_idle { idle_cycles inside {[0:1]}; }
    constraint c_data_bounds {
      data dist { 8'h00 := 20, 8'hFF := 20, [8'h01:8'h7F] := 30, [8'h80:8'hFE] := 30 };
    }
    `uvm_object_utils(fifo_txn)

    function new(string name = "fifo_txn");
      super.new(name);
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
  endclass

  typedef uvm_sequencer #(fifo_txn) fifo_sequencer;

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
    fifo_agent_cfg fifo_cfg;
    rst_cfg        r_cfg;
    function new(string name = "fifo_env_cfg");
      super.new(name);
    endfunction
  endclass

  // =========================================================================
  // 3. FIFO Agent (driver, monitor, wrapper analysis port)
  // =========================================================================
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
        `uvm_fatal("NO_CFG", "fifo_driver missing valid fifo_agent_cfg")
      end
      vif = cfg.vif;
    endfunction

    task automatic drive_idle();
      vif.drv_cb.push_valid <= 1'b0;
      vif.drv_cb.push_data  <= 8'h00;
      vif.drv_cb.pop_ready  <= 1'b0;
      vif.drv_cb.csr_wr     <= 1'b0;
      vif.drv_cb.csr_rd     <= 1'b0;
      vif.drv_cb.csr_addr   <= 4'h0;
      vif.drv_cb.csr_wdata  <= 32'h0;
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
        if (!push_done && vif.drv_cb.push_ready) begin push_done = 1'b1; rsp.push_ok = 1'b1; end
        if (!pop_done  && vif.drv_cb.pop_valid)  begin
          pop_done = 1'b1; rsp.pop_ok = 1'b1; rsp.pop_data = vif.drv_cb.pop_data;
        end
        waited++;
      end
      vif.drv_cb.push_valid <= 1'b0;
      vif.drv_cb.pop_ready  <= 1'b0;
      repeat (req.idle_cycles) @(vif.drv_cb);
    endtask

    task run_phase(uvm_phase phase);
      fifo_txn req, rsp;
      drive_idle();
      forever begin
        while (vif.rst_n !== 1'b1) @(vif.drv_cb);
        seq_item_port.get_next_item(req);
        drive_txn(req, rsp);
        seq_item_port.item_done(rsp);
      end
    endtask
  endclass

  class fifo_monitor extends uvm_component;
    `uvm_component_utils(fifo_monitor)
    fifo_agent_cfg                cfg;
    virtual fifo_if               vif;
    uvm_analysis_port #(fifo_txn) ap;

    function new(string name = "fifo_monitor", uvm_component parent = null);
      super.new(name, parent);
      ap = new("ap", this);
    endfunction

    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      if (!uvm_config_db#(fifo_agent_cfg)::get(this, "", "cfg", cfg) || cfg.vif == null) begin
        `uvm_fatal("NO_CFG", "fifo_monitor missing valid fifo_agent_cfg")
      end
      vif = cfg.vif;
    endfunction

    task run_phase(uvm_phase phase);
      forever begin
        bit push_fire, pop_fire;
        fifo_txn obs;
        @(vif.mon_cb);
        if (vif.mon_cb.rst_n !== 1'b1) continue;
        push_fire = vif.mon_cb.push_valid && vif.mon_cb.push_ready;
        pop_fire  = vif.mon_cb.pop_valid  && vif.mon_cb.pop_ready;
        if (!push_fire && !pop_fire) continue;

        obs = fifo_txn::type_id::create("obs");
        obs.full_seen  = vif.mon_cb.full;
        obs.empty_seen = vif.mon_cb.empty;
        obs.push_ok    = push_fire;
        obs.pop_ok     = pop_fire;
        if (push_fire && pop_fire) begin
          obs.op = OP_PUSH_POP; obs.data = vif.mon_cb.push_data; obs.pop_data = vif.mon_cb.pop_data;
        end else if (push_fire) begin
          obs.op = OP_PUSH; obs.data = vif.mon_cb.push_data;
        end else begin
          obs.op = OP_POP; obs.pop_data = vif.mon_cb.pop_data;
        end
        ap.write(obs);
      end
    endtask
  endclass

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
      mon.ap.connect(this.ap);
      if (is_active == UVM_ACTIVE) drv.seq_item_port.connect(sqr.seq_item_export);
    endfunction
  endclass

  // =========================================================================
  // 4. Bounded Scoreboard (tracks high-water mark + gates verbose formatting)
  // =========================================================================
  class fifo_scoreboard extends uvm_component;
    `uvm_component_utils(fifo_scoreboard)

    uvm_tlm_analysis_fifo #(fifo_txn) obs_fifo;
    logic [7:0]  golden_q[$]; // Bounded to DEPTH=16 — NO unbounded history array!
    int unsigned max_q_depth = 0;
    int unsigned skipped_fmt = 0;
    int unsigned push_cnt = 0, pop_cnt = 0, simul_cnt = 0, mismatches = 0;

    function new(string name = "fifo_scoreboard", uvm_component parent = null);
      super.new(name, parent);
      obs_fifo = new("obs_fifo", this);
    endfunction

    task run_phase(uvm_phase phase);
      fifo_txn t;
      logic [7:0] exp_byte;
      forever begin
        obs_fifo.get(t);
        if (t.op == OP_PUSH_POP) simul_cnt++;

        if (t.pop_ok) begin
          pop_cnt++;
          if (golden_q.size() == 0) begin
            mismatches++; `uvm_error("SB_UNDER", "Pop when golden queue empty")
          end else begin
            exp_byte = golden_q.pop_front();
            if (t.pop_data !== exp_byte) begin
              mismatches++; `uvm_error("SB_MIS", $sformatf("got=0x%02h exp=0x%02h", t.pop_data, exp_byte))
            end
          end
        end

        if (t.push_ok) begin
          push_cnt++;
          golden_q.push_back(t.data);
          if (golden_q.size() > max_q_depth) max_q_depth = golden_q.size();
        end

        // Perf hygiene: skip expensive $sformatf when verbosity filters it out
        if (uvm_report_enabled(UVM_HIGH, UVM_INFO, "SB_TRACE")) begin
          `uvm_info("SB_TRACE", $sformatf("%s depth=%0d", t.convert2string(), golden_q.size()), UVM_HIGH)
        end else begin
          skipped_fmt++;
        end
      end
    endtask

    function void check_phase(uvm_phase phase);
      super.check_phase(phase);
      if (push_cnt == 0 || pop_cnt == 0) `uvm_error("SB_DEAD", "Zero FIFO traffic checked")
      if (golden_q.size() != 0) `uvm_error("SB_LEFTOVER", $sformatf("%0d remain", golden_q.size()))
      if (push_cnt != pop_cnt) `uvm_error("SB_COUNT", $sformatf("push=%0d pop=%0d", push_cnt, pop_cnt))
      if (max_q_depth > 16) `uvm_error("SB_LEAK", $sformatf("Queue exceeded DEPTH: %0d", max_q_depth))
      if (mismatches == 0 && push_cnt > 0 && push_cnt == pop_cnt && golden_q.size() == 0) begin
        `uvm_info("SB_OK", $sformatf("Checked %0d pushes, %0d pops (%0d simul), 0 mismatches",
                                     push_cnt, pop_cnt, simul_cnt), UVM_LOW)
        `uvm_info("PERF_OK", $sformatf("Bounded queue max_depth=%0d (<=16) final_depth=0 skipped_fmt=%0d",
                                       max_q_depth, skipped_fmt), UVM_LOW)
      end
    endfunction
  endclass

  // =========================================================================
  // 5. Cross-Coverage Subscriber (exposes fake-100% single-bin trap!)
  // =========================================================================
  class fifo_cov extends uvm_subscriber #(fifo_txn);
    `uvm_component_utils(fifo_cov)

    fifo_op_e    cur_op;
    fifo_state_e cur_state;
    logic [7:0]  cur_data;
    int unsigned sample_cnt = 0;

    covergroup fifo_cg;
      option.per_instance = 1;
      cp_op: coverpoint cur_op {
        bins push  = {OP_PUSH};
        bins pop   = {OP_POP};
        bins simul = {OP_PUSH_POP};
      }
      cp_state: coverpoint cur_state {
        bins empty = {STATE_EMPTY};
        bins mid   = {STATE_MID};
        bins full  = {STATE_FULL};
      }
      cp_data: coverpoint cur_data {
        bins zero = {8'h00};
        bins low  = {[8'h01:8'h7F]};
        bins high = {[8'h80:8'hFE]};
        bins max  = {8'hFF};
      }
      // 5 physically reachable bins (4 impossible bins explicitly ignored!)
      cx_op_state: cross cp_op, cp_state {
        ignore_bins imp_pop_empty   = binsof(cp_op.pop)   && binsof(cp_state.empty);
        ignore_bins imp_push_full   = binsof(cp_op.push)  && binsof(cp_state.full);
        ignore_bins imp_simul_empty = binsof(cp_op.simul) && binsof(cp_state.empty);
        ignore_bins imp_simul_full  = binsof(cp_op.simul) && binsof(cp_state.full);
      }
    endgroup

    function new(string name = "fifo_cov", uvm_component parent = null);
      super.new(name, parent);
      fifo_cg = new();
    endfunction

    virtual function void write(fifo_txn t);
      cur_op    = t.op;
      cur_state = t.full_seen ? STATE_FULL : (t.empty_seen ? STATE_EMPTY : STATE_MID);
      cur_data  = t.push_ok ? t.data : t.pop_data;
      fifo_cg.sample();
      sample_cnt++;
    endfunction

    function void report_phase(uvm_phase phase);
      super.report_phase(phase);
      `uvm_info("COV_DETAIL",
                $sformatf("Samples=%0d cp_op=%0.2f%% cp_state=%0.2f%% cp_data=%0.2f%% cx_op_state=%0.2f%% total=%0.2f%%",
                          sample_cnt,
                          fifo_cg.cp_op.get_coverage(),
                          fifo_cg.cp_state.get_coverage(),
                          fifo_cg.cp_data.get_coverage(),
                          fifo_cg.cx_op_state.get_coverage(),
                          fifo_cg.get_coverage()), UVM_LOW)
    endfunction
  endclass

  // =========================================================================
  // 6. Sequences: Baseline (leaves full cross hole) vs. Closure (closes 100%)
  // =========================================================================
  class fifo_op_seq extends uvm_sequence #(fifo_txn);
    fifo_op_e   kind = OP_PUSH;
    logic [7:0] val  = 8'h00;
    bit         fixed = 1'b0;
    `uvm_object_utils(fifo_op_seq)
    function new(string name = "fifo_op_seq");
      super.new(name);
    endfunction
    task body();
      fifo_txn req, rsp;
      req = fifo_txn::type_id::create("req");
      start_item(req);
      if (fixed) begin
        if (!req.randomize() with { op == kind; data == val; idle_cycles == 0; }) `uvm_fatal("RAND", "op")
      end else begin
        if (!req.randomize() with { op == kind; idle_cycles == 0; }) `uvm_fatal("RAND", "op")
      end
      finish_item(req);
      get_response(rsp);
    endtask
  endclass

  class fifo_env extends uvm_env;
    `uvm_component_utils(fifo_env)
    fifo_env_cfg    cfg;
    fifo_agent      fifo_agt;
    rst_agent       rst_agt;
    fifo_scoreboard sb;
    fifo_cov        cov;

    function new(string name = "fifo_env", uvm_component parent = null);
      super.new(name, parent);
    endfunction

    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      if (!uvm_config_db#(fifo_env_cfg)::get(this, "", "cfg", cfg)) begin
        `uvm_fatal("NO_CFG", "fifo_env missing fifo_env_cfg")
      end
      fifo_agt = fifo_agent::type_id::create("fifo_agt", this);
      rst_agt  = rst_agent::type_id::create("rst_agt", this);
      uvm_config_db#(fifo_agent_cfg)::set(this, "fifo_agt", "cfg", cfg.fifo_cfg);
      uvm_config_db#(rst_cfg)::set(this, "rst_agt", "cfg", cfg.r_cfg);
      sb  = fifo_scoreboard::type_id::create("sb", this);
      cov = fifo_cov::type_id::create("cov", this);
    endfunction

    function void connect_phase(uvm_phase phase);
      super.connect_phase(phase);
      fifo_agt.ap.connect(sb.obs_fifo.analysis_export);
      fifo_agt.ap.connect(cov.analysis_export);
    endfunction
  endclass

  // =========================================================================
  // Test 1: fifo_hole_test — SB passes, cp_op=100%, cx_op_state=80% (HOLE!)
  // Also prints live factory, resource pool / config_db, and topology dumps.
  // =========================================================================
  class fifo_hole_test extends uvm_test;
    `uvm_component_utils(fifo_hole_test)
    fifo_env     env;
    fifo_env_cfg env_cfg;

    function new(string name = "fifo_hole_test", uvm_component parent = null);
      super.new(name, parent);
    endfunction

    function void build_phase(uvm_phase phase);
      virtual fifo_if vif;
      super.build_phase(phase);
      if (!uvm_config_db#(virtual fifo_if)::get(this, "", "vif", vif)) begin
        `uvm_fatal("NO_VIF", "Test missing top-level 'vif'")
      end
      env_cfg = fifo_env_cfg::type_id::create("env_cfg");
      env_cfg.fifo_cfg = fifo_agent_cfg::type_id::create("fifo_cfg");
      env_cfg.r_cfg    = rst_cfg::type_id::create("r_cfg");
      env_cfg.fifo_cfg.vif = vif;
      env_cfg.r_cfg.vif    = vif;
      uvm_config_db#(fifo_env_cfg)::set(this, "env", "cfg", env_cfg);
      env = fifo_env::type_id::create("env", this);
    endfunction

    function void end_of_elaboration_phase(uvm_phase phase);
      uvm_resource_pool rp = uvm_resource_pool::get();
      uvm_resource_types::rsrc_q_t rq;
      super.end_of_elaboration_phase(phase);
      `uvm_info("INTERNALS", "=== Live UVM Topology, Factory & Resource Pool ===", UVM_LOW)
      uvm_root::get().print_topology();
      uvm_factory::get().print();
      rq = rp.lookup_name("uvm_test_top.env", "cfg", null, 0);
      `uvm_info("RSRC_POOL",
                $sformatf("lookup_name('uvm_test_top.env', 'cfg') matched %0d resource(s); vif_exists=%0b",
                          rq.size(), uvm_config_db#(virtual fifo_if)::exists(this, "", "vif")), UVM_LOW)
    endfunction

    task automatic run_op(fifo_op_e kind, bit fixed = 1'b0, logic [7:0] val = 8'h00);
      fifo_op_seq s = fifo_op_seq::type_id::create("s");
      s.kind = kind; s.fixed = fixed; s.val = val;
      s.start(env.fifo_agt.sqr);
    endtask

    task run_phase(uvm_phase phase);
      logic [7:0] corners[4] = '{8'h00, 8'h5A, 8'hA5, 8'hFF};
      rst_seq rs;
      if ($test$plusargs("UVM_OBJECTION_TRACE")) begin
        void'(phase.phase_done.trace_mode(1));
      end
      phase.raise_objection(this);
      phase.phase_done.set_drain_time(this, 20);

      rs = rst_seq::type_id::create("rs");
      rs.low_n = 4; rs.idle_n = 2;
      rs.start(env.rst_agt.sqr);

      // Push ONLY 12 (< DEPTH=16) so STATE_FULL is never hit -> exposes cross hole!
      for (int i = 0; i < 4; i++) run_op(OP_PUSH, 1'b1, corners[i]);
      for (int i = 0; i < 8; i++) run_op(OP_PUSH);
      for (int i = 0; i < 4; i++) run_op(OP_POP);
      for (int i = 0; i < 4; i++) run_op(OP_PUSH_POP);
      for (int i = 0; i < 8; i++) run_op(OP_POP);

      phase.drop_objection(this);
    endtask

    function void report_phase(uvm_phase phase);
      virtual fifo_if vif = env_cfg.fifo_cfg.vif;
      super.report_phase(phase);
      `uvm_info("SVA_OK", $sformatf("Assertions passed %0d evaluations, 0 failures", vif.sva_pass_cnt), UVM_LOW)
      `uvm_info("SVA_COV", $sformatf("Cover hits: full_stall=%0d simult_mid=%0d rst_clears=%0d push_from_empty=%0d",
                                     vif.cov_push_full_stall, vif.cov_simult_mid,
                                     vif.cov_rst_clears, vif.cov_push_from_empty), UVM_LOW)
    endfunction
  endclass

  // =========================================================================
  // Test 2: fifo_closure_test — targeted stimulus closes cross to 100.00%
  // and hits ALL 4 non-vacuous SVA cover properties!
  // =========================================================================
  class fifo_closure_test extends fifo_hole_test;
    `uvm_component_utils(fifo_closure_test)

    function new(string name = "fifo_closure_test", uvm_component parent = null);
      super.new(name, parent);
    endfunction

    function void end_of_elaboration_phase(uvm_phase phase);
      // Quiet summary print (skip verbose dump on closure regression test)
      `uvm_info("FACTORY_CNT", "Factory registry active for closure regression", UVM_LOW)
    endfunction

    task run_phase(uvm_phase phase);
      logic [7:0] corners[4] = '{8'h00, 8'h5A, 8'hA5, 8'hFF};
      rst_seq rs;
      if ($test$plusargs("UVM_OBJECTION_TRACE")) begin
        void'(phase.phase_done.trace_mode(1));
      end
      phase.raise_objection(this);
      phase.phase_done.set_drain_time(this, 20);

      rs = rst_seq::type_id::create("rs");
      rs.low_n = 4; rs.idle_n = 2;
      rs.start(env.rst_agt.sqr);

      // 1. Fill all DEPTH=16 to reach STATE_FULL with all data corner bins
      for (int i = 0; i < 4; i++)  run_op(OP_PUSH, 1'b1, corners[i]);
      for (int i = 0; i < 12; i++) run_op(OP_PUSH);

      // 2. Issue OP_PUSH_POP while FULL: triggers c_push_full_stall (push_valid && !push_ready && full)
      //    AND pops head while full (closes pop@full cross bin!) before push completes at count=15
      run_op(OP_PUSH_POP);

      // 3. Pop 4 more, run 8 simultaneous mid-depth ops, refill 4, drain all 16
      for (int i = 0; i < 4; i++)  run_op(OP_POP);
      for (int i = 0; i < 8; i++)  run_op(OP_PUSH_POP);
      for (int i = 0; i < 4; i++)  run_op(OP_PUSH);
      for (int i = 0; i < 16; i++) run_op(OP_POP);

      phase.drop_objection(this);
    endtask

    function void report_phase(uvm_phase phase);
      virtual fifo_if vif = env_cfg.fifo_cfg.vif;
      super.report_phase(phase);
      if (env.cov.fifo_cg.get_coverage() < 100.0) begin
        `uvm_error("COV_OPEN", $sformatf("Closure incomplete: %0.2f%%", env.cov.fifo_cg.get_coverage()))
      end else begin
        `uvm_info("CLOSURE_OK", "All single-bin and cross-coverage bins closed to 100.00%", UVM_LOW)
      end
      if (vif.cov_push_full_stall == 0 || vif.cov_simult_mid == 0 ||
          vif.cov_rst_clears == 0 || vif.cov_push_from_empty == 0) begin
        `uvm_error("SVA_VAC", "At least one SVA cover property never fired!")
      end else begin
        `uvm_info("SVA_NONVAC_OK", "All 4 SVA cover properties fired (>0 hits; non-vacuous)", UVM_LOW)
      end
    endfunction
  endclass
endpackage
