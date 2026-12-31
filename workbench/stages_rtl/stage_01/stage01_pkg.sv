`include "uvm_macros.svh"
package stage01_pkg;
  import uvm_pkg::*;

  class fifo_env extends uvm_env;
    `uvm_component_utils(fifo_env)

    function new(string name = "fifo_env", uvm_component parent = null);
      super.new(name, parent);
    endfunction

    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      `uvm_info("ENV", "build_phase (top-down)", UVM_LOW)
    endfunction

    function void connect_phase(uvm_phase phase);
      super.connect_phase(phase);
      `uvm_info("ENV", "connect_phase (bottom-up)", UVM_LOW)
    endfunction
  endclass

  class fifo_live_test extends uvm_test;
    `uvm_component_utils(fifo_live_test)

    fifo_env       env;
    virtual fifo_if vif;
    int            checks_passed;

    function new(string name = "fifo_live_test", uvm_component parent = null);
      super.new(name, parent);
      checks_passed = 0;
    endfunction

    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      env = fifo_env::type_id::create("env", this);
      if (!uvm_config_db#(virtual fifo_if)::get(this, "", "vif", vif)) begin
        `uvm_fatal("NO_VIF", "Virtual interface 'vif' missing from config_db")
      end
      `uvm_info("TEST", "build_phase complete; vif retrieved", UVM_LOW)
    endfunction

    task automatic apply_reset();
      vif.rst_n      <= 1'b0;
      vif.push_valid <= 1'b0;
      vif.push_data  <= 8'h00;
      vif.pop_ready  <= 1'b0;
      // Tie CSR ports idle cleanly in Stages 01-05
      vif.csr_wr     <= 1'b0;
      vif.csr_rd     <= 1'b0;
      vif.csr_addr   <= 4'h0;
      vif.csr_wdata  <= 32'h0;
      repeat (3) @(posedge vif.clk);
      vif.rst_n <= 1'b1;
      @(posedge vif.clk);
      if (!vif.empty || vif.full || vif.count !== 5'd0) begin
        `uvm_error("RST_CHK", $sformatf("Bad reset state: empty=%0b full=%0b count=%0d",
                                         vif.empty, vif.full, vif.count))
      end else begin
        checks_passed++;
        `uvm_info("RST", "Reset verified: empty=1 full=0 count=0", UVM_LOW)
      end
    endtask

    task automatic push_byte(input logic [7:0] val);
      vif.push_data  <= val;
      vif.push_valid <= 1'b1;
      @(posedge vif.clk);
      while (!vif.push_ready) @(posedge vif.clk);
      `uvm_info("PUSH", $sformatf("Committed 0x%02h (pre-count=%0d)", val, vif.count), UVM_LOW)
      vif.push_valid <= 1'b0;
    endtask

    task automatic pop_expect(input logic [7:0] exp_val);
      logic [7:0] got;
      vif.pop_ready <= 1'b1;
      @(posedge vif.clk);
      while (!vif.pop_valid) @(posedge vif.clk);
      got = vif.pop_data;
      vif.pop_ready <= 1'b0;
      if (got !== exp_val) begin
        `uvm_error("MISMATCH", $sformatf("Pop mismatch: got=0x%02h exp=0x%02h", got, exp_val))
      end else begin
        checks_passed++;
        `uvm_info("POP", $sformatf("Verified 0x%02h (pre-count=%0d)", got, vif.count), UVM_LOW)
      end
    endtask

    task automatic push_pop_same_cycle(input logic [7:0] p_val, input logic [7:0] exp_val);
      logic [7:0] got;
      vif.push_data  <= p_val;
      vif.push_valid <= 1'b1;
      vif.pop_ready  <= 1'b1;
      @(posedge vif.clk);
      got = vif.pop_data;
      vif.push_valid <= 1'b0;
      vif.pop_ready  <= 1'b0;
      if (got !== exp_val) begin
        `uvm_error("MISMATCH", $sformatf("Simul pop mismatch: got=0x%02h exp=0x%02h", got, exp_val))
      end else begin
        checks_passed++;
        `uvm_info("SIMUL", $sformatf("Simul push=0x%02h pop=0x%02h verified", p_val, got), UVM_LOW)
      end
    endtask

    task run_phase(uvm_phase phase);
      // Test-owned objection keeps run_phase alive for all DUT cycles
      phase.raise_objection(this);
      apply_reset();

      // Drive 4 sequential pushes into sync_fifo
      push_byte(8'hA1);
      push_byte(8'hB2);
      push_byte(8'hC3);
      push_byte(8'hD4);

      // Simultaneous push (0xE5) and pop (expect 0xA1)
      push_pop_same_cycle(8'hE5, 8'hA1);

      // Drain remaining 4 words in FIFO order
      pop_expect(8'hB2);
      pop_expect(8'hC3);
      pop_expect(8'hD4);
      pop_expect(8'hE5);

      @(posedge vif.clk);
      if (!vif.empty || vif.count !== 5'd0) begin
        `uvm_error("END_CHK", $sformatf("FIFO not empty at end: count=%0d", vif.count))
      end else begin
        checks_passed++;
        `uvm_info("DONE", $sformatf("All %0d checks passed; FIFO drained", checks_passed), UVM_LOW)
      end
      phase.drop_objection(this);
    endtask

    function void report_phase(uvm_phase phase);
      super.report_phase(phase);
      `uvm_info("REPORT", $sformatf("Final checks_passed=%0d", checks_passed), UVM_LOW)
    endfunction
  endclass
endpackage
