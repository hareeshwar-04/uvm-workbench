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
endinterface
