`include "uvm_macros.svh"
package stage02_pkg;
  import uvm_pkg::*;

  typedef enum bit [1:0] {
    OP_PUSH     = 2'b00,
    OP_POP      = 2'b01,
    OP_PUSH_POP = 2'b10,
    OP_IDLE     = 2'b11
  } fifo_op_e;

  // -------------------------------------------------------------------------
  // Transaction: explicit manual do_copy / do_compare / do_print (NO field macros)
  // -------------------------------------------------------------------------
  class fifo_txn extends uvm_sequence_item;
    rand fifo_op_e     op;
    rand logic [7:0]   data;
    rand int unsigned  idle_cycles;

    // Non-randomized response fields populated by driver
    logic [7:0]        pop_data;
    bit                push_ok;
    bit                pop_ok;
    int unsigned       wait_cycles;

    constraint c_idle { idle_cycles inside {[0:2]}; }
    constraint c_op_dist {
      op dist {
        OP_PUSH     := 35,
        OP_POP      := 30,
        OP_PUSH_POP := 25,
        OP_IDLE     := 10
      };
    }
    constraint c_data_bounds {
      data dist {
        8'h00           := 5,
        8'hFF           := 5,
        [8'h01:8'hFE]   := 90
      };
    }

    `uvm_object_utils(fifo_txn)

    function new(string name = "fifo_txn");
      super.new(name);
      pop_data    = 8'h00;
      push_ok     = 1'b0;
      pop_ok      = 1'b0;
      wait_cycles = 0;
    endfunction

    virtual function string convert2string();
      return $sformatf("op=%s data=0x%02h idle=%0d pop=0x%02h wait=%0d",
                       op.name(), data, idle_cycles, pop_data, wait_cycles);
    endfunction

    virtual function void do_copy(uvm_object rhs);
      fifo_txn rhs_;
      super.do_copy(rhs);
      if (!$cast(rhs_, rhs)) begin
        `uvm_fatal("CAST", "fifo_txn::do_copy cast failed")
      end
      this.op          = rhs_.op;
      this.data        = rhs_.data;
      this.idle_cycles = rhs_.idle_cycles;
      this.pop_data    = rhs_.pop_data;
      this.push_ok     = rhs_.push_ok;
      this.pop_ok      = rhs_.pop_ok;
      this.wait_cycles = rhs_.wait_cycles;
    endfunction

    virtual function bit do_compare(uvm_object rhs, uvm_comparer comparer);
      fifo_txn rhs_;
      if (!$cast(rhs_, rhs)) return 1'b0;
      return super.do_compare(rhs, comparer) &&
             (this.op          === rhs_.op)          &&
             (this.data        === rhs_.data)        &&
             (this.idle_cycles === rhs_.idle_cycles) &&
             (this.pop_data    === rhs_.pop_data)    &&
             (this.push_ok     === rhs_.push_ok)     &&
             (this.pop_ok      === rhs_.pop_ok)      &&
             (this.wait_cycles === rhs_.wait_cycles);
    endfunction

    virtual function void do_print(uvm_printer printer);
      super.do_print(printer);
      printer.print_string("op", op.name());
      printer.print_field_int("data",        data,        8,  UVM_HEX);
      printer.print_field_int("idle_cycles", idle_cycles, 32, UVM_DEC);
      printer.print_field_int("pop_data",    pop_data,    8,  UVM_HEX);
      printer.print_field_int("wait_cycles", wait_cycles, 32, UVM_DEC);
    endfunction
  endclass

  typedef uvm_sequencer #(fifo_txn) fifo_sequencer;

  // -------------------------------------------------------------------------
  // Base Sequences (explicit create -> start_item -> randomize -> finish_item)
  // -------------------------------------------------------------------------
  class fifo_fill_seq extends uvm_sequence #(fifo_txn);
    int unsigned num_pushes = 18; // > DEPTH=16 to force real full backpressure
    `uvm_object_utils(fifo_fill_seq)

    function new(string name = "fifo_fill_seq");
      super.new(name);
    endfunction

    task body();
      fifo_txn req, rsp;
      for (int unsigned i = 0; i < num_pushes; i++) begin
        req = fifo_txn::type_id::create($sformatf("fill_%0d", i));
        start_item(req);
        if (!req.randomize() with { op == OP_PUSH; idle_cycles == 0; }) begin
          `uvm_fatal("RAND", "fifo_fill_seq randomize failed")
        end
        finish_item(req);
        get_response(rsp);
        `uvm_info("FILL_SEQ", {"rsp: ", rsp.convert2string()}, UVM_HIGH)
      end
    endtask
  endclass

  class fifo_stress_seq extends uvm_sequence #(fifo_txn);
    int unsigned num_items = 16;
    `uvm_object_utils(fifo_stress_seq)

    function new(string name = "fifo_stress_seq");
      super.new(name);
    endfunction

    task body();
      fifo_txn req, rsp;
      for (int unsigned i = 0; i < num_items; i++) begin
        req = fifo_txn::type_id::create($sformatf("stress_%0d", i));
        start_item(req);
        if (!req.randomize()) begin
          `uvm_fatal("RAND", "fifo_stress_seq randomize failed")
        end
        finish_item(req);
        get_response(rsp);
        `uvm_info("STRESS_SEQ", {"rsp: ", rsp.convert2string()}, UVM_HIGH)
      end
    endtask
  endclass

  class fifo_drain_seq extends uvm_sequence #(fifo_txn);
    int unsigned num_pops = 4;
    `uvm_object_utils(fifo_drain_seq)

    function new(string name = "fifo_drain_seq");
      super.new(name);
    endfunction

    task body();
      fifo_txn req, rsp;
      for (int unsigned i = 0; i < num_pops; i++) begin
        req = fifo_txn::type_id::create($sformatf("pop_%0d", i));
        start_item(req);
        if (!req.randomize() with { op == OP_POP; idle_cycles == 0; }) begin
          `uvm_fatal("RAND", "fifo_drain_seq randomize failed")
        end
        finish_item(req);
        get_response(rsp);
        `uvm_info("DRAIN_SEQ", {"rsp: ", rsp.convert2string()}, UVM_HIGH)
      end
    endtask
  endclass

  // -------------------------------------------------------------------------
  // Driver: clocking-block driven valid/ready + backpressure + timeout guard
  // -------------------------------------------------------------------------
  class fifo_driver extends uvm_driver #(fifo_txn);
    `uvm_component_utils(fifo_driver)

    virtual fifo_if vif;
    int unsigned max_wait_cycles = 32;
    int unsigned pushed_cnt      = 0;
    int unsigned popped_cnt      = 0;
    int unsigned backpressure_cy = 0;

    function new(string name = "fifo_driver", uvm_component parent = null);
      super.new(name, parent);
    endfunction

    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      if (!uvm_config_db#(virtual fifo_if)::get(this, "", "vif", vif)) begin
        `uvm_fatal("NO_VIF", "fifo_driver missing virtual interface 'vif'")
      end
    endfunction

    task automatic drive_reset();
      vif.drv_cb.rst_n      <= 1'b0;
      vif.drv_cb.push_valid <= 1'b0;
      vif.drv_cb.push_data  <= 8'h00;
      vif.drv_cb.pop_ready  <= 1'b0;
      // Tie CSR ports idle in Stages 01-05
      vif.drv_cb.csr_wr     <= 1'b0;
      vif.drv_cb.csr_rd     <= 1'b0;
      vif.drv_cb.csr_addr   <= 4'h0;
      vif.drv_cb.csr_wdata  <= 32'h0;
      repeat (3) @(vif.drv_cb);
      vif.drv_cb.rst_n <= 1'b1;
      @(vif.drv_cb);
      `uvm_info("DRV", "Reset released via drv_cb", UVM_LOW)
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
          // Safe abort: release stalled side cleanly (e.g., push while full with no pop)
          if (!push_done && vif.drv_cb.full) begin
            `uvm_info("DRV_BP", $sformatf("Full backpressure held %0d cycles; releasing push", waited), UVM_LOW)
            break;
          end
          if (!pop_done && vif.drv_cb.empty) begin
            `uvm_info("DRV_BP", $sformatf("Empty wait held %0d cycles; releasing pop", waited), UVM_LOW)
            break;
          end
          `uvm_fatal("TIMEOUT", $sformatf("Handshake timeout on %s", req.convert2string()))
        end

        vif.drv_cb.push_valid <= !push_done;
        vif.drv_cb.push_data  <= req.data;
        vif.drv_cb.pop_ready  <= !pop_done;
        @(vif.drv_cb);

        if (!push_done && vif.drv_cb.push_ready) begin
          push_done   = 1'b1;
          rsp.push_ok = 1'b1;
          pushed_cnt++;
        end else if (!push_done) begin
          backpressure_cy++;
        end

        if (!pop_done && vif.drv_cb.pop_valid) begin
          pop_done     = 1'b1;
          rsp.pop_ok   = 1'b1;
          rsp.pop_data = vif.drv_cb.pop_data;
          popped_cnt++;
        end

        waited++;
      end

      vif.drv_cb.push_valid <= 1'b0;
      vif.drv_cb.pop_ready  <= 1'b0;
      rsp.wait_cycles = waited;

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
  // Stage 02 Test (test-owned objection; runtime hook self-check + stimulus)
  // -------------------------------------------------------------------------
  class fifo_stim_test extends uvm_test;
    `uvm_component_utils(fifo_stim_test)

    fifo_sequencer sqr;
    fifo_driver    drv;

    function new(string name = "fifo_stim_test", uvm_component parent = null);
      super.new(name, parent);
    endfunction

    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      sqr = fifo_sequencer::type_id::create("sqr", this);
      drv = fifo_driver::type_id::create("drv", this);
    endfunction

    function void connect_phase(uvm_phase phase);
      super.connect_phase(phase);
      drv.seq_item_port.connect(sqr.seq_item_export);
    endfunction

    function void verify_txn_hooks();
      fifo_txn orig, cloned, copied;
      uvm_object base_h;

      orig = fifo_txn::type_id::create("orig");
      if (!orig.randomize()) `uvm_fatal("RAND", "hook self-check randomize failed")
      orig.pop_data    = 8'h5A;
      orig.push_ok     = 1'b1;
      orig.wait_cycles = 3;

      base_h = orig.clone();
      if (!$cast(cloned, base_h)) `uvm_fatal("CAST", "clone cast failed")
      if (!cloned.compare(orig)) begin
        `uvm_fatal("HOOK_ERR", "cloned.compare(orig) returned 0")
      end

      copied = fifo_txn::type_id::create("copied");
      copied.copy(orig);
      if (!copied.compare(orig)) begin
        `uvm_fatal("HOOK_ERR", "copied.compare(orig) returned 0")
      end

      // Mutate clone and prove compare catches mismatch (also proves no handle aliasing)
      cloned.data = orig.data ^ 8'hFF;
      if (cloned.compare(orig)) begin
        `uvm_fatal("HOOK_ERR", "compare failed to detect mutated clone")
      end

      orig.print();
      `uvm_info("HOOK_OK", {"Manual hooks verified: ", orig.convert2string()}, UVM_LOW)
    endfunction

    task run_phase(uvm_phase phase);
      fifo_fill_seq   fill_s;
      fifo_stress_seq stress_s;
      fifo_drain_seq  drain_s;

      phase.raise_objection(this);
      verify_txn_hooks();

      // Wait briefly for driver reset to release cleanly
      repeat (6) @(drv.vif.drv_cb);

      // 1. Push 17 items (DEPTH=16 -> item #17 intentionally hits real FULL backpressure)
      fill_s = fifo_fill_seq::type_id::create("fill_s");
      fill_s.num_pushes = 17;
      fill_s.start(sqr);

      // 2. Drain 4 items to make room, then launch randomized push/pop/simul/idle stress
      drain_s = fifo_drain_seq::type_id::create("drain_s");
      drain_s.num_pops = 4;
      drain_s.start(sqr);

      stress_s = fifo_stress_seq::type_id::create("stress_s");
      stress_s.num_items = 16;
      stress_s.start(sqr);

      `uvm_info("DONE", $sformatf("Stimulus complete: pushed=%0d popped=%0d backpressure_cycles=%0d",
                                  drv.pushed_cnt, drv.popped_cnt, drv.backpressure_cy), UVM_LOW)
      phase.drop_objection(this);
    endtask
  endclass
endpackage
