interface fifo_if #(
  parameter int DATA_W = 8,
  parameter int DEPTH  = 16,
  parameter int CNT_W  = $clog2(DEPTH) + 1
) (
  input logic clk
);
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

  // CSR signals (tied idle in Stages 01-05; active in Stage 06 RAL)
  logic              csr_wr;
  logic              csr_rd;
  logic [3:0]        csr_addr;
  logic [31:0]       csr_wdata;
  logic [31:0]       csr_rdata;

  // Driver clocking block: race-free drive after edge, sample pre-edge ready/valid
  clocking drv_cb @(posedge clk);
    default input #1step output #1;
    output rst_n, push_valid, push_data, pop_ready;
    output csr_wr, csr_rd, csr_addr, csr_wdata;
    input  push_ready, pop_valid, pop_data, full, empty, count, csr_rdata;
  endclocking

  // Passive monitor clocking block: input-only pre-edge sampling
  clocking mon_cb @(posedge clk);
    default input #1step;
    input rst_n, push_valid, push_ready, push_data;
    input pop_valid, pop_ready, pop_data;
    input full, empty, count;
  endclocking
endinterface
