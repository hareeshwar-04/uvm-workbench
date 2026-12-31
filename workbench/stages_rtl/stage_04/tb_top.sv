module tb_top;
  import uvm_pkg::*;
  import stage04_pkg::*;

  logic clk = 1'b0;
  always #5 clk = ~clk;

  fifo_if #(.DATA_W(8), .DEPTH(16)) vif (.clk(clk));

  sync_fifo #(.DATA_W(8), .DEPTH(16)) dut (
    .clk        (clk),
    .rst_n      (vif.rst_n),
    .push_valid (vif.push_valid),
    .push_ready (vif.push_ready),
    .push_data  (vif.push_data),
    .pop_valid  (vif.pop_valid),
    .pop_ready  (vif.pop_ready),
    .pop_data   (vif.pop_data),
    .full       (vif.full),
    .empty      (vif.empty),
    .count      (vif.count),
    .csr_wr     (vif.csr_wr),
    .csr_rd     (vif.csr_rd),
    .csr_addr   (vif.csr_addr),
    .csr_wdata  (vif.csr_wdata),
    .csr_rdata  (vif.csr_rdata)
  );

  initial begin
    $dumpfile("dump.vcd");
    $dumpvars(0, tb_top);
    // Single top-level vif handoff; test wraps it into structured cfg objects
    uvm_config_db#(virtual fifo_if)::set(null, "uvm_test_top", "vif", vif);
    run_test("fifo_base_test");
  end
endmodule
