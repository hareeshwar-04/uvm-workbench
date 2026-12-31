interface fifo_if #(
  parameter int DATA_W = 8,
  parameter int DEPTH  = 16,
  parameter int CNT_W  = $clog2(DEPTH) + 1
) (
  input logic clk
);
  import uvm_pkg::*;
  `include "uvm_macros.svh"

  logic              rst_n;
  logic              push_valid;
  logic              push_ready;
  logic [DATA_W-1:0] push_data;
  logic              pop_valid;
  logic              pop_ready;
  logic [DATA_W-1:0] pop_data;
  logic              full;
  logic              empty;
  logic [CNT_W-1:0]  count;

  // CSR signals (tied idle in Stage 07 perf/closure regression; active in Stage 06 RAL)
  logic              csr_wr;
  logic              csr_rd;
  logic [3:0]        csr_addr;
  logic [31:0]       csr_wdata;
  logic [31:0]       csr_rdata;

  clocking rst_cb @(posedge clk);
    default input #1step output #1;
    output rst_n;
  endclocking

  clocking drv_cb @(posedge clk);
    default input #1step output #1;
    input  rst_n;
    output push_valid, push_data, pop_ready;
    output csr_wr, csr_rd, csr_addr, csr_wdata;
    input  push_ready, pop_valid, pop_data, full, empty, count, csr_rdata;
  endclocking

  clocking mon_cb @(posedge clk);
    default input #1step;
    input rst_n, push_valid, push_ready, push_data;
    input pop_valid, pop_ready, pop_data;
    input full, empty, count;
  endclocking

  // -------------------------------------------------------------------------
  // Concurrent SVA Assertions + Non-Vacuous Cover Properties
  // -------------------------------------------------------------------------
  int unsigned sva_pass_cnt        = 0;
  int unsigned cov_push_full_stall = 0;
  int unsigned cov_simult_mid      = 0;
  int unsigned cov_rst_clears      = 0;
  int unsigned cov_push_from_empty = 0;

  property p_no_full_and_empty;
    @(posedge clk) disable iff (rst_n !== 1'b1) !(full && empty);
  endproperty
  a_no_full_and_empty: assert property (p_no_full_and_empty)
    sva_pass_cnt++;
  else `uvm_error("SVA_FE", "FIFO asserted full and empty simultaneously")

  property p_count_bounds;
    @(posedge clk) disable iff (rst_n !== 1'b1) (count <= CNT_W'(DEPTH));
  endproperty
  a_count_bounds: assert property (p_count_bounds)
    sva_pass_cnt++;
  else `uvm_error("SVA_CNT", $sformatf("count=%0d exceeded DEPTH=%0d", count, DEPTH))

  property p_pop_valid_implies_not_empty;
    @(posedge clk) disable iff (rst_n !== 1'b1) (pop_valid |-> !empty);
  endproperty
  a_pop_valid_implies_not_empty: assert property (p_pop_valid_implies_not_empty)
    sva_pass_cnt++;
  else `uvm_error("SVA_FWFT", "pop_valid asserted while FIFO is empty")

  property p_rst_clears_state;
    @(posedge clk) disable iff ($isunknown(rst_n))
      (!rst_n) |=> (empty && !full && (count == '0));
  endproperty
  a_rst_clears_state: assert property (p_rst_clears_state)
    sva_pass_cnt++;
  else `uvm_error("SVA_RST", "Reset failed to clear empty/full/count")

  property p_push_valid_stable;
    @(posedge clk) disable iff (rst_n !== 1'b1)
      (push_valid && !push_ready) |=> (push_valid && $stable(push_data));
  endproperty
  a_push_valid_stable: assert property (p_push_valid_stable)
    sva_pass_cnt++;
  else `uvm_error("SVA_STB", "push_valid/push_data changed while stalled")

  // Non-vacuity antecedent-hit tracker (portable across Vivado XSIM 2025.2):
  // Note: XSIM 2025.2 emits WARNING [XSIM 43-4127] and ignores concurrent
  // `cover property` statements. On VCS/Xcelium/Questa, replace this block
  // with native `cover property` directives matching the same conditions.
  always @(posedge clk) begin
    if ($isunknown(rst_n)) begin
      // skip uninitialized startup
    end else if (rst_n === 1'b0) begin
      cov_rst_clears++;
    end else begin
      if (push_valid && !push_ready && full)                      cov_push_full_stall++;
      if ((push_valid && push_ready) && (pop_valid && pop_ready)) cov_simult_mid++;
      if (empty && push_valid && push_ready)                      cov_push_from_empty++;
    end
  end
endinterface
