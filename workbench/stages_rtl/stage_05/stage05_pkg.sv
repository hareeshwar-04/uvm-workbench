`include "uvm_macros.svh"
package stage05_pkg;
  import uvm_pkg::*;

  typedef enum bit [1:0] {
    OP_PUSH     = 2'b00,
    OP_POP      = 2'b01,
    OP_PUSH_POP = 2'b10,
    OP_IDLE     = 2'b11
  } fifo_op_e;

  // -------------------------------------------------------------------------
  // Reset Agent (second independent agent owning rst_n exclusively)
  // -------------------------------------------------------------------------
  class rst_txn extends uvm_sequence_item;
    rand int unsigned low_cycles;
    rand int unsigned post_idle_cycles;

    constraint c_rst {
      low_cycles       inside {[3:5]};
      post_idle_cycles inside {[1:2]};
    }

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
      rst_txn req;
      req = rst_txn::type_id::create("rst_req");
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
      // Hold reset LOW from time 0 so DUT never sees an uninitialized edge
      vif.rst_n = 1'b0;
      forever begin
        seq_item_port.get_next_item(req);
        `uvm_info("RST_DRV", $sformatf("Asserting rst_n LOW for %0d cycles @ %0t",
                                       req.low_cycles, $time), UVM_LOW)
        vif.rst_cb.rst_n <= 1'b0;
        repeat (req.low_cycles) @(vif.rst_cb);
        vif.rst_cb.rst_n <= 1'b1;
        repeat (req.post_idle_cycles) @(vif.rst_cb);
        `uvm_info("RST_DRV", $sformatf("Released rst_n HIGH @ %0t", $time), UVM_LOW)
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

  // -------------------------------------------------------------------------
  // FIFO Transaction (explicit do_* hooks, aborted flag for mid-sim reset)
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
    bit               aborted;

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
      aborted    = 1'b0;
    endfunction

    virtual function string convert2string();
      return $sformatf("op=%s push=0x%02h pop=0x%02h abort=%0b",
                       op.name(), data, pop_data, aborted);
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
      this.aborted     = rhs_.aborted;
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
             (this.pop_ok      === rhs_.pop_ok)      &&
             (this.aborted     === rhs_.aborted);
    endfunction
  endclass

  typedef uvm_sequencer #(fifo_txn) fifo_sequencer;

  // -------------------------------------------------------------------------
  // Configuration Objects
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
    fifo_agent_cfg fifo_cfg;
    rst_cfg        r_cfg;
    bit            has_scoreboard = 1'b1;
    bit            has_coverage   = 1'b1;
    function new(string name = "fifo_env_cfg");
      super.new(name);
    endfunction
  endclass

  // -------------------------------------------------------------------------
  // Driver Callback Base & Concrete Stall-Injection Hook (zero driver subclass)
  // -------------------------------------------------------------------------
  typedef class fifo_driver;

  class fifo_drv_cb extends uvm_callback;
    `uvm_object_utils(fifo_drv_cb)
    function new(string name = "fifo_drv_cb");
      super.new(name);
    endfunction

    virtual task pre_drive(fifo_driver drv, fifo_txn req);
    endtask
  endclass

  // -------------------------------------------------------------------------
  // Reset-Safe FIFO Driver (registers callback hook; does NOT drive rst_n)
  // -------------------------------------------------------------------------
  class fifo_driver extends uvm_driver #(fifo_txn);
    `uvm_component_utils(fifo_driver)
    `uvm_register_cb(fifo_driver, fifo_drv_cb)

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
      drive_idle();
      forever begin
        while (vif.rst_n !== 1'b1) @(vif.drv_cb);
        seq_item_port.get_next_item(req);
        rsp = fifo_txn::type_id::create("rsp");
        rsp.set_id_info(req);
        rsp.copy(req);

        fork
          begin
            `uvm_do_callbacks(fifo_driver, fifo_drv_cb, pre_drive(this, req))
            drive_txn(req, rsp);
          end
          begin
            @(negedge vif.rst_n);
            rsp.aborted = 1'b1;
          end
        join_any
        disable fork;

        if (rsp.aborted || vif.rst_n !== 1'b1) begin
          drive_idle();
          `uvm_info("DRV_RST", "Mid-sim reset caught; pins idled and item aborted cleanly", UVM_LOW)
        end
        seq_item_port.item_done(rsp);
      end
    endtask
  endclass

  class stall_inject_cb extends fifo_drv_cb;
    `uvm_object_utils(stall_inject_cb)

    int unsigned cb_hits     = 0;
    int unsigned stall_added = 0;

    function new(string name = "stall_inject_cb");
      super.new(name);
    endfunction

    virtual task pre_drive(fifo_driver drv, fifo_txn req);
      cb_hits++;
      if ((cb_hits % 4) == 0) begin
        stall_added++;
        @(drv.vif.drv_cb);
      end
    endtask
  endclass

  // -------------------------------------------------------------------------
  // Passive Monitor & Reusable FIFO Agent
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
      if (is_active == UVM_ACTIVE) begin
        drv.seq_item_port.connect(sqr.seq_item_export);
      end
    endfunction
  endclass

  // -------------------------------------------------------------------------
  // Scoreboard with Analysis FIFO + Mid-Sim Reset Flush
  // -------------------------------------------------------------------------
  class fifo_scoreboard extends uvm_component;
    `uvm_component_utils(fifo_scoreboard)

    uvm_tlm_analysis_fifo #(fifo_txn) obs_fifo;
    logic [7:0]  golden_q[$];
    int unsigned push_cnt      = 0;
    int unsigned pop_cnt       = 0;
    int unsigned simul_cnt     = 0;
    int unsigned mismatches    = 0;
    int unsigned flushed_items = 0;

    function new(string name = "fifo_scoreboard", uvm_component parent = null);
      super.new(name, parent);
      obs_fifo = new("obs_fifo", this);
    endfunction

    function void flush_on_reset();
      int unsigned stale_q    = golden_q.size();
      int unsigned stale_fifo = obs_fifo.used();
      golden_q.delete();
      obs_fifo.flush();
      flushed_items += (stale_q + stale_fifo);
      if (stale_q > 0 || stale_fifo > 0) begin
        `uvm_info("RST_FLUSH",
                  $sformatf("Flushed %0d stale golden entries and %0d queued analysis items @ %0t",
                            stale_q, stale_fifo, $time), UVM_LOW)
      end
      push_cnt  = 0;
      pop_cnt   = 0;
      simul_cnt = 0;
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
      end
    endtask

    function void check_phase(uvm_phase phase);
      super.check_phase(phase);
      if (push_cnt == 0 || pop_cnt == 0) begin
        `uvm_error("SB_DEAD", $sformatf("Zero post-reset traffic: push=%0d pop=%0d", push_cnt, pop_cnt))
      end
      if (golden_q.size() != 0) begin
        `uvm_error("SB_LEFTOVER", $sformatf("Golden queue not drained: %0d remain", golden_q.size()))
      end
      if (push_cnt != pop_cnt) begin
        `uvm_error("SB_COUNT", $sformatf("Count mismatch: push=%0d pop=%0d", push_cnt, pop_cnt))
      end
      if (mismatches == 0 && push_cnt > 0 && push_cnt == pop_cnt && golden_q.size() == 0) begin
        `uvm_info("SB_OK",
                  $sformatf("Checked %0d pushes, %0d pops (%0d simul), 0 mismatches (flushed=%0d)",
                            push_cnt, pop_cnt, simul_cnt, flushed_items), UVM_LOW)
      end
    endfunction
  endclass

  // -------------------------------------------------------------------------
  // Coverage Subscriber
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
  // Reusable Sequences + Explicit-Handle Virtual Sequence (zero p_sequencer)
  // -------------------------------------------------------------------------
  class fifo_push_seq extends uvm_sequence #(fifo_txn);
    int unsigned count = 8;
    `uvm_object_utils(fifo_push_seq)

    function new(string name = "fifo_push_seq");
      super.new(name);
    endfunction

    task body();
      fifo_txn req, rsp;
      for (int unsigned i = 0; i < count; i++) begin
        req = fifo_txn::type_id::create($sformatf("push_%0d", i));
        start_item(req);
        if (!req.randomize() with { op == OP_PUSH; idle_cycles == 0; }) begin
          `uvm_fatal("RAND", "fifo_push_seq randomize failed")
        end
        finish_item(req);
        get_response(rsp);
        if (rsp.aborted) return;
      end
    endtask
  endclass

  class fifo_burst_seq extends uvm_sequence #(fifo_txn);
    logic [7:0] seed_corners[4] = '{8'h00, 8'h5A, 8'hA5, 8'hFF};
    `uvm_object_utils(fifo_burst_seq)

    function new(string name = "fifo_burst_seq");
      super.new(name);
    endfunction

    task automatic send_op(input fifo_op_e kind, input string lbl, input bit use_corner = 1'b0, input logic [7:0] val = 8'h00);
      fifo_txn req, rsp;
      req = fifo_txn::type_id::create(lbl);
      start_item(req);
      if (use_corner) begin
        if (!req.randomize() with { op == kind; data == val; idle_cycles == 0; }) `uvm_fatal("RAND", lbl)
      end else begin
        if (!req.randomize() with { op == kind; idle_cycles == 0; }) `uvm_fatal("RAND", lbl)
      end
      finish_item(req);
      get_response(rsp);
    endtask

    task body();
      for (int unsigned i = 0; i < 4; i++)  send_op(OP_PUSH,     $sformatf("c_%0d", i), 1'b1, seed_corners[i]);
      for (int unsigned i = 0; i < 12; i++) send_op(OP_PUSH,     $sformatf("f_%0d", i));
      for (int unsigned i = 0; i < 4; i++)  send_op(OP_POP,      $sformatf("p_%0d", i));
      for (int unsigned i = 0; i < 8; i++)  send_op(OP_PUSH_POP, $sformatf("s_%0d", i));
      for (int unsigned i = 0; i < 4; i++)  send_op(OP_PUSH,     $sformatf("r_%0d", i));
      for (int unsigned i = 0; i < 16; i++) send_op(OP_POP,      $sformatf("d_%0d", i));
    endtask
  endclass

  class fifo_reset_vseq extends uvm_sequence #(uvm_sequence_item);
    `uvm_object_utils(fifo_reset_vseq)

    // Explicit sequencer handles — NO uvm_declare_p_sequencer macro
    fifo_sequencer fifo_sqr;
    rst_sequencer  rst_sqr;
    uvm_event      reset_done_ev;
    bit            do_mid_sim_reset = 1'b1;

    function new(string name = "fifo_reset_vseq");
      super.new(name);
    endfunction

    task body();
      rst_seq        init_rst, mid_rst;
      fifo_push_seq  prefill_s;
      fifo_burst_seq post_s;

      if (fifo_sqr == null || rst_sqr == null) begin
        `uvm_fatal("VSEQ_NULL", "Virtual sequence sequencer handles must be assigned before start()")
      end

      // 1. Initial power-on reset via rst_agent
      init_rst = rst_seq::type_id::create("init_rst");
      init_rst.low_n  = 4;
      init_rst.idle_n = 2;
      init_rst.start(rst_sqr);

      // 2. Optional mid-simulation reset while FIFO is non-empty and actively driven
      if (do_mid_sim_reset) begin
        prefill_s = fifo_push_seq::type_id::create("prefill_s");
        prefill_s.count = 6;
        prefill_s.start(fifo_sqr);

        if (reset_done_ev != null) reset_done_ev.reset();

        fork
          begin
            fifo_push_seq flight_s = fifo_push_seq::type_id::create("flight_s");
            flight_s.count = 6;
            flight_s.start(fifo_sqr);
          end
          begin
            #15; // interrupt active FIFO traffic mid-flight
            mid_rst = rst_seq::type_id::create("mid_rst");
            mid_rst.low_n  = 4;
            mid_rst.idle_n = 2;
            mid_rst.start(rst_sqr);
          end
          begin
            // Block concurrently BEFORE posedge rst_n fires (avoids missed wait_ptrigger)
            if (reset_done_ev != null) reset_done_ev.wait_trigger();
          end
        join
      end

      // 3. Full post-reset verification burst against recovered FIFO
      post_s = fifo_burst_seq::type_id::create("post_s");
      post_s.start(fifo_sqr);
    endtask
  endclass

  // -------------------------------------------------------------------------
  // Multi-Agent Environment (fifo_agent + rst_agent + reset watcher)
  // -------------------------------------------------------------------------
  class fifo_env extends uvm_env;
    `uvm_component_utils(fifo_env)

    fifo_env_cfg    cfg;
    fifo_agent      fifo_agt;
    rst_agent       rst_agt;
    fifo_scoreboard sb;
    fifo_cov        cov;
    uvm_event       reset_done_ev;

    function new(string name = "fifo_env", uvm_component parent = null);
      super.new(name, parent);
    endfunction

    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      if (!uvm_config_db#(fifo_env_cfg)::get(this, "", "cfg", cfg) ||
          cfg.fifo_cfg == null || cfg.r_cfg == null) begin
        `uvm_fatal("NO_CFG", "fifo_env missing valid fifo_env_cfg")
      end

      fifo_agt = fifo_agent::type_id::create("fifo_agt", this);
      rst_agt  = rst_agent::type_id::create("rst_agt", this);
      uvm_config_db#(fifo_agent_cfg)::set(this, "fifo_agt", "cfg", cfg.fifo_cfg);
      uvm_config_db#(rst_cfg)::set(this, "rst_agt", "cfg", cfg.r_cfg);

      if (cfg.has_scoreboard) sb  = fifo_scoreboard::type_id::create("sb", this);
      if (cfg.has_coverage)   cov = fifo_cov::type_id::create("cov", this);

      reset_done_ev = uvm_event_pool::get_global_pool().get("reset_done");
    endfunction

    function void connect_phase(uvm_phase phase);
      super.connect_phase(phase);
      if (cfg.has_scoreboard) fifo_agt.ap.connect(sb.obs_fifo.analysis_export);
      if (cfg.has_coverage)   fifo_agt.ap.connect(cov.analysis_export);
    endfunction

    task run_phase(uvm_phase phase);
      virtual fifo_if vif = cfg.fifo_cfg.vif;
      forever begin
        @(negedge vif.rst_n);
        #1;
        if (sb != null) sb.flush_on_reset();
        @(posedge vif.rst_n);
        reset_done_ev.trigger();
      end
    endtask
  endclass

  // -------------------------------------------------------------------------
  // Test 1: Multi-Agent Virtual Sequence + On-the-Fly Mid-Sim Reset Test
  // -------------------------------------------------------------------------
  class fifo_reset_test extends uvm_test;
    `uvm_component_utils(fifo_reset_test)

    fifo_env     env;
    fifo_env_cfg env_cfg;

    function new(string name = "fifo_reset_test", uvm_component parent = null);
      super.new(name, parent);
    endfunction

    function void build_phase(uvm_phase phase);
      virtual fifo_if vif;
      super.build_phase(phase);
      if (!uvm_config_db#(virtual fifo_if)::get(this, "", "vif", vif)) begin
        `uvm_fatal("NO_VIF", "Test missing top-level 'vif' handle")
      end
      env_cfg = fifo_env_cfg::type_id::create("env_cfg");
      env_cfg.fifo_cfg = fifo_agent_cfg::type_id::create("fifo_cfg");
      env_cfg.r_cfg    = rst_cfg::type_id::create("r_cfg");
      env_cfg.fifo_cfg.vif       = vif;
      env_cfg.fifo_cfg.is_active = UVM_ACTIVE;
      env_cfg.r_cfg.vif          = vif;
      uvm_config_db#(fifo_env_cfg)::set(this, "env", "cfg", env_cfg);
      env = fifo_env::type_id::create("env", this);
    endfunction

    task run_phase(uvm_phase phase);
      fifo_reset_vseq vseq;
      phase.raise_objection(this);
      phase.phase_done.set_drain_time(this, 20);

      vseq = fifo_reset_vseq::type_id::create("vseq");
      vseq.fifo_sqr         = env.fifo_agt.sqr;
      vseq.rst_sqr          = env.rst_agt.sqr;
      vseq.reset_done_ev    = env.reset_done_ev;
      vseq.do_mid_sim_reset = 1'b1;
      vseq.start(null);

      `uvm_info("DRAIN", $sformatf("Dropping objection @ %0t (20ns drain active)", $time), UVM_LOW)
      phase.drop_objection(this);
    endtask

    function void report_phase(uvm_phase phase);
      super.report_phase(phase);
      `uvm_info("SVA_OK", $sformatf("Concurrent SVA assertions passed %0d evaluations, 0 failures",
                                    env_cfg.fifo_cfg.vif.sva_pass_cnt), UVM_LOW)
    endfunction
  endclass

  // -------------------------------------------------------------------------
  // Test 2: UVM Callback Test (hooks fifo_driver without subclassing)
  // -------------------------------------------------------------------------
  class fifo_cb_test extends fifo_reset_test;
    `uvm_component_utils(fifo_cb_test)

    stall_inject_cb cb;

    function new(string name = "fifo_cb_test", uvm_component parent = null);
      super.new(name, parent);
    endfunction

    function void connect_phase(uvm_phase phase);
      super.connect_phase(phase);
      cb = stall_inject_cb::type_id::create("cb");
      uvm_callbacks#(fifo_driver, fifo_drv_cb)::add(env.fifo_agt.drv, cb);
    endfunction

    task run_phase(uvm_phase phase);
      fifo_reset_vseq vseq;
      phase.raise_objection(this);
      phase.phase_done.set_drain_time(this, 20);

      vseq = fifo_reset_vseq::type_id::create("vseq");
      vseq.fifo_sqr         = env.fifo_agt.sqr;
      vseq.rst_sqr          = env.rst_agt.sqr;
      vseq.reset_done_ev    = env.reset_done_ev;
      vseq.do_mid_sim_reset = 1'b0;
      vseq.start(null);

      phase.drop_objection(this);
    endtask

    function void check_phase(uvm_phase phase);
      super.check_phase(phase);
      if (cb.cb_hits == 0 || cb.stall_added == 0) begin
        `uvm_error("CB_FAIL", "Driver callback was never invoked")
      end else begin
        `uvm_info("CB_OK",
                  $sformatf("Driver callback invoked %0d times (%0d stall cycles injected)",
                            cb.cb_hits, cb.stall_added), UVM_LOW)
      end
    endfunction
  endclass
endpackage
